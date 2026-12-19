"""Random wait and random key."""

MIN_WAIT_S = 5.0


def wait_bounds(interval_s, variation_pct):
    """Shortest and longest possible wait in seconds (before rounding to 0.1 s)."""
    v = variation_pct / 100.0
    return max(MIN_WAIT_S, interval_s * (1 - v)), max(MIN_WAIT_S, interval_s * (1 + v))


def next_wait(rng, interval_s, variation_pct):
    """T x (1 + u), u uniform in [-V, +V], rounded to 0.1 s, never below 5.0 s."""
    v = variation_pct / 100.0
    u = rng.uniform(-v, v) if v else 0.0
    return max(MIN_WAIT_S, round(interval_s * (1 + u), 1))


def pick_key(rng, key_ids):
    """One ticked key, uniformly at random. key_ids must be non-empty."""
    return key_ids[rng.randrange(len(key_ids))]


def format_duration(seconds):
    """'1 min', '2 min 30 s', '45 s'."""
    seconds = int(round(seconds))
    minutes, rest = divmod(seconds, 60)
    if minutes and rest:
        return "%d min %d s" % (minutes, rest)
    if minutes:
        return "%d min" % minutes
    return "%d s" % rest


def timing_hint(interval_s, variation_pct):
    """The live hint under the timing fields."""
    head = format_duration(interval_s)
    if variation_pct == 0:
        return "%s; each wait is exactly %d seconds." % (head, interval_s)
    lo, hi = wait_bounds(interval_s, variation_pct)
    return "%s; each wait is %d–%d seconds." % (head, round(lo), round(hi))


def range_text(interval_s, variation_pct):
    """'every 60 s ± 30% (42–78 s)' for the CLI settings line."""
    if variation_pct == 0:
        return "every %d s" % interval_s
    lo, hi = wait_bounds(interval_s, variation_pct)
    return "every %d s ± %d%% (%d–%d s)" % (interval_s, variation_pct, round(lo), round(hi))


def mm_ss(seconds):
    seconds = max(0, int(round(seconds)))
    return "%d:%02d" % divmod(seconds, 60)
