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
![MIT](https://img.shields.io/badge/license-MIT-blue)

![the bar mid-roll: play glyph, artist, title, and one lyric line sliding in](assets/waybar.png)

</div>

## Contents

- [Status](#status-alpha) — what is and is not stable
- [How it works](#how-it-works)
- [Usage](#usage) · [Requirements](#requirements) · [Configuration](#configuration)
- [Manual install](#manual-install) · [Nix](#nix)
- [Development](#development) · [Contributing](#contributing) · [License](#license)

## Status: alpha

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

There are two config planes and they do not share key names. `config.toml`
tunes the **scripts** (polling, the roll, the window bounds, the state/cache
paths — snake_case keys, read once at process start, so edits need a waybar
reload to take effect). Anything that is rendered by waybar itself — module
placement, bar styling, per-class text colours — is CSS, lives only in the
nix options, and has no `config.toml` key; the one exception is
`nolyric_color`, the colour of the lyricless filler, which the scripts paint
directly (pango markup) and which overrides its CSS rule. Unknown keys in
the file are silently ignored, so a typo or a nix camelCase name pasted in
does nothing without complaint.

Everything is tuned through one optional file, `~/.config/utatte/config.toml`.
Missing keys keep their default, unknown keys are ignored. The nix module
below creates this file from its options the first time it activates — and
then leaves it alone: it is a plain file you own, edit it in any editor, nix
never rewrites or removes it.

```toml
# ~/.config/utatte/config.toml
poll_interval = 0.5              # seconds between MPRIS polls
lyric_animation = "roll"  # or "instant": swap lines instead of sliding them
lyric_resize = "line"     # or "track": one width for the whole track
lyric_lead = 0.2          # seconds before a stamp that the roll starts
lyric_min = 12            # lyric window clamp, in characters
lyric_max = 60
lyric_char_width = 7.5    # bar font advance (px), for the half-screen cap
nolyric_color = ""        # paint the lyricless filler this colour ("#ff0000");
                          # empty lets the nolyric CSS rule decide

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
   On a track with no synced lyrics the lyric module shows filler text with
   the class `nolyric` instead (`#custom-utatte-lyrics.nolyric { color: ...; }`)
   — the nix module gives it a muted grey by default. `nolyric_color` in
   `config.toml` overrides that colour at runtime, no rebuild.

5. Restart waybar. Each module starts its own `src/main.py` process; they
   share state through the files under `~/.local/state/utatte/`.

Tweaks go in `~/.config/utatte/config.toml` (see [Configuration](#configuration))
— create it even when the scripts run from the checkout, it is the only place
the scripts look. Outside Hyprland the half-screen lyric clamp assumes a
1920px screen; set `lyric_char_width` and the `lyric_min`/`lyric_max` bounds
to taste if that misfits your bar font.

## Nix

The repo is itself a flake and exposes, for `aarch64-linux` and
`x86_64-linux`:

- `packages.utatte` — the scripts plus `utatte-run` / `utatte-ctl` wrappers
  that carry `python3`, `playerctl` and `hyprctl` on their PATH, so the
  package runs on any distro with nix, home manager or not:

  ```bash
  nix build github:imLymei/utatte
  ./result/bin/utatte-run lyrics   # author | song | lyrics
  ```
- `overlays.default` — `pkgs.utatte` from the consumer's own nixpkgs, no
  pinned nixpkgs pulled in through the flake
- `homeManagerModules.default` — the module below
- `devShells.default` — `python3` + `playerctl` for editing the scripts and
  running them from the checkout
- `checks.packageTest` — imports every script from the installed directory,
  which catches the one packaging mistake that actually bites: the scripts
  import each other, so they must live in a single directory

### Home manager

```nix
# flake inputs
utatte.url = "github:imLymei/utatte";

# home manager imports
imports = [ inputs.utatte.homeManagerModules.default ];

utatte.enable = true;
programs.waybar.settings.main.modules-center = [
  "custom/utatte-author"
  "custom/utatte-song"
  "custom/utatte-lyrics"
];
```

The module:

- links the four scripts, file by file, into `~/.local/share/utatte/` —
  scripts are program data, not config; your `~/.config` gets exactly one
  file, and nothing in the module ever moves or removes anything there
- creates `~/.config/utatte/config.toml` from its options on first
  activation, only if it does not exist; after that it never touches it —
  every setting below is also just editable in that file directly
- puts `utatte-run` and `utatte-ctl` on your PATH
- defines the three waybar modules (with the click handlers above) on the
  chosen bar and appends the style

Module options: `pollInterval`, `lyricAnimation`, `lyricLead`, `lyricResize`,
`lyricMin`, `lyricMax`, `lyricCharWidth`, `nolyricColor` (the filler-text
colour's CSS default — the config's `nolyric_color` wins over it when set),
`fields` (which modules to define),
`bar` (which waybar bar to attach to), `waybar` (extra settings merged into
the module), and `srcDir` (checkout root: symlink the scripts from its `src/`
instead of installing the store copy, so editing them takes effect on the
next waybar reload — `pkill -USR2 waybar` — with no rebuild at all).

Tuning the lyric box and the polling:

```nix
utatte = {
  enable = true;

  pollInterval = 0.2;        # faster reaction to player changes
  lyricAnimation = "instant";  # swap lines instead of sliding them
  lyricResize = "track";       # one width for the whole track, no resizing
  lyricLead = 0.4;             # start the roll earlier (roll only)
  lyricMin = 16;               # window bounds, in characters
  lyricMax = 48;
  lyricCharWidth = 8.2;        # your bar font's advance in px
  nolyricColor = "#ff0000";    # filler text on lyricless tracks
};
```

Fewer modules, a different bar, extra waybar settings, and the dev checkout:

```nix
utatte.fields = [ "author" "song" ];  # define only these modules
utatte.bar = "top";                   # attach to programs.waybar.settings.top
utatte.waybar = { max-length = 120; };  # merged into each module's settings
utatte.srcDir = "/home/you/utatte";   # symlink the scripts from a checkout
```

One caveat that trips people up: these options are the *seed* for
`~/.config/utatte/config.toml` — they write the file only when it does not
exist yet. Change an option and the running behaviour stays what the file
says; either edit the file, or delete it and rebuild to reseed from the new
options (`srcDir` is the exception — it is real module wiring, applied on
every activation).

### Without home manager

Install the package (overlay, `nix profile install`, whatever) and add the
three modules to waybar as in [Manual install](#manual-install), replacing
the `python3 ~/utatte/src/...` paths with `utatte-run <field>` and
`utatte-ctl <action>`. The config file is the same one you would create by
hand; with no `config.toml` the built-in defaults apply.

## Development

`nix develop` in the checkout gives a shell with `python3` and `playerctl`.
The full loop — editing scripts live on your bar (`srcDir` + waybar reload),
testing unpushed flake changes (`dev` helper / `--override-input`), the
checks, and the JSON/class contract — is in
[DEVELOPMENT.md](DEVELOPMENT.md).

## Contributing

Issues welcome — especially where the roll misfits another bar font, another
player, or another distro's waybar build. PRs too, with the alpha caveat: at
this stage the structure moves, so read [DEVELOPMENT.md](DEVELOPMENT.md)
first; the contracts it documents are the parts worth keeping stable.

## License

MIT — see [LICENSE](LICENSE). The lyrics themselves belong to their writers
and to [lrclib.net](https://lrclib.net), which only serves the timing data.
