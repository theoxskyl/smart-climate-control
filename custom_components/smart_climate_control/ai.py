"""OpenAI advisor: decides on/off from sensor history, within safety limits."""
import asyncio
import json
import logging
from datetime import timedelta

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import (
    AI_MODE_CONTROL,
    AI_MODE_OFF,
    AI_SAFETY_MARGIN,
    CONF_AI_HISTORY_HOURS,
    CONF_AI_INTERVAL,
    CONF_AI_MODE,
    CONF_AVERAGE_SENSOR,
    CONF_OPENAI_API_KEY,
    CONF_OPENAI_MODEL,
    CONF_OUTSIDE_SENSOR,
    CONF_ROOM_SENSOR,
    DEFAULT_AI_HISTORY_HOURS,
    DEFAULT_AI_INTERVAL,
    DEFAULT_OPENAI_MODEL,
)

_LOGGER = logging.getLogger(__name__)

API_URL = "https://api.openai.com/v1/chat/completions"

SYSTEM_PROMPT = (
    "You control a home heat pump. Given the current conditions, hourly sensor "
    "history (oldest first) and recent on/off events, decide whether the heat "
    "pump should be on or off for the next interval, in the given mode (heat or "
    "cool). Keep the room near the target, avoid short cycling and do not waste "
    "energy. Use the history to judge how fast the room warms or cools. "
    "Give the reason in one short sentence."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["on", "off"]},
        "reason": {"type": "string"},
    },
    "required": ["action", "reason"],
    "additionalProperties": False,
}


def hourly_averages(samples) -> list:
    """Reduce (datetime, state) samples to one average per hour."""
    buckets = {}
    for when, state in samples:
        try:
            value = float(state)
        except (TypeError, ValueError):
            continue
        hour = dt_util.as_local(when).strftime("%d %H:00")
        buckets.setdefault(hour, []).append(value)
    return [[hour, round(sum(v) / len(v), 1)] for hour, v in buckets.items()]


class AIAdvisor:
    """Ask OpenAI in the background and keep the latest decision."""

    def __init__(self, coordinator) -> None:
        self.coordinator = coordinator
        self.decision = None  # {"action", "reason", "mode", "time"}
        self.error = None
        self._last_request = None
        self._task = None

    def _option(self, key, default):
        return self.coordinator._get_config_value(key, default)

    @property
    def mode(self) -> str:
        if not self._option(CONF_OPENAI_API_KEY, ""):
            return AI_MODE_OFF
        return self._option(CONF_AI_MODE, AI_MODE_OFF)

    @property
    def interval(self) -> timedelta:
        return timedelta(minutes=self._option(CONF_AI_INTERVAL, DEFAULT_AI_INTERVAL))

    def reset(self) -> None:
        self.decision = None
        self.error = None
        self._last_request = None

    def apply(self, action, reason, room, target, mode):
        """Replace the rule based action with the AI one, if that is safe."""
        decision = self.decision
        if (
            self.mode != AI_MODE_CONTROL
            or not decision
            or decision["mode"] != mode
            or dt_util.utcnow() - decision["time"] > self.interval * 2
        ):
            return action, reason

        # Positive = how far the room is past the target on the "satisfied" side
        excess = room - target if mode == "heat" else target - room
        if decision["action"] == "on" and excess >= AI_SAFETY_MARGIN:
            return action, reason
        if decision["action"] == "off" and excess <= -AI_SAFETY_MARGIN:
            return action, reason
        return decision["action"], f"AI: {decision['reason']}"

    def maybe_refresh(self, context: dict) -> None:
        """Start a new request if the interval has passed."""
        if self.mode == AI_MODE_OFF or (self._task and not self._task.done()):
            return
        now = dt_util.utcnow()
        if self._last_request and now - self._last_request < self.interval:
            return
        self._last_request = now
        self._task = self.coordinator.entry.async_create_background_task(
            self.coordinator.hass, self._refresh(context), "smart_climate_ai"
        )

    async def _history(self) -> dict:
        """Hourly history of the temperature sensors from the recorder."""
        hass = self.coordinator.hass
        if "recorder" not in hass.config.components:
            return {}

        from homeassistant.components.recorder import get_instance, history

        hours = self._option(CONF_AI_HISTORY_HOURS, DEFAULT_AI_HISTORY_HOURS)
        start = dt_util.utcnow() - timedelta(hours=hours)
        result = {}
        for name, key in (
            ("room", CONF_ROOM_SENSOR),
            ("outside", CONF_OUTSIDE_SENSOR),
            ("house_average", CONF_AVERAGE_SENSOR),
        ):
            entity_id = self.coordinator.config.get(key)
            if not entity_id:
                continue
            states = await get_instance(hass).async_add_executor_job(
                history.state_changes_during_period, hass, start, None, entity_id
            )
            result[name] = hourly_averages(
                (s.last_updated, s.state) for s in states.get(entity_id, [])
            )
        return result

    async def _refresh(self, context: dict) -> None:
        try:
            payload = dict(context, history=await self._history())
            async with asyncio.timeout(30):
                response = await async_get_clientsession(self.coordinator.hass).post(
                    API_URL,
                    headers={"Authorization": f"Bearer {self._option(CONF_OPENAI_API_KEY, '')}"},
                    json={
                        "model": self._option(CONF_OPENAI_MODEL, DEFAULT_OPENAI_MODEL),
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": json.dumps(payload)},
                        ],
                        "response_format": {
                            "type": "json_schema",
                            "json_schema": {"name": "decision", "strict": True, "schema": SCHEMA},
                        },
                    },
                )
                body = await response.json()
            if response.status != 200:
                message = body.get("error", {}).get("message", "")
                raise ValueError(f"HTTP {response.status}: {message}")
            answer = json.loads(body["choices"][0]["message"]["content"])
            if answer["action"] not in ("on", "off"):
                raise ValueError(f"unexpected action {answer['action']!r}")
            self.decision = {
                "action": answer["action"],
                "reason": str(answer["reason"])[:200],
                "mode": context["mode"],
                "time": dt_util.utcnow(),
            }
            self.error = None
        except Exception as err:  # the rules keep working without the AI
            if self.error is None:
                _LOGGER.warning("OpenAI request failed, using normal rules: %s", err)
            self.error = str(err)[:200] or type(err).__name__
