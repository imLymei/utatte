import os
import re
import tomllib
from typing import Any

# everything is tuned through one optional TOML file; missing keys keep their
# default and unknown keys are ignored. state_dir and cache_dir accept `~`
# and resolve against the config file's directory when relative.
CONFIG_FILE = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "utatte",
    "config.toml",
)

DEFAULTS = {
    "state_dir": os.path.join(
        os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"),
        "utatte",
    ),
    "cache_dir": os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "lyrics"
    ),
    "poll_interval": 0.5,
    # "roll" slides the lines past each other, "instant" swaps them; "line"
    # makes the window as wide as the line on screen, "track" as wide as the
    # widest line of the whole track
    "lyric_animation": "roll",
    "lyric_resize": "line",
    # a line starts showing this many seconds before its stamp, so the slide
    # is over by the time the line is actually sung
    "lyric_lead": 0.2,
    # the window is as wide as the line it shows, or as the widest line of the
    # track in "track" mode, clamped to [lyric_min, max(lyric_max, half the
    # screen)]; half the screen is measured in characters using
    # lyric_char_width, the advance of the bar's font
    "lyric_min": 12,
    "lyric_max": 60,
    "lyric_char_width": 7.5,
    # paints the filler text of lyricless tracks directly (any CSS colour
    # string) through pango markup; empty means fall back to the bar's CSS
    # rule for the `nolyric` class
    "nolyric_color": "#a0a0aa",
}


def _load() -> dict[str, Any]:
    try:
        with open(CONFIG_FILE, "rb") as handle:
            return tomllib.load(handle)
    except (OSError, ValueError):
        return {}


_CONFIG = _load()


def _setting(name: str):
    return _CONFIG[name] if name in _CONFIG else DEFAULTS[name]


def _path(name: str) -> str:
    value = os.path.expanduser(str(_setting(name)))
    if not os.path.isabs(value):
        value = os.path.join(os.path.dirname(CONFIG_FILE), value)
    return os.path.normpath(value)


STATE_DIR = _path("state_dir")
CACHE_DIR = _path("cache_dir")
LAST_UPDATED_PATH: str = os.path.join(CACHE_DIR, "updated_at")
POLL = max(float(_setting("poll_interval")), 0.05)
API = "https://lrclib.net/api/search"
USER_AGENT = "utatte/1.0 (personal desktop)"

STATUS_FIELDS = "{{playerName}}%%{{status}}"
META_FIELDS = (
    "{{xesam:title}}\n{{xesam:artist}}\n{{xesam:album}}\n"
    "{{playerName}}\n{{mpris:length}}"
)

NO_LYRIC_TEXTS = [
    "*-,._.,-*-,.",
    "/\\/\\/\\/\\/\\/\\",
    "｡･ﾟ★｡ ﾟ ★｡ ✧ ﾟ∴ ﾟ",
    "_T_T_T_T_T_",
    "s5S5s*s5S5s*",
    ":) (: :) (: :) (:",
    "c'est la vie",
    "im going back to 505",
    "falling, dreaming...",
    "i skipped my highscholl prom",
    "falling, dreaming...",
    "you lost your earrings in her bed",
    "i use arch btw",
    "lovefool4you",
    "good vibes :)",
    "unloading our memories...",
    "mic check!",
    "good night, day or evening!",
    "your turn!",
    "i'm a weirdo!1!!1",
    "like him...",
    "Jane, your early!",
    "you're just a little bit late",
    "life goes on and on and on",
    "i thought i saw your face today",
    "oh babydoll...",
    "chi city! chi city!",
]
ICONS = {
    "Playing": "\uf04b",
    "Paused": "\uf04c",
    "Stopped": "\uf04d",
}  # nerd-font glyphs
FIELDS = ("author", "song", "lyrics")

TS_RE = re.compile(r"^\[(\d+):(\d+(?:\.\d+)?)\]")
# non-breaking space keeps waybar from trimming the padding, so a short lyric
# still occupies a full window and the bar layout does not jitter
PAD = "\xa0"  # U+00A0, not a normal space

ANIMATION = str(_setting("lyric_animation"))
RESIZE = str(_setting("lyric_resize"))
NOLYRIC_COLOR = str(_setting("nolyric_color"))

# the roll is time-based and eased: about ROLL_STEP characters a frame,
# ROLL_MS apart, with an ease-out curve, so it leaves fast and lands softly and
# stays smooth whatever the distance. ROLL_MAX_FRAMES caps one slide at about
# half a second.
ROLL_STEP = 3  # characters a frame covers
ROLL_MS = 20  # frame interval, so 150 characters a second
ROLL_MIN_FRAMES = 4  # a short slide still has to be seen
ROLL_MAX_FRAMES = 25
GAP = "   "  # separator between the outgoing and incoming line
ELLIPSIS = "..."  # shown during a gap that is not the track's last one
CUT = "…"  # shown instead of the tail of a line past the window

LEAD = float(_setting("lyric_lead"))
LYRIC_MIN = int(_setting("lyric_min"))
LYRIC_MAX = int(_setting("lyric_max"))
CHAR_WIDTH = float(_setting("lyric_char_width"))
