#!/usr/bin/env python3
"""Generate matched dark/light GitHub stats SVG cards for georgian3590.

Uses only the Python standard library and only aggregates public, non-fork
repositories (excluding the profile README repo itself).
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USERNAME = "georgian3590"
API_BASE = "https://api.github.com"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

LANG_COLORS = {
    "Rust": "#dea584",
    "Python": "#3572A5",
    "Jupyter Notebook": "#da5b0b",
    "Kotlin": "#a97bff",
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Shell": "#89e051",
    "Java": "#b07219",
    "C#": "#178600",
    "Go": "#00add8",
    "C++": "#f34b7d",
    "C": "#555555",
    "Other": "#8b949e",
}

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "card": "#161b22",
        "border": "#30363d",
        "title": "#f0f6fc",
        "text": "#c9d1d9",
        "muted": "#8b949e",
        "accent": "#f46623",
        "accent2": "#58a6ff",
        "track": "#21262d",
        "tile": "#0d1117",
        "dot_stroke": "#0d1117",
    },
    "light": {
        "bg": "#ffffff",
        "card": "#f6f8fa",
        "border": "#d0d7de",
        "title": "#1f2328",
        "text": "#24292f",
        "muted": "#59636e",
        "accent": "#d94e0f",
        "accent2": "#0969da",
        "track": "#e6ebf1",
        "tile": "#ffffff",
        "dot_stroke": "#ffffff",
    },
}


def api_get(path: str) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-stats",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{API_BASE}{path}", headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_stats() -> tuple[list[tuple[str, str]], list[tuple[str, float, str]], str]:
    user = api_get(f"/users/{USERNAME}")
    repos = api_get(f"/users/{USERNAME}/repos?type=owner&per_page=100")

    public_repos = int(user.get("public_repos", 0))
    public_gists = int(user.get("public_gists", 0))
    created_at = user.get("created_at", "2017-08-20T00:00:00Z")
    created_year = dt.datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    years = max(1, round((now - created_year).days / 365.25))

    original = [
        r for r in repos
        if not r.get("private") and not r.get("fork") and r.get("name") != USERNAME
    ]

    lang_bytes: dict[str, int] = {}
    for repo in original:
        langs = api_get(f"/repos/{USERNAME}/{repo['name']}/languages")
        for name, count in langs.items():
            lang_bytes[name] = lang_bytes.get(name, 0) + int(count)

    total = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top = sorted_langs[:5]
    rest = sum(v for _, v in sorted_langs[5:])
    lang_rows: list[tuple[str, float, str]] = [
        (name, (count / total) * 100.0, LANG_COLORS.get(name, "#8b949e"))
        for name, count in top
    ]
    if rest > 0 and (rest / total) * 100.0 >= 0.1:
        lang_rows.append(("Other", (rest / total) * 100.0, LANG_COLORS["Other"]))

    metrics = [
        ("Public Repos", str(public_repos)),
        ("Original Projects", str(len(original))),
        ("Public Gists", str(public_gists)),
        ("Years on GitHub", f"{years}+"),
    ]
    updated = now.strftime("%Y-%m-%d")
    return metrics, lang_rows, updated


def render_svg(
    theme_name: str,
    metrics: list[tuple[str, str]],
    lang_rows: list[tuple[str, float, str]],
    updated: str,
) -> str:
    t = THEMES[theme_name]
    font_sans = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
    font_mono = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

    # Left card: 4 metric tiles (2x2)
    tiles_svg = []
    positions = [(22, 54), (208, 54), (22, 114), (208, 114)]
    for (label, value), (x, y) in zip(metrics, positions):
        tiles_svg.append(
            f'<rect x="{x}" y="{y}" width="174" height="48" rx="8" fill="{t["tile"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{x + 14}" y="{y + 20}" font-family="{font_sans}" font-size="11.5" fill="{t["muted"]}">{html.escape(label)}</text>'
            f'<text x="{x + 14}" y="{y + 39}" font-family="{font_mono}" font-size="17" font-weight="700" fill="{t["title"]}">{html.escape(value)}</text>'
        )

    # Right card: stacked language bar + 2-column legend
    bar_x, bar_y, bar_w, bar_h = 22, 56, 424, 14
    cur_x = float(bar_x)
    segments = []
    for i, (_, pct, color) in enumerate(lang_rows):
        seg_w = (pct / 100.0) * bar_w
        if i == len(lang_rows) - 1:
            seg_w = (bar_x + bar_w) - cur_x
        if seg_w > 0.2:
            segments.append(
                f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{color}"/>'
            )
        cur_x += seg_w

    legend_svg = []
    for idx, (name, pct, color) in enumerate(lang_rows):
        col = idx % 2
        row = idx // 2
        lx = 22 + col * 214
        ly = 92 + row * 24
        legend_svg.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{color}"/>'
            f'<text x="{lx + 18}" y="{ly}" font-family="{font_sans}" font-size="12.5" fill="{t["text"]}">{html.escape(name)}</text>'
            f'<text x="{lx + 200}" y="{ly}" text-anchor="end" font-family="{font_mono}" font-size="12" fill="{t["muted"]}">{pct:.1f}%</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="190" viewBox="0 0 900 190" role="img" aria-label="GitHub Stats for {USERNAME}">
  <defs>
    <clipPath id="lang-bar-clip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="7"/>
    </clipPath>
  </defs>

  <!-- Left card: GitHub Snapshot -->
  <g transform="translate(0, 0)">
    <rect x="0.75" y="0.75" width="403.5" height="188.5" rx="12" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1.5"/>
    <circle cx="26" cy="30" r="4" fill="{t["accent"]}"/>
    <text x="38" y="34.5" font-family="{font_sans}" font-size="14" font-weight="600" fill="{t["title"]}">GitHub Snapshot</text>
    <text x="382" y="34" text-anchor="end" font-family="{font_mono}" font-size="11" fill="{t["muted"]}">@{USERNAME}</text>
    {''.join(tiles_svg)}
  </g>

  <!-- Right card: Language Breakdown -->
  <g transform="translate(432, 0)">
    <rect x="0.75" y="0.75" width="467.5" height="188.5" rx="12" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1.5"/>
    <circle cx="26" cy="30" r="4" fill="{t["accent2"]}"/>
    <text x="38" y="34.5" font-family="{font_sans}" font-size="14" font-weight="600" fill="{t["title"]}">Language Breakdown</text>
    <text x="446" y="34" text-anchor="end" font-family="{font_mono}" font-size="11" fill="{t["muted"]}">public original repos</text>

    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="7" fill="{t["track"]}"/>
    <g clip-path="url(#lang-bar-clip)">
      {''.join(segments)}
    </g>

    {''.join(legend_svg)}
    <text x="446" y="176" text-anchor="end" font-family="{font_mono}" font-size="10" fill="{t["muted"]}">Updated {html.escape(updated)}</text>
  </g>
</svg>
'''


def main() -> None:
    metrics, lang_rows, updated = compute_stats()
    ASSETS.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        svg = render_svg(theme, metrics, lang_rows, updated)
        ET.fromstring(svg)  # Validate XML well-formedness before writing
        out = ASSETS / f"stats-{theme}.svg"
        out.write_text(svg, encoding="utf-8")
        print(f"Wrote {out}")
    print("Metrics:", metrics)
    print("Languages:", [(n, round(p, 1)) for n, p, _ in lang_rows])


if __name__ == "__main__":
    main()
