<div align="center">

# utatte 🎤

now playing on [waybar](https://github.com/Alexays/Waybar): author, song and a
rolling lyric line as three modules, fed by MPRIS and synced lyrics from
[lrclib.net](https://lrclib.net).

![Python](https://img.shields.io/badge/-Python-000?&logo=Python)
![Linux](https://img.shields.io/badge/-Linux-000?&logo=Linux)
![Waybar](https://img.shields.io/badge/-Waybar-000?&logo=Waybar)
![Hyprland](https://img.shields.io/badge/-Hyprland-000?&logo=Hyprland)
![Nix](https://img.shields.io/badge/-Nix-000?&logo=NixOS)

</div>

## 🚧 Status: alpha

I'm new to NixOS, and this is one of the things I'm learning it with. Nothing
here is stable: the home manager options, the waybar wiring, the state file
layout and the scripts themselves can change at any commit, without
deprecation or a migration. If you use it, pin a revision; if you read it,
expect it to drift from the code for a commit or two.

One script runs as each module; all three share the same state, so the bar can
place the pieces anywhere, in any order:

- `custom/utatte-author` — the artist, with a play/pause/stop glyph
- `custom/utatte-song` — the title
- `custom/utatte-lyrics` — a single-line window that rolls through the synced
  LRC lyrics; the incoming line slides in as the outgoing one leaves, starting
  just before its timestamp so it has landed by the time it is sung

Each tick prints one JSON object (`text`, `class`, `tooltip`) in waybar's
`return-type: json` format. The tooltip carries the full metadata (title,
artist, album, player, length), so the bar line itself stays small. With no
player running the text is empty and the CSS collapses the module.

A line change keeps its width to the line it shows (or to the widest line of
the track), clamped so a line is normally shown whole and centred. Gaps the
LRC marks get `...`.

## How it works

- The feed polls every MPRIS player through `playerctl` and tracks the right
  source automatically; middle-click cycles between registered players and
  pins the pick until a new track starts a fresh one.
- Lyrics are fetched from the lrclib search API keyed on
  `artist - title`, and cached.
- State lives in `~/.local/state/utatte/` (`player`, `players`, `manual`) and
  the lyric cache in `~/.cache/lyrics/`.

## Usage

Directly (this is what waybar runs, one process per module; run it from the
checkout, the scripts live under `src/`):

```bash
python3 src/main.py <author|song|lyrics> [poll-seconds]
```

Or with [uv](https://docs.astral.sh/uv/) — there is nothing to install (the
`pyproject.toml` carries only metadata, no dependencies), `uv run` just picks
the interpreter:

```bash
uv run src/main.py <author|song|lyrics>
uv run src/utatte-ctl.py <toggle|next|previous|cycle>
```

From outside the checkout, both the project and the script path have to be
given, which is also the waybar form:
`uv run --project ~/utatte ~/utatte/src/main.py lyrics`.

Media actions, aimed at the player the bar is showing rather than whatever
`playerctl` would pick:

```bash
utatte-ctl <toggle|next|previous|cycle>
```

The waybar wiring maps clicks accordingly: left-click toggles playback,
scroll up/down skip tracks, middle-click cycles the source.

## Requirements

- Python 3.11+ (stdlib only; `tomllib` reads the config), `playerctl`, waybar
  with custom modules
- `hyprctl` (hyprland) to measure the screen for the lyric window clamp
- a nerd font, for the status glyphs (`constants.ICONS`)

## Configuration

Everything is tuned through one optional file, `~/.config/utatte/config.toml`.
Missing keys keep their default, unknown keys are ignored, and the nix module
below writes this file from its options — so on NixOS you never touch it by
hand.

```toml
# ~/.config/utatte/config.toml
poll = 0.5              # seconds between MPRIS polls
lyric_animation = "roll"  # or "instant": swap lines instead of sliding them
lyric_resize = "line"     # or "track": one width for the whole track
lyric_lead = 0.2          # seconds before a stamp that the roll starts
lyric_min = 12            # lyric window clamp, in characters
lyric_max = 60
lyric_char_width = 7.5    # bar font advance (px), for the half-screen cap

# where the shared state and the lyric cache live; `~` works, and relative
# paths resolve against the config file's directory
state_dir = "~/.local/state/utatte"
cache_dir = "~/.cache/lyrics"
```

## Manual install

Without nix, on any Wayland compositor running waybar.

1. Install the dependencies (python3 ships with every distro; only the stdlib
   is used):

   ```bash
   sudo apt install waybar playerctl   # Debian/Ubuntu
   sudo dnf install waybar playerctl   # Fedora
   sudo pacman -S waybar playerctl     # Arch
   ```

2. Clone the repo and keep the checkout — everything below runs from it, and
   the scripts import each other, so the four Python files stay together (the
   repo keeps them under `src/`):

   ```bash
   git clone https://github.com/imLymei/utatte ~/utatte
   ```

   An update is then just `git pull` in the checkout plus a waybar restart —
   no install step to redo.

3. Add the three modules to `~/.config/waybar/config.jsonc` — the same script
   with a different field, so each can go anywhere in the bar:

   ```jsonc
   // in "modules-center" (or any position, any order):
   "modules-center": ["custom/utatte-author", "custom/utatte-song", "custom/utatte-lyrics"],

   // each of the three, only the field and max-length differ:
   "custom/utatte-author": {
     "exec": "python3 ~/utatte/src/main.py author",
     "return-type": "json",
     "max-length": 80,
     "tooltip": true,
     "on-click": "python3 ~/utatte/src/utatte-ctl.py toggle",
     "on-scroll-up": "python3 ~/utatte/src/utatte-ctl.py next",
     "on-scroll-down": "python3 ~/utatte/src/utatte-ctl.py previous",
     "on-click-middle": "python3 ~/utatte/src/utatte-ctl.py cycle"
   },
   "custom/utatte-song": {
     "exec": "python3 ~/utatte/src/main.py song",
     "return-type": "json",
     "max-length": 80,
     "tooltip": true,
     "on-click": "python3 ~/utatte/src/utatte-ctl.py toggle",
     "on-scroll-up": "python3 ~/utatte/src/utatte-ctl.py next",
     "on-scroll-down": "python3 ~/utatte/src/utatte-ctl.py previous",
     "on-click-middle": "python3 ~/utatte/src/utatte-ctl.py cycle"
   },
   "custom/utatte-lyrics": {
     "exec": "python3 ~/utatte/src/main.py lyrics",
     "return-type": "json",
     "max-length": 200,   // the lyric box sizes itself; waybar must not cut it
     "tooltip": true,
     "on-click": "python3 ~/utatte/src/utatte-ctl.py toggle",
     "on-scroll-up": "python3 ~/utatte/src/utatte-ctl.py next",
     "on-scroll-down": "python3 ~/utatte/src/utatte-ctl.py previous",
     "on-click-middle": "python3 ~/utatte/src/utatte-ctl.py cycle"
   }
   ```

4. Add the style to `~/.config/waybar/style.css`. The `idle` class comes from
   the JSON output and collapses the module when nothing is playing:

   ```css
   #custom-utatte-author, #custom-utatte-song, #custom-utatte-lyrics {
     padding: 0 10px;
   }
   #custom-utatte-author.idle, #custom-utatte-song.idle, #custom-utatte-lyrics.idle {
     padding: 0;
   }
   ```

   Per-state colours are available the same way: the class is also
   `playing`/`paused`, so `#custom-utatte-song.paused { color: ...; }` works.

5. Restart waybar. Each module starts its own `src/main.py` process; they
   share state through the files under `~/.local/state/utatte/`.

Tweaks go in `~/.config/utatte/config.toml` (see [Configuration](#configuration))
— create it even when the scripts run from the checkout, it is the only place
the scripts look. Outside Hyprland the half-screen lyric clamp assumes a
1920px screen; set `lyric_char_width` and the `lyric_min`/`lyric_max` bounds
to taste if that misfits your bar font.

## Nix

The flake exposes a Home Manager module that installs the scripts as one
directory, generates
`~/.config/utatte/config.toml` from its options, defines the waybar modules
(with click handlers and style), and lets you place the fields:

The repo is itself a flake exposing that module, so a nix config just adds it
as an input and imports it:

```nix
# flake inputs
utatte.url = "github:imLymei/utatte";

# home manager imports
imports = [ inputs.utatte.homeModules.utatte ];

utatte.enable = true;
programs.waybar.settings.main.modules-center = [
  "custom/utatte-author"
  "custom/utatte-song"
  "custom/utatte-lyrics"
];
```

Module options: `pollInterval`, `lyricAnimation`, `lyricLead`, `lyricResize`,
`lyricMin`, `lyricMax`, `lyricCharWidth`, `fields` (which modules to define),
`bar` (which waybar bar to attach to), `waybar` (extra settings merged into
the module), and `srcDir` (checkout root: symlink the scripts from its `src/`
instead of installing the store copy, so edits take effect on the next waybar
restart). Without `srcDir`, iterating on the scripts means: push a change,
`nix flake update utatte`, rebuild.
