#!/usr/bin/env python3
"""Builds every SVG of the profile README, in a light and a dark version.

    python3 tools/build.py            # refresh the stats with `gh`, then draw
    python3 tools/build.py --offline  # redraw from assets/data.json

Stats cover every repository of the account, private ones included, so they
need a local `gh` session: a GitHub Actions token only sees this repository.
Fonts are subset through Google Fonts and embedded in each file, so the SVGs
render the same everywhere, with no third-party service at view time.
"""
import base64, datetime as dt, json, math, re, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
DATA = ASSETS / "data.json"
USER = "sosocht"
EXTRA_SITES = ["https://sofian-chtioui.vercel.app"]        # deployed without a homepage field

# ---------------------------------------------------------------- data

def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True).stdout

def collect():
    repos = json.loads(gh("repo", "list", USER, "--limit", "300", "--json", "name,visibility,homepageUrl"))
    langs, dates, sites = {}, [], set(EXTRA_SITES)
    for r in repos:
        name = r["name"]
        langs[name] = json.loads(gh("api", f"repos/{USER}/{name}/languages") or "{}")
        out = gh("api", "--paginate", f"repos/{USER}/{name}/commits?per_page=100", "--jq", ".[].commit.author.date")
        dates += [l[:10] for l in out.splitlines() if re.match(r"\d{4}-\d\d-\d\d", l)]
        if r["visibility"] == "PUBLIC":
            page = gh("api", f"repos/{USER}/{name}/pages", "--jq", ".html_url").strip()
            if page.startswith("http"):
                sites.add(page)
        home = (r.get("homepageUrl") or "").strip()
        if home:
            try:
                if urllib.request.urlopen(home, timeout=15).status == 200:
                    sites.add(home)
            except Exception:
                pass
    data = {"updated": dt.date.today().isoformat(), "repos": len(repos), "languages": langs,
            "commit_dates": sorted(dates), "sites": len(sites)}
    DATA.write_text(json.dumps(data, indent=1))
    return data

# ---------------------------------------------------------------- design system

THEMES = {
    "light": dict(card="#F4F1E9", ink="#151515", muted="#69645A", line="rgba(21,21,21,.13)",
                  dot="rgba(21,21,21,.09)", pink="#E3127A", soft="rgba(227,18,122,.13)"),
    "dark": dict(card="#141416", ink="#F4F1E9", muted="#9D988C", line="rgba(244,241,233,.13)",
                 dot="rgba(244,241,233,.07)", pink="#FF2E88", soft="rgba(255,46,136,.17)"),
}
FONTS = {  # alias: (Google Fonts family query, css font-style)
    "serif": ("Instrument Serif", "normal"),
    "italic": ("Instrument Serif:ital@1", "italic"),
    "mono": ("JetBrains Mono:wght@500", "normal"),
    "sans": ("Inter Tight:wght@400", "normal"),
    "bold": ("Inter Tight:wght@600", "normal"),
}
USED = {k: set() for k in FONTS}
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def T(x, y, s, f="sans", size=16, fill="ink", anchor="start", ls=0, extra=""):
    """A text element. `s` may hold <tspan> markup; its characters feed the font subsets."""
    USED[f].update(re.sub(r"<[^>]+>", "", s).replace("&amp;", "&"))
    for m in re.finditer(r'class="(\w+)"[^>]*>([^<]*)', s):
        USED[m.group(1)].update(m.group(2))
    ls_attr = f' letter-spacing="{ls}"' if ls else ""
    return (f'<text x="{x}" y="{y}" class="{f}" font-size="{size}" fill="{{{fill}}}" '
            f'text-anchor="{anchor}"{ls_attr} {extra}>{s}</text>')

def font_faces():
    chars = "".join(sorted(set().union(*USED.values()) | set("0123456789")))
    css = []
    for alias, (family, style) in FONTS.items():
        q = urllib.parse.quote(family.replace(" ", "+"), safe="+:@;")
        url = f"https://fonts.googleapis.com/css2?family={q}&text={urllib.parse.quote(chars)}"
        sheet = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA})).read().decode()
        src = re.search(r"url\((https://[^)]+)\)", sheet).group(1)
        b64 = base64.b64encode(urllib.request.urlopen(src).read()).decode()
        css.append(f"@font-face{{font-family:'{alias}';font-style:{style};src:url(data:font/woff2;base64,{b64}) format('woff2')}}"
                   f".{alias}{{font-family:'{alias}'}}")
    return "".join(css)

def card(x, y, w, h, r=22):
    return f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="{r}" fill="{{card}}" stroke="{{line}}"/>'

def header(label, right=""):
    out = T(2, 30, label, "mono", 14, "ink", ls=2.2)
    end = 1198 if not right else 1198 - len(right) * 8.8 - 22
    out += f'<line x1="{len(label)*10.6+22:.0f}" y1="25" x2="{end:.0f}" y2="25" stroke="{{line}}"/>'
    if right:
        out += T(1198, 30, right, "mono", 12, "muted", "end", ls=1.6)
    return out

def tag(x, y, s):
    w = len(s) * (11 * .6 + 1.4) + 22
    return (f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="26" rx="13" fill="none" stroke="{{line}}"/>'
            + T(f"{x+11:.0f}", y + 17.5, s, "mono", 11, "muted", ls=1.4)), w

# ---------------------------------------------------------------- drawings

def banner():
    W, H = 1200, 360
    b = [card(0, 0, W, H, 26),
         T(50, 176, "Sofian Chtioui", "serif", 120, "ink", ls=-1.5),
         T(56, 236, "Applied AI &amp; Growth Engineering  ·  Workflow &amp; Knowledge", "sans", 24, "muted"),
         f'<line x1="56" y1="276" x2="1144" y2="276" stroke="{{line}}"/>',
         T(56, 316, "OPEN TO AN INTERNSHIP  ·  MARCH TO JUNE 2027  ·  LILLE OR PARIS", "mono", 13, "ink", ls=1.8),
         T(1144, 316, "UNIVERSITY OF LILLE", "mono", 13, "muted", "end", ls=1.8)]
    return W, H, "".join(b)

PROJECTS = [
    ("E-COMMERCE  ·  2026", "Prêt à Jardiner", ["Store overhaul: 6,000+ products migrated,", "plus a 50-page ERP linking 9 marketplaces"], ["NEXT.JS", "POSTGRESQL", "VERCEL"]),
    ("INTERNAL TOOL  ·  2026", "Deploy IT", ["Tracks 200+ IT rollouts in retail stores:", "steps, hardware, budget and AI agents"], ["JAVASCRIPT", "POSTGRESQL", "RAG"]),
    ("HACKATHON  ·  DEC 2026", "Brainfold", ["Built in 32 hours at EuraTechnologies:", "turns SME files into AI-ready data"], ["NEXT.JS", "SUPABASE", "CLAUDE CODE"]),
    ("COMPETITION  ·  DEC 2026", "Simbound Masters", ["1st of 25 teams from 14 schools in a", "digital marketing business simulation"], ["SEA", "SEO", "EMAILING"]),
]

def projects():
    W, H = 1200, 56 + 2 * 268 + 36
    b = [header("PROJECTS")]
    for i, (lab, title, lines, tags) in enumerate(PROJECTS):
        x, y, w, h = (i % 2) * 612, 56 + (i // 2) * 304, 588, 268
        b.append(card(x, y, w, h))
        b.append(T(x + 28, y + 46, lab, "mono", 12, "muted", ls=2))
        b.append(T(x + 26, y + 104, esc(title), "serif", 48, "ink", ls=-.6))
        for j, l in enumerate(lines):
            b.append(T(x + 28, y + 146 + j * 28, esc(l), "sans", 19, "muted"))
        tx = x + 28
        for t in tags:
            s_, tw = tag(tx, y + 214, t)
            b.append(s_); tx += tw + 8
    return W, H, "".join(b)

def lang_shares(data):
    """Share of each language, every repository weighted the same, so one big static export
    does not drown the rest. Languages under the top five are grouped."""
    tot = {}
    for l in data["languages"].values():
        s = sum(l.values())
        for k, v in (l.items() if s else []):
            tot[k] = tot.get(k, 0) + v / s
    total = sum(tot.values())
    share = {k: v / total * 100 for k, v in tot.items()}
    main = sorted(share, key=lambda k: -share[k])[:5]
    rows = [(k, share[k]) for k in main]
    rest = [k for k in share if k not in main]
    if rest:
        name = " &amp; ".join("SQL" if k == "PLpgSQL" else k for k in sorted(rest, key=lambda k: -share[k])[:2])
        rows.append((name, sum(share[k] for k in rest)))
    return rows, len(share)

def weeks(dates):
    first = dt.date.fromisoformat(dates[0]); first -= dt.timedelta(days=first.weekday())
    last = dt.date.fromisoformat(dates[-1])
    counts = [0] * ((last - first).days // 7 + 1)
    for d in dates:
        counts[(dt.date.fromisoformat(d) - first).days // 7] += 1
    return first, counts

def stats(data):
    W, H = 1200, 720
    upd = dt.date.fromisoformat(data["updated"])
    b = [header("LANGUAGES AND ACTIVITY",
                f"{data['repos']} REPOSITORIES, PUBLIC AND PRIVATE  ·  {upd.strftime('%b %d, %Y').upper()}")]
    rows, nlang = lang_shares(data)
    # radar
    b.append(card(0, 56, 582, 392))
    b.append(T(26, 100, "LANGUAGE RADAR", "mono", 12, "muted", ls=2))
    cx, cy, R = 291, 262, 112
    axes = rows[:5]
    top = max(p for _, p in axes)
    ang = [-math.pi / 2 + i * 2 * math.pi / len(axes) for i in range(len(axes))]
    pt = lambda a, r: (cx + r * math.cos(a), cy + r * math.sin(a))
    for k in (.25, .5, .75, 1):
        b.append('<polygon points="%s" fill="none" stroke="{line}"/>' % " ".join("%.1f,%.1f" % pt(a, R * k) for a in ang))
    for a in ang:
        x2, y2 = pt(a, R); b.append(f'<line x1="{cx}" y1="{cy}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{{line}}"/>')
    vals = [pt(a, R * max(math.sqrt(p / top), .05)) for a, (_, p) in zip(ang, axes)]
    b.append('<polygon points="%s" fill="{soft}" stroke="{pink}" stroke-width="2" stroke-linejoin="round"/>' % " ".join("%.1f,%.1f" % v for v in vals))
    for v in vals:
        b.append(f'<circle cx="{v[0]:.1f}" cy="{v[1]:.1f}" r="4" fill="{{pink}}"/>')
    for a, (name, p) in zip(ang, axes):
        x, y = pt(a, R + 28)
        anc = "middle" if abs(math.cos(a)) < .3 else ("start" if math.cos(a) > 0 else "end")
        y += -10 if math.sin(a) < -.5 else (10 if math.sin(a) > .5 else -4)
        b.append(T(f"{x:.0f}", f"{y:.0f}", name.upper(), "mono", 11.5, "ink", anc, ls=1.4))
        b.append(T(f"{x:.0f}", f"{y+16:.0f}", f"{p:.1f}%", "mono", 11, "muted", anc, ls=.6))
    b.append(T(26, 424, "SQUARE-ROOT SCALE, EVERY REPOSITORY WEIGHTED THE SAME", "mono", 10.5, "muted", ls=1.2))
    # bars
    x0, bw = 618 + 26, 530
    b.append(card(618, 56, 582, 392))
    b.append(T(x0, 100, "MAIN LANGUAGES", "mono", 12, "muted", ls=2))
    shades = [("pink", 1), ("ink", .85), ("ink", .62), ("ink", .42), ("ink", .26), ("ink", .14)]
    sx = x0
    b.append(f'<clipPath id="s"><rect x="{x0}" y="122" width="{bw}" height="10" rx="5"/></clipPath><g clip-path="url(#s)">')
    for (name, p), (c, o) in zip(rows, shades):
        w = bw * p / 100
        b.append(f'<rect x="{sx:.1f}" y="122" width="{w+.6:.1f}" height="10" fill="{{{c}}}" fill-opacity="{o}"/>'); sx += w
    b.append("</g>")
    for i, ((name, p), (c, o)) in enumerate(zip(rows, shades)):
        y = 176 + i * 44
        b.append(f'<rect x="{x0}" y="{y-11}" width="10" height="10" rx="2.5" fill="{{{c}}}" fill-opacity="{o}"/>')
        b.append(T(x0 + 20, y, name, "sans", 16.5, "ink"))
        b.append(T(x0 + bw, y, f"{p:.1f}%", "mono", 12.5, "muted", "end"))
        b.append(f'<rect x="{x0}" y="{y+10}" width="{bw}" height="4" rx="2" fill="{{line}}"/>')
        b.append(f'<rect x="{x0}" y="{y+10}" width="{max(bw*p/100, 3):.1f}" height="4" rx="2" fill="{{{c}}}" fill-opacity="{o}"/>')
    # counters and weekly activity
    y0 = 484
    b.append(card(0, y0, 1200, 236))
    dates = data["commit_dates"]
    since = dt.date.fromisoformat(dates[0]).strftime("%B %Y")
    counters = [(str(data["repos"]), "REPOSITORIES"), (f"{len(dates):,}", "COMMITS"),
                (str(data["sites"]), "SITES ONLINE"), (str(nlang), "LANGUAGES")]
    for i, (v, lab) in enumerate(counters):
        x, y = 30 + (i % 2) * 190, y0 + 86 + (i // 2) * 96
        b.append(T(x - 2, y, v, "serif", 56, "ink", ls=-1))
        b.append(T(x, y + 24, lab, "mono", 11, "muted", ls=1.8))
    b.append(f'<line x1="410" y1="{y0+26}" x2="410" y2="{y0+210}" stroke="{{line}}"/>')
    b.append(T(442, y0 + 44, f"COMMITS PER WEEK, SINCE {since.upper()}", "mono", 12, "muted", ls=2))
    first, counts = weeks(dates)
    ax0, ax1, base, hmax = 442, 1172, y0 + 184, 104
    slot = (ax1 - ax0) / len(counts); bwid = max(slot * .62, 3); peak = max(counts)
    for i, c in enumerate(counts):
        h = max(hmax * c / peak, 2 if c else 0)
        x = ax0 + i * slot + (slot - bwid) / 2
        top_week = c == peak
        b.append(f'<rect x="{x:.1f}" y="{base-h:.1f}" width="{bwid:.1f}" height="{h:.1f}" rx="2.5" '
                 f'fill="{{{"pink" if top_week else "ink"}}}" fill-opacity="{1 if top_week else .78}"/>')
        if top_week:
            anc = "end" if i > len(counts) * .8 else "middle"
            b.append(T(f"{x+bwid/2 + (bwid/2 if anc == 'end' else 0):.1f}", f"{base-h-10:.1f}", f"{c} COMMITS", "mono", 10.5, "pink", anc, ls=1))
    b.append(f'<line x1="{ax0}" y1="{base+.5}" x2="{ax1}" y2="{base+.5}" stroke="{{line}}"/>')
    seen = set()
    for i in range(len(counts)):
        d = first + dt.timedelta(weeks=i)
        if d.month not in seen:
            seen.add(d.month)
            b.append(T(f"{ax0+i*slot+(slot-bwid)/2:.1f}", base + 22, d.strftime("%b").upper(), "mono", 10.5, "muted", "start", ls=1.4))
    return W, H, "".join(b)

def pill(label, value):
    w = 406
    b = [f'<rect x=".75" y=".75" width="{w-1.5}" height="54.5" rx="27.25" fill="{{card}}" stroke="{{ink}}" stroke-width="1.5"/>',
         '<circle cx="30" cy="28" r="4.5" fill="{pink}"/>',
         T(48, 33, label, "mono", 13, "ink", ls=2.2),
         T(w - 26, 33, value, "sans", 15, "muted", "end")]
    return w, 56, "".join(b)

# ---------------------------------------------------------------- output

def main():
    data = json.loads(DATA.read_text()) if "--offline" in sys.argv else collect()
    drawings = {"banner": banner(), "projects": projects(), "languages": stats(data),
                "pill-portfolio": pill("PORTFOLIO", "sofian-chtioui.vercel.app"),
                "pill-linkedin": pill("LINKEDIN", "in/sofian-chtioui")}
    faces = font_faces()
    for name, (W, H, body) in drawings.items():
        for theme, pal in THEMES.items():
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img">'
                   f'<style>{faces}</style>{body}</svg>')
            for k, v in pal.items():
                svg = svg.replace("{" + k + "}", v)
            (ASSETS / f"{name}-{theme}.svg").write_text(svg)
    print(f"{len(drawings)*2} SVG written, {data['repos']} repos, {len(data['commit_dates'])} commits, {data['sites']} sites")

if __name__ == "__main__":
    main()
