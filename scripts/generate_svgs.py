#!/usr/bin/env python3
"""Generates dist/terminal.svg and dist/snake.svg for the GitHub profile README."""
import json
import os
import pathlib
import urllib.request
from html import escape

USER = "hasnain2o"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = pathlib.Path("dist")

# ---------- theme ----------
BG = "#0d1117"
EMPTY = "#161b22"
BORDER = "#30363d"
TEXT = "#c9d1d9"
MUTED = "#8b949e"
BLUE = "#58a6ff"
PROMPT = "#3fb950"
GREEN_LEVELS = ["#0e4429", "#006d32", "#26a641", "#39d353"]
SNAKE_HEAD = "#7ee787"
SNAKE_BODY = "#2ea043"
MONO = "ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', monospace"

# ---------- snake settings ----------
CELL, GAP = 11, 3
STEP = CELL + GAP
PAD_X, PAD_Y = 22, 64
BODY_SEGMENTS = 10
SEGMENT_SPACING = 2       # cells between each body part
SECONDS_PER_CELL = 0.075  # speed: lower = faster

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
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
            "User-Agent": "profile-svg-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise SystemExit(json.dumps(payload["errors"], indent=2))
    return payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def build_cells(calendar):
    """Return list of (column, row, count). Row 0 = Sunday."""
    cells = []
    for col, week in enumerate(calendar["weeks"]):
        for day in week["contributionDays"]:
            cells.append((col, day["weekday"], day["contributionCount"]))
    return cells


def serpentine(cells):
    """Order cells column by column, alternating up and down, so the snake never jumps."""
    cols = {}
    for c in cells:
        cols.setdefault(c[0], []).append(c)
    order = []
    for i, col in enumerate(sorted(cols)):
        group = sorted(cols[col], key=lambda c: c[1], reverse=(i % 2 == 1))
        order.extend(group)
    return order


def level_color(count, peak):
    if count == 0:
        return EMPTY
    idx = min(3, int(count / peak * 4))
    return GREEN_LEVELS[idx]


# ---------- terminal.svg ----------
def make_terminal():
    lines = [
        ("cmd", "whoami"),
        ("out", "Hasnain Saleem · Computer Engineering student @ UET"),
        ("cmd", "cat goal.txt"),
        ("out", "Become an SAP ABAP Developer and work in Enterprise Software"),
        ("cmd", "ls ~/skills"),
        ("out", "C++   Python   SQL   MySQL   SQL-Server   NumPy   Pandas"),
        ("out", "Matplotlib   Git   GitHub   Linux   VS-Code"),
        ("cmd", "./status.sh"),
        ("out", "[✔] Git & GitHub    [~] DSA    [~] Problem Solving    [~] SAP Fundamentals"),
        ("cmd", ""),
    ]
    width = 860
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="HEIGHT" viewBox="0 0 {width} HEIGHT">',
        f'<rect width="{width}" height="HEIGHT" rx="12" fill="{BG}" stroke="{BORDER}"/>',
        f'<path d="M1 36 V12 Q1 1 12 1 H{width-12} Q{width-1} 1 {width-1} 12 V36 Z" fill="{EMPTY}"/>',
        '<circle cx="22" cy="18" r="6" fill="#ff5f56"/>',
        '<circle cx="42" cy="18" r="6" fill="#ffbd2e"/>',
        '<circle cx="62" cy="18" r="6" fill="#27c93f"/>',
        f'<text x="{width/2}" y="22" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{MUTED}">bash — hasnain@uet: ~</text>',
    ]
    y = 84
    last_y = y
    for kind, text in lines:
        last_y = y
        if kind == "cmd":
            parts.append(
                f'<text x="24" y="{y}" font-family="{MONO}" font-size="14" xml:space="preserve">'
                f'<tspan fill="{PROMPT}">hasnain</tspan><tspan fill="{MUTED}">@</tspan>'
                f'<tspan fill="{PROMPT}">uet</tspan> <tspan fill="{BLUE}">~</tspan>'
                f'<tspan fill="{TEXT}"> $ </tspan>'
                f'<tspan fill="{TEXT}">{escape(text)}</tspan></text>'
            )
        else:
            parts.append(
                f'<text x="24" y="{y}" font-family="{MONO}" font-size="14" fill="{MUTED}">{escape(text)}</text>'
            )
        y += 24

    # blinking cursor on the last prompt line
    parts.append(
        f'<rect x="158" y="{last_y - 14}" width="9" height="17" fill="{TEXT}">'
        '<animate attributeName="opacity" values="1;1;0;0;1" keyTimes="0;0.5;0.51;0.99;1" dur="1.2s" repeatCount="indefinite"/>'
        "</rect>"
    )
    parts.append("</svg>")
    height = y + 4
    svg = "\n".join(parts)
    return svg.replace("HEIGHT", str(height))


# ---------- snake.svg ----------
def make_snake(calendar):
    cells = serpentine(build_cells(calendar))
    n = len(cells)
    cols = len(calendar["weeks"])
    peak = max((c[2] for c in cells), default=1) or 1
    duration = round(n * SECONDS_PER_CELL, 2)
    per_cell = duration / n

    width = PAD_X * 2 + cols * STEP
    grid_h = 7 * STEP
    bar_y = PAD_Y + grid_h + 28
    bar_w = width - PAD_X * 2
    height = bar_y + 36

    points = [
        (PAD_X + col * STEP + CELL / 2, PAD_Y + row * STEP + CELL / 2)
        for col, row, _ in cells
    ]
    path_d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in points)

    eaten = sum(1 for c in cells if c[2] > 0)
    pct = round(eaten / n * 100) if n else 0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" rx="12" fill="{BG}" stroke="{BORDER}"/>',
        f'<text x="{PAD_X}" y="30" font-family="{MONO}" font-size="14">'
        f'<tspan fill="{PROMPT}">hasnain</tspan><tspan fill="{MUTED}">@</tspan>'
        f'<tspan fill="{PROMPT}">uet</tspan> <tspan fill="{BLUE}">~</tspan>'
        f'<tspan fill="{TEXT}"> $ ./snake --eat contributions</tspan></text>',
        f'<text x="{width - PAD_X}" y="30" text-anchor="end" font-family="{MONO}" font-size="13" fill="{MUTED}">hasnain2o</text>',
        f'<defs><path id="track" d="{path_d}" fill="none"/></defs>',
    ]

    # contribution grid: green boxes get eaten as the snake passes
    for i, (col, row, count) in enumerate(cells):
        x = PAD_X + col * STEP
        y = PAD_Y + row * STEP
        if count == 0:
            parts.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{EMPTY}"/>')
        else:
            g = level_color(count, peak)
            t = (i + 1) / (n + 1)
            parts.append(
                f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{g}">'
                f'<animate attributeName="fill" values="{g};{g};{EMPTY};{EMPTY}" '
                f'keyTimes="0;{t:.5f};{t + 0.001:.5f};1" dur="{duration}s" repeatCount="indefinite"/>'
                "</rect>"
            )

    # snake body (trailing segments, fading out)
    for k in range(BODY_SEGMENTS, 0, -1):
        lag = per_cell * SEGMENT_SPACING * k
        opacity = round(1 - k / (BODY_SEGMENTS + 1), 2)
        parts.append(
            f'<g><animateMotion dur="{duration}s" begin="-{lag:.3f}s" repeatCount="indefinite">'
            '<mpath xlink:href="#track"/></animateMotion>'
            f'<rect x="-5" y="-5" width="10" height="10" rx="3" fill="{SNAKE_BODY}" opacity="{opacity}"/></g>'
        )

    # snake head with eyes
    parts.append(
        f'<g><animateMotion dur="{duration}s" repeatCount="indefinite">'
        '<mpath xlink:href="#track"/></animateMotion>'
        f'<rect x="-6" y="-6" width="12" height="12" rx="3" fill="{SNAKE_HEAD}"/>'
        f'<circle cx="-2" cy="-2" r="1.2" fill="{BG}"/>'
        f'<circle cx="2" cy="-2" r="1.2" fill="{BG}"/></g>'
    )

    # progress bar
    parts.append(
        f'<text x="{PAD_X}" y="{bar_y - 10}" font-family="{MONO}" font-size="13" fill="{MUTED}">progress</text>'
    )
    parts.append(
        f'<text x="{width - PAD_X}" y="{bar_y - 10}" text-anchor="end" font-family="{MONO}" '
        f'font-size="13" fill="{TEXT}">{eaten}/{n} days eaten · {pct}%</text>'
    )
    parts.append(f'<rect x="{PAD_X}" y="{bar_y}" width="{bar_w}" height="10" rx="5" fill="{EMPTY}"/>')
    parts.append(
        f'<rect x="{PAD_X}" y="{bar_y}" width="0" height="10" rx="5" fill="{SNAKE_BODY}">'
        f'<animate attributeName="width" values="0;{bar_w}" dur="{duration}s" repeatCount="indefinite"/>'
        "</rect>"
    )
    parts.append("</svg>")
    return "\n".join(parts)


def main():
    OUT.mkdir(exist_ok=True)
    calendar = fetch_calendar()
    (OUT / "terminal.svg").write_text(make_terminal(), encoding="utf-8")
    (OUT / "snake.svg").write_text(make_snake(calendar), encoding="utf-8")
    print(f"Done. Total contributions: {calendar['totalContributions']}")


if __name__ == "__main__":
    main()
