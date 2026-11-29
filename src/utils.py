import json
import re
import subprocess
from ast import Tuple

import constants

screen_width = 0


def sh(args: list[str]) -> str:
    try:
        out = subprocess.run(
            args, capture_output=True, text=True, timeout=5, check=False
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    return out


def to_seconds(value: str) -> float:
    parts = value.strip().split(":")
    try:
        numbers = [float(p) for p in parts]
    except ValueError:
        return 0.0
    total = 0.0
    for number in numbers:
        total = total * 60 + number
    return total


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def write(path: str, text: str) -> None:
    try:
        with open(path, "w", encoding="utf-8") as handle:
            _ = handle.write(f"{text}\n")
    except OSError:
        pass


def track_key(artist: str, title: str) -> str:
    key = re.sub(r"[^a-z0-9 _-]", "", f"{artist.lower()} - {title.lower()}")
    return re.sub(r" +", " ", key).strip()


def parse_lrc(text: str) -> list[tuple[float, str]]:
    """Synced LRC -> [(seconds, text)]; empty bodies are kept as gaps."""
    entries: list[tuple[float, str]] = []
    for line in text.splitlines():
        body = line
        stamps: list[float] = []
        while True:
            match = constants.TS_RE.match(body)
            if not match:
                break
            stamps.append(int(match.group(1)) * 60 + float(match.group(2)))
            body = body[match.end() :]
        body = body.strip()
        if stamps:
            entries.extend((stamp, body) for stamp in stamps)
    return sorted(entries)


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def get_screen_width() -> int:
    """Widest monitor in pixels; the lyric window may take half of it."""
    try:
        monitors = json.loads(sh(["hyprctl", "monitors", "-j"]))
        return max(int(m["width"]) for m in monitors)
    except (ValueError, TypeError, KeyError):
        return 1920


def lyric_cap() -> int:
    """Characters the lyric window may take: half the screen, never below
    LYRIC_MAX, so the ceiling is at worst the configured size."""
    global screen_width
    if screen_width == 0:
        screen_width = get_screen_width()
    return max(constants.LYRIC_MAX, int(screen_width * 0.5 / constants.CHAR_WIDTH))


def fit(text: str, width: int, cut_off: bool = True) -> str:
    """One line inside a window: centred, with the tail cut if it is too long."""
    if cut_off and len(text) > width:
        text = text[: width - 1] + constants.CUT
    room = width - len(text)
    left = room // 2
    return constants.PAD * left + text + constants.PAD * (room - left)
