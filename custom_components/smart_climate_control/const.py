DOMAIN = "smart_climate_control"

CONF_HEAT_PUMP = "heat_pump"
CONF_ROOM_SENSOR = "room_sensor"
CONF_OUTSIDE_SENSOR = "outside_sensor"
CONF_AVERAGE_SENSOR = "average_sensor"
CONF_HEAT_PUMP_CONTACT = "heat_pump_contact"
CONF_DOOR_SENSOR = "door_sensor"
CONF_BED_SENSORS = "bed_sensors"
CONF_PRESENCE_TRACKER = "presence_tracker"
CONF_COMFORT_TEMP = "comfort_temp"
CONF_ECO_TEMP = "eco_temp"
CONF_BOOST_TEMP = "boost_temp"
CONF_COOLING_TEMP = "cooling_temp"
CONF_DEADBAND_BELOW = "deadband_below"
CONF_DEADBAND_ABOVE = "deadband_above"
CONF_MAX_HOUSE_TEMP = "max_house_temp"
CONF_WEATHER_COMP_FACTOR = "weather_comp_factor"
CONF_SCHEDULE_ENTITY = "schedule_entity"
CONF_MAX_COMP_TEMP = "max_comp_temp"
CONF_MIN_COMP_TEMP = "min_comp_temp"

DEFAULT_COMFORT_TEMP = 20.0
DEFAULT_ECO_TEMP = 18.0
DEFAULT_BOOST_TEMP = 23.0
DEFAULT_COOLING_TEMP = 22.0
DEFAULT_DEADBAND = 0.5
DEFAULT_MAX_HOUSE_TEMP = 25.0
DEFAULT_WEATHER_COMP_FACTOR = 0.5
DEFAULT_MAX_COMP_TEMP = 25.0
DEFAULT_MIN_COMP_TEMP = 16.0

CONF_ALLOWED_MODES = "allowed_modes"
ALLOWED_HEAT = "heat"
ALLOWED_COOL = "cool"
ALLOWED_BOTH = "both"

CONF_AI_MODE = "ai_mode"
AI_MODE_OFF = "off"
AI_MODE_ADVISORY = "advisory"
AI_MODE_CONTROL = "control"
CONF_OPENAI_API_KEY = "openai_api_key"
CONF_OPENAI_MODEL = "openai_model"
CONF_AI_INTERVAL = "ai_interval"
CONF_AI_HISTORY_HOURS = "ai_history_hours"
DEFAULT_OPENAI_MODEL = "gpt-5.4-mini"
DEFAULT_AI_INTERVAL = 15
DEFAULT_AI_HISTORY_HOURS = 24
# The AI cannot switch on/off once the room is this far past the target
AI_SAFETY_MARGIN = 1.5
