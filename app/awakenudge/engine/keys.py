"""Key catalogue."""

from collections import namedtuple

Key = namedtuple("Key", "id label vk extended")

ORDER = ("pgup", "pgdn", "f15", "shift")

CATALOGUE = {
    "pgup": Key("pgup", "Page Up", 0x21, True),     # VK_PRIOR, navigation cluster: extended
    "pgdn": Key("pgdn", "Page Down", 0x22, True),   # VK_NEXT
    "f15": Key("f15", "F15", 0x7E, False),          # VK_F15
    "shift": Key("shift", "Shift", 0xA0, False),    # VK_LSHIFT
}


def label(key_id):
    return CATALOGUE[key_id].label


def in_order(key_ids):
    """The given ids in catalogue order (stable choice order for repeatable seeds)."""
    wanted = set(key_ids)
    return tuple(k for k in ORDER if k in wanted)


def join_labels(key_ids, last_word="or"):
    """'Page Up or Page Down', 'Page Up, Page Down or F15', 'F15'."""
    labels = [label(k) for k in in_order(key_ids)]
    if len(labels) == 1:
        return labels[0]
    return ", ".join(labels[:-1]) + " " + last_word + " " + labels[-1]
