#!/usr/bin/env python3
"""utatte: author, song and lyric as three waybar modules.

Usage: main.py <author|song|lyrics> [poll-seconds]

Waybar runs one process per module - the same script with a different field,
all sharing the same state (return-type json). Each tick it tracks the right
MPRIS source and, when its own text changes, prints one JSON object:

    {"text": ..., "class": "playing|paused|idle", "tooltip": ...}

Only the lyric module prints a rolling window; author carries the status glyph.
The tooltip is the same on all three, which keeps the bar line itself small.
With no player at all the text is empty and the class is idle, which the
module's own CSS collapses.

The lyric window is as wide as the line it shows (utatte.lyricResize = "track"
keeps one width for the whole track instead), clamped to [LYRIC_MIN,
max(LYRIC_MAX, half the screen)], so a line is normally shown whole and centred.
With animation on the line change slides: the outgoing line leaves to the left
as the incoming one enters from the right, eased so it leaves fast and lands
softly, at most about half a second; with it off the new line is simply there.
Either way it stays one line, so nothing floats over the desktop. A line starts
coming in LEAD (utatte.lyricLead, 0.2s) before its stamp, so the slide has
landed by the time it is sung. A gap the LRC marks with an empty stamp shows
"..." unless nothing but silence follows it.

Shared state (contract with utatte-ctl):
  ~/.local/state/utatte/player   tracked player, short MPRIS name
  ~/.local/state/utatte/players  every registered player
  ~/.local/state/utatte/manual   manual pick (bar middle-click)
  ~/.cache/lyrics/lrc.<key>          cached synced LRC for "artist - title"
"""

import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from random import random

import constants
import utils


class Roller:
    """Holds the lyric window: `animate` slides the lines past each other,
    otherwise a new line is simply there."""

    width: int
    animate: bool
    text: str
    seq: str
    at: int
    end: int
    start: int
    frame: int
    frames: int
    width_start: int
    width_end: int

    def __init__(self, width: int = constants.LYRIC_MIN, animate: bool = True):
        self.width = width
        self.animate = animate
        self.text = ""
        self.seq = ""
        self.at = 0
        self.end = 0
        self.start = 0
        self.frame = 0
        self.frames = 0
        self.width_start = width
        self.width_end = width

    def resize(self, width: int):
        """New window width for a new track: the old line is dropped, so the
        first line of the new one slides in on the new size."""
        if width == self.width:
            return
        self.width = self.width_start = self.width_end = width
        self.text = ""
        self.seq = constants.PAD * width
        self.at = self.end = self.start = self.frame = self.frames = 0

    def retarget(self, text: str, forward: bool = True, width: int | None = None):
        """Queue a slide from the visible line to `text`, easing the window to
        `width` over the same frames when it has to change."""
        if text == self.text:
            return
        old = self.text
        # an empty side gets a whole window of space, so the text slides in
        # (or out) instead of just swapping
        gap = constants.GAP if old and text else constants.PAD * self.width
        if forward:
            self.seq = f"{old}{gap}{text}"
            self.at, self.end = 0, len(old) + len(gap)
        else:
            self.seq = f"{text}{gap}{old}"
            self.at, self.end = len(text) + len(gap), 0
        self.start = self.at
        self.width_start = self.width
        self.width_end = width or self.width
        distance = abs(self.end - self.start)
        self.frames = min(
            max(-(-distance // constants.ROLL_STEP), constants.ROLL_MIN_FRAMES),
            constants.ROLL_MAX_FRAMES,
        )
        self.frame = 0
        if not self.animate:
            self.at = self.end
            self.width = self.width_end
            self.frames = 0
        self.text = text

    def next_frame(self):
        """One frame of the eased slide; True while it is still moving."""
        if self.frame >= self.frames:
            self.at = self.end
            return False
        self.frame += 1
        # ease-out cubic: it leaves fast and lands softly
        p = self.frame / self.frames
        eased = 1 - (1 - p) ** 3
        self.at = self.start + round((self.end - self.start) * eased)
        self.width = self.width_start + round(
            (self.width_end - self.width_start) * eased
        )
        return self.frame < self.frames

    def get_visible_text(self):
        if self.at == self.end:
            return utils.fit(self.text, self.width)
        # mid-roll: the slice slides through the window, still centred in it
        window = self.seq[self.at : self.at + self.width]
        return utils.fit(window, self.width, False)


class Feed:
    """MPRIS + lyrics state behind the bar line."""

    player: str
    status: str
    title: str
    artist: str
    album: str
    source: str
    length: float
    position: float
    entries: list[tuple[float, str]]
    index: int
    shown: str
    is_fetching: bool
    _lyrics: list[tuple[float, str]]
    _lyrics_key: tuple[str, int, int] | None
    _fetching: set[str]

    def __init__(self):
        self.player = ""
        self.status = "Stopped"
        self.title = ""
        self.artist = ""
        self.album = ""
        self.source = ""
        self.length = 0.0
        self.position = 0.0
        self.entries = []
        self.index = -1
        self.shown = ""  # last text printed; waybar calls it text
        self.is_fetching = False
        self._lyrics = []
        self._lyrics_key = None
        self._fetching = set()  # cache paths already being searched

    def player_names(self) -> list[tuple[str, str]]:
        rows: list[tuple[str, str]] = []
        for line in utils.sh(
            ["playerctl", "-a", "-f", constants.STATUS_FIELDS, "status"]
        ).splitlines():
            name, _, status = line.partition("%%")
            if name and status:
                rows.append((name.strip(), status.strip()))
        return rows

    def pick(self, rows: list[tuple[str, str]]) -> tuple[str, str]:
        """Manual pick, then Playing, then last-active (Paused), then anything.

        {{playerName}} is the short name that `playerctl -p` accepts, unlike the
        instance names `playerctl -l` prints.
        """
        by_name = dict(rows)
        manual = utils.read(os.path.join(constants.STATE_DIR, "manual"))
        if manual in by_name:
            return manual, by_name[manual]
        for wanted in ("Playing", "Paused"):
            for name, status in rows:
                if status == wanted:
                    return name, status
        if rows:
            return rows[0]
        return "", "Stopped"

    def update(self) -> None:
        rows = self.player_names()
        if rows:
            names = "".join(f"{name}\n" for name in sorted({n for n, _ in rows}))
            try:
                with open(
                    os.path.join(constants.STATE_DIR, "players"), "w", encoding="utf-8"
                ) as f:
                    _ = f.write(names)
            except OSError:
                pass

        player, status = self.pick(rows)
        if player:
            utils.write(os.path.join(constants.STATE_DIR, "player"), player)
        self.player = player
        self.status = status if player else "Stopped"

        if not player:
            self.title = self.artist = self.album = self.source = ""
            self.entries = []
            self.index = -1
            self.position = 0.0
            return

        title, artist, album, source, length = self.meta(player)
        self.position = utils.to_seconds(
            utils.sh(["playerctl", "-p", player, "position"])
        )
        self.title, self.artist, self.album, self.source = title, artist, album, source
        self.length = length
        self.entries = self.load_lyrics(title, artist, length)
        # the roll starts LEAD early, so the line has landed by its own stamp
        self.index = self.line_index(self.position + constants.LEAD)

    def meta(self, player: str) -> tuple[*tuple[str, ...], float]:
        out = utils.sh(
            ["playerctl", "-p", player, "-f", constants.META_FIELDS, "metadata"]
        )
        fields = [field.strip() for field in out.splitlines()]
        while len(fields) < 5:
            fields.append("")
        try:
            # mpris:length is microseconds
            length = float(fields[4]) / 1000000.0
        except ValueError:
            length = 0.0
        return (*fields[:4], length)

    def load_lyrics(
        self, title: str, artist: str, length: float
    ) -> list[tuple[float, str]]:
        """Cached LRC for the track, re-parsed only when that file changes.

        A missing file means a network search, and that has to wait on lrclib,
        so it runs on a thread: the bar line must never stall behind it. The
        next tick picks the file up once the thread has written it.
        """
        if not title:
            return []
        path = os.path.join(
            constants.CACHE_DIR, f"lrc.{utils.track_key(artist, title)}"
        )
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            self.fetch_async(title, artist, length, path)
        try:
            info = os.stat(path)
            key = (path, info.st_mtime_ns, info.st_size)
        except OSError:
            return []
        if key != self._lyrics_key:
            try:
                with open(path, encoding="utf-8") as handle:
                    self._lyrics = utils.parse_lrc(handle.read())
            except OSError:
                self._lyrics = []
            self._lyrics_key = key
        return self._lyrics

    def fetch_async(self, title: str, artist: str, length: float, path: str) -> None:
        """Start the search once per track; the main loop only ever waits 0."""
        if path in self._fetching:
            return
        self._fetching.add(path)
        threading.Thread(
            target=self.fetch, args=(title, artist, length, path), daemon=True
        ).start()

    def fetch(self, title: str, artist: str, length: float, path: str) -> None:
        """One lrclib search per track, on its own thread; the marker stops
        refetch storms."""
        self.is_fetching = True

        marker = os.path.join(
            constants.CACHE_DIR, f"searched.{os.path.basename(path)[4:]}"
        )

        if os.path.isfile(marker):
            if time.time() - os.path.getmtime(path) >= 60 * 60 * 24 * 7:
                os.remove(marker)
            else:
                self.is_fetching = False
                return

        os.makedirs(constants.CACHE_DIR, exist_ok=True)
        query = urllib.parse.urlencode(
            {"q": f"{title} {artist}", "length": int(length or 0)}
        )
        request = urllib.request.Request(
            f"{constants.API}?{query}", headers={"User-Agent": constants.USER_AGENT}
        )

        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                results = json.loads(response.read().decode("utf-8", "replace"))
        except (OSError, ValueError):
            results = []

        open(marker, "w", encoding="utf-8").close()
        matches = [r for r in results if isinstance(r, dict) and r.get("syncedLyrics")]
        if not matches:
            self.is_fetching = False
            return

        def delta(item):
            self.is_fetching = False
            return abs(float(item.get("duration") or 0) - (length or 0))

        best_delta_matches = [r for r in matches if delta(r) < 20]
        best = matches[0]

        if len(best_delta_matches) > 0:
            best = best_delta_matches[0]
            for r in range(1, len(best_delta_matches)):
                lyric = best_delta_matches[r]
                if lyric["id"] > best["id"]:
                    best = lyric

        temp = f"{path}.part"
        with open(temp, "w", encoding="utf-8") as handle:
            handle.write(best["syncedLyrics"])
        os.replace(temp, path)

        self.is_fetching = False

    def line_index(self, position: float) -> int:
        index = -1
        for i, (stamp, _) in enumerate(self.entries):
            if stamp > position:
                break
            index = i
        return index

    def roll_wait(self) -> float | None:
        """Seconds until the next line should start rolling in, None when the
        lyrics are done. `index` already counts LEAD, so this is the wait that
        lands the slide on the stamp itself; the poll alone would be too coarse
        to catch it."""
        following = self.index + 1
        if not self.entries or following >= len(self.entries):
            return None
        return self.entries[following][0] - constants.LEAD - self.position

    def lyric(self, offset: int = 0) -> str:
        index = self.index + offset
        if not self.entries or index < 0 or index >= len(self.entries):
            return constants.ELLIPSIS
        text = self.entries[index][1]
        # an empty stamp is the song only pausing, so say so - unless nothing
        # but silence follows it, which is the end of the lyrics
        if not text and any(entry[1] for entry in self.entries[index + 1 :]):
            return constants.ELLIPSIS
        return text

    def window_width(self, line: str = "") -> int:
        """How wide the lyric box has to be: in `line` mode the line on screen
        now, in `track` mode the longest line of the whole track. Clamped to the
        floor and to half the screen."""
        if constants.RESIZE == "track" and self.entries:
            widest = max(len(text) for _, text in self.entries)
        else:
            widest = len(line)
        return max(constants.LYRIC_MIN, min(widest, utils.lyric_cap()))

    def text(self, field: str, window: str) -> str:
        """What one of the three bar modules shows. waybar parses it as Pango
        markup, so the values stay escaped."""
        if not self.player:
            return ""
        if field == "author":
            glyph = constants.ICONS.get(self.status, constants.ICONS["Stopped"])
            return f"{glyph} {utils.esc(self.artist)}".strip()
        if field == "song":
            return utils.esc(self.title)
        return utils.esc(window)

    def tooltip(self) -> str:
        """The details that do not fit the bar line."""
        if not self.player:
            return "nothing playing"
        rows = [f"<b>{utils.esc(self.title or '(no track)')}</b>"]
        if self.artist:
            rows.append(utils.esc(self.artist))
        if self.album:
            rows.append(f"<i>{utils.esc(self.album)}</i>")
        rows.append(f"{utils.esc(self.player)} · {self.status}")
        if self.length:
            rows.append(f"{utils.clock(self.position)} / {utils.clock(self.length)}")
        rows.append(
            f"lyrics: {len(self.entries)} lines" if self.entries else "lyrics: none"
        )
        return "\n".join(rows)


def main():
    os.makedirs(constants.STATE_DIR, exist_ok=True)
    os.makedirs(constants.CACHE_DIR, exist_ok=True)
    field = sys.argv[1] if len(sys.argv) > 1 else "lyrics"
    if field not in constants.FIELDS:
        sys.exit(f"field must be one of {', '.join(constants.FIELDS)}")
    poll = float(sys.argv[2]) if len(sys.argv) > 2 else constants.POLL
    feed = Feed()
    roller = Roller(animate=constants.ANIMATION == "roll")
    last_index = feed.index
    last_title: str = "__NON_NULL_TITLE__"
    has_no_lyric: bool = False
    no_lyric_text: str = ""

    rolling = False
    while True:
        started = time.monotonic()
        if rolling:
            # a frame of the roll: the MPRIS poll stays out of the animation,
            # which is what made the slide stutter over a second
            rolling = roller.next_frame()
        else:
            feed.update()
            lyric = feed.lyric()
            width = None

            if feed.is_fetching:
                lyric = "Loading..."
            else:
                has_no_lyric = len(feed.entries) == 0
                if has_no_lyric:
                    if last_title != feed.title:
                        no_lyric_text = constants.NO_LYRIC_TEXTS[
                            round(random() * len(constants.NO_LYRIC_TEXTS) - 1)
                        ]

                    lyric = no_lyric_text

            if field == "lyrics":
                if constants.RESIZE == "track":
                    # one width for the whole track, so a new track drops the
                    # line
                    roller.resize(feed.window_width(lyric))
                else:
                    # the box follows the line, eased along with the slide
                    width = feed.window_width(lyric)
            if lyric != roller.text:
                roller.retarget(lyric, forward=feed.index >= last_index, width=width)
                rolling = field == "lyrics" and roller.frames > 0
            last_index = feed.index

        # only the lyric module animates; author and song just print a value
        window = roller.get_visible_text() if field == "lyrics" else ""
        line = feed.text(field, window)
        if line != feed.shown:
            feed.shown = line
            cls = (
                "idle"
                if not line
                else "nolyric"
                if has_no_lyric or feed.is_fetching and field == "lyrics"
                else feed.status.lower()
            )
            # nolyric_color in config.toml paints the filler through
            # pango markup, so the colour is settable without a rebuild;
            # with it empty the bar's CSS rule for `nolyric` decides
            text = (
                f'<span foreground="{constants.NOLYRIC_COLOR}">{line}</span>'
                if cls == "nolyric" and constants.NOLYRIC_COLOR
                else line
            )
            # the tooltip only refreshes with the line; that is often enough.
            # waybar accepts only one class here, and the slot goes to the
            # state: `idle` collapses the padding through the module's own CSS,
            # so the bar keeps no gap when nothing is playing. A lyricless
            # track's lyric module gets `nolyric` instead, for a muted styling
            # of the filler text. (Per-module styling uses the node id, which
            # already names the module.)
            print(
                json.dumps(
                    {
                        "text": text,
                        "class": cls,
                        "tooltip": feed.tooltip(),
                    }
                ),
                flush=True,
            )

        # frames run at the animation rate; an idle tick waits for the next
        # line's roll, capped by the poll interval so state still stays fresh
        if rolling:
            time.sleep(constants.ROLL_MS / 1000)
        else:
            wait = poll
            if field == "lyrics":
                ahead = feed.roll_wait()
                if ahead is not None and 0 < ahead < wait:
                    wait = ahead
            time.sleep(max(0.0, wait - (time.monotonic() - started)))

        last_title = feed.title


if __name__ == "__main__":
    main()
