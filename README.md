<div align="center">

# utatte 🎤

Now playing for [waybar](https://github.com/Alexays/Waybar). Artist, song and a
scrolling lyric line, each as its own module. It reads MPRIS and gets synced
lyrics from [lrclib.net](https://lrclib.net).

![Python](https://img.shields.io/badge/-Python-000?&logo=Python)
![Linux](https://img.shields.io/badge/-Linux-000?&logo=Linux)
![Waybar](https://img.shields.io/badge/-Waybar-000?&logo=Waybar)
![Hyprland](https://img.shields.io/badge/-Hyprland-000?&logo=Hyprland)
![Nix](https://img.shields.io/badge/-Nix-000?&logo=NixOS)
![MIT](https://img.shields.io/badge/license-MIT-blue)

https://github.com/user-attachments/assets/e9ca207a-e911-4d39-a977-448e2f0a7eb7

</div>

## Status: alpha

I'm new to NixOS and this is one of the projects I'm learning it with. Nothing
here is stable. The home manager options, the waybar setup, the state file
layout and the scripts can all change in any commit, with no deprecation and
no migration. If you use it, pin a revision. If you're reading this, it may be
a commit or two behind the code.

## What it does

There's one script, run once per module. All three share state, so you can put
them anywhere in the bar, in any order.

- `custom/utatte-author`: the artist, with a play/pause/stop glyph
- `custom/utatte-song`: the title
- `custom/utatte-lyrics`: a one-line window that scrolls through the synced
  LRC lyrics. The next line slides in as the old one slides out, and it
  starts a little before the timestamp so it has arrived by the time the
  line is sung

Every tick prints one JSON object (`text`, `class`, `tooltip`) in waybar's
`return-type: json` format. The tooltip has the full metadata (title, artist,
album, player, length), so the bar itself stays short. When no player is
running the text is empty and the CSS collapses the module.

When a line changes, the window resizes to fit that line (or the widest line
in the track), clamped so a line normally shows whole and centred. Gaps
marked in the LRC show `...`.

## How it works

- It polls every MPRIS player through `playerctl` and picks the right source
  on its own. Middle-click cycles between players and pins your choice until
  a new track starts.
- Lyrics come from the lrclib search API, looked up by `artist - title`, and
  are cached.
- State is in `~/.local/state/utatte/` (`player`, `players`, `manual`) and the
  lyric cache is in `~/.cache/lyrics/`.

## Usage

Run it directly, from the checkout (the scripts live in `src/`). This is what
waybar runs, one process per module:

```bash
python3 src/main.py <author|song|lyrics> [poll-seconds]
```

Or with [uv](https://docs.astral.sh/uv/). There's nothing to install, since
`pyproject.toml` has metadata only and no dependencies. `uv run` just picks
the interpreter:

```bash
uv run src/main.py <author|song|lyrics>
uv run src/utatte-ctl.py <toggle|next|previous|cycle>
```

From outside the checkout you need to pass both the project and the script
path, which is also how waybar calls it:
`uv run --project ~/utatte ~/utatte/src/main.py lyrics`.

For media controls, use `utatte-ctl`. It targets the player the bar is
showing, not whichever one `playerctl` would pick:

```bash
utatte-ctl <toggle|next|previous|cycle>
```

In the waybar config, left-click toggles playback, scroll up/down skips
tracks and middle-click cycles the source.

## Requirements

- Python 3.11+ (stdlib only, `tomllib` reads the config), `playerctl`, and
  waybar with custom modules
- `hyprctl` (Hyprland), used to measure the screen for the lyric window clamp
- a nerd font for the status glyphs (`constants.ICONS`)

## Configuration

There are two separate places to configure things, and they don't share key
names.

`config.toml` controls the scripts: polling, the roll, window bounds, state
and cache paths. Keys are snake_case and it's read once at startup, so after
editing it you need to reload waybar. Anything waybar draws itself (module
placement, bar styling, per-class text colours) is CSS, lives only in the nix
options, and has no `config.toml` key. The one exception is `nolyric_color`,
the colour of the filler text on tracks without lyrics. The scripts paint it
directly with pango markup, so it overrides the CSS rule.

Everything goes in one optional file, `~/.config/utatte/config.toml`. Missing
keys use their default. Unknown keys are ignored without a warning, so a typo
or a nix camelCase name pasted in will silently do nothing. The nix module
creates this file from its options the first time it activates, then leaves it
alone. It's your file: edit it however you like, nix never rewrites or removes
it.

```toml
# ~/.config/utatte/config.toml
poll_interval = 0.5       # seconds between MPRIS polls
lyric_animation = "roll"  # or "instant": swap lines instead of sliding them
lyric_resize = "line"     # or "track": one width for the whole track
lyric_lead = 0.2          # seconds before a timestamp that the roll starts
lyric_min = 12            # lyric window clamp, in characters
lyric_max = 60
lyric_char_width = 7.5    # bar font advance in px, for the half-screen cap
nolyric_color = ""        # colour for the lyricless filler ("#ff0000");
                          # empty lets the nolyric CSS rule decide

# where the shared state and lyric cache live. `~` works, and relative
# paths are resolved against the config file's directory
state_dir = "~/.local/state/utatte"
cache_dir = "~/.cache/lyrics"
```

## Manual install

This works without nix, on any Wayland compositor running waybar.

1. Install the dependencies. Python 3 comes with every distro and only the
   stdlib is used.

   ```bash
   sudo apt install waybar playerctl   # Debian/Ubuntu
   sudo dnf install waybar playerctl   # Fedora
   sudo pacman -S waybar playerctl     # Arch
   ```

2. Clone the repo and keep the checkout, since everything runs from it. The
   scripts import each other, so the four Python files have to stay together
   (they're in `src/`).

   ```bash
   git clone https://github.com/imLymei/utatte ~/utatte
   ```

   To update, `git pull` and restart waybar. There's no install step to redo.

3. Add the three modules to `~/.config/waybar/config.jsonc`. It's the same
   script with a different field, so each module can go anywhere in the bar:

   ```jsonc
   // in "modules-center", or any position, in any order:
   "modules-center": ["custom/utatte-author", "custom/utatte-song", "custom/utatte-lyrics"],

   // the three modules; only the field and max-length differ:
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
     "max-length": 200,   // the lyric box sizes itself, waybar shouldn't cut it
     "tooltip": true,
     "on-click": "python3 ~/utatte/src/utatte-ctl.py toggle",
     "on-scroll-up": "python3 ~/utatte/src/utatte-ctl.py next",
     "on-scroll-down": "python3 ~/utatte/src/utatte-ctl.py previous",
     "on-click-middle": "python3 ~/utatte/src/utatte-ctl.py cycle"
   }
   ```

4. Add some style to `~/.config/waybar/style.css`. The `idle` class comes from
   the JSON output and collapses the module when nothing is playing:

   ```css
   #custom-utatte-author, #custom-utatte-song, #custom-utatte-lyrics {
     padding: 0 10px;
   }
   #custom-utatte-author.idle, #custom-utatte-song.idle, #custom-utatte-lyrics.idle {
     padding: 0;
   }
   ```

   The class is also `playing` or `paused`, so you can colour by state, e.g.
   `#custom-utatte-song.paused { color: ...; }`. On a track with no synced
   lyrics, the lyric module shows filler text with the class `nolyric`
   (`#custom-utatte-lyrics.nolyric { color: ...; }`). The nix module makes it
   a muted grey by default. `nolyric_color` in `config.toml` overrides that at
   runtime, no rebuild needed.

5. Restart waybar. Each module starts its own `src/main.py` process, and they
   share state through the files in `~/.local/state/utatte/`.

Settings go in `~/.config/utatte/config.toml` (see
[Configuration](#configuration)). Create it even when running from the
checkout, because it's the only place the scripts look. Outside Hyprland, the
half-screen lyric clamp assumes a 1920px screen. If that doesn't fit your bar
font, adjust `lyric_char_width` and the `lyric_min`/`lyric_max` bounds.

## Nix

The repo is a flake and exposes these for `aarch64-linux` and `x86_64-linux`:

- `packages.utatte`: the scripts plus `utatte-run` and `utatte-ctl` wrappers
  that bring `python3`, `playerctl` and `hyprctl` on their PATH. It runs on
  any distro with nix, with or without home manager:

  ```bash
  nix build github:imLymei/utatte
  ./result/bin/utatte-run lyrics   # author | song | lyrics
  ```
- `overlays.default`: `pkgs.utatte` built from your own nixpkgs, so the flake
  doesn't pull in a pinned one
- `homeManagerModules.default`: the module described below
- `devShells.default`: `python3` and `playerctl`, for editing the scripts and
  running them from the checkout
- `checks.packageTest`: imports every script from the installed directory.
  This catches the one packaging mistake that actually happens, since the
  scripts import each other and have to sit in a single directory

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

What the module does:

- links the four scripts one by one into `~/.local/share/utatte/`. Scripts
  are program data, not config, so your `~/.config` only gets one file and
  the module never moves or removes anything there
- creates `~/.config/utatte/config.toml` from its options on first
  activation, only if the file doesn't exist. After that it never touches it,
  and every setting below can be edited in that file directly
- puts `utatte-run` and `utatte-ctl` on your PATH
- defines the three waybar modules (with the click handlers above) on the bar
  you choose, and appends the style

Options: `pollInterval`, `lyricAnimation`, `lyricLead`, `lyricResize`,
`lyricMin`, `lyricMax`, `lyricCharWidth`, `nolyricColor` (the CSS default for
the filler text; `nolyric_color` in the config wins when set), `fields` (which
modules to define), `bar` (which waybar bar to attach to), `waybar` (extra
settings merged into each module) and `srcDir` (a checkout root: the scripts
are symlinked from its `src/` instead of the store copy, so edits apply on the
next waybar reload with `pkill -USR2 waybar`, no rebuild).

Tuning the lyric box and polling:

```nix
utatte = {
  enable = true;

  pollInterval = 0.2;          # react to player changes faster
  lyricAnimation = "instant";  # swap lines instead of sliding them
  lyricResize = "track";       # one width for the whole track
  lyricLead = 0.4;             # start the roll earlier (roll only)
  lyricMin = 16;               # window bounds, in characters
  lyricMax = 48;
  lyricCharWidth = 8.2;        # your bar font's advance, in px
  nolyricColor = "#ff0000";    # filler text on lyricless tracks
};
```

Fewer modules, a different bar, extra waybar settings, and the dev checkout:

```nix
utatte.fields = [ "author" "song" ];    # only define these modules
utatte.bar = "top";                     # attach to programs.waybar.settings.top
utatte.waybar = { max-length = 120; };  # merged into each module's settings
utatte.srcDir = "/home/you/utatte";     # symlink the scripts from a checkout
```

One thing that trips people up: these options only seed
`~/.config/utatte/config.toml`, and they write it only if it doesn't exist.
If you change an option, the running behaviour stays whatever the file says.
Either edit the file, or delete it and rebuild to reseed it from the new
options. `srcDir` is the exception, since it's real module wiring and applies
on every activation.

### Without home manager

Install the package however you like (overlay, `nix profile install`, etc.)
and add the three modules to waybar as in [Manual install](#manual-install),
using `utatte-run <field>` and `utatte-ctl <action>` in place of the
`python3 ~/utatte/src/...` paths. The config file is the same one you'd write
by hand. Without a `config.toml`, the built-in defaults apply.

## Development

`nix develop` in the checkout gives you a shell with `python3` and
`playerctl`. [DEVELOPMENT.md](DEVELOPMENT.md) covers the rest: editing the
scripts live on your bar (`srcDir` plus a waybar reload), testing unpushed
flake changes (the `dev` helper or `--override-input`), the checks, and the
JSON/class contract.

## Contributing

Issues are welcome, especially if the roll looks wrong with your bar font,
another player, or another distro's waybar build. PRs too, but it's alpha and
the structure still moves around, so read [DEVELOPMENT.md](DEVELOPMENT.md)
first. The contracts it documents are the parts I'd like to keep stable.

## License

MIT, see [LICENSE](LICENSE). The lyrics belong to their writers and to
[lrclib.net](https://lrclib.net), which only serves the timing data.
