"""Run state shown outside the window: taskbar badge, window-title suffix, console title. Pure."""

from . import schedule

# badge id -> (window-title suffix, accessible description)
BADGES = {
    "none": ("", ""),
    "running": (" – Running", "Running"),
    "blocked": (" – Running, last nudge blocked", "Running, last nudge blocked"),
    "paused": (" – Paused", "Paused while the computer is locked"),
}


def badge_for(snapshot):
    """'none', 'running', 'blocked' or 'paused' for a status snapshot."""
    state = snapshot["state"]
    if state == "paused_locked":
        return "paused"
    if state != "running":
        return "none"
    last = snapshot.get("last_event")
    if last is not None and last["kind"] == "blocked":
        return "blocked"
    return "running"


def window_title(base, snapshot):
    return base + BADGES[badge_for(snapshot)][0]


def description(snapshot):
    return BADGES[badge_for(snapshot)][1]


def console_title(app_name, snapshot):
    """'Awake Nudge – running, next nudge 0:52' and similar, for the command-line window."""
    badge = badge_for(snapshot)
    if badge == "paused":
        return "%s – paused (computer locked)" % app_name
    if badge == "blocked":
        return "%s – running, last nudge blocked" % app_name
    if badge == "running":
        nxt = snapshot.get("next_in_s")
        if nxt is None:
            return "%s – running" % app_name
        return "%s – running, next nudge %s" % (app_name, schedule.mm_ss(nxt))
    return "%s – stopped" % app_name
