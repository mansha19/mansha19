"""Builds the AI-style analytics cards for the profile README:
assets/stats.svg, langs.svg, streak.svg, heatmap.svg
Uses only the GitHub API + the built-in GITHUB_TOKEN (no outside servers)."""
import json, os, datetime as dt
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "mansha19")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("OUT_DIR", "assets")
os.makedirs(OUT, exist_ok=True)


def api(url, data=None):
    req = urllib.request.Request(url, data=data)
    req.add_header("User-Agent", "profile-cards")
    req.add_header("Accept", "application/vnd.github+json")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


# ------------------------------------------------------------------ data
user = api(f"https://api.github.com/users/{USER}")
repos, page = [], 1
while True:
    chunk = api(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}")
    repos += chunk
    if len(chunk) < 100:
        break
    page += 1

own = [r for r in repos if not r["fork"]]
stars = sum(r["stargazers_count"] for r in own)

calendar = None  # list of (date, count)
total_contrib = None
if TOKEN:
    try:
        q = {"query": """query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{
              totalContributions weeks{contributionDays{date contributionCount}}}}}}""",
             "variables": {"l": USER}}
        res = api("https://api.github.com/graphql", json.dumps(q).encode())
        cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        total_contrib = cal["totalContributions"]
        calendar = [(dt.date.fromisoformat(d["date"]), d["contributionCount"])
                    for w in cal["weeks"] for d in w["contributionDays"]]
    except Exception as e:
        print("calendar skipped:", e)

langs = {}
for r in own:
    try:
        for k, v in api(r["languages_url"]).items():
            langs[k] = langs.get(k, 0) + v
    except Exception as e:
        print("lang skipped", r["name"], e)

# ------------------------------------------------------------------ shared style
STYLE = """<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#070b1a"/><stop offset=".6" stop-color="#120c33"/><stop offset="1" stop-color="#06263f"/></linearGradient>
<linearGradient id="ac" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#00C9FF"/><stop offset=".55" stop-color="#8E54E9"/><stop offset="1" stop-color="#FF6B9D"/></linearGradient>
<linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#00C9FF" stop-opacity=".7"/><stop offset=".5" stop-color="#8E54E9" stop-opacity=".5"/><stop offset="1" stop-color="#FF6B9D" stop-opacity=".7"/></linearGradient>
<filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<style>
text{font-family:'Segoe UI',Ubuntu,Arial,sans-serif}
.mono{font-family:Consolas,Menlo,'Courier New',monospace}
.prompt{font-size:14px;fill:#00C9FF}
.dim{fill:#8f9bd6}
.lab{font-size:12px;fill:#9fb0ff;letter-spacing:1px}
.num{font-size:28px;font-weight:800;fill:url(#ac)}
.l{font-size:13px;fill:#d6dcff}
.in{opacity:0;animation:in .7s ease forwards}
.cur{animation:blink 1s steps(1) infinite}
@keyframes in{to{opacity:1}}
@keyframes blink{50%{opacity:0}}
</style>"""


def open_svg(w, h):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">', STYLE,
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16" fill="url(#bg)" stroke="url(#bd)" stroke-width="1.5"/>']


def prompt(text):
    return (f'<text x="24" y="34" class="mono prompt">$ {escape(text)}<tspan class="cur">_</tspan></text>'
            '<g fill="#FF6B9D"><circle cx="{0}" cy="26" r="4"/></g>')


def save(name, parts):
    parts.append("</svg>")
    open(f"{OUT}/{name}.svg", "w", encoding="utf-8").write("\n".join(parts))


# ------------------------------------------------------------------ stats card
def stats_card():
    W, H = 495, 230
    s = open_svg(W, H)
    s.append(prompt(f"git stats --user {USER}").replace("{0}", str(W - 26)))
    years = max(0, dt.date.today().year - int(user["created_at"][:4]))
    tiles = [("REPOSITORIES", len(repos)), ("STARS EARNED", stars), ("FOLLOWERS", user["followers"]),
             ("FOLLOWING", user["following"]),
             ("CONTRIBUTIONS", total_contrib if total_contrib is not None else "-"),
             ("ON GITHUB SINCE", user["created_at"][:4])]
    for i, (lab, val) in enumerate(tiles):
        x = 22 + (i % 3) * 152
        y = 56 + (i // 3) * 82
        s.append(f'<g class="in" style="animation-delay:{i*0.12}s">'
                 f'<rect x="{x}" y="{y}" width="142" height="72" rx="12" fill="#ffffff" fill-opacity=".05" stroke="#ffffff" stroke-opacity=".12"/>'
                 f'<text x="{x+14}" y="{y+26}" class="lab" style="font-size:10px">{lab}</text>'
                 f'<text x="{x+14}" y="{y+57}" class="num" filter="url(#glow)">{escape(str(val))}</text></g>')
    save("stats", s)


# ------------------------------------------------------------------ languages card
COLORS = {"Python": "#4B8BBE", "HTML": "#E34F26", "CSS": "#2965F1", "JavaScript": "#F7DF1E", "PHP": "#8892BF",
          "Jupyter Notebook": "#F37626", "TypeScript": "#3178C6", "Java": "#ED8B00", "C": "#A8B9CC",
          "C++": "#00599C", "SCSS": "#C6538C", "Shell": "#89E051"}
FALLBACK = ["#00C9FF", "#8E54E9", "#FF6B9D", "#06D6A0", "#FFD166", "#5C7CFA"]


def langs_card():
    W, H = 495, 230
    s = open_svg(W, H)
    s.append(prompt("top --languages --source own-repos").replace("{0}", str(W - 26)))
    tot = sum(langs.values())
    items = sorted(langs.items(), key=lambda x: -x[1])[:6]
    if not items:
        s.append('<text x="24" y="100" class="l">No language data yet</text>')
        return save("langs", s)
    # stacked bar
    s.append('<clipPath id="cp"><rect x="24" y="58" width="447" height="16" rx="8"/></clipPath><g clip-path="url(#cp)" class="in">')
    x = 24.0
    for i, (k, v) in enumerate(items):
        w = 447 * v / tot
        s.append(f'<rect x="{x:.1f}" y="58" width="{w:.1f}" height="16" fill="{COLORS.get(k, FALLBACK[i % 6])}"/>')
        x += w
    s.append("</g>")
    for i, (k, v) in enumerate(items):
        col, row = divmod(i, 3)
        cx = 24 + col * 230
        cy = 112 + row * 36
        c = COLORS.get(k, FALLBACK[i % 6])
        s.append(f'<g class="in" style="animation-delay:{i*0.12}s">'
                 f'<circle cx="{cx+6}" cy="{cy-4}" r="6" fill="{c}" filter="url(#glow)"/>'
                 f'<text x="{cx+20}" y="{cy}" class="l">{escape(k)}</text>'
                 f'<text x="{cx+200}" y="{cy}" class="l" text-anchor="end" style="font-weight:700">{v/tot*100:.0f}%</text></g>')
    save("langs", s)


# ------------------------------------------------------------------ streak card
def streaks():
    days = sorted(calendar)
    cur = 0
    seq = days[:]
    if seq and seq[-1][1] == 0:
        seq = seq[:-1]
    for d, c in reversed(seq):
        if c > 0:
            cur += 1
        else:
            break
    cur_end = seq[-1][0] if seq else None
    best, run, start, best_rng = 0, 0, None, None
    for d, c in days:
        if c > 0:
            if run == 0:
                start = d
            run += 1
            if run > best:
                best, best_rng = run, (start, d)
        else:
            run = 0
    return cur, best, best_rng, cur_end


def fmt(d):
    return d.strftime("%b %d").replace(" 0", " ")


def streak_card():
    W, H = 1000, 182
    s = open_svg(W, H)
    s.append(prompt("git streak --analyze").replace("{0}", str(W - 26)))
    if calendar is None:
        s.append('<text x="500" y="105" class="l" text-anchor="middle">Contribution data unavailable (run the workflow with a token)</text>')
        return save("streak", s)
    cur, best, rng, cur_end = streaks()
    first, last = calendar[0][0], calendar[-1][0]
    cols = [(167, total_contrib, "TOTAL CONTRIBUTIONS", f"{fmt(first)} – {fmt(last)}"),
            (500, cur, "CURRENT STREAK", f"ending {fmt(cur_end)}" if cur_end and cur else "start one today"),
            (833, best, "LONGEST STREAK", f"{fmt(rng[0])} – {fmt(rng[1])}" if rng else "-")]
    for x in (333, 666):
        s.append(f'<line x1="{x}" y1="60" x2="{x}" y2="145" stroke="#ffffff" stroke-opacity=".15"/>')
    for i, (cx, val, lab, sub) in enumerate(cols):
        s.append(f'<g class="in" style="animation-delay:{i*0.2}s">')
        if i == 1:
            frac = min(1.0, val / 30)
            circ = 2 * 3.14159 * 34
            s.append(f'<circle cx="{cx}" cy="92" r="34" fill="none" stroke="#ffffff" stroke-opacity=".1" stroke-width="7"/>'
                     f'<circle cx="{cx}" cy="92" r="34" fill="none" stroke="url(#ac)" stroke-width="7" stroke-linecap="round" '
                     f'stroke-dasharray="{circ*frac:.1f} {circ:.1f}" transform="rotate(-90 {cx} 92)" filter="url(#glow)"/>'
                     f'<text x="{cx}" y="101" class="num" text-anchor="middle" style="font-size:26px">{val}</text>'
                     f'<text x="{cx}" y="150" class="lab" text-anchor="middle">{lab}</text>'
                     f'<text x="{cx}" y="166" class="lab dim" text-anchor="middle" style="font-size:11px;letter-spacing:0">{escape(sub)}</text>')
        else:
            s.append(f'<text x="{cx}" y="98" class="num" text-anchor="middle" style="font-size:38px" filter="url(#glow)">{val}</text>'
                     f'<text x="{cx}" y="128" class="lab" text-anchor="middle">{lab}</text>'
                     f'<text x="{cx}" y="146" class="lab dim" text-anchor="middle" style="font-size:11px;letter-spacing:0">{escape(sub)}</text>')
        s.append("</g>")
    save("streak", s)


# ------------------------------------------------------------------ heatmap card
LEVELS = ["#151a35", "#14456e", "#1294b8", "#00C9FF", "#B07CFF"]


def heatmap_card():
    W, H = 1000, 215
    s = open_svg(W, H)
    s.append(prompt("contributions --last-year --view heatmap").replace("{0}", str(W - 26)))
    if calendar is None:
        s.append('<text x="500" y="115" class="l" text-anchor="middle">Contribution data unavailable (run the workflow with a token)</text>')
        return save("heatmap", s)
    days = sorted(calendar)
    mx = max(c for _, c in days) or 1
    pad = (days[0][0].weekday() + 1) % 7  # Sunday-first rows
    cells = [None] * pad + days
    cs, gap, x0, y0 = 14, 4, 26, 62
    last_month = None
    for i, cell in enumerate(cells):
        wk, row = divmod(i, 7)
        if cell is None:
            continue
        d, c = cell
        lvl = 0 if c == 0 else min(4, 1 + int(3 * (c - 1) / max(mx - 1, 1) + 0.0001)) if mx > 1 else 4
        x, y = x0 + wk * (cs + gap), y0 + row * (cs + gap)
        s.append(f'<rect x="{x}" y="{y}" width="{cs}" height="{cs}" rx="3" fill="{LEVELS[lvl]}" class="in" '
                 f'style="animation-delay:{wk*0.03:.2f}s"><title>{d.isoformat()}: {c}</title></rect>')
        if row == 0 and d.month != last_month and wk < 50:
            s.append(f'<text x="{x}" y="54" class="lab" style="font-size:11px;letter-spacing:0">{d.strftime("%b")}</text>')
            last_month = d.month
    lx = W - 205
    s.append(f'<text x="{lx-8}" y="{H-14}" class="lab" text-anchor="end" style="font-size:11px">Less</text>')
    for i, c in enumerate(LEVELS):
        s.append(f'<rect x="{lx+i*20}" y="{H-25}" width="14" height="14" rx="3" fill="{c}"/>')
    s.append(f'<text x="{lx+108}" y="{H-14}" class="lab" style="font-size:11px">More</text>')
    save("heatmap", s)


# ------------------------------------------------------------------ status bar (typing + live pills)
LINES = ["Learning AI & Machine Learning", "Turning messy data into decisions",
         "Python | ML | Deep Learning | Web", "Open to internships & collabs"]


def status_card():
    W, H = 1000, 150
    s = open_svg(W, H)
    CW, SLOT, CYC = 13.0, 4.0, 16.0
    for i, line in enumerate(LINES):
        n = len(line)
        tw = n * CW
        x0 = (W - (tw + 26)) / 2 + 26          # text start (after the "> " prompt)
        s0 = i * SLOT / CYC
        dt = 1.5 / n / CYC
        end = (i * SLOT + 3.6) / CYC
        kt = [0, s0] + [s0 + k * dt for k in range(1, n + 1)] + [end, 1]
        wv = [0, 0] + [k * CW for k in range(1, n + 1)] + [0, 0]
        kts = ";".join(f"{t:.5f}" for t in kt)
        wvs = ";".join(f"{v:.1f}" for v in wv)
        xvs = ";".join(f"{x0 + v:.1f}" for v in wv)
        s.append(f'<g opacity="0"><animate attributeName="opacity" calcMode="discrete" keyTimes="0;{s0:.5f};{end:.5f};1" values="0;1;0;0" dur="{CYC}s" repeatCount="indefinite"/>'
                 f'<clipPath id="c{i}"><rect x="{x0:.1f}" y="40" width="0" height="34"><animate attributeName="width" calcMode="discrete" keyTimes="{kts}" values="{wvs}" dur="{CYC}s" repeatCount="indefinite"/></rect></clipPath>'
                 f'<text x="{x0-26:.1f}" y="66" class="mono" font-size="22" fill="#00C9FF">&gt;</text>'
                 f'<text x="{x0:.1f}" y="66" class="mono" font-size="22" fill="#e6eaff" textLength="{tw:.1f}" lengthAdjust="spacing" clip-path="url(#c{i})" xml:space="preserve">{escape(line)}</text>'
                 f'<rect y="44" width="11" height="24" rx="2" fill="#FF6B9D"><animate attributeName="x" calcMode="discrete" keyTimes="{kts}" values="{xvs}" dur="{CYC}s" repeatCount="indefinite"/>'
                 f'<animate attributeName="opacity" values="1;0;1" dur="0.9s" repeatCount="indefinite"/></rect></g>')
    pills = [("C-DAC  AI COURSE", "#00C9FF", None), (f"FOLLOWERS  {user['followers']}", "#B07CFF", None),
             (f"REPOSITORIES  {len(repos)}", "#FF6B9D", None), ("OPEN TO INTERNSHIPS", "#06D6A0", "dot")]
    widths = [len(t) * 8.4 + 34 + (14 if d else 0) for t, _, d in pills]
    x = (W - (sum(widths) + 14 * (len(pills) - 1))) / 2
    for (t, c, d), w in zip(pills, widths):
        s.append(f'<rect x="{x:.0f}" y="96" width="{w:.0f}" height="32" rx="16" fill="{c}" fill-opacity=".12" stroke="{c}" stroke-opacity=".6"/>')
        tx = x + w / 2
        if d:
            s.append(f'<circle cx="{x+20:.0f}" cy="112" r="4.5" fill="{c}" filter="url(#glow)"><animate attributeName="r" values="3.5;6;3.5" dur="1.6s" repeatCount="indefinite"/><animate attributeName="opacity" values="1;.4;1" dur="1.6s" repeatCount="indefinite"/></circle>')
            tx += 8
        s.append(f'<text x="{tx:.0f}" y="117" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle" letter-spacing="1">{escape(t)}</text>')
        x += w + 14
    save("status", s)


# ------------------------------------------------------------------ footer
def footer_card():
    import random
    random.seed(11)
    W, H = 1000, 230
    s = open_svg(W, H)
    s.append(f'<clipPath id="fc"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="16"/></clipPath><g clip-path="url(#fc)">')
    for k in range(34):
        s.append(f'<circle cx="{random.randint(20,980)}" cy="{random.randint(14,150)}" r="{random.choice([1,1.4,2])}" fill="#00C9FF"><animate attributeName="opacity" values=".1;.9;.1" dur="{random.uniform(2.5,5):.1f}s" begin="{random.uniform(0,3):.1f}s" repeatCount="indefinite"/></circle>')
    for amp, y0, op, dur, col in [(22, 168, .22, 11, "#00C9FF"), (16, 180, .20, 8, "#8E54E9"), (12, 192, .22, 6, "#FF6B9D")]:
        d = f"M-250 {y0} " + " ".join(["q 62.5 -%d 125 0 t 125 0" % amp] + ["t 125 0"] * 15) + f" V{H} H-250 Z"
        s.append(f'<path d="{d}" fill="{col}" fill-opacity="{op}"><animateTransform attributeName="transform" type="translate" from="0 0" to="250 0" dur="{dur}s" repeatCount="indefinite"/></path>')
    s.append('<text x="500" y="70" text-anchor="middle" font-size="34" font-weight="800" fill="url(#ac)" filter="url(#glow)">Thanks for stopping by</text>')
    s.append('<text x="500" y="102" text-anchor="middle" font-size="16" fill="#cdd5ff" letter-spacing="1">Let’s build something intelligent together.</text>')
    s.append('<text x="500" y="140" text-anchor="middle" class="mono" font-size="15" fill="#7fe7ff">$ echo "see you in the next commit"<tspan class="cur" fill="#FF6B9D">_</tspan></text>')
    today = dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y")
    s.append(f'<text x="500" y="214" text-anchor="middle" font-size="12" fill="#9fb0ff" letter-spacing="1.5" opacity=".9">LAST UPDATED {today.upper()}  •  BUILT WITH PYTHON + GITHUB ACTIONS</text>')
    s.append("</g>")
    save("footer", s)


stats_card()
langs_card()
streak_card()
heatmap_card()
status_card()
footer_card()
print("done:", len(repos), "repos; langs", list(langs)[:5], "; contrib", total_contrib)
