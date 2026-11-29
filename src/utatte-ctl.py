#!/usr/bin/env python3
"""Media actions for the waybar now-playing module.

usage: utatte-ctl <toggle|next|previous|cycle>

They target the player the bar is showing (~/.local/state/utatte/player)
instead of whatever playerctl would pick, so the buttons always act on the
source you can read. `cycle` moves to the next registered source and pins it in
`manual`, which the feed then prefers until a new track starts a fresh pick.
"""

import os
import subprocess
import sys

import constants

STATE_DIR = constants.STATE_DIR
ACTIONS = {"toggle": "play-pause", "next": "next", "previous": "previous"}


def read(name):
    try:
        with open(os.path.join(STATE_DIR, name), encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def cycle():
    names = [name for name in read("players").splitlines() if name]
    if not names:
        return 1
    try:
        index = names.index(read("player"))
    except ValueError:
        index = -1
    with open(os.path.join(STATE_DIR, "manual"), "w", encoding="utf-8") as handle:
        handle.write(f"{names[(index + 1) % len(names)]}\n")
    return 0


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action == "cycle":
        return cycle()
    if action not in ACTIONS:
        print(f"usage: utatte-ctl {'|'.join([*ACTIONS, 'cycle'])}", file=sys.stderr)
        return 2
    player = read("player")
    args = ["playerctl"]
    if player:
        args += ["-p", player]
    args.append(ACTIONS[action])
    try:
        return subprocess.run(args, capture_output=True, check=False).returncode
    except OSError as error:
        print(f"playerctl: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
