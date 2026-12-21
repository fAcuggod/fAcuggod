#!/usr/bin/env python3
"""Generates animated header-dark.svg and header-light.svg from GitHub's
GraphQL contribution calendar. Standard library only.

Animation loop (12s):
  1. Modular chords (k -> 2k mod 29) draw sequentially around the ring.
  2. The 7 daily contribution cells from the past week glide one by one from
     the input tape into the ring, pulsing and highlighting the running
     cumulative residue (sum mod 29) on the circumference.
  3. The readout converges on the weekly total, its prime factorization, and
     its residue modulo 29.
"""
import datetime
import json
import math
import os
import urllib.request

LOGIN = os.environ.get("GITHUB_LOGIN", "fAcuggod")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

W, H = 840, 276
LOOP = 12.0  # seconds
P = 29
MULT = 2

CX, CY, R = 678.0, 152.0, 74.0
TAPE_X, TAPE_Y, CELL, GAP = 46, 166, 32, 10

THEMES = {
    "dark": {
        "bg": "#0b1220",
        "border": "#1f304d",
        "title": "#f1f5f9",
        "rule": "#233654",
        "subtitle": "#cbd5e1",
        "meta": "#8aa0bc",
        "pill_bg": "#111c30",
        "pill_border": "#274066",
        "pill_text": "#f8d070",
        "ring": "#3b659e",
        "chord": "#60a5fa",
        "chord_opacity": "0.36",
        "node": "#93c5fd",
        "active": "#fbbf24",
        "pulse": "#fbbf24",
        "slot": "#263b5c",
        "cells": ["#111b2e", "#1b3358", "#255799", "#3b82f6", "#f5b942"],
        "cell_text": ["#637a99", "#93c5fd", "#e0f2fe", "#ffffff", "#0b1220"],
    },
    "light": {
        "bg": "#fafcff",
        "border": "#cddbeb",
        "title": "#0f172a",
        "rule": "#d5e2f0",
        "subtitle": "#1e293b",
        "meta": "#52657d",
        "pill_bg": "#eef5ff",
        "pill_border": "#bdd4f2",
        "pill_text": "#1e3a8a",
        "ring": "#6488b8",
        "chord": "#2563eb",
        "chord_opacity": "0.28",
        "node": "#3b82f6",
        "active": "#d97706",
        "pulse": "#d97706",
        "slot": "#c5d6e8",
        "cells": ["#f0f5fb", "#cfe2fb", "#7cb2f8", "#2563eb", "#d97706"],
        "cell_text": ["#7d91aa", "#1e3a8a", "#0f172a", "#ffffff", "#ffffff"],
    },
}

SUPERSCRIPTS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def factorize_str(n: int) -> str:
    if n <= 1:
        return ""
    rem = n
    factors = []
    d = 2
    while d * d <= rem:
        exp = 0
        while rem % d == 0:
            rem //= d
            exp += 1
        if exp:
            factors.append((d, exp))
        d += 1 if d == 2 else 2
    if rem > 1:
        factors.append((rem, 1))
    if len(factors) == 1 and factors[0][1] == 1:
        return " (prime)"
    parts = [f"{b}{str(e).translate(SUPERSCRIPTS)}" if e > 1 else str(b) for b, e in factors]
    return " = " + " · ".join(parts)


def fetch_contributions(login: str):
    query = """query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays { date contributionCount }
            }
          }
        }
      }
    }"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": login}}).encode(),
        headers={
            "Authorization": f"bearer {os.environ['GITHUB_TOKEN']}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        cal = json.load(resp)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    today = datetime.date.today().isoformat()
    days = [d for d in days if d["date"] <= today]
    return days, cal["totalContributions"]


def compute_streak(days) -> int:
    counts = [d["contributionCount"] for d in days]
    if counts and counts[-1] == 0:
        counts = counts[:-1]
    run = 0
    for c in reversed(counts):
        if c == 0:
            break
        run += 1
    return run


def level(count: int, top: int) -> int:
    if count <= 0:
        return 0
    if top <= 1:
        return 4
    return min(4, 1 + int(3 * count / top))


def pct(sec: float) -> str:
    return f"{100.0 * sec / LOOP:.2f}%"


def ring_points():
    return [
        (CX + R * math.cos(math.pi + (2.0 * math.pi * k) / P),
         CY + R * math.sin(math.pi + (2.0 * math.pi * k) / P))
        for k in range(P)
    ]


def build_svg(theme: dict, week: list, run: int, year_total: int) -> str:
    counts = [d["contributionCount"] for d in week]
    total = sum(counts)
    top = max(counts, default=0)
    pts = ring_points()

    ingest_start, ingest_step, ingest_dur = 2.7, 0.68, 0.50

    cum_residues = []
    acc = 0
    for c in counts:
        acc += c
        cum_residues.append(acc % P)

    serif = "Georgia, 'Times New Roman', Times, serif"
    sans = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
    mono = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"

    r1_text = f"k ↦ {MULT}k (mod {P})"
    r2_text = "a = [" + ", ".join(str(c) for c in counts) + "]"
    r3_text = f"Σ = {total}{factorize_str(total)}  ≡  {total % P} (mod {P})"

    css = [
        f".r1{{opacity:0;animation:r1 {LOOP}s infinite}}"
        f"@keyframes r1{{0%,{pct(0.2)}{{opacity:0}}{pct(0.5)}{{opacity:1}}"
        f"{pct(2.3)}{{opacity:1}}{pct(2.6)}{{opacity:0}}100%{{opacity:0}}}}",
        f".r2{{opacity:0;animation:r2 {LOOP}s infinite}}"
        f"@keyframes r2{{0%,{pct(2.55)}{{opacity:0}}{pct(2.85)}{{opacity:1}}"
        f"{pct(7.65)}{{opacity:1}}{pct(7.95)}{{opacity:0}}100%{{opacity:0}}}}",
        f".r3{{opacity:0;animation:r3 {LOOP}s infinite}}"
        f"@keyframes r3{{0%,{pct(7.9)}{{opacity:0}}{pct(8.2)}{{opacity:1}}"
        f"{pct(11.15)}{{opacity:1}}{pct(11.55)}{{opacity:0}}100%{{opacity:0}}}}",
    ]

    for k in range(1, P):
        k2 = (MULT * k) % P
        length = math.hypot(pts[k2][0] - pts[k][0], pts[k2][1] - pts[k][1])
        t0 = 0.20 + (k - 1) * 0.055
        t1 = t0 + 0.42
        css.append(
            f".ch{k}{{stroke-dasharray:{length:.1f};stroke-dashoffset:{length:.1f};"
            f"animation:ch{k} {LOOP}s infinite}}"
            f"@keyframes ch{k}{{0%,{pct(t0)}{{stroke-dashoffset:{length:.1f};opacity:0}}"
            f"{pct(t0 + 0.04)}{{opacity:{theme['chord_opacity']}}}"
            f"{pct(t1)}{{stroke-dashoffset:0;opacity:{theme['chord_opacity']}}}"
            f"{pct(11.35)}{{stroke-dashoffset:0;opacity:{theme['chord_opacity']}}}"
            f"{pct(11.85)}{{stroke-dashoffset:0;opacity:0}}"
            f"100%{{stroke-dashoffset:{length:.1f};opacity:0}}}}"
        )

    for i, day in enumerate(week):
        x = TAPE_X + i * (CELL + GAP)
        dx = CX - (x + CELL / 2.0)
        dy = CY - (TAPE_Y + CELL / 2.0)
        ts = ingest_start + i * ingest_step
        te = ts + ingest_dur
        css.append(
            f".d{i}{{transform-box:fill-box;transform-origin:center;animation:d{i} {LOOP}s infinite}}"
            f"@keyframes d{i}{{0%,{pct(ts)}{{transform:translate(0,0) scale(1);opacity:1}}"
            f"{pct(te)}{{transform:translate({dx:.1f}px,{dy:.1f}px) scale(.18);opacity:.9}}"
            f"{pct(te + 0.04)}{{transform:translate({dx:.1f}px,{dy:.1f}px) scale(0);opacity:0}}"
            f"{pct(11.35)}{{transform:translate(0,0) scale(0);opacity:0}}"
            f"{pct(11.85)},100%{{transform:translate(0,0) scale(1);opacity:1}}}}"
        )
        arr = te
        peak_op = 0.55 if day["contributionCount"] > 0 else 0.22
        css.append(
            f".p{i}{{transform-box:fill-box;transform-origin:center;opacity:0;animation:p{i} {LOOP}s infinite}}"
            f"@keyframes p{i}{{0%,{pct(arr - 0.02)}{{transform:scale(.25);opacity:0}}"
            f"{pct(arr + 0.04)}{{transform:scale(.45);opacity:{peak_op}}}"
            f"{pct(arr + 0.48)}{{transform:scale(1.65);opacity:0}}100%{{opacity:0}}}}"
        )
        next_arr = ingest_start + (i + 1) * ingest_step + ingest_dur if i < len(week) - 1 else 11.30
        css.append(
            f".m{i}{{opacity:0;animation:m{i} {LOOP}s infinite}}"
            f"@keyframes m{i}{{0%,{pct(arr - 0.02)}{{opacity:0}}"
            f"{pct(arr + 0.06)}{{opacity:1}}"
            f"{pct(next_arr - 0.04)}{{opacity:1}}"
            f"{pct(next_arr + 0.10)}{{opacity:0}}100%{{opacity:0}}}}"
        )

    word = "contribution" if total == 1 else "contributions"
    footer = (
        f"{total} {word} this week  ·  {run}d streak  ·  {year_total} this year"
        if run > 0
        else f"{total} {word} this week  ·  {year_total} this year"
    )

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="fAcuggod — Computer Science, Cryptography, Number Theory and Algorithms. {footer}">',
        f'  <style>{"".join(css)}</style>',
        f'  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="6" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}" stroke-width="1"/>',
        f'  <text x="{TAPE_X}" y="66" fill="{theme["title"]}" font-family="{serif}" '
        f'font-size="40" font-weight="400" letter-spacing="0.3">fAcuggod</text>',
        f'  <line x1="{TAPE_X}" y1="82" x2="452" y2="82" stroke="{theme["rule"]}" stroke-width="1"/>',
        f'  <text x="{TAPE_X}" y="104" fill="{theme["subtitle"]}" font-family="{sans}" '
        f'font-size="13" letter-spacing="0.2">Computer Science&#160;&#160;·&#160;&#160;Cryptography&#160;&#160;·&#160;&#160;Number Theory&#160;&#160;·&#160;&#160;Algorithms</text>',
        f'  <text x="{TAPE_X}" y="124" fill="{theme["meta"]}" font-family="{sans}" '
        f'font-size="11.5" letter-spacing="0.2">University of Buenos Aires (FCEN–UBA)&#160;&#160;·&#160;&#160;Argentina</text>',
    ]

    for i, day in enumerate(week):
        x = TAPE_X + i * (CELL + GAP)
        wd = datetime.date.fromisoformat(day["date"]).strftime("%a").lower()
        out.append(
            f'  <rect x="{x}" y="{TAPE_Y}" width="{CELL}" height="{CELL}" rx="5" '
            f'fill="none" stroke="{theme["slot"]}" stroke-width="1" stroke-dasharray="2 2" stroke-opacity="0.65"/>'
        )
        out.append(
            f'  <text x="{x + CELL / 2:.1f}" y="{TAPE_Y + CELL + 17}" text-anchor="middle" '
            f'fill="{theme["meta"]}" font-family="{mono}" font-size="10.5">{wd}</text>'
        )

    out.append(
        f'  <text x="{TAPE_X}" y="250" fill="{theme["meta"]}" font-family="{mono}" '
        f'font-size="11">{footer}</text>'
    )
    out.append(
        f'  <circle cx="{CX:.1f}" cy="{CY:.1f}" r="{R:.1f}" fill="none" '
        f'stroke="{theme["ring"]}" stroke-width="0.9" stroke-opacity="0.65"/>'
    )

    for k in range(1, P):
        k2 = (MULT * k) % P
        out.append(
            f'  <line class="ch{k}" x1="{pts[k][0]:.2f}" y1="{pts[k][1]:.2f}" '
            f'x2="{pts[k2][0]:.2f}" y2="{pts[k2][1]:.2f}" stroke="{theme["chord"]}" stroke-width="0.85"/>'
        )

    out.append(f'  <g fill="{theme["node"]}" fill-opacity="0.7">')
    for px, py in pts:
        out.append(f'    <circle cx="{px:.2f}" cy="{py:.2f}" r="1.35"/>')
    out.append("  </g>")

    for i in range(len(week)):
        out.append(
            f'  <circle class="p{i}" cx="{CX:.1f}" cy="{CY:.1f}" r="20" fill="none" '
            f'stroke="{theme["pulse"]}" stroke-width="1.2"/>'
        )

    for i, res in enumerate(cum_residues):
        rx, ry = pts[res]
        out.append(
            f'  <g class="m{i}">'
            f'<circle cx="{rx:.2f}" cy="{ry:.2f}" r="5.5" fill="none" stroke="{theme["active"]}" stroke-width="1" stroke-opacity="0.8"/>'
            f'<circle cx="{rx:.2f}" cy="{ry:.2f}" r="2.4" fill="{theme["active"]}"/>'
            f'</g>'
        )

    for i, day in enumerate(week):
        c = day["contributionCount"]
        lv = level(c, top)
        x = TAPE_X + i * (CELL + GAP)
        cx_cell = x + CELL / 2.0
        out.append(
            f'  <g class="d{i}">'
            f'<rect x="{x}" y="{TAPE_Y}" width="{CELL}" height="{CELL}" rx="5" '
            f'fill="{theme["cells"][lv]}" stroke="{theme["border"]}" stroke-width="1"/>'
            f'<text x="{cx_cell:.1f}" y="{TAPE_Y + 20.5}" text-anchor="middle" '
            f'fill="{theme["cell_text"][lv]}" font-family="{mono}" font-size="11.5">{c}</text>'
            f'</g>'
        )

    for cls, txt in (("r1", r1_text), ("r2", r2_text), ("r3", r3_text)):
        pw = max(164, int(len(txt) * 7.2) + 28)
        px = min(CX - pw / 2.0, W - pw - 22.0)
        text_cx = px + pw / 2.0
        out.append(
            f'  <g class="{cls}">'
            f'<rect x="{px:.1f}" y="26.0" width="{pw}" height="26.0" rx="5" '
            f'fill="{theme["pill_bg"]}" stroke="{theme["pill_border"]}" stroke-width="1"/>'
            f'<text x="{text_cx:.1f}" y="42.8" text-anchor="middle" '
            f'fill="{theme["pill_text"]}" font-family="{mono}" font-size="11">{txt}</text>'
            f'</g>'
        )

    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    days, year_total = fetch_contributions(LOGIN)
    week = days[-7:]
    run = compute_streak(days)
    for name, theme in THEMES.items():
        path = os.path.join(OUT_DIR, f"header-{name}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(build_svg(theme, week, run, year_total))
    print(f"week={sum(d['contributionCount'] for d in week)} streak={run} year={year_total}")


if __name__ == "__main__":
    main()
