"""Persistent log of when the heat pump turned on and off."""
from datetime import timedelta

from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN

MAX_EVENTS = 500
NOT_A_STATE = ("unknown", "unavailable")


class EventLog:
    """Transitions between off and running."""

    def __init__(self, coordinator) -> None:
        self.coordinator = coordinator
        self.store = Store(coordinator.hass, 1, f"{DOMAIN}.{coordinator.entry.entry_id}.log")
        self.events = []

    async def async_load(self) -> None:
        data = await self.store.async_load()
        self.events = data["events"] if data else []

    async def async_observe(self, state, source: str, reason: str) -> None:
        """Record the state if the heat pump went from off to on or back."""
        if state is None or state.state in NOT_A_STATE:
            return
        action = "off" if state.state == "off" else "on"
        previous = self.events[-1]["action"] if self.events else "off"
        if action == previous:
            return
        event = {
            "time": dt_util.utcnow().isoformat(),
            "action": action,
            "mode": state.state,
            "temperature": state.attributes.get("temperature"),
            "source": source,
            "reason": reason,
        }
        self.events = [*self.events, event][-MAX_EVENTS:]
        await self.store.async_save({"events": self.events})
        self.coordinator.hass.bus.async_fire(
            "logbook_entry",
            {
                "name": "Smart Climate",
                "message": f"heat pump turned {action} ({source}: {reason})",
                "domain": DOMAIN,
                "entity_id": self.coordinator.heat_pump_entity_id,
            },
        )

    def recent(self, count: int = 20) -> list:
        return self.events[-count:][::-1]

    @property
    def last_turned_on(self):
        for event in reversed(self.events):
            if event["action"] == "on":
                return dt_util.parse_datetime(event["time"])
        return None

    def hours_on(self, hours: int = 24) -> float:
        """Running time within the last `hours`."""
        now = dt_util.utcnow()
        start = now - timedelta(hours=hours)
        total, on_since = timedelta(), None
        for event in self.events:
            when = dt_util.parse_datetime(event["time"])
            if event["action"] == "on":
                on_since = on_since or when
            elif on_since:
                total += max(when - max(on_since, start), timedelta())
                on_since = None
        if on_since:
            total += now - max(on_since, start)
        return round(total.total_seconds() / 3600, 2)
