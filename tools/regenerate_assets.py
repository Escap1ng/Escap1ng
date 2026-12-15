#!/usr/bin/env python3
"""Regenerate the contribution ledger from live GitHub data.

A chart on paper rather than a card: the six months' contributions as one long
isometric carpet across the full width, with the contribution-type radar and the
language ring in the empty corners and a ledger row underneath. On narrow
screens the carpet becomes a flat heat strip so every week, month and language
stays readable. No panel, no rounded box; it sits directly on the page ground.

Run locally with the gh CLI logged in, or with GITHUB_TOKEN set:
    python tools/regenerate_assets.py
Scheduled in CI (.github/workflows/refresh.yml).
"""
import math
from datetime import datetime, timedelta, timezone

from gh_api import USER as GH_USER, graphql
from plates import F, T, ROOT, plate

QUERY = """query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      nodes {
        name stargazerCount forkCount
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalIssueContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalRepositoryContributions
      contributionCalendar { weeks { contributionDays { contributionCount date } } }
    }
  }
}"""


def fetch():
    now = datetime.now(timezone.utc)
    u = graphql(QUERY, {"login": GH_USER,
                        "from": (now - timedelta(days=26 * 7)).isoformat(),
                        "to": now.isoformat()})["user"]
    cc = u["contributionsCollection"]
    days = [{"c": d["contributionCount"], "d": d["date"]}
            for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return {
        "days": days,
        "radar": [cc["totalCommitContributions"], cc["totalIssueContributions"],
                  cc["totalPullRequestContributions"], cc["totalPullRequestReviewContributions"],
                  cc["totalRepositoryContributions"]],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "forks": sum(r["forkCount"] for r in u["repositories"]["nodes"]),
        "followers": u["followers"]["totalCount"],
        "projects": len(u["repositories"]["nodes"]),
        "languages": sorted(langs.items(), key=lambda kv: -kv[1]),
    }


# ── ink ─────────────────────────────────────────────────────────────────────
# Paper and ink; the five greens are the data's own ink, quiet enough to sit
# on a page.
THEMES = {
    "light": dict(
        ink="#191b1b", text="#4e5248", mute="#7d8075", hair="#191b1b", hair_op=0.12,
        ramp=["#e9ece2", "#cfdccc", "#a4c0ab", "#679275", "#2c5a43"],
        accent="#2f7a58", radar_fill=0.14, dash=0.55,
        shade=(-0.20, -0.40), shadow=("#101a14", 0.10), zero_op=0.75,
    ),
    "dark": dict(
        ink="#f2f0e8", text="#c3c5ba", mute="#8d9086", hair="#f2f0e8", hair_op=0.14,
        ramp=["#131a16", "#1a2e22", "#234a35", "#356a50", "#86b39a"],
        accent="#4fbf8f", radar_fill=0.16, dash=0.5,
        shade=(-0.14, -0.30), shadow=("#000000", 0.38), zero_op=0.95,
    ),
}

SNAP = ""
COS30 = math.cos(math.radians(30))

SET = {
    "w": dict(design=880, margin=24, weeks=26, bar=1.45, band=558, top=44, labels_y=23,
              radar=(62, 236, 236, 116, True, 11, 8.5),
              donut=(44, 248, 190, 10, 18), legend=True),
    "m": dict(design=700, margin=20, weeks=26, bar=1.45, band=540, top=38, labels_y=21,
              radar=(52, 196, 200, 98, True, 10, 8),
              donut=(38, 212, 164, 9.5, 16.5), legend=True),
    "n": dict(design=290, margin=17, weeks=26,
              labels_y=18, radar=(38, 0, 0, 0, False, 8.4, 7.5),
              donut=(26, 0, 0, 8.0, 13.5), legend=True),
}

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug",
                "Sep", "Oct", "Nov", "Dec"]


def level(c):
    if c == 0:
        return 0
    if c <= 3:
        return 1
    if c <= 8:
        return 2
    if c <= 16:
        return 3
    return 4


def shade(colour, k):
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    if k < 0:
        f = 1 + k
        r, g, b = r * f, g * f, b * f
    else:
        r, g, b = r + (255 - r) * k, g + (255 - g) * k, b + (255 - b) * k
    return f"#{int(r):02x}{int(g):02x}{int(b):02x}"


def fmt(n):
    return f"{n:,}"


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


# ── the carpet (wide and medium) ────────────────────────────────────────────
def strip(st, t, days):
    s = (st["design"] - 2 * st["margin"]) / ((st["weeks"] + 7) * COS30)
    ux, uy = COS30 * s, 0.5 * s
    x0 = st["margin"]
    top_cube = st["bar"] * s + uy * 0.92
    visual_h = top_cube + (st["weeks"] + 5) * uy + 40
    y0 = top_cube + max(2.0, (st["band"] - visual_h) / 2)
    top = max(d["c"] for d in days) or 1
    cells = []
    for i, day in enumerate(days):
        wi, di = divmod(i, 7)
        cells.append((wi - di, wi, di, day))
    cells.sort()
    out, labels, last_month = [], [], None
    for _, wi, di, day in cells:
        cx = x0 + (wi + di) * ux
        cy = y0 + (wi - di + 6) * uy
        c = day["c"]
        col = t["ramp"][level(c)]
        h = 0.0 if c == 0 else st["bar"] * s * max(0.12, (c / top) ** 0.55)
        k = 0.92
        p = [f"{cx:.1f} {cy - uy * k - h:.1f}", f"{cx + ux * k:.1f} {cy - h:.1f}",
             f"{cx:.1f} {cy + uy * k - h:.1f}", f"{cx - ux * k:.1f} {cy - h:.1f}"]
        if h > 0:
            dk1, dk2 = t["shade"]
            sx, sy = ux * 0.42, uy * 0.85
            out.append(f'<polygon points="{cx + sx:.1f} {cy - uy * k + sy:.1f} '
                       f'{cx + ux * k + sx:.1f} {cy + sy:.1f} {cx + sx:.1f} {cy + uy * k + sy:.1f} '
                       f'{cx - ux * k + sx:.1f} {cy + sy:.1f}" '
                       f'fill="{t["shadow"][0]}" fill-opacity="{t["shadow"][1]:g}"/>')
            out.append(f'<polygon points="{cx - ux * k:.1f} {cy - h:.1f} {cx:.1f} {cy + uy * k - h:.1f} '
                       f'{cx:.1f} {cy + uy * k:.1f} {cx - ux * k:.1f} {cy:.1f}" fill="{shade(col, dk1)}"/>')
            out.append(f'<polygon points="{cx:.1f} {cy + uy * k - h:.1f} {cx + ux * k:.1f} {cy - h:.1f} '
                       f'{cx + ux * k:.1f} {cy:.1f} {cx:.1f} {cy + uy * k:.1f}" fill="{shade(col, dk2)}"/>')
            out.append(f'<polygon points="{" ".join(p)}" fill="{col}" stroke="{shade(col, 0.16)}" '
                       f'stroke-opacity="0.45" stroke-width="0.5"/>')
        else:
            out.append(f'<polygon points="{" ".join(p)}" fill="{col}" fill-opacity="{t["zero_op"]:g}" '
                       f'stroke="{t["hair"]}" stroke-opacity="0.22" stroke-width="0.5"/>')
    for wi in range(st["weeks"]):
        month = int(days[wi * 7]["d"][5:7])
        if month != last_month:
            lx = x0 + wi * ux
            ly = y0 + (wi + 6) * uy + 26
            labels.append((lx, MONTHS[month - 1], ly))
            last_month = month
    squeezed = []
    for lx, name, ly in labels:
        if squeezed and lx - squeezed[-1][0] < 36:
            squeezed[-1] = (lx, name, ly)
        else:
            squeezed.append((lx, name, ly))
    msize = 8.5 if st["design"] >= 880 else 8
    out.append("".join(T(lx, ly, name.upper(), "book", msize, t["mute"], "middle", track=0.14,
                         transform=f"rotate(30 {lx:.1f} {ly:.1f})")
                       for lx, name, ly in squeezed))
    band = st["band"]
    return (f'<svg x="0" y="{st["top"]}" width="100%" height="{band}" '
            f'viewBox="0 0 {st["design"]} {band}" preserveAspectRatio="xMidYMid meet">'
            f'{"".join(out)}</svg>')


# ── the flat heat strip (narrow) ────────────────────────────────────────────
def heat_strip(st, t, days, top):
    m = st["margin"]
    design = st["design"]
    avail = design - 2 * m
    gap = 1.4 if design >= 290 else 1.2
    cell = (avail - (st["weeks"] - 1) * gap) / st["weeks"]
    out = []
    for i, day in enumerate(days):
        wi, di = divmod(i, 7)
        col = t["ramp"][level(day["c"])]
        x = m + wi * (cell + gap)
        y = top + di * (cell + gap)
        if day["c"] == 0:
            out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{cell:.2f}" height="{cell:.2f}" '
                       f'fill="{col}" fill-opacity="{t["zero_op"]:g}" stroke="{t["hair"]}" '
                       f'stroke-opacity="0.22" stroke-width="0.5"/>')
        else:
            out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{cell:.2f}" height="{cell:.2f}" '
                       f'fill="{col}"/>')
    grid_h = 7 * cell + 6 * gap
    font = 8.2 if design >= 290 else 7.5
    track = 0.16
    ly = top + grid_h + font + 4
    seen, last = [], None
    for wi in range(st["weeks"]):
        month = int(days[wi * 7]["d"][5:7])
        if month != last:
            seen.append((wi, MONTHS_SHORT[month - 1].upper()))
            last = month
    for wi, name in seen:
        w = F["book"].width(name, font, track * font)
        cx = m + wi * (cell + gap) + cell / 2
        x = min(max(cx, m + w / 2), design - m - w / 2)
        out.append(T(f"{x:.1f}", ly, name, "book", font, t["mute"], "middle", track=track))
    return "".join(out), top + grid_h + font + 8


# ── the corners ─────────────────────────────────────────────────────────────
def radar_group(values, st, t, cx, cy):
    r, _, _, _, ticks, lab, tick_size = st["radar"]
    angs = [72 * i for i in range(5)]
    names = ["Commits", "Issues", "PRs", "Reviews", "Repos"]
    out = [f'<g fill="none" stroke="{t["mute"]}" stroke-opacity="0.5">']
    for f in (0.25, 0.5, 0.75, 1):
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (polar(cx, cy, r * f, a) for a in angs))
        out.append(f'<polygon points="{pts}" stroke-dasharray="{2 * t["dash"]:.1f} {3 * t["dash"]:.1f}"/>')
    for a in angs:
        x1, y1 = polar(cx, cy, r, a)
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{x1:.1f}" y2="{y1:.1f}"/>')
    out.append("</g>")
    fr = [min(1.0, math.log10(v + 1) / 4) if v > 0 else 0.0 for v in values]
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (polar(cx, cy, r * f, a) for a, f in zip(angs, fr)))
    out.append(f'<polygon points="{pts}" fill="{t["accent"]}" fill-opacity="{t["radar_fill"]}" '
               f'stroke="{t["accent"]}" stroke-width="1.3" stroke-linejoin="round"/>')
    for a, f in zip(angs, fr):
        x1, y1 = polar(cx, cy, r * f, a)
        out.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="1.8" fill="{t["accent"]}"/>')
    if ticks:
        for f, label in ((0.25, "10"), (0.5, "100"), (0.75, "1K"), (1.0, "10K")):
            out.append(T(f"{cx - 5:.1f}", cy - r * f + tick_size * 0.34, label,
                         "book", tick_size, t["mute"], "end"))
    for a, name in zip(angs, names):
        x1, y1 = polar(cx, cy, r * 1.18, a)
        side = math.sin(math.radians(a))
        anchor = "start" if side > 0.01 else ("end" if side < -0.01 else "middle")
        out.append(T(f"{x1:.1f}", y1 + lab * 0.32, name.upper(), "book", lab,
                     t["ink"], anchor, track=0.14, opacity=0.9))
    return "".join(out)


def radar(values, st, t, x_attr, y, right=True, centre=False):
    _, bw, bh, cy, _, _, _ = st["radar"]
    body = radar_group(values, st, t, bw / 2, cy)
    if right:
        pin, x = f'style="transform:translateX(-{bw + st["margin"]}px)"', "100%"
    elif centre:
        pin, x = f'style="transform:translateX(-{bw / 2}px)"', "50%"
    else:
        pin, x = "", str(x_attr)
    return (f'<svg x="{x}" y="{y}" width="{bw}" height="{bh}" viewBox="0 0 {bw} {bh}" '
            f'overflow="visible" {pin}>{body}</svg>')


def wedge(cx, cy, r1, r0, a0, a1):
    x0o, y0o = polar(cx, cy, r1, a0)
    x1o, y1o = polar(cx, cy, r1, a1)
    x1i, y1i = polar(cx, cy, r0, a1)
    x0i, y0i = polar(cx, cy, r0, a0)
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return (f"M {x0o:.1f} {y0o:.1f} A {r1} {r1} 0 {large} 1 {x1o:.1f} {y1o:.1f} "
            f"L {x1i:.1f} {y1i:.1f} A {r0} {r0} 0 {large} 0 {x0i:.1f} {y0i:.1f} Z")


def donut_group(langs, st, t, cx, cy):
    r, _, _, leg_size, leg_step = st["donut"]
    top = list(langs[:5])
    rest = sum(v for _, v in langs[5:])
    if rest:
        top.append(("Other", rest))
    total = sum(v for _, v in top) or 1
    r0 = r * 0.62
    out, a0 = [], -90.0
    for i, (name, size) in enumerate(top):
        share = 360 * size / total
        col = t["ramp"][max(0, 4 - i)] if name != "Other" else t["ramp"][0]
        out.append(f'<path d="{wedge(cx, cy, r, r0, a0, a0 + max(share - 0.6, 0.6))}" '
                   f'fill="{col}" stroke="{t["hair"]}" stroke-opacity="0.25" stroke-width="0.5"/>')
        a0 += share
    if st["legend"]:
        lx = cx + r + 10
        ly = cy - (len(top) - 1) * leg_step / 2
        for i, (name, size) in enumerate(top):
            col = t["ramp"][max(0, 4 - i)] if name != "Other" else t["ramp"][0]
            sw = leg_size * 0.72
            out.append(f'<rect x="{lx:.1f}" y="{ly + i * leg_step - sw * 1.7:.1f}" '
                       f'width="{sw:.1f}" height="{sw:.1f}" rx="1" fill="{col}"/>')
            out.append(T(f"{lx + leg_size * 1.35:.1f}", ly + i * leg_step, name,
                         "book", leg_size, t["text"], "start"))
    return "".join(out)


def donut(langs, st, t, x, y):
    _, bw, bh, _, _ = st["donut"]
    cx, cy = bw * 0.32, bh * 0.52
    body = donut_group(langs, st, t, cx, cy)
    return (f'<svg x="{x}" y="{y}" width="{bw}" height="{bh}" viewBox="0 0 {bw} {bh}" '
            f'overflow="visible">{body}</svg>')


def star_icon(x, y, r, fill):
    pts = []
    for i in range(10):
        ang = math.radians(-90 + 36 * i)
        rr = r if i % 2 == 0 else r * 0.42
        pts.append(f"{x + rr * math.cos(ang):.1f},{y + rr * math.sin(ang):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'


def fork_icon(x, y, r, fill):
    """A Y: three nodes and two branches, the shape of a fork."""
    mid = y - r * 0.1
    return (f'<g fill="none" stroke="{fill}" stroke-width="{max(1.1, r * 0.2):.2f}" '
            f'stroke-linecap="round">'
            f'<path d="M {x:.1f} {y + r * 0.75:.1f} L {x:.1f} {mid:.1f} '
            f'L {x - r:.1f} {y - r * 0.75:.1f}"/>'
            f'<path d="M {x:.1f} {mid:.1f} L {x + r:.1f} {y - r * 0.75:.1f}"/></g>'
            + "".join(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * 0.26:.1f}" fill="{fill}"/>'
                      for cx, cy in ((x - r, y - r), (x + r, y - r), (x, y + r))))


def figures(days):
    total = sum(d["c"] for d in days)
    best = max(days, key=lambda d: d["c"])
    best_fmt = datetime.strptime(best["d"], "%Y-%m-%d").strftime("%d %b").upper()
    active = sum(1 for d in days if d["c"] > 0)
    streak = best_streak = 0
    for d in days:
        streak = streak + 1 if d["c"] > 0 else 0
        best_streak = max(best_streak, streak)
    return total, best, best_fmt, best_streak, active


def labels_top(d, st, t):
    m = st["margin"]
    big = st["design"] >= 880
    left_sz = 9 if big else 8.5
    mid_sz = 8.5 if big else 8
    date = datetime.strptime(d["days"][-1]["d"], "%Y-%m-%d").strftime("%d %B %Y").upper()
    first = datetime.strptime(d["days"][0]["d"], "%Y-%m-%d").strftime("%d %b %Y").upper()
    last = datetime.strptime(d["days"][-1]["d"], "%Y-%m-%d").strftime("%d %b %Y").upper()
    return (T(m, st["labels_y"], "GITHUB ACTIVITY", "book", left_sz, t["mute"], "start", track=0.24)
            + T("50%", st["labels_y"], "RECKONED " + date, "book", mid_sz, t["mute"], track=0.2)
            + T("100%", st["labels_y"], f"{first} — {last}", "book", mid_sz,
                t["mute"], "end", track=0.14, dx=-m))


def ledger_row(d, st, t, key):
    """Rule and figures under the carpet: total, stars, forks and the three
    activity statistics, all set on one baseline grid."""
    m = st["margin"]
    rule_y = st["top"] + st["band"] + 2
    big = key == "w"
    total, best, best_fmt, streak, active = figures(d["days"])
    lab_sz = 8.5 if big else 7.8
    val_sz = 40 if big else 34
    sub_sz = 23 if big else 20
    num_y = rule_y + (58 if big else 54)
    lab_y = rule_y + (20 if big else 18)
    out = [f'<rect y="{rule_y}" width="100%" height="1" fill="{t["hair"]}" '
           f'fill-opacity="{t["hair_op"]}"/>']
    out.append(T(m, lab_y, "CONTRIBUTIONS · SIX MONTHS", "book", lab_sz, t["mute"],
                 "start", track=0.2))
    out.append(T(m, num_y, fmt(total), "serif", val_sz, t["ink"], "start", lnum=True))
    star_x = m + (250 if big else 172)
    fork_x = m + (390 if big else 252)
    for x, label, kind, n in ((star_x, "STARS", "star", d["stars"]),
                              (fork_x, "FORKS", "fork", d["forks"])):
        out.append(T(x, lab_y, label, "book", lab_sz, t["mute"], "start", track=0.2))
        r = sub_sz * 0.32
        cy = num_y - sub_sz * 0.32
        if kind == "star":
            out.append(star_icon(x + r, cy, r, t["ink"]))
        else:
            out.append(fork_icon(x + r, cy + r * 0.1, r * 0.9, t["ink"]))
        out.append(T(x + 2 * r + 7, num_y, fmt(n), "serif", sub_sz, t["ink"], "start", lnum=True))
    sw = 190 if big else 125
    rows = [(fmt(best["c"]), f"BEST DAY · {best_fmt}"), (f"{streak}D", "LONGEST STREAK"),
            (fmt(active), "ACTIVE DAYS")]
    r0 = rule_y + (22 if big else 19)
    step = 20 if big else 18
    vsz = 15 if big else 13.5
    for i, (value, label) in enumerate(rows):
        yy = r0 + i * step
        out.append(T("100%", yy, label, "book", lab_sz, t["mute"], "start", track=0.16,
                     dx=-(m + sw)))
        out.append(T("100%", yy, value, "serif", vsz, t["ink"], "end", dx=-m, lnum=True))
    height = rule_y + (80 if big else 72)
    return "".join(out), height


def narrow_setting(d, st, t):
    design = st["design"]
    m = st["margin"]
    days = d["days"][-st["weeks"] * 7:]
    parts = []
    date = datetime.strptime(d["days"][-1]["d"], "%Y-%m-%d").strftime("%d %B %Y").upper()
    parts.append(T(design / 2, st["labels_y"], "RECKONED " + date, "book",
                   8.2, t["mute"], "middle", track=0.18))
    grid, grid_bottom = heat_strip(st, t, days, 32)
    parts.append(grid)
    total, best, best_fmt, streak, active = figures(d["days"])
    row_y = grid_bottom + 14
    cy = row_y + 62
    parts.append(radar_group(d["radar"], st, t, m + 66, cy))
    dr, _, _, dls, _ = st["donut"]
    top_names = [nm for nm, _ in d["languages"][:5]]
    if len(d["languages"]) > 5:
        top_names.append("Other")
    maxw = max(F["book"].width(nm, dls, 0) for nm in top_names)
    dcx = design - m - dr - 10 - dls * 1.35 - maxw
    dcy = row_y + 60
    parts.append(donut_group(d["languages"], st, t, dcx, dcy))
    after = row_y + 112 + 10
    num_sz, lab_sz, meta_sz, stat_sz = 34, 8.5, 14, 8.3
    num_y, lab_y, meta_y, stat_y = after + 28, after + 43, after + 64, after + 85
    cx = design / 2
    parts.append(T(cx, num_y, fmt(total), "serif", num_sz, t["ink"], "middle", lnum=True))
    parts.append(T(cx, lab_y, "CONTRIBUTIONS · SIX MONTHS", "book", lab_sz, t["mute"],
                   "middle", track=0.2))
    sr = meta_sz * 0.34
    sw = (2 * sr + 7 + F["serif"].width(fmt(d["stars"]), meta_sz, 0) + 20
          + 2 * sr * 0.9 + 7 + F["serif"].width(fmt(d["forks"]), meta_sz, 0))
    x = cx - sw / 2
    parts.append(star_icon(x + sr, meta_y - meta_sz * 0.32, sr, t["ink"]))
    parts.append(T(x + 2 * sr + 7, meta_y, fmt(d["stars"]), "serif",
                   meta_sz, t["ink"], "start", lnum=True))
    x += 2 * sr + 7 + F["serif"].width(fmt(d["stars"]), meta_sz, 0) + 20
    parts.append(fork_icon(x + sr * 0.9, meta_y - meta_sz * 0.32 + sr * 0.1, sr * 0.9, t["ink"]))
    parts.append(T(x + 2 * sr * 0.9 + 7, meta_y, fmt(d["forks"]), "serif",
                   meta_sz, t["ink"], "start", lnum=True))
    stat = f"BEST DAY {fmt(best['c'])} · STREAK {streak}D · ACTIVE {fmt(active)}"
    parts.append(T(cx, stat_y, stat, "book", stat_sz, t["mute"], "middle", track=0.14))
    return "".join(parts), stat_y + 14


def setting(d, st, t, key):
    m = st["margin"]
    days = d["days"][-st["weeks"] * 7:]
    out = [labels_top(d, st, t), strip(st, t, days)]
    out.append(radar(d["radar"], st, t, "100%", st["top"] + 12))
    _, _, dh, _, _ = st["donut"]
    out.append(donut(d["languages"], st, t, m, st["top"] + st["band"] - dh - 2))
    ledger, height = ledger_row(d, st, t, key)
    out.append(ledger)
    return "".join(out), height


def build(d):
    out = {}
    for theme, t in THEMES.items():
        total = sum(x["c"] for x in d["days"])
        title = f"GitHub activity: {total} contributions in six months, reckoned {SNAP}"
        desk = {"w": setting(d, dict(SET["w"]), t, "w"),
                "m": setting(d, dict(SET["m"]), t, "m")}
        out[f"activity-{theme}.svg"] = plate(title, desk, ground=None, valign="top")
        nar = {"w": narrow_setting(d, dict(SET["n"]), t)}
        out[f"activity-narrow-{theme}.svg"] = plate(
            title, nar, ground=None, valign="top", responsive=SET["n"]["design"])
    return out


def main():
    global SNAP
    d = fetch()
    SNAP = datetime.now(timezone.utc).strftime("%d %B %Y")
    svgs = build(d)
    for name, svg in svgs.items():
        path = ROOT / "assets" / name
        path.write_text(svg, encoding="utf-8")
        print(f"{name}: {path.stat().st_size} bytes")
    total, best, best_fmt, streak, active = figures(d["days"])
    print(f"reckoned {SNAP}: {total} contributions, best {best['c']} ({best_fmt}), "
          f"streak {streak}d, active {active}; languages: {len(d['languages'])}")


if __name__ == "__main__":
    main()
