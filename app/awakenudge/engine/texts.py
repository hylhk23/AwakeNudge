"""User-facing texts for events, shared by the GUI and the CLI."""

from . import keys as keycat

# Why a nudge did not work. Each cause is something the app has observed; "may" marks a possible reason.
CAUSE_REFUSED = "refused"        # Windows did not take the input
CAUSE_NO_EFFECT = "no_effect"    # Windows took the input, but its idle timer did not restart
CAUSE_POINTER = "pointer"        # the pointer or its screen could not be read
BLOCKED = {
    ("keys", CAUSE_REFUSED): "Key press blocked: Windows refused it. Another program may be blocking input.",
    ("mouse", CAUSE_REFUSED): "Mouse move blocked: Windows refused it. Another program may be blocking input.",
    ("keys", CAUSE_NO_EFFECT): "Key press blocked: it had no effect. An administrator window may be in front.",
    ("mouse", CAUSE_NO_EFFECT): "Mouse move blocked: it had no effect. An administrator window may be in front.",
    ("mouse", CAUSE_POINTER): "Mouse move blocked: the pointer could not be read. A secure screen may be showing.",
}
FALLBACK_ON = "Nudges are blocked. Asking Windows not to sleep instead."
FALLBACK_OFF = "Nudges work again. No longer asking Windows not to sleep."
SLEEP_REFUSED = "Windows refused the request not to sleep. The computer may go to sleep."
PAUSED = "Paused – the computer is locked."
RESUMED = "Resumed"
SKIP_REASONS = {
    "active": "you were active",
    "key_held": "a key was held down",
    "button_held": "a mouse button was held down",
}


def started_text(settings):
    if settings.variation_pct:
        timing = "%d s ± %d%%" % (settings.interval_s, settings.variation_pct)
    else:
        timing = "%d s" % settings.interval_s
    if settings.action == "mouse":
        return "Started (mouse up to %d px, %s)" % (settings.mouse_distance_px, timing)
    return "Started (keys, %s)" % timing


def moved_text(px, outcome):
    if outcome == "back":
        return "Moved the mouse %d px and back" % px
    if outcome == "stopped_by_user":
        return "Moved the mouse %d px; stopped because you moved the mouse." % px
    return "Moved the mouse %d px" % px


def duration_text(seconds):
    """'51 minutes', '1 minute' or '2 h 5 min'."""
    minutes = max(1, int(round(seconds / 60.0)))
    if minutes < 60:
        return "%d minute%s" % (minutes, "" if minutes == 1 else "s")
    return "%d h %d min" % divmod(minutes, 60)


def slept_text(seconds):
    return "The computer was asleep or suspended for about %s." % duration_text(seconds)


def sleep_request_text(snapshot):
    """The 'Sleep request:' status line for a snapshot."""
    state = snapshot["sleep_request"]
    if state == "refused":
        return "Sleep request: refused by Windows"
    if state == "off":
        return "Sleep request: off"
    if snapshot["fallback"]:
        return "Sleep request: on, because nudges are blocked"
    if snapshot["screen_request"]:
        return "Sleep request: on, and the screen stays on"
    return "Sleep request: on"


def counts_text(nudged, skipped, blocked):
    return "Nudged %d, skipped %d, blocked %d." % (nudged, skipped, blocked)


def stopped_text(reason, stop_after_min):
    if reason == "time_limit":
        return "Stopped after %d minutes, as set." % stop_after_min
    if reason == "error":
        return "Stopped because of an unexpected error."
    return "Stopped"


def event_text(kind, detail):
    """GUI text of an event from its kind and detail dict."""
    if kind == "pressed":
        return "Pressed " + keycat.label(detail["key"])
    if kind == "moved":
        return moved_text(detail["px"], detail["outcome"])
    if kind == "skipped":
        return "Skipped (%s)" % SKIP_REASONS[detail["reason"]]
    if kind == "blocked":
        return BLOCKED[detail["action"], detail["cause"]]
    if kind == "fallback_on":
        return FALLBACK_ON
    if kind == "fallback_off":
        return FALLBACK_OFF
    if kind == "sleep_refused":
        return SLEEP_REFUSED
    if kind == "slept":
        return slept_text(detail["seconds"])
    if kind == "paused":
        return PAUSED
    if kind == "resumed":
        return RESUMED
    if kind == "started":
        return detail["text"]
    if kind == "stopped":
        return stopped_text(detail["reason"], detail.get("stop_after_min", 0))
    return detail.get("text", kind)


def last_text(event, clock_text):
    """The 'Last:' status line; clock_text formats the event time."""
    if event is None:
        return "—"
    kind, detail = event["kind"], event["detail"]
    at = clock_text(event["wall"])
    if kind == "pressed":
        return "%s at %s" % (keycat.label(detail["key"]), at)
    if kind == "moved":
        tail = {"back": " and back", "stayed": "", "stopped_by_user": " (you moved the mouse)"}[detail["outcome"]]
        return "mouse %d px%s at %s" % (detail["px"], tail, at)
    if kind == "skipped":
        return "skipped at %s (%s)" % (at, SKIP_REASONS[detail["reason"]])
    if kind == "blocked":
        return "blocked at %s" % at
    return "—"
