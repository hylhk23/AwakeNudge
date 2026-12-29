"""Settings record, defaults, ranges and field-by-field validation."""

from collections import namedtuple

from . import keys as keycat

SCHEMA = 1
ACTIONS = ("keys", "mouse")

# Integer fields: (min, max, unit for messages, label for messages)
INT_RANGES = {
    "mouse_distance_px": (1, 100, "pixels", "Distance"),
    "interval_s": (10, 3600, "seconds", "Interval"),
    "variation_pct": (0, 50, "%", "Random variation"),
    "stop_after_min": (0, 1440, "minutes", "Stop after"),
}
BOOL_FIELDS = ("mouse_back", "only_when_away", "keep_system_awake", "keep_screen_on", "start_on_open")
POSITION_FIELDS = ("window_x", "window_y")

FIELDS = ("action", "keys", "mouse_distance_px", "mouse_back", "interval_s", "variation_pct",
          "only_when_away", "keep_system_awake", "keep_screen_on", "stop_after_min", "start_on_open",
          "window_x", "window_y")

Settings = namedtuple("Settings", FIELDS)

DEFAULTS = Settings(
    action="keys",
    keys=("pgup", "pgdn"),
    mouse_distance_px=10,
    mouse_back=True,
    interval_s=60,
    variation_pct=30,
    only_when_away=True,
    keep_system_awake=True,
    keep_screen_on=False,
    stop_after_min=0,
    start_on_open=False,
    window_x=None,
    window_y=None,
)


class SettingError(ValueError):
    """A value that is not valid for its field. str() is a user-facing sentence."""


def _is_int(value):
    return type(value) is int  # bool is a subclass of int and is refused


def check_field(name, value):
    """Return the normalised value or raise SettingError."""
    if name == "action":
        if isinstance(value, str) and value in ACTIONS:
            return value
        raise SettingError("Action must be keys or mouse.")
    if name == "keys":
        if not isinstance(value, (list, tuple)) or not value:
            raise SettingError("Tick at least one key.")
        if any(not isinstance(k, str) or k not in keycat.CATALOGUE for k in value):
            raise SettingError("Keys must be from: " + ", ".join(keycat.ORDER) + ".")
        if len(set(value)) != len(value):
            raise SettingError("Each key may appear only once.")
        return keycat.in_order(value)
    if name in INT_RANGES:
        lo, hi, unit, label = INT_RANGES[name]
        if not _is_int(value) or not lo <= value <= hi:
            raise SettingError("%s must be %d–%d %s." % (label, lo, hi, unit))
        return value
    if name in BOOL_FIELDS:
        if type(value) is not bool:
            raise SettingError("%s must be true or false." % name)
        return value
    if name in POSITION_FIELDS:
        if value is None or _is_int(value):
            return value
        raise SettingError("%s must be a whole number or null." % name)
    raise SettingError("Unknown setting %s." % name)


def from_dict(data):
    """Field-by-field load.

    Returns (settings, invalid_field_names, newer_schema).
    Missing fields take their default silently; present-but-invalid fields are listed.
    """
    if not isinstance(data, dict):
        raise SettingError("The settings file is not a JSON object.")
    values = DEFAULTS._asdict()
    invalid = []
    for name in FIELDS:
        if name not in data:
            continue
        try:
            values[name] = check_field(name, data[name])
        except SettingError:
            invalid.append(name)
    newer = False
    schema = data.get("schema", SCHEMA)
    if not _is_int(schema) or schema < 1:
        invalid.append("schema")
    elif schema > SCHEMA:
        newer = True
    return Settings(**values), invalid, newer


def to_dict(settings):
    out = {"schema": SCHEMA}
    for name in FIELDS:
        value = getattr(settings, name)
        out[name] = list(value) if name == "keys" else value
    return out


def update(settings, **changes):
    """A new Settings with validated changes; raises SettingError on the first bad value."""
    clean = {name: check_field(name, value) for name, value in changes.items()}
    return settings._replace(**clean)
