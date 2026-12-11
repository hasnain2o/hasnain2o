#!/usr/bin/env python3
"""Generates dist/snake.svg: a random-walking snake that eats contribution boxes."""
import json
import os
import pathlib
import random
import urllib.request

USER = "hasnain2o"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = pathlib.Path("dist")

# ---------- theme ----------
BG = "#0d1117"
BORDER = "#30363d"
EMPTY = "#161b22"
MUTED = "#8b949e"
GREEN_LEVELS = ["#0e4429", "#006d32", "#26a641", "#39d353"]
SNAKE_COLOR = "#2ea043"
MONO = "ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', monospace"

# ---------- layout & behaviour ----------
CELL, GAP = 11, 3
STEP = CELL + GAP
PAD_X, TOP = 22, 44
BODY_LEN = 5                  # snake = head + 5 body parts
MOVES = 320                   # snake moves per loop
SECONDS_PER_MOVE = 0.12       # lower = faster
RESPAWN_MIN, RESPAWN_MAX = 5, 6   # eaten box returns after snake moves this many steps
BODY_OPACITY = [0.75, 0.6, 0.45, 0.3, 0.15]  # head is solid, tail fades out

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { weekday contributionCount } }
      }
    }
  }
}
"""


def fetch_calendar():
    if not TOKEN:
        raise SystemExit("GITHUB_TOKEN environment variable is missing")
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "snake-svg-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise SystemExit(json.dumps(payload["errors"], indent=2))
    return payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def load_grid(calendar):
    """Return {(col, row): count} and number of columns. Row 0 = Sunday."""
    grid = {}
    for col, week in enumerate(calendar["weeks"]):
        for day in week["contributionDays"]:
            grid[(col, day["weekday"])] = day["contributionCount"]
    return grid, len(calendar["weeks"])


def neighbors(p, cols):
    x, y = p
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < cols and 0 <= ny < 7:
            yield (nx, ny)


def simulate(grid, cols, rng):
    """Random walk. Returns snake states (tail->head per frame), eat events, initial visibility."""
    head = rng.choice(list(grid))
    body = [head]
    while len(body) <= BODY_LEN:
        opts = [n for n in neighbors(body[-1], cols) if n not in body]
        if not opts:
            return simulate(grid, cols, rng)
        body.append(rng.choice(opts))

    state = list(reversed(body))           # tail ... head
    states = [state]

    visible = {c: grid[c] > 0 for c in grid}
    for c in state:                        # boxes under the snake at start are already gone
        visible[c] = False
    visible0 = dict(visible)

    respawn = {}
    for c in state:
        if grid[c] > 0:
            respawn.setdefault(rng.randint(RESPAWN_MIN, RESPAWN_MAX), []).append(c)

    events = {}
    for t in range(1, MOVES + 1):
        for c in respawn.pop(t, []):
            visible[c] = True
            events.setdefault(c, []).append((t, True))

        opts = [n for n in neighbors(state[-1], cols) if n not in state]
        if not opts:
            break
        nxt = rng.choice(opts)

        if visible[nxt]:                   # green box in front: eat it
            visible[nxt] = False
            events.setdefault(nxt, []).append((t, False))
            respawn.setdefault(t + rng.randint(RESPAWN_MIN, RESPAWN_MAX), []).append(nxt)

        state = state[1:] + [nxt]
        states.append(state)

    return states, events, visible0


def level_color(count, peak):
    idx = min(3, int(count / peak * 4))
    return GREEN_LEVELS[idx]


def make_svg(grid, cols, rng):
    states, events, visible0 = simulate(grid, cols, rng)
    T = len(states) - 1
    dur = round(T * SECONDS_PER_MOVE, 2)
    peak = max(grid.values()) or 1

    width = PAD_X * 2 + cols * STEP - GAP
    height = TOP + 7 * STEP - GAP + 22

    def xy(col, row):
        return PAD_X + col * STEP, TOP + row * STEP

    time_keys = ";".join(f"{t / T:.5f}" for t in range(T + 1))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" rx="12" fill="{BG}" stroke="{BORDER}"/>',
        f'<text x="{width - PAD_X}" y="28" text-anchor="end" font-family="{MONO}" font-size="13" fill="{MUTED}">hasnain2o</text>',
    ]

    # empty cells
    for (col, row) in grid:
        x, y = xy(col, row)
