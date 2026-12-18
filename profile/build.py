#!/usr/bin/env python3
"""Rebuild the profile README and its SVG assets from live data.

Runs in GitHub Actions on a schedule. Reads public repos of the account,
PyPI versions and Hugging Face datasets, then rewrites only the blocks of
README.md that sit between AUTO markers, plus the SVGs under assets/.
Nothing is written when the GitHub listing fails, so a bad run never
blanks the profile.

Local test: PROFILE_FIXTURE=profile/fixture.json python profile/build.py
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "profile" / "config.json").read_text(encoding="utf-8"))
USER = CFG["user"]
ASSETS = ROOT / "assets"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
TODAY = dt.datetime.now(dt.timezone.utc)

# --------------------------------------------------------------------------- data

def get_json(url: str, github: bool = False):
    headers = {"User-Agent": f"{USER}-profile-builder", "Accept": "application/json"}
    if github:
        headers["Accept"] = "application/vnd.github+json"
        if TOKEN:
            headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def soft(fn, default=None):
    try:
        return fn()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
        print(f"  ! {e}", file=sys.stderr)
        return default


def load_live():
    repos = []
    page = 1
    while True:
        batch = get_json(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}&type=owner", github=True)
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    for ext in CFG.get("external", []):
        r = soft(lambda: get_json(f"https://api.github.com/repos/{ext['owner']}/{ext['name']}", github=True))
        if r:
            r["_external"] = ext
            repos.append(r)

    pypi = {}
    for r in repos:
        name = r["name"]
        info = soft(lambda: get_json(f"https://pypi.org/pypi/{name}/json"))
        if info and "info" in info:
            pypi[name] = {"version": info["info"]["version"], "summary": info["info"].get("summary") or ""}

    weeks = CFG.get("activity_weeks", 26)
    since = (TODAY - dt.timedelta(weeks=weeks)).strftime("%Y-%m-%dT%H:%M:%SZ")
    commits = []
    for r in repos:
        if r.get("_external") or r.get("fork"):
            continue
        for p in range(1, 6):
            batch = soft(lambda: get_json(
                f"https://api.github.com/repos/{USER}/{r['name']}/commits?since={since}&per_page=100&page={p}",
                github=True), [])
            if not isinstance(batch, list):
                break
            commits += [c["commit"]["author"]["date"] for c in batch]
            if len(batch) < 100:
                break

    datasets = soft(lambda: get_json(f"https://huggingface.co/api/datasets?author={USER}&limit=200"))
    datasets = [d["id"].split("/", 1)[1] for d in datasets] if isinstance(datasets, list) else None

    readme_first = {}
    for r in repos:
        if (r.get("description") or "").strip() or r["name"] in pypi:
            continue
        owner = r["owner"]["login"]
        req = urllib.request.Request(f"https://api.github.com/repos/{owner}/{r['name']}/readme", headers={
            "User-Agent": "profile", "Accept": "application/vnd.github.raw+json",
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
        txt = soft(lambda: urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace"))
        summary = readme_summary(txt, r["name"]) if txt else ""
        if not summary:
            summary = describe_from_files(owner, r)
        readme_first[r["name"]] = summary or humanize(r["name"])

    return {"repos": repos, "pypi": pypi, "commits": commits, "datasets": datasets, "readme_first": readme_first}


META = re.compile(r"^\s*[\w .()/-]{1,30}:\s")  # "Author: ...", "License: ..."


def clean(md: str) -> str:
    md = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", md)
    md = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    md = re.sub(r"<[^>]+>|[`*_]", "", md)
    return " ".join(md.split())


def readme_summary(md: str, repo: str) -> str:
    """The README's title when it says more than the repo name, else its first prose paragraph."""
    m = re.search(r"^#\s+(.+)$", md, re.M)
    if m:
        title = clean(m.group(1))
        norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
        if title and norm(title) != norm(repo):
            return shorten(title)
    for block in re.split(r"\n\s*\n", md):
        b = block.strip()
        if not b or b.startswith(("#", "<", "!", "[!", "```", "|", ">", "-", "*", "---")) or META.match(b):
            continue
        return shorten(clean(b))
    return ""


def raw_file(owner: str, repo: str, path: str) -> str:
    req = urllib.request.Request(f"https://api.github.com/repos/{owner}/{repo}/contents/{path}", headers={
        "User-Agent": "profile", "Accept": "application/vnd.github.raw+json",
        **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    return soft(lambda: urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace"), "") or ""


def describe_from_files(owner: str, r) -> str:
    """No About, no README: look at what the repo actually contains."""
    listing = soft(lambda: get_json(f"https://api.github.com/repos/{owner}/{r['name']}/contents", github=True), [])
    names = {f["name"]: f for f in listing} if isinstance(listing, list) else {}
    if "pyproject.toml" in names:
        m = re.search(r'^description\s*=\s*["\'](.+?)["\']', raw_file(owner, r["name"], "pyproject.toml"), re.M)
        if m:
            return shorten(m.group(1))
    if "package.json" in names:
        d = soft(lambda: json.loads(raw_file(owner, r["name"], "package.json")), {}) or {}
        if d.get("description"):
            return shorten(d["description"])
    for f in sorted(names):
        if f.lower().endswith((".html", ".htm")):
            t = raw_file(owner, r["name"], f)
            for pat in (r"<title[^>]*>(.*?)</title>", r"<h1[^>]*>(.*?)</h1>"):
                m = re.search(pat, t, re.S | re.I)
                if m and clean(m.group(1)):
                    return shorten(clean(html.unescape(m.group(1))))
    for f in sorted(names):
        if f.lower().endswith(".md"):
            got = readme_summary(raw_file(owner, r["name"], f), r["name"])
            if got:
                return got
    for f in sorted(names):
        if f.endswith(".py"):
            m = re.match(r'\s*(?:#![^\n]*\n)?\s*(?:"""|\'\'\')(.+?)(?:\n|"""|\'\'\')', raw_file(owner, r["name"], f), re.S)
            if m and len(m.group(1).strip()) > 8:
                return shorten(m.group(1).strip())
    return ""


ACRONYMS = {"ai", "pm", "oh", "llm", "ess", "smr", "ui", "api", "pdf", "gpu", "ml", "cot"}


def humanize(name: str) -> str:
    words = re.split(r"[-_.\s]+", name)
    return " ".join(w.upper() if w.lower() in ACRONYMS else w.capitalize() for w in words if w)


def shorten(text: str, limit: int = 160) -> str:
    """First sentence when it is long enough, otherwise cut on a word boundary."""
    m = re.match(r"(.{30,}?[.!?。])(\s|$)", text)
    if m and len(m.group(1)) <= limit:
        return m.group(1)
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:—-") + "…"


# --------------------------------------------------------------------------- model

def build_model(data):
    over = CFG.get("overrides", {})
    excl = set(CFG.get("exclude", []))
    suffixes = tuple(CFG.get("exclude_suffixes", []))
    pattern = CFG.get("exclude_pattern", "")
    sections = {s["key"]: {**s, "items": []} for s in CFG["sections"]}
    fallback = CFG["sections"][-1]["key"]
    items = []
    for r in data["repos"]:
        name = r["name"]
        ext = r.get("_external")
        if not ext and (r.get("private") or r.get("fork") or r.get("archived") or name.lower() == USER.lower()
                        or name in excl or name.endswith(suffixes) or (pattern and re.search(pattern, name, re.I))):
            continue
        o = {**over.get(name, {}), **(ext or {})}
        pkg = data["pypi"].get(name)
        desc = (o.get("description") or (r.get("description") or "").strip()
                or (pkg or {}).get("summary", "") or data["readme_first"].get(name, "") or "")
        sec = o.get("section")
        if sec not in sections:
            hay = " ".join([name.lower(), desc.lower(), " ".join(r.get("topics") or [])])
            sec = next((s["key"] for s in CFG["sections"] if any(k in hay for k in s["keywords"])), fallback)
        it = {
            "name": name,
            "owner": r["owner"]["login"],
            "url": r["html_url"],
            "desc": desc,
            "lang": r.get("language") or "",
            "stars": r.get("stargazers_count", 0),
            "created": r.get("created_at", ""),
            "pushed": r.get("pushed_at", ""),
            "version": (pkg or {}).get("version"),
            "section": sec,
            "now": o.get("now"),
            "hue": sections[sec]["hue"],
        }
        sections[sec]["items"].append(it)
        items.append(it)
    for s in sections.values():
        # packages on PyPI first, then most recently pushed
        s["items"].sort(key=lambda i: i["pushed"], reverse=True)
        s["items"].sort(key=lambda i: i["version"] is None)
    own = [i for i in items if i["owner"] == USER]
    newest = max(own, key=lambda i: i["created"]) if own else None
    return [s for s in sections.values() if s["items"]], items, newest

# --------------------------------------------------------------------------- svg helpers

FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

THEMES = {
    "dark": {"bg": "#0d1117", "card": "#161b22", "border": "#30363d", "text": "#e6edf3", "muted": "#8b949e",
             "faint": "#21262d", "kw": "#ff7b72", "str": "#a5d6ff", "fn": "#d2a8ff", "op": "#79c0ff"},
    "light": {"bg": "#ffffff", "card": "#f6f8fa", "border": "#d0d7de", "text": "#1f2328", "muted": "#59636e",
              "faint": "#eaeef2", "kw": "#cf222e", "str": "#0a3069", "fn": "#8250df", "op": "#0550ae"},
}
HUES = {
    "violet": {"dark": "#a78bfa", "light": "#7c3aed"},
    "blue": {"dark": "#60a5fa", "light": "#2563eb"},
    "teal": {"dark": "#2dd4bf", "light": "#0f766e"},
    "amber": {"dark": "#fbbf24", "light": "#b45309"},
    "rose": {"dark": "#fb7185", "light": "#be123c"},
}
LANG_COLORS = {"Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Jupyter Notebook": "#DA5B0B",
               "HTML": "#e34c26", "Rust": "#dea584", "C": "#555555", "Shell": "#89e051"}

E = html.escape
REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"


def rng(seed: str):
    h = hashlib.sha256(seed.encode()).digest()
    state = int.from_bytes(h[:8], "big")
    while True:
        state = (state * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        yield (state >> 11) / (1 << 53)


def text_width(s: str, size: float) -> float:
    w = 0.0
    for ch in s:
        if ord(ch) > 0x1100:
            w += 1.0
        elif ch in "il.,:;'|!":
            w += 0.28
        elif ch in "mwMW":
            w += 0.85
        elif ch.isupper():
            w += 0.66
        elif ch == " ":
            w += 0.28
        else:
            w += 0.53
    return w * size


def wrap(s: str, size: float, max_w: float, max_lines: int):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if text_width(t, size) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and text_width(last + "…", size) > max_w:
            last = last[:-1].rstrip()
        lines[-1] = last + "…"
    return lines


def write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old != content:
        path.write_text(content, encoding="utf-8")

# --------------------------------------------------------------------------- header

def header_svg(theme: str, now_line: str) -> str:
    t = THEMES[theme]
    acc = HUES["teal"][theme]
    h = CFG["header"]
    W, H = 900, 250
    q = lambda s: f'<tspan fill="{t["str"]}">"{E(s)}"</tspan>'
    lst = lambda xs: "[" + ", ".join(q(x) for x in xs) + "]"
    rows = [
        (f'<tspan fill="{t["kw"]}">class</tspan> <tspan fill="{t["fn"]}">{E(h["name"])}</tspan>:', 15),
        (f'    focus  <tspan fill="{t["op"]}">=</tspan> {q(h["focus"])}', 63),
        (f'    rules  <tspan fill="{t["op"]}">=</tspan> {lst(h["rules"])}', 66),
        (f'    stack  <tspan fill="{t["op"]}">=</tspan> {lst(h["stack"])}', 37),
        (f'    now    <tspan fill="{t["op"]}">=</tspan> {q(now_line)}', 13 + len(now_line)),
        (f'    also   <tspan fill="{t["op"]}">=</tspan> {q(h["also"])}', 15 + len(h["also"])),
    ]
    g = rng("header")
    pts = [(40 + next(g) * (W - 80), 20 + next(g) * (H - 40)) for _ in range(33)]
    bg = []
    for i, (x, y) in enumerate(pts):
        dur = 3 + next(g) * 4
        bg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.6" fill="{acc}" opacity="0.25">'
                  f'<animate attributeName="opacity" values="0.1;0.45;0.1" dur="{dur:.1f}s" begin="{next(g)*3:.1f}s" repeatCount="indefinite"/></circle>')
    curves = []
    for k in range(7):
        a, b = pts[int(next(g) * 33)], pts[int(next(g) * 33)]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        nx, ny = -(b[1] - a[1]), b[0] - a[0]
        bend = (next(g) - 0.5) * 0.6
        cx, cy = mx + nx * bend, my + ny * bend
        length = math.dist(a, b) * 1.3 + 40
        curves.append(
            f'<path d="M{a[0]:.1f},{a[1]:.1f} Q{cx:.1f},{cy:.1f} {b[0]:.1f},{b[1]:.1f}" fill="none" stroke="{acc}" '
            f'stroke-width="1" opacity="0.22" stroke-dasharray="{length:.0f}" stroke-dashoffset="{length:.0f}">'
            f'<animate attributeName="stroke-dashoffset" values="{length:.0f};0;0;{-length:.0f}" keyTimes="0;0.4;0.7;1" '
            f'dur="{9 + k * 1.7:.1f}s" begin="{k * 0.9:.1f}s" repeatCount="indefinite"/></path>')

    y0, lh, cw = 58, 29, 9.15
    lines, clips = [], []
    t0 = 0.4
    for i, (markup, _) in enumerate(rows):
        nchar = len(html.unescape(re.sub(r"<[^>]+>", "", markup)))
        y = y0 + i * lh
        w = nchar * cw + 12
        dur = max(0.25, nchar * 0.022)
        tot = t0 + dur
        clips.append(f'<clipPath id="c{i}"><rect x="40" y="{y - 20}" width="{w:.0f}" height="{lh}">'
                     f'<animate attributeName="width" values="0;0;{w:.0f}" keyTimes="0;{t0 / tot:.3f};1" '
                     f'dur="{tot:.2f}s" fill="freeze"/></rect></clipPath>')
        lines.append(f'<text x="44" y="{y}" clip-path="url(#c{i})" xml:space="preserve">{markup}</text>')
        t0 += dur + 0.12
    cy_last = y0 + (len(rows) - 1) * lh
    cursor = (f'<rect x="44" y="{cy_last + 10}" width="10" height="3" fill="{acc}" opacity="0">'
              f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.01;0.5;0.51" dur="1.05s" begin="{t0:.2f}s" repeatCount="indefinite"/></rect>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{E(h["name"])}: {E(h["focus"])}">
<style>text{{font-family:{MONO};font-size:15.5px;fill:{t["text"]}}}{REDUCED}</style>
<defs>{"".join(clips)}<linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="{t["card"]}" stop-opacity="1"/><stop offset="0.75" stop-color="{t["card"]}" stop-opacity="0.85"/><stop offset="1" stop-color="{t["card"]}" stop-opacity="0.2"/></linearGradient></defs>
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{t["card"]}" stroke="{t["border"]}"/>
<g>{"".join(curves)}{"".join(bg)}</g>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="url(#fade)" opacity="0.55"/>
<circle cx="22" cy="20" r="5" fill="#ff5f57"/><circle cx="38" cy="20" r="5" fill="#febc2e"/><circle cx="54" cy="20" r="5" fill="#28c840"/>
{"".join(lines)}
{cursor}
</svg>
'''

# --------------------------------------------------------------------------- cards

def card_svg(it, theme: str) -> str:
    t = THEMES[theme]
    acc = HUES[it["hue"]][theme]
    W, H = 440, 150
    is_new = it["created"] and (TODAY - dt.datetime.fromisoformat(it["created"].replace("Z", "+00:00"))).days <= 14
    title = it["name"] if it["owner"] == USER else f'{it["owner"]}/{it["name"]}'
    lines = wrap(it["desc"] or "—", 13, W - 48, 3)
    desc = "".join(f'<text x="24" y="{66 + i * 19}" class="d">{E(l)}</text>' for i, l in enumerate(lines))

    # unique little geodesic for each card
    g = rng(it["name"])
    left = max(W - 150, 24 + text_width(title, 17) + (70 if is_new else 20))
    span = max(40, W - 18 - left)
    pts = sorted([(left + next(g) * span, 12 + next(g) * 30) for _ in range(5)])
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f} " + " ".join(
        f"Q{(a[0] + b[0]) / 2 + (next(g) - .5) * 20:.1f},{min(44, max(6, (a[1] + b[1]) / 2 + (next(g) - .5) * 24)):.1f} {b[0]:.1f},{b[1]:.1f}"
        for a, b in zip(pts, pts[1:]))
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="{acc}" opacity="0.55">'
                   f'<animate attributeName="r" values="2.2;3.4;2.2" dur="{2.4 + i * 0.5:.1f}s" repeatCount="indefinite"/></circle>'
                   for i, (x, y) in enumerate(pts))

    meta, x = [], 24
    if it["lang"]:
        meta.append(f'<circle cx="{x + 5}" cy="{H - 24}" r="5" fill="{LANG_COLORS.get(it["lang"], t["muted"])}"/>'
                    f'<text x="{x + 15}" y="{H - 20}" class="m">{E(it["lang"])}</text>')
        x += 22 + text_width(it["lang"], 12)
    if it["version"]:
        label = f'PyPI v{it["version"]}'
        pw = text_width(label, 11.5) + 16
        meta.append(f'<rect x="{x}" y="{H - 35}" width="{pw:.0f}" height="20" rx="10" fill="none" stroke="{acc}" opacity="0.9"/>'
                    f'<text x="{x + 8}" y="{H - 21}" class="m" style="fill:{acc};font-size:11.5px">{E(label)}</text>')
        x += pw + 12
    if it["stars"]:
        meta.append(f'<text x="{x}" y="{H - 20}" class="m">★ {it["stars"]}</text>')
        x += 30 + 7 * len(str(it["stars"]))
    if it["pushed"]:
        meta.append(f'<text x="{W - 24}" y="{H - 20}" class="m" text-anchor="end">updated {it["pushed"][:10]}</text>')

    badge = ""
    if is_new:
        tx = 24 + text_width(title, 17) + 12
        badge = (f'<g><rect x="{tx:.0f}" y="21" width="40" height="18" rx="9" fill="{acc}"/>'
                 f'<text x="{tx + 20:.0f}" y="34" text-anchor="middle" style="font:700 10.5px {FONT};fill:{t["card"]}">NEW</text>'
                 f'<rect x="{tx:.0f}" y="21" width="40" height="18" rx="9" fill="none" stroke="{acc}">'
                 f'<animate attributeName="opacity" values="0.9;0;0.9" dur="2s" repeatCount="indefinite"/></rect></g>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{E(title)}: {E(it["desc"])}">
<style>.n{{font:600 17px {FONT};fill:{t["text"]}}}.d{{font:400 13px {FONT};fill:{t["muted"]}}}.m{{font:400 12px {FONT};fill:{t["muted"]}}}
.draw{{stroke-dasharray:600;stroke-dashoffset:600;animation:draw 2.2s ease-out .3s forwards}}@keyframes draw{{to{{stroke-dashoffset:0}}}}{REDUCED}
@media (prefers-reduced-motion: reduce){{.draw{{stroke-dashoffset:0}}}}</style>
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>
<rect x="0.5" y="12" width="3" height="{H - 24}" rx="1.5" fill="{acc}"/>
<path class="draw" d="{d}" fill="none" stroke="{acc}" stroke-width="1.3" opacity="0.45"/>{dots}
<text x="24" y="36" class="n">{E(title)}</text>{badge}
{desc}
{"".join(meta)}
</svg>
'''

# --------------------------------------------------------------------------- activity

def activity_svg(commits, stats, theme: str) -> str:
    t = THEMES[theme]
    acc = HUES["teal"][theme]
    weeks = CFG.get("activity_weeks", 26)
    W, H = 900, 150
    start = (TODAY - dt.timedelta(days=TODAY.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    start -= dt.timedelta(weeks=weeks - 1)
    counts = [0] * weeks
    for c in commits:
        d = dt.datetime.fromisoformat(c.replace("Z", "+00:00"))
        k = (d - start).days // 7
        if 0 <= k < weeks:
            counts[k] += 1
    peak = max(counts) or 1
    x0, x1, base, top = 330, W - 24, H - 34, 26
    bw = (x1 - x0) / weeks
    bars = []
    for i, c in enumerate(counts):
        h = max(2.0, (base - top) * (math.sqrt(c / peak) if c else 0))
        x = x0 + i * bw + 2
        op = 0.35 if c == 0 else 0.55 + 0.45 * (c / peak)
        b = 0.2 + i * 0.035
        kt = f"0;{b / (b + 0.6):.3f};1"
        bars.append(f'<rect x="{x:.1f}" y="{base - h:.1f}" width="{bw - 4:.1f}" height="{h:.1f}" rx="2" fill="{acc}" opacity="{op:.2f}">'
                    f'<animate attributeName="height" values="0;0;{h:.1f}" keyTimes="{kt}" dur="{b + 0.6:.2f}s" fill="freeze"/>'
                    f'<animate attributeName="y" values="{base};{base};{base - h:.1f}" keyTimes="{kt}" dur="{b + 0.6:.2f}s" fill="freeze"/>'
                    f'<title>week of {(start + dt.timedelta(weeks=i)).date()}: {c} commits</title></rect>')
    label = (start).strftime("%b %Y")
    st = "".join(
        f'<text x="24" y="{44 + i * 30}" class="big">{E(str(v))}<tspan class="m" dx="8">{E(k)}</tspan></text>'
        for i, (k, v) in enumerate(stats))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Commit activity, last {weeks} weeks">
<style>.big{{font:700 20px {FONT};fill:{t["text"]}}}.m{{font:400 13px {FONT};fill:{t["muted"]}}}{REDUCED}</style>
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>
{st}
<line x1="{x0}" y1="{base + 0.5}" x2="{x1}" y2="{base + 0.5}" stroke="{t["border"]}"/>
{"".join(bars)}
<text x="{x0}" y="{H - 14}" class="m">{label}</text>
<text x="{x1}" y="{H - 14}" class="m" text-anchor="end">commits per week · last {weeks} weeks</text>
</svg>
'''

# --------------------------------------------------------------------------- readme

def picture(base: str, alt: str, width: str, href: str | None = None) -> str:
    p = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{base}-dark.svg">'
         f'<img src="{base}-light.svg" alt="{E(alt)}" width="{width}"></picture>')
    return f'<a href="{href}">{p}</a>' if href else p


def replace_block(readme: str, key: str, body: str) -> str:
    start, end = f"<!-- AUTO:{key}:start -->", f"<!-- AUTO:{key}:end -->"
    pat = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    new = f"{start}\n{body.strip()}\n{end}"
    if pat.search(readme):
        return pat.sub(lambda _: new, readme)
    raise SystemExit(f"marker AUTO:{key} missing in README.md")


def main():
    fixture = os.environ.get("PROFILE_FIXTURE")
    if fixture:
        data = json.loads(Path(fixture).read_text(encoding="utf-8"))
    else:
        try:
            data = load_live()
        except Exception as e:  # never blank the profile on a failed listing
            print(f"GitHub listing failed, leaving profile untouched: {e}", file=sys.stderr)
            return
    sections, items, newest = build_model(data)
    if not items:
        print("no repos found, leaving profile untouched", file=sys.stderr)
        return

    now_line = "building"
    if newest:
        now_line = f'{newest["name"]} · {newest["now"] or newest["desc"] or "new repo"}'
        if len(now_line) > 78:
            now_line = now_line[:77].rstrip() + "…"

    for th in THEMES:
        write(ASSETS / f"header-{th}.svg", header_svg(th, now_line))

    keep = set()
    blocks = []
    for s in sections:
        cells = []
        for it in s["items"]:
            slug = re.sub(r"[^A-Za-z0-9_.-]", "-", it["name"]).lower()
            for th in THEMES:
                f = ASSETS / "cards" / f"{slug}-{th}.svg"
                write(f, card_svg(it, th))
                keep.add(f.name)
            cells.append(picture(f"assets/cards/{slug}", f'{it["name"]}: {it["desc"]}', "49%", it["url"]))
        blocks.append(f"### {s['title']}\n\n<p>\n" + "\n".join(cells) + "\n</p>")
    for f in (ASSETS / "cards").glob("*.svg"):
        if f.name not in keep:
            f.unlink()

    n_pkg = sum(1 for i in items if i["version"])
    weeks = CFG.get("activity_weeks", 26)
    stats = [("public repos", len(items)), ("packages on PyPI", n_pkg), (f"commits in {weeks} weeks", len(data["commits"]))]
    for th in THEMES:
        write(ASSETS / f"activity-{th}.svg", activity_svg(data["commits"], stats, th))

    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    readme = replace_block(readme, "header", picture("assets/header", f"class ChaemunLee — now: {now_line}", "100%"))
    readme = replace_block(readme, "packages", "\n\n".join(blocks))
    readme = replace_block(readme, "activity", picture("assets/activity", "commit activity", "100%"))
    if data.get("datasets"):
        comments = CFG["datasets"]["comments"]
        names = sorted(data["datasets"], key=lambda n: (n not in comments, list(comments).index(n) if n in comments else 0, n))
        pad = max(len(n) for n in names) + 3
        rows = "\n".join(f"{(n + '/').ljust(pad)}" + (f"# {comments[n]}" if n in comments else "").rstrip() for n in names)
        readme = replace_block(readme, "datasets", f"```text\n$ ls datasets/\n{rows}\n```")
    write(readme_path, readme)
    print(f"ok: {len(items)} repos in {len(sections)} sections, now = {now_line}")


if __name__ == "__main__":
    main()
