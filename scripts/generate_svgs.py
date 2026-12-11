#!/usr/bin/env python3
"""Generates dist/snake.svg: a 5-box snake that roams the whole contribution grid
along a random maze path, eating purple boxes that come back 5-6 moves later."""
import json
import os
import pathlib
import random
import sys
import urllib.request
from collections import defaultdict

sys.setrecursionlimit(10000)

USER = "hasnain2o"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = pathlib.Path("dist")

# ---------- theme ----------
BG = "#0d1117"
BORDER = "#30363d"
EMPTY = "#161b22"
MUTED = "#8b949e"
BOX_LEVELS = ["#3b2466", "#5b3a9a", "#8957e5", "#a371f7"]  # purple boxes by activity
SNAKE_HEAD = "#e2c5ff"
SNAKE_BODY = "#a371f7"

# ---------- snake behaviour ----------
CELL, GAP = 11, 3
STEP = CELL + GAP
PAD_X, TOP = 22, 26
BODY_LEN = 4                              # head + 4 body = 5 boxes long
BODY_OPACITY = [0.7, 0.55, 0.4, 0.25]     # neck -> tail, head is solid
SECONDS_PER_MOVE = 0.15                   # slow. higher = slower
RESPAWN_MIN, RESPAWN_MAX = 5, 6           # eaten box returns after this many moves
LOOPS = 4                                 # simulate a few loops so the state settles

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


def neighbors(p, cells):
    x, y = p
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        n = (x + dx, y + dy)
        if n in cells:
            yield n


def build_loop(cells, rng):
    """Random spanning tree over all cells, then walk around it (Euler tour).
    The result is a closed loop that visits every cell, adjacent steps only,
    and looks random. The snake follows it forever without any jump."""
    root = rng.choice(list(cells))
    visited = {root}
    children = defaultdict(list)
    stack = [root]
    while stack:
        cur = stack[-1]
        opts = [n for n in neighbors(cur, cells) if n not in visited]
        if opts:
            nxt = rng.choice(opts)
            visited.add(nxt)
            children[cur].append(nxt)
            stack.append(nxt)
        else:
            stack.pop()

    seq = [root]

    def walk(u):
        for v in children[u]:
            seq.append(v)
            walk(v)
            seq.append(u)

    walk(root)
    seq.pop()  # last entry is root again. Drop it so the loop closes cleanly.
    return seq


def simulate(grid, cells, seq, rng):
    """Run the eating logic for several loops. Return the state at the start of the
    last loop and every visibility change inside that loop."""
    L = len(seq)
    delay = {c: rng.randint(RESPAWN_MIN, RESPAWN_MAX) for c in cells}
    visible = {c: grid[c] > 0 for c in cells}
    pending = defaultdict(list)
    changes = defaultdict(list)
    last_start = (LOOPS - 1) * L
    init = None

    for t in range(LOOPS * L):
        if t == last_start:
            init = dict(visible)
        for c in pending.pop(t, []):
            visible[c] = True
            if t >= last_start:
                changes[c].append((t - last_start, True))
        head = seq[t % L]
        if visible[head]:
            visible[head] = False
            pending[t + delay[head]].append(head)
            if t >= last_start:
                changes[head].append((t - last_start, False))

    return init, changes, dict(visible), L


def make_svg(grid, cells, cols, seq, init, changes, end_state, L):
    dur = round(L * SECONDS_PER_MOVE, 2)

    width = PAD_X * 2 + cols * STEP - GAP
    height = TOP + 7 * STEP - GAP + 22

    def xy(c):
        col, row = c
        return PAD_X + col * STEP, TOP + row * STEP

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" rx="12" fill="{BG}" stroke="{BORDER}"/>',
        f'<text x="{width - PAD_X}" y="20" text-anchor="end" font-family="monospace" font-size="13" fill="{MUTED}">hasnain2o</text>',
    ]

    # empty background cells
    for c in cells:
        x, y = xy(c)
        parts.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{EMPTY}"/>')

    # purple boxes: disappear when the snake eats them, come back later
    peak = max(grid.values()) or 1
    for c in cells:
        if grid[c] == 0:
            continue
        x, y = xy(c)
        idx = min(3, int(grid[c] / peak * 4))
        color = BOX_LEVELS[idx]
        pts = {0.0: 1 if init[c] else 0}
        for tn, val in changes.get(c, []):
            pts[round(tn / L, 5)] = 1 if val else 0
        pts[1.0] = 1 if end_state[c] else 0
        keys = sorted(pts)
        kts = ";".join(f"{k:.5f}" for k in keys)
        vals = ";".join(str(pts[k]) for k in keys)
        parts.append(
            f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{color}" opacity="{pts[0.0]}">'
            f'<animate attributeName="opacity" calcMode="discrete" dur="{dur}s" repeatCount="indefinite" '
            f'keyTimes="{kts}" values="{vals}"/></rect>'
        )

    # snake: tail first, head last so it sits on top
    key_times = ";".join(f"{t / L:.5f}" for t in range(L + 1))
    for k in range(BODY_LEN, -1, -1):
        xs, ys = [], []
        for t in range(L + 1):
            px, py = xy(seq[(t - k) % L])
            xs.append(str(px))
            ys.append(str(py))
        if k == 0:
            color, opacity = SNAKE_HEAD, 1
        else:
            color, opacity = SNAKE_BODY, BODY_OPACITY[k - 1]
        parts.append(
            f'<rect x="{xs[0]}" y="{ys[0]}" width="{CELL}" height="{CELL}" rx="2" '
            f'fill="{color}" opacity="{opacity}">'
            f'<animate attributeName="x" dur="{dur}s" repeatCount="indefinite" '
            f'keyTimes="{key_times}" values="{";".join(xs)}"/>'
            f'<animate attributeName="y" dur="{dur}s" repeatCount="indefinite" '
            f'keyTimes="{key_times}" values="{";".join(ys)}"/>'
            "</rect>"
        )

    parts.append("</svg>")
    return "\n".join(parts)


def main():
    OUT.mkdir(exist_ok=True)
    calendar = fetch_calendar()
    grid, cols = load_grid(calendar)
    cells = set(grid.keys())
    rng = random.Random()
    seq = build_loop(cells, rng)
    init, changes, end_state, L = simulate(grid, cells, seq, rng)
    svg = make_svg(grid, cells, cols, seq, init, changes, end_state, L)
    (OUT / "snake.svg").write_text(svg, encoding="utf-8")
    print(f"Done: dist/snake.svg ({L} moves per loop, {len(cells)} cells)")


if __name__ == "__main__":
    main()
