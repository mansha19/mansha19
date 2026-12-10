"""Generates assets/stats.svg and assets/langs.svg for the profile README.
Uses only the GitHub API + the built-in GITHUB_TOKEN. No third-party servers."""
import json, os, sys, urllib.request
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
forks = sum(r["forks_count"] for r in own)

contrib = None
if TOKEN:
    try:
        q = {"query": 'query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{totalContributions}}}}',
             "variables": {"l": USER}}
        res = api("https://api.github.com/graphql", json.dumps(q).encode())
        contrib = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    except Exception as e:
        print("contrib skipped:", e)

langs = {}
for r in own:
    try:
        for k, v in api(r["languages_url"]).items():
            langs[k] = langs.get(k, 0) + v
    except Exception as e:
        print("lang skipped", r["name"], e)

BG = """<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0d1117"/><stop offset="1" stop-color="#1a1040"/></linearGradient>
<linearGradient id="ac" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#00C9FF"/><stop offset="1" stop-color="#8E54E9"/></linearGradient>
</defs>
<style>
text{font-family:'Segoe UI',Ubuntu,Arial,sans-serif}
.t{font-size:19px;font-weight:700;fill:url(#ac)}
.l{font-size:14px;fill:#c9d1f0}
.v{font-size:15px;font-weight:700;fill:#ffffff}
.row{opacity:0;animation:in .6s ease forwards}
@keyframes in{to{opacity:1}}
</style>"""


def stats_svg():
    rows = [("Public repositories", len(own) + sum(1 for r in repos if r["fork"]), "#00C9FF"),
            ("Own repositories", len(own), "#8E54E9"),
            ("Stars earned", stars, "#FFD166"),
            ("Followers", user["followers"], "#06D6A0"),
            ("Contributions (last year)", contrib if contrib is not None else "-", "#FF6B9D")]
    h = 70 + 30 * len(rows)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="495" height="{h}" viewBox="0 0 495 {h}">', BG,
         f'<rect x="1" y="1" width="493" height="{h-2}" rx="14" fill="url(#bg)" stroke="#33336b"/>',
         f'<text x="25" y="38" class="t">{escape(USER)} · GitHub Stats</text>',
         '<g fill="#8E54E9" opacity=".5"><circle cx="455" cy="28" r="3"/><circle cx="470" cy="20" r="2.5"/><circle cx="470" cy="38" r="2.5"/></g>',
         '<g stroke="#8E54E9" opacity=".4"><line x1="455" y1="28" x2="470" y2="20"/><line x1="455" y1="28" x2="470" y2="38"/></g>']
    for i, (lab, val, col) in enumerate(rows):
        y = 78 + 30 * i
        s.append(f'<g class="row" style="animation-delay:{i*0.15}s"><circle cx="32" cy="{y-5}" r="6" fill="{col}"/>'
                 f'<text x="50" y="{y}" class="l">{escape(lab)}</text>'
                 f'<text x="465" y="{y}" class="v" text-anchor="end">{escape(str(val))}</text></g>')
    s.append("</svg>")
    return "\n".join(s)


COLORS = {"Python": "#3776AB", "HTML": "#E34F26", "CSS": "#1572B6", "JavaScript": "#F7DF1E", "PHP": "#777BB4",
          "Jupyter Notebook": "#F37626", "TypeScript": "#3178C6", "Java": "#ED8B00", "C": "#A8B9CC", "C++": "#00599C",
          "SCSS": "#C6538C", "Shell": "#89E051"}


def langs_svg():
    tot = sum(langs.values())
    items = sorted(langs.items(), key=lambda x: -x[1])[:6]
    h = 70 + 34 * max(len(items), 1)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="495" height="{h}" viewBox="0 0 495 {h}">', BG,
         f'<rect x="1" y="1" width="493" height="{h-2}" rx="14" fill="url(#bg)" stroke="#33336b"/>',
         '<text x="25" y="38" class="t">Top Languages</text>']
    if not items:
        s.append('<text x="25" y="80" class="l">No language data yet</text>')
    for i, (k, v) in enumerate(items):
        y = 72 + 34 * i
        pct = v / tot * 100
        w = max(4, 270 * pct / 100)
        col = COLORS.get(k, "#8E54E9")
        s.append(f'<g class="row" style="animation-delay:{i*0.15}s">'
                 f'<text x="25" y="{y+12}" class="l">{escape(k)}</text>'
                 f'<rect x="150" y="{y}" width="270" height="12" rx="6" fill="#23234d"/>'
                 f'<rect x="150" y="{y}" width="{w:.0f}" height="12" rx="6" fill="{col}"/>'
                 f'<text x="465" y="{y+12}" class="v" text-anchor="end" style="font-size:12px">{pct:.0f}%</text></g>')
    s.append("</svg>")
    return "\n".join(s)


open(f"{OUT}/stats.svg", "w", encoding="utf-8").write(stats_svg())
open(f"{OUT}/langs.svg", "w", encoding="utf-8").write(langs_svg())
print("done", len(repos), "repos", dict(list(langs.items())[:5]), "contrib", contrib)
