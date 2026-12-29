"""Command line: runs with the last saved settings, with optional overrides."""

import argparse
import signal
import sys
import time

from . import store
from .engine import keys as keycat
from .engine import schedule, status
from .engine import settings as st
from .engine.texts import counts_text
from .platform import PlatformNotSupported, get_platform
from .service import Service
from .version import APP_NAME, __version__

EXIT_OK, EXIT_ERROR, EXIT_ARGS, EXIT_RUNNING, EXIT_UNSUPPORTED = 0, 1, 2, 3, 4
MSG_RUNNING = "Awake Nudge is already running (in another window or at the command line)."
POLL_S = 0.25
TEXT_WIDTH = 35


class ArgError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ArgError(message[:1].upper() + message[1:].rstrip(".") + ".")


def _int_in(field):
    lo, hi, unit, label = st.INT_RANGES[field]

    def parse(text):
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError("%s must be a whole number" % label)
        if not lo <= value <= hi:
            raise argparse.ArgumentTypeError("%s must be %d–%d %s" % (label, lo, hi, unit))
        return value
    return parse


def _key_list(text):
    ids = [part.strip().lower() for part in text.split(",") if part.strip()]
    if not ids:
        raise argparse.ArgumentTypeError("--keys needs at least one key")
    unknown = [k for k in ids if k not in keycat.CATALOGUE]
    if unknown:
        raise argparse.ArgumentTypeError("unknown key %s; use %s" % (unknown[0], ", ".join(keycat.ORDER)))
    if len(set(ids)) != len(ids):
        raise argparse.ArgumentTypeError("each key may appear only once")
    return ids


def build_parser():
    p = _Parser(prog="run-cli.bat", add_help=True,
                description="%s %s – command line. With no options it runs with the last saved settings."
                % (APP_NAME, __version__))
    p.add_argument("--action", choices=st.ACTIONS, help="keys or mouse, for this run")
    p.add_argument("--keys", type=_key_list, metavar="LIST", help="keys for this run, e.g. pgup,pgdn (pgup, pgdn, f15, shift)")
    p.add_argument("--distance", type=_int_in("mouse_distance_px"), metavar="PIXELS", help="mouse distance, up to (1–100)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--back", dest="mouse_back", action="store_const", const=True, help="move the pointer back")
    g.add_argument("--stay", dest="mouse_back", action="store_const", const=False, help="leave the pointer where it lands")
    p.add_argument("--interval", type=_int_in("interval_s"), metavar="SECONDS", help="interval (10–3600)")
    p.add_argument("--variation", type=_int_in("variation_pct"), metavar="PERCENT", help="random variation (0–50)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--when-away", dest="only_when_away", action="store_const", const=True, help="only nudge when you are away")
    g.add_argument("--always", dest="only_when_away", action="store_const", const=False, help="nudge every wait")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--no-sleep", dest="keep_system_awake", action="store_const", const=True, help="also ask Windows not to sleep")
    g.add_argument("--allow-sleep", dest="keep_system_awake", action="store_const", const=False, help="ask Windows not to sleep only when nudges are blocked")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--screen-on", dest="keep_screen_on", action="store_const", const=True, help="keep the screen on")
    g.add_argument("--screen-off", dest="keep_screen_on", action="store_const", const=False, help="let the screen turn off")
    p.add_argument("--stop-after", type=_int_in("stop_after_min"), metavar="MINUTES", help="stop after (0–1440, 0 = never)")
    p.add_argument("--save", action="store_true", help="save these options as the new last settings, then run")
    p.add_argument("--show", action="store_true", help="print the saved settings and the data folder, then exit")
    p.add_argument("--dry-run", action="store_true", help="decide and print, but send no input")
    p.add_argument("--seed", type=int, help="fixed random seed (testing)")
    p.add_argument("--version", action="store_true", help="print the version and exit")
    return p


def overrides(args):
    changes = {}
    for field, value in (("action", args.action), ("keys", args.keys), ("mouse_distance_px", args.distance),
                         ("mouse_back", args.mouse_back), ("interval_s", args.interval),
                         ("variation_pct", args.variation), ("only_when_away", args.only_when_away),
                         ("keep_system_awake", args.keep_system_awake), ("keep_screen_on", args.keep_screen_on),
                         ("stop_after_min", args.stop_after)):
        if value is not None:
            changes[field] = value
    return changes


def settings_line(s):
    if s.action == "mouse":
        what = "move the mouse up to %d px %s" % (s.mouse_distance_px, "and back" if s.mouse_back else "(no return)")
    else:
        what = "press " + keycat.join_labels(s.keys)
    parts = [what, schedule.range_text(s.interval_s, s.variation_pct),
             "only when away" if s.only_when_away else "every wait"]
    if s.keep_system_awake:
        parts.append("asks Windows not to sleep")
    if s.keep_screen_on:
        parts.append("keeps the screen on")
    parts.append("stop: " + ("after %d min" % s.stop_after_min if s.stop_after_min else "never"))
    return "Settings: " + " · ".join(parts)


def show_text(s, folder):
    lines = [settings_line(s), "Data folder: %s" % folder]
    if s.action == "mouse":
        lines.append("Keys (not used now): " + keycat.join_labels(s.keys, "and"))
    else:
        lines.append("Mouse (not used now): up to %d px, %s" % (s.mouse_distance_px, "back" if s.mouse_back else "stays"))
    return "\n".join(lines)


def event_line(event, clock_text):
    kind, detail = event["kind"], event["detail"]
    if kind == "started":
        text = "Started"
    elif kind == "stopped":
        nudged, skipped, blocked = detail["counts"]
        if detail["reason"] == "time_limit":
            text = event["text"] + " " + counts_text(nudged, skipped, blocked)
        elif detail["reason"] == "error":
            text = event["text"]
        else:
            text = "Stopped. " + counts_text(nudged, skipped, blocked)
    else:
        text = event["text"]
    line = "%s  %s" % (clock_text(event["wall"]), text)
    if event.get("next_in") is not None and kind != "started":
        line = "%s  %s  next in %s" % (clock_text(event["wall"]), text.ljust(TEXT_WIDTH - 2),
                                      schedule.mm_ss(event["next_in"]))
    return line


def local_clock(wall):
    return time.strftime("%H:%M:%S", time.localtime(wall))


def _out(stream, text):
    if stream is not None:
        stream.write(text + "\n")
        stream.flush()


def main(argv=None, platform=None, clock=None, stdout=None, stderr=None, root=None,
         clock_text=local_clock, max_polls=None, sleep=time.sleep):
    stdout = stdout if stdout is not None else sys.stdout
    stderr = stderr if stderr is not None else sys.stderr
    for stream in (stdout, stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    try:
        args = build_parser().parse_args(argv)
    except ArgError as exc:
        _out(stderr, str(exc))
        _out(stderr, "Use --help for the options.")
        return EXIT_ARGS
    if args.version:
        _out(stdout, "%s %s" % (APP_NAME, __version__))
        return EXIT_OK

    folder, moved = store.data_folder(root)
    loaded = store.load(folder)
    messages = list(loaded.messages)
    if moved:
        messages.insert(0, store.MSG_MOVED % folder)
    if args.show:
        for m in messages:
            _out(stdout, m)
        _out(stdout, show_text(loaded.settings, folder))
        return EXIT_OK

    try:
        settings = st.update(loaded.settings, **overrides(args))
    except st.SettingError as exc:
        _out(stderr, str(exc))
        _out(stderr, "Use --help for the options.")
        return EXIT_ARGS

    if platform is None:
        try:
            platform = get_platform()
        except PlatformNotSupported as exc:
            _out(stderr, str(exc))
            return EXIT_UNSUPPORTED
    if not platform.acquire_single_instance():
        _out(stderr, MSG_RUNNING)
        return EXIT_RUNNING

    if args.save:
        try:
            store.save(folder, settings)
        except OSError as exc:
            _out(stderr, "Settings could not be saved: %s" % exc)
            return EXIT_ERROR

    _out(stdout, "%s %s – command line" % (APP_NAME, __version__))
    if not loaded.found:
        _out(stdout, "No saved settings; using the defaults.")
    for m in messages:
        _out(stdout, m)
    _out(stdout, settings_line(settings))
    _out(stdout, "Press Ctrl+C to stop.")

    import random
    service = Service(platform, settings, rng=random.Random(args.seed) if args.seed is not None else None,
                      clock=clock, dry_run=args.dry_run)
    closing = []

    def on_console_close():
        closing.append(True)
        service.close()

    platform.install_console_handler(on_console_close)
    if hasattr(signal, "SIGBREAK"):
        def on_break(signum, frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGBREAK, on_break)

    threaded = clock is None
    if threaded:
        service.start_thread()
    service.start()
    original_title = platform.get_console_title()
    shown_title = None
    printed = 0
    polls = 0
    code = EXIT_OK
    started = False   # the worker applies Start asynchronously; "stopped" before it is not the end
    try:
        while True:
            if not threaded:
                deadline = service.process()
                if deadline is not None:
                    clock.t = max(clock.t, deadline)
            snap = service.snapshot()
            for event in snap["events"]:
                if event["seq"] > printed:
                    _out(stdout, event_line(event, clock_text))
                    printed = event["seq"]
                    started = started or event["kind"] == "started"
            title = status.console_title(APP_NAME, snap)
            if title != shown_title:
                platform.set_console_title(title)
                shown_title = title
            if snap["error"]:
                _out(stderr, snap["error"].strip().splitlines()[-1])
                code = EXIT_ERROR
                break
            if (started and snap["state"] == "stopped") or closing:
                break
            polls += 1
            if max_polls is not None and polls >= max_polls:
                raise KeyboardInterrupt
            if threaded:
                sleep(POLL_S)
    except KeyboardInterrupt:
        pass
    service.close()
    if not threaded:
        service.process()
    snap = service.snapshot()
    for event in snap["events"]:
        if event["seq"] > printed:
            _out(stdout, event_line(event, clock_text))
            printed = event["seq"]
    if original_title is not None:
        platform.set_console_title(original_title)
    return code
