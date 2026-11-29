# Development

## Layout

Everything meaningful is four stdlib-only Python scripts under `src/`:

- `main.py` — one process per waybar module: polls MPRIS through
  `playerctl`, tracks the source, fetches and syncs lyrics, runs the roll
  animation, prints the JSON line
- `utils.py` — lyric fetching/caching, escaping, shared helpers
- `constants.py` — every default and tuning constant (`CONFIG`, `ICONS`,
  `NO_LYRIC_TEXTS`, roll sizes...), overridden by the config file
- `utatte-ctl.py` — media actions aimed at the player the bar shows

`pyproject.toml` carries metadata only, no dependencies — it exists so
`uv run src/main.py lyrics` picks an interpreter.

The one packaging invariant: **the scripts import each other by sibling
module** (`main.py` → `constants`, `utils`), so they must be installed,
linked and run as one directory — never split per-file. `checks.packageTest`
exists exactly to fail if that breaks: it imports all four from the installed
directory.

## Contracts

Output, one JSON object per changed line (waybar `return-type: json`):

```json
{"text": "...", "class": "...", "tooltip": "..."}
```

`text` may carry pango markup: with `nolyric_color` set, filler lines go
out as `<span foreground="...">…</span>`, so that colour is a config-file
key at runtime; with it empty the bar's `#custom-utatte-lyrics.nolyric`
CSS rule decides.

`class` carries exactly one value — waybar accepts only one — and which one
it is encodes state:

| class | when |
|---|---|
| `playing` / `paused` / `stopped` | the lowercased playerctl status |
| `idle` | the module has nothing to show (the module's own CSS collapses its padding) |
| `nolyric` | the **lyric** module is showing filler text because the track has no synced lyrics — style it muted |

Per-module styling uses the node id (`#custom-utatte-author`, `-song`,
`-lyrics`), so state and module cross-product without two classes.

Config is one file, `$XDG_CONFIG_HOME/utatte/config.toml` (or `~`- and
path-relative values against the config file's directory). Missing keys keep
`constants.py` defaults, unknown keys are ignored — never add required config.

State: `~/.local/state/utatte/` (`player`, `players`, `manual`); lyric cache:
`~/.cache/lyrics/`. Delete either to reset; the cache refetches on demand.

## Environment

Python 3.11+ (needs `tomllib`), stdlib only, plus a running MPRIS player and
`playerctl` for anything to show:

```bash
nix develop                                  # python3 + playerctl
python3 src/main.py <author|song|lyrics>     # watch the JSON on a terminal
python3 src/utatte-ctl.py <toggle|next|previous|cycle>
```

## Testing on your bar, by cost

1. **scripts only — no nix involved.** With `utatte.srcDir` pointed at the
   checkout, the linked scripts *are* your working tree: edit, then
   `pkill -USR2 waybar` (or the module restarts on its own), next poll shows
   the change.
2. **module, package or CSS changes, unpushed.** The consumer config pins a
   github revision in its `flake.lock`; to test the checkout instead, pass it
   as an override. In `nix develop` there is a `dev` helper (bash `shellHook`
   in `devShells`, machine-specific on purpose):

   ```bash
   dev   
        
   # equivalent by hand, from any directory:
   sudo nixos-rebuild test --flake ~/nixos-dotfiles#nixos \
     --override-input utatte path:/path/to/this-checkout
   ```

3. **released changes.** Push, then in the consuming config
   `nix flake update utatte` and rebuild — no overrides left.

## Checks

```bash
nix flake check          # packages for all supported systems + packageTest
python3 -m py_compile src/*.py   # if you have no nix at all
```

For lyric behaviour, force a fresh fetch with `rm -rf ~/.cache/lyrics` and
play the track again; the tooltip shows the lyric line count, which is the
fastest tell that a fetch worked or failed.
