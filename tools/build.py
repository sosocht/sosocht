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
    W, H = 1200, 480
    b = [f'<defs><pattern id="g" width="22" height="22" patternUnits="userSpaceOnUse">'
         f'<circle cx="1.5" cy="1.5" r="1.1" fill="{{dot}}"/></pattern></defs>',
         card(0, 0, W, H, 26), f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="25" fill="url(#g)"/>',
         T(56, 62, "SOSOCHT  /  LILLE, FRANCE", "mono", 13, "ink", ls=2),
         T(1144, 62, "BUT MARKETING &amp; SALES, UNIVERSITY OF LILLE", "mono", 13, "muted", "end", ls=2),
         f'<line x1="56" y1="86" x2="1144" y2="86" stroke="{{line}}"/>',
         T(50, 206, "Sofian", "serif", 132, "ink", ls=-1.5),
         T(50, 318, 'Chtioui<tspan class="serif" fill="{pink}">.</tspan>', "italic", 132, "ink", ls=-1.5),
         T(56, 368, "Websites that get seen, tools that save time,", "sans", 21, "muted"),
         T(56, 396, "and agents with a human kept in the loop.", "sans", 21, "muted"),
         f'<circle cx="62" cy="436" r="9" fill="{{soft}}"><animate attributeName="r" values="5;11;5" dur="2.6s" repeatCount="indefinite"/></circle>',
         '<circle cx="62" cy="436" r="4.5" fill="{pink}"/>',
         T(80, 441, "AVAILABLE MARCH 2027  ·  WEB MARKETING &amp; AI INTERNSHIP  ·  LILLE OR PARIS", "mono", 12.5, "ink", ls=1.6)]
    # right: the outbound pipeline built at Munity, as described in the CV
    px, pw = 768, 376
    b.append(f'<rect x="{px}" y="116" width="{pw}" height="336" rx="18" fill="{{card}}" stroke="{{line}}"/>')
    b.append(T(px + 24, 150, "B2B OUTBOUND  ·  MUNITY, 2026", "mono", 11.5, "muted", ls=1.6))
    cx = px + 50
    b.append(f'<path d="M{cx} 196 V398" stroke="{{ink}}" stroke-opacity=".55" stroke-dasharray="3 4"/>')
    b.append(f'<circle r="4" fill="{{pink}}"><animateMotion dur="3.2s" repeatCount="indefinite" path="M{cx} 196 V404"/>'
             f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.85;1" dur="3.2s" repeatCount="indefinite"/></circle>')
    nodes = [("01", "Python scraping", "CLAUDE CODE"), ("02", "Apollo API", ""), ("03", "n8n workflow", "")]
    for i, (n, label, side) in enumerate(nodes):
        y = 172 + i * 70
        b.append(f'<rect x="{px+24}" y="{y}" width="{pw-48}" height="48" rx="12" fill="{{card}}" stroke="{{ink}}" stroke-opacity=".55"/>')
        b.append(T(px + 42, y + 29.5, n, "mono", 12, "muted", ls=1))
        b.append(T(px + 74, y + 30, label, "bold", 17, "ink"))
        if side:
            b.append(T(px + pw - 40, y + 29.5, side, "mono", 10.5, "muted", "end", ls=1.4))
    b.append(f'<circle cx="{cx}" cy="412" r="6" fill="{{pink}}"/>')
    b.append(T(cx + 22, 428, "1,000", "serif", 46, "ink", ls=-.5))
    b.append(T(cx + 134, 426, "leads in 30 days", "sans", 17, "muted"))
    return W, H, "".join(b)

def bento():
    W, H = 1200, 660
    b = [header("[01] WHAT I DO")]
    cards = [
        ("WEBSITES", "10+", "", ["websites delivered, up to", "6,000+ products in e-commerce"], ["FRAMER", "SHOPIFY", "NEXT.JS"]),
        ("AI AUTOMATION", "1,000", "", ["leads in 30 days at Munity,", "prospecting automated with n8n"], ["N8N", "PYTHON", "CLAUDE CODE"]),
        ("VISIBILITY", "100", "/100", ["SEO score on Lighthouse for the", "agency website I built on Framer"], ["SEO", "GEO", "AEO"]),
    ]
    for i, (lab, big, small, lines, tags) in enumerate(cards):
        x, y, w, h = i * 412, 56, 376, 304
        b.append(card(x, y, w, h))
        b.append(T(x + 26, y + 44, lab, "mono", 12, "muted", ls=2))
        b.append(T(x + w - 26, y + 44, f"0{i+1}", "mono", 12, "muted", "end", ls=1))
        num = big + (f'<tspan class="serif" font-size="44" fill="{{muted}}">{small}</tspan>' if small else "")
        b.append(T(x + 22, y + 164, num, "serif", 108, "ink", ls=-2))
        for j, l in enumerate(lines):
            b.append(T(x + 26, y + 204 + j * 26, l, "sans", 18, "muted"))
        tx = x + 26
        for t in tags:
            s, tw = tag(tx, y + 254, t)
            b.append(s); tx += tw + 8
    # method card, with the folder tree it describes
    y = 396
    b.append(card(0, y, 782, 264))
    b.append(T(26, y + 44, "[00] MY METHOD", "mono", 12, "muted", ls=2))
    b.append(T(24, y + 112, "All my work fits in folders.", "italic", 46, "ink", ls=-.5))
    for j, l in enumerate(["Markdown files that AI can read: Jake Van Clief's",
                           "ICM method, applied to my classes, my clients", "and my projects."]):
        b.append(T(26, y + 158 + j * 26, l, "sans", 18, "muted"))
    tree = [("vault/", "ink"), ("├─ CLAUDE.md", "pink"), ("├─ classes/", "ink"), ("├─ clients/", "ink"), ("└─ projects/", "ink")]
    b.append(f'<line x1="530" y1="{y+28}" x2="530" y2="{y+236}" stroke="{{line}}"/>')
    for j, (l, c) in enumerate(tree):
        b.append(T(566, y + 78 + j * 36, esc(l), "mono", 17, c))
    # competition card
    b.append(card(818, y, 382, 264))
    b.append(T(844, y + 44, "COMPETITION  ·  DEC. 2026", "mono", 12, "muted", ls=2))
    b.append(T(838, y + 176, '1<tspan class="italic">st</tspan>', "serif", 120, "pink", ls=-2))
    b.append(T(844, y + 218, "place at Simbound Masters 2026", "sans", 18, "muted"))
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
    b = [header("[02] LANGUAGES AND ACTIVITY",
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

WORK = [
    ("balls-kingdom", "E-COMMERCE MOCKUP  ·  2026", "Balls Kingdom", "A 300+ product store and its CRM, built with Next.js and Supabase", "NEXT.JS  ·  SUPABASE"),
    ("villa-lazhar", "SHOWCASE WEBSITE  ·  2026", "Villa Lazhar", "Holiday villa in Djerba, in French, English and Arabic", "VERCEL"),
    ("munity", "INTERNSHIP  ·  2026", "Munity", "The agency's website on Framer, SEO 100/100 on Lighthouse", "FRAMER"),
    ("lacoste", "SOCIAL MEDIA AUDIT  ·  2026", "Lacoste", "Enhancing the Social-Media Experience, a 13-slide deck", "GITHUB PAGES"),
]

def work(slug, label, title, desc, side):
    W, H = 600, 476
    img = base64.b64encode((ASSETS / "work" / f"{slug}.jpg").read_bytes()).decode()
    b = [card(0, 0, W, H, 22),
         f'<clipPath id="c"><rect x="12" y="12" width="{W-24}" height="336" rx="14"/></clipPath>',
         f'<image href="data:image/jpeg;base64,{img}" x="12" y="12" width="{W-24}" height="336" preserveAspectRatio="xMidYMid slice" clip-path="url(#c)"/>',
         f'<rect x="12.5" y="12.5" width="{W-25}" height="335" rx="14" fill="none" stroke="{{line}}"/>',
         T(28, 384, label, "mono", 11, "muted", ls=1.8),
         T(W - 28, 384, side, "mono", 11, "muted", "end", ls=1.8),
         T(26, 424, title, "serif", 36, "ink", ls=-.4),
         T(28, 452, esc(desc), "sans", 16, "muted")]
    return W, H, "".join(b)

def section(label):
    return 1200, 44, header(label)

def contact():
    W, H = 1200, 196
    b = [card(0, 0, W, H, 22),
         T(30, 44, "[04] CONTACT", "mono", 12, "muted", ls=2),
         T(28, 118, 'Let\'s work <tspan class="italic">together</tspan><tspan fill="{pink}">.</tspan>', "serif", 62, "ink", ls=-1),
         T(30, 150, "A web marketing and AI internship, a project,", "sans", 19, "muted"),
         T(30, 176, "a question: write to me, I reply fast.", "sans", 19, "muted"),
         f'<line x1="760" y1="34" x2="760" y2="162" stroke="{{line}}"/>']
    facts = [("INTERNSHIP", "MAR 1 TO JUN 5, 2027"), ("WHERE", "LILLE OR PARIS"),
             ("LANGUAGES", "FR NATIVE · EN B2+ · ES B2"), ("BASED IN", "LILLE, FRANCE")]
    for i, (k, v) in enumerate(facts):
        y = 64 + i * 34
        b.append(T(792, y, k, "mono", 11, "muted", ls=1.6))
        b.append(T(1170, y, v, "mono", 11.5, "ink", "end", ls=1.2))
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
    drawings = {"banner": banner(), "what-i-do": bento(), "languages": stats(data),
                "selected-work": section("[03] SELECTED WORK"), "contact": contact(),
                "pill-portfolio": pill("PORTFOLIO", "sofian-chtioui.vercel.app"),
                "pill-linkedin": pill("LINKEDIN", "in/sofian-chtioui")}
    for w in WORK:
        drawings[f"work-{w[0]}"] = work(*w)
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
