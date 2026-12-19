#!/usr/bin/env python3
"""Set README.md and the chapter plates from one body of copy.

    python tools/build_readme.py

The page is composed as a short folio: a compact masthead, the statement, three
chapters of work, the contribution ledger, writing, and a colophon. Section
openers and the colophon are SVG plates set in the page's own serif; the running
text stays Markdown so it can be selected, searched and read aloud. Star counts
come from the live API and the latest posts from the blog feed, so the README is
never half-stale.
"""
import hashlib
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from gh_api import USER, repositories
from plates import ROOT, T, flat, hairline, img, link, plate, themed, wrap

PROFILE = f"https://github.com/{USER}"
REPO = f"{PROFILE}/"
BLOG = "https://escaping.top"
FEED = f"{BLOG}/rss.xml"
EMAIL = "chunqi-yu@outlook.com"

STATEMENT = ("Independent developer in Hangzhou. I build tools for mathematical modeling "
             "contests and local-first desktop apps, and write about AI-assisted writing and "
             "code verification.")
TOOLBOX = "**Toolbox** — Python · TypeScript · Electron · Vue · LaTeX"
INDEX = ("[I · Selected Work](#selected-work) · [II · The Ledger](#the-ledger) · "
         "[III · Recent Projects](#recent-projects) · [IV · Writing](#writing)")

SECTIONS = [
    ("I", "Selected Work", "Three projects I keep coming back to.",
     f"{PROFILE}?tab=repositories", "selected-work"),
    ("II", "The Ledger", "Six months of work, counted.", None, "the-ledger"),
    ("III", "Recent Projects", "The five most recently pushed repositories.",
     f"{PROFILE}?tab=repositories", "recent-projects"),
    ("IV", "Writing", "Notes from the long exposure.", BLOG, "writing"),
]

WORKS = [
    ("math-modeling-skill", "End-to-end AI skill for mathematical modeling contests: an eight-stage "
                            "loop from problem analysis to final paper, with a curated algorithm "
                            "library and misuse guards, publication-grade figures, PDF and Word "
                            "delivery, and a hundred-point self-assessment."),
    ("VisualLaTeX", "Visual LaTeX editor with multi-file projects and click-to-edit formulas and "
                    "references. Editing is fully offline; PDF preview and export use a "
                    "loopback-only local service with Tectonic/XeLaTeX and Ghostscript."),
    ("altiora-agent", "A full agent at work on your machine: writes code, runs commands, "
                      "researches primary sources and builds 3D models — with skills and MCP "
                      "extensions, enforced permissions, rewindable checkpoints and unattended "
                      "schedules. CLI and Windows desktop."),
]

# English one-liners for repositories likely to appear in Recent Projects; any
# other repository falls back to the description from the GitHub API.
BLURBS = {
    "mathmodel-skills": "Modular AI skill pack for modeling contests: one entry point and nine "
                        "on-demand sub-skills, split from math-modeling-skill (MIT).",
    "mathmodel-studio": "Local-first desktop agent for modeling contests: human-in-the-loop "
                        "model selection, quality gates, scoring, figures and LaTeX/Word papers. "
                        "Electron + Python; bring your own model.",
    "SatisfyRead": "Local-first ebook reader with TTS narration over a portrait video feed: "
                   "library and vertical stream, outlined subtitles, lite and full builds, "
                   "optional yt-dlp component.",
    "Escaping-Notes": "Personal blog and journal: articles, collections, updates, gallery and "
                      "projects.",
    "math-modeling-figure-handbook": "Practical handbook for contest figures: 49 general rules, "
                                     "8 chart templates, pre-submission QA and Matplotlib "
                                     "templates with self-checks (MIT).",
    "deai-writing": "General-purpose de-AI writing skill: vocabulary, structural and "
                    "character-level gates with bilingual rules and regression checks.",
    "dsh-novel-break": "DSH plugin that slips novels between reasoning chunks: TXT/EPUB import, "
                       "reading progress and zero context cost.",
    "yijing-atlas": "Zhouyi divination and hexagram atlas: the 49-stalk yarrow ritual, "
                    "hexagram texts with Wang Bi commentary, and a 365¼-day star chart of "
                    "lunar mansions and solar terms. Pure static, offline.",
    "kaggle-store-sales-timesfm": "Kaggle Store Sales forecasting: TimesFM-3 zero-shot plus "
                                   "recursive LightGBM, blended in log space (public LB 0.38980).",
    "readback": "Evidence ledger for AI-written code: marks the parts you cannot explain and "
                "the parts that were never verified.",
}

WRITING_LEAD = f"[Escaping Notes]({BLOG}) — essays and notes, a long exposure of star trails."
ELSEWHERE = (f"**Elsewhere** — [Blog]({BLOG}) · [GitHub]({PROFILE}) · "
             f"[Email](mailto:{EMAIL})")

COLOPHON = ("Set in Cormorant Garamond. The plates are drawn by tools/plates.py, the ledger is "
            "refreshed every six hours, and the whole is printed for the author.")
COLOPHON_MARK = f"{USER.upper()} · MMXXVI"

BANNER_ALT = "Escap1ng — Altiora petamus — Independent developer in Hangzhou"
ACTIVITY_ALT = ("Six months of GitHub activity: a contribution calendar, a contribution-type "
                "radar, the language ring, and the figures (auto-refreshed)")

INK = {
    "light": dict(ink="#191b1b", text="#4e5248", mute="#7d8075",
                  accent="#2f7a58", hair=("#191b1b", 0.14)),
    "dark": dict(ink="#f2f0e8", text="#c3c5ba", mute="#8d9086",
                 accent="#4fbf8f", hair=("#f2f0e8", 0.16)),
}

SECTION_SIZES = {
    "w": dict(num=28, caps=12.5, deck=15.5, y_num=44, y_caps=78, y_deck=104, h=122),
    "m": dict(num=26, caps=12, deck=14.5, y_num=42, y_caps=74, y_deck=98, h=116),
    "n": dict(num=24, caps=11, deck=13.5, y_num=40, y_caps=70, y_deck=92, h=110),
    "s": dict(num=22, caps=10.5, deck=12.5, y_num=38, y_caps=66, y_deck=86, h=104),
}

COLOPHON_SIZES = {
    "w": dict(size=14, lead=21, measure=580),
    "m": dict(size=13.5, lead=20.5, measure=410),
    "n": dict(size=13, lead=19.5, measure=250),
    "s": dict(size=12.5, lead=19, measure=204),
}

MONTHS_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def section_svg(num, label, deck, t):
    settings = {}
    for key, z in SECTION_SIZES.items():
        body = (hairline(0, t["hair"])
                + T(0, z["y_num"], num, "italic", z["num"], t["accent"], "start")
                + T(0, z["y_caps"], label.upper(), "book", z["caps"], t["ink"], "start", track=0.3)
                + T(0, z["y_deck"], deck, "italic", z["deck"], t["text"], "start"))
        settings[key] = (body, z["h"])
    return plate(f"{num} · {label}. {deck}", settings, valign="top")


def colophon_svg(t):
    settings = {}
    for key, z in COLOPHON_SIZES.items():
        lines = wrap("italic", z["size"], COLOPHON, z["measure"])
        y = 34.0
        body = [hairline(0, t["hair"])]
        for ln in lines:
            body.append(T("50%", y, ln, "italic", z["size"], t["text"]))
            y += z["lead"]
        y += 16
        body.append(T("50%", y, COLOPHON_MARK, "book", 9.5, t["ink"], track=0.3))
        settings[key] = ("".join(body), y + 26)
    return plate(flat(f"{COLOPHON} {COLOPHON_MARK}"), settings, valign="top")


def write_plates():
    for theme, t in INK.items():
        for i, (num, label, deck, _, _) in enumerate(SECTIONS, start=1):
            name = f"sec-{i}-{theme}.svg"
            (ROOT / "assets" / name).write_text(section_svg(num, label, deck, t), encoding="utf-8")
        name = f"colophon-{theme}.svg"
        (ROOT / "assets" / name).write_text(colophon_svg(t), encoding="utf-8")


def asset_version():
    """One cache marker for the whole set, derived from the files themselves."""
    h = hashlib.sha1()
    names = ([f"banner-animated-{t}.svg" for t in INK]
             + [f"activity-{t}.svg" for t in INK]
             + [f"activity-narrow-{t}.svg" for t in INK]
             + [f"sec-{i}-{t}.svg" for t in INK for i in range(1, len(SECTIONS) + 1)]
             + [f"colophon-{t}.svg" for t in INK])
    for name in names:
        h.update((ROOT / "assets" / name).read_bytes())
    return h.hexdigest()[:10]


def activity_picture(asset, alt):
    """Four sources: theme and width are picked by the browser before load. The
    narrow drawing is a scaled viewBox so its height stays compact on phones."""
    return (
        "<picture>"
        '<source media="(max-width: 549px) and (prefers-color-scheme: dark)" '
        f'srcset="{asset("activity-narrow-dark.svg")}">'
        '<source media="(max-width: 549px)" '
        f'srcset="{asset("activity-narrow-light.svg")}">'
        '<source media="(prefers-color-scheme: dark)" '
        f'srcset="{asset("activity-dark.svg")}">'
        f'{img(asset("activity-light.svg"), alt)}</picture>'
    )


def latest_posts(limit=3):
    try:
        req = urllib.request.Request(FEED, headers={"User-Agent": "profile-readme"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read(2_500_000)
        root = ET.fromstring(data)
        items = []
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            href = (it.findtext("link") or "").strip()
            pub = (it.findtext("pubDate") or "").strip()
            if not (title and href and pub):
                continue
            dt = parsedate_to_datetime(pub)
            title = title.replace("[", "\\[").replace("]", "\\]")
            items.append((dt, title, href))
        items.sort(key=lambda x: x[0], reverse=True)
        return [(title, href, f"{dt.day} {MONTHS_ABBR[dt.month - 1]} {dt.year}")
                for dt, title, href in items[:limit]]
    except Exception as exc:
        print(f"feed unavailable ({exc}); Writing list skipped")
        return []


def recent_repos(repos, limit=5):
    """The most recently pushed repositories, minus the profile repo itself and
    the three featured ones."""
    skip = {USER, *(name for name, _ in WORKS)}
    pool = [r for r in repos if not r.get("fork") and r["name"] not in skip]
    pool.sort(key=lambda r: (r.get("pushed_at") or "", r["name"]), reverse=True)
    out = []
    for r in pool[:limit]:
        blurb = BLURBS.get(r["name"]) or flat(r.get("description") or "") or "New repository."
        out.append(dict(name=r["name"], stars=r["stargazers_count"], blurb=blurb))
    return out


def build(counts, recent, posts, version):
    def asset(name):
        return f"assets/{name}?v={version}"

    def anchor(name):
        return f'<a id="{name}"></a>'

    def chip(repo):
        return f"★ {counts.get(repo, 0)}"

    def plate_block(i):
        num, label, deck, href, slug = SECTIONS[i]
        inner = themed(asset(f"sec-{i + 1}-{{theme}}.svg"), f"{num} · {label} — {deck}")
        body = link(href, inner) if href else inner
        return anchor(slug) + body

    blocks = [
        "<!-- set by tools/build_readme.py — edit that, not this -->",
        themed(asset("banner-animated-{theme}.svg"), BANNER_ALT),
        STATEMENT,
        TOOLBOX,
        INDEX,
        plate_block(0),
    ]
    for name, text in WORKS:
        blocks.append(f"**[{name}]({REPO}{name})** · {chip(name)}\n\n{text}")
    blocks.append(plate_block(1))
    blocks.append(link(PROFILE, activity_picture(asset, ACTIVITY_ALT)))
    blocks.append(plate_block(2))
    blocks.append("\n".join(f"- **[{r['name']}]({REPO}{r['name']})** · ★ {r['stars']} — {r['blurb']}"
                            for r in recent))
    blocks.append(plate_block(3))
    writing = [WRITING_LEAD]
    if posts:
        writing.append("\n".join(f"- **[{title}]({href})** · {date}"
                                 for title, href, date in posts))
    blocks.append("\n\n".join(writing))
    blocks.append(ELSEWHERE)
    blocks.append(themed(asset("colophon-{theme}.svg"), flat(f"{COLOPHON} {COLOPHON_MARK}")))
    return "\n\n".join(blocks) + "\n"


def main():
    write_plates()
    repos = repositories()
    counts = {r["name"]: r["stargazers_count"] for r in repos if not r["fork"]}
    recent = recent_repos(repos)
    version = asset_version()
    posts = latest_posts()
    text = build(counts, recent, posts, version)
    (ROOT / "README.md").write_text(text, encoding="utf-8")
    print(f"README.md: {len(text)} chars; v={version}; posts: {len(posts)}; "
          "recent: " + ", ".join(f"{r['name']} ({r['stars']})" for r in recent) + "; "
          "stars: " + ", ".join(f"{k} {v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
