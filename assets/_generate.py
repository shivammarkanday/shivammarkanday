"""Builds the macOS Terminal-style SVGs for the profile README.

    python3 assets/_generate.py assets

Writes header-{dark,light}.svg, stats-{dark,light}.svg and footer-{dark,light}.svg.
Live data (last login date, latest commit, stats, languages) is fetched from GitHub
with $GITHUB_TOKEN, or with `gh auth token` when run locally. Without a token the
SVGs are still built, with "—" in place of the live numbers.

To change what the terminal says, edit the CONTENT section below.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else "assets"
USER = os.environ.get("USERNAME_OVERRIDE") or "shivammarkanday"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

# =============================================================== CONTENT
NAME = "Shivam Markanday"
ABOUT = [
    "B.Tech CSE (AI/ML), final year · Adani University, Gandhinagar",
    "Data Science Intern @ IQM",
    "I build computer vision, ML and full-stack products, and sometimes",
    "the hardware they run on.",
]
# (label, text, color key)
HIGHLIGHTS = [
    ("hackathons", "3 attended · won 1 · top 20 · top 25", "orange"),
    ("grant", "₹2.5 lakh SSIP grant", "green"),
    ("leadership", "Vice-Chair, ACM Student Chapter · Treasurer, IEEE Student Branch", "purple"),
]
HOBBIES = [("astrophotography", "teal"), ("guitar", "orange"), ("reading", "green"), ("sketching", "pink")]
MERGE_LANGS = {"Jupyter Notebook": "Python"}  # notebooks count as Python
SKIP_REPOS = {USER}                           # the profile repo itself

# =============================================================== THEMES
THEMES = {
    "dark": dict(
        bg="#1e1e1e", bar="#2b2b2b", hair="#000000", hair_op=.6, title="#a1a1a6",
        fg="#d4d4d4", dim="#8e8e93", bold="#ffffff", grid="#ffffff", grid_op=.035,
        shadow=.35, track="#3a3a3c",
        blue="#409cff", green="#30d158", orange="#ff9f0a", purple="#bf5af2",
        pink="#ff375f", teal="#64d2ff", yellow="#ffd60a"),
    "light": dict(
        bg="#ffffff", bar="#ececec", hair="#c6c6c6", hair_op=1, title="#4d4d4d",
        fg="#1d1d1f", dim="#6e6e73", bold="#000000", grid="#000000", grid_op=.03,
        shadow=.16, track="#e5e5ea",
        blue="#0066cc", green="#248a3d", orange="#c93400", purple="#8944ab",
        pink="#d30f45", teal="#0071a4", yellow="#a05a00"),
}

MONO = "'SF Mono',SFMono-Regular,Menlo,Monaco,Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'SF Pro Text','Helvetica Neue',Helvetica,Arial,sans-serif"
PROMPT = "shivam@MacBook-Pro ~ % "
CH, SIZE, LH = 8.43, 14, 22   # glyph advance, font size, line height
PAD, W = 24, 860              # shadow margin, window width
X0 = PAD + 22


# =============================================================== DATA
def token():
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def graphql(q, tok):
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": q}).encode(),
                                 {"Authorization": f"bearer {tok}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = json.load(r)
    except urllib.error.URLError:
        # e.g. python.org Python on macOS without its certificates installed: ask the gh CLI instead
        out = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], capture_output=True, text=True, timeout=60)
        body = json.loads(out.stdout or "{}")
    if "errors" in body:
        raise RuntimeError(body["errors"])
    return body["data"]


def ago(when, now):
    s = (now - when).total_seconds()
    for unit, n in (("year", 31536000), ("month", 2592000), ("day", 86400), ("hour", 3600), ("minute", 60)):
        if s >= n:
            k = int(s // n)
            return f"{k} {unit}{'s' if k > 1 else ''} ago"
    return "just now"


def fetch():
    now = dt.datetime.now(IST)
    data = dict(now=now, commit=None, stats=None, langs=None)
    tok = token()
    if not tok:
        print("no token: building without live data")
        return data
    q = """{ user(login: "%s") {
      followers { totalCount }
      contributionsCollection {
        totalCommitContributions restrictedContributionsCount totalPullRequestContributions
        contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } } }
      repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100, orderBy: {field: PUSHED_AT, direction: DESC}) {
        totalCount
        nodes { name stargazerCount
          languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
          defaultBranchRef { target { ... on Commit { history(first: 1) { nodes { abbreviatedOid messageHeadline committedDate } } } } } } } } }""" % USER
    try:
        u = graphql(q, tok)["user"]
    except Exception as e:
        print("GitHub API failed, building without live data:", e)
        return data

    repos = [r for r in u["repositories"]["nodes"] if r["name"] not in SKIP_REPOS]
    for r in repos:
        ref = r["defaultBranchRef"]
        if ref and ref["target"]["history"]["nodes"]:
            c = ref["target"]["history"]["nodes"][0]
            when = dt.datetime.fromisoformat(c["committedDate"].replace("Z", "+00:00"))
            data["commit"] = (c["abbreviatedOid"], r["name"], c["messageHeadline"], ago(when, now))
            break

    days = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    days = [d for d in days if d["date"] <= now.date().isoformat()]
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    current = 0
    for i, d in enumerate(reversed(days)):
        if d["contributionCount"]:
            current += 1
        elif i == 0:
            continue  # today not counted yet
        else:
            break
    cc = u["contributionsCollection"]
    data["stats"] = [
        ("Contributions (1y)", cc["contributionCalendar"]["totalContributions"]),
        ("Commits (1y)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("Pull requests (1y)", cc["totalPullRequestContributions"]),
        ("Stars earned", sum(r["stargazerCount"] for r in repos)),
        ("Current streak", f"{current} day{'s' if current != 1 else ''}"),
        ("Longest streak (1y)", f"{longest} day{'s' if longest != 1 else ''}"),
        ("Public repos", u["repositories"]["totalCount"]),
        ("Followers", u["followers"]["totalCount"]),
    ]

    # Each repo counts equally (its languages split by byte share inside that repo),
    # so one notebook-heavy repo can't drown out everything else.
    sizes, colors = {}, {}
    for r in repos:
        edges = r["languages"]["edges"]
        repo_total = sum(e["size"] for e in edges) or 1
        for e in edges:
            name = MERGE_LANGS.get(e["node"]["name"], e["node"]["name"])
            sizes[name] = sizes.get(name, 0) + e["size"] / repo_total
            colors.setdefault(name, e["node"]["color"] or "#8e8e93")
    colors["Python"] = "#3572A5"
    total = sum(sizes.values()) or 1
    data["langs"] = [(n, s / total * 100, colors[n]) for n, s in sorted(sizes.items(), key=lambda x: -x[1])[:6]]
    return data


# =============================================================== DRAWING
def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def window(th, h, title, body):
    Wc, Hc = W + PAD * 2, h + PAD * 2
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{Wc}" height="{Hc}" viewBox="0 0 {Wc} {Hc}" role="img" aria-label="{esc(title)}">
<style>
  .t {{ font-family: {MONO}; font-size: {SIZE}px; fill: {th["fg"]}; white-space: pre; }}
  .show {{ animation: show 0s linear both; }}
  @keyframes show {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  .grow {{ transform-box: fill-box; transform-origin: left; animation: grow .9s cubic-bezier(.2,.7,.2,1) both; }}
  @keyframes grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
  .cursor {{ animation: blink 1.1s step-end infinite; }}
  @keyframes blink {{ 50% {{ opacity: 0; }} }}
</style>
<defs>
  <filter id="shadow" x="-10%" y="-10%" width="120%" height="130%">
    <feDropShadow dx="0" dy="8" stdDeviation="10" flood-color="#000" flood-opacity="{th["shadow"]}"/>
  </filter>
  <pattern id="grid" width="6" height="6" patternUnits="userSpaceOnUse">
    <path d="M6 0H0V6" fill="none" stroke="{th["grid"]}" stroke-opacity="{th["grid_op"]}" stroke-width="1"/>
  </pattern>
  <clipPath id="win"><rect x="{PAD}" y="{PAD}" width="{W}" height="{h}" rx="10"/></clipPath>
</defs>
<rect x="{PAD}" y="{PAD}" width="{W}" height="{h}" rx="10" fill="{th["bg"]}" filter="url(#shadow)"/>
<g clip-path="url(#win)">
  <rect x="{PAD}" y="{PAD + 28}" width="{W}" height="{h - 28}" fill="url(#grid)"/>
  <rect x="{PAD}" y="{PAD}" width="{W}" height="28" fill="{th["bar"]}"/>
  <rect x="{PAD}" y="{PAD + 28}" width="{W}" height="1" fill="{th["hair"]}" fill-opacity="{th["hair_op"]}"/>
  <circle cx="{PAD + 16}" cy="{PAD + 14}" r="6" fill="#ff5f57"/>
  <circle cx="{PAD + 36}" cy="{PAD + 14}" r="6" fill="#febc2e"/>
  <circle cx="{PAD + 56}" cy="{PAD + 14}" r="6" fill="#28c840"/>
  <text x="{PAD + W / 2}" y="{PAD + 18.5}" text-anchor="middle" font-family="{SANS}" font-size="13" font-weight="600" fill="{th["title"]}">{esc(title)}</text>
  {body}
</g>
</svg>
'''


class Term:
    """Lays out terminal lines top to bottom on a simple timeline."""

    def __init__(self, th, start=0.3):
        self.th, self.y, self.t, self.out, self.n = th, PAD + 28 + 30, start, [], 0

    def _at(self, inner, delay=None):
        return f'<g class="show" style="animation-delay:{self.t if delay is None else delay:.2f}s">{inner}</g>'

    def blank(self):
        self.y += LH

    def spans(self, parts, gap=0.08, x=X0):
        """parts: list of (text, color-key-or-hex[, bold])."""
        inner = ""
        for p in parts:
            s, c = p[0], self.th.get(p[1], p[1])
            w = ' font-weight="bold"' if len(p) > 2 and p[2] else ""
            inner += f'<tspan fill="{c}"{w}>{esc(s)}</tspan>'
        self.out.append(self._at(f'<text class="t" x="{x}" y="{self.y}">{inner}</text>'))
        self.y += LH
        self.t += gap

    def text(self, s, color="fg", bold=False, gap=0.08):
        self.spans([(s, color, bold)], gap)

    def command(self, cmd, per_char=0.045):
        self.n += 1
        cid = f"c{self.n}"
        x = X0 + len(PROMPT) * CH
        steps = len(cmd)
        dur = steps * per_char
        widths = ";".join(f"{i * CH:.1f}" for i in range(steps + 1))
        keys = ";".join(f"{i / steps:.4f}" for i in range(steps + 1))
        self.out.append(self._at(f'<text class="t" x="{X0}" y="{self.y}">{esc(PROMPT)}</text>'))
        self.out.append(
            f'<clipPath id="{cid}"><rect x="{x}" y="{self.y - SIZE}" width="0" height="{SIZE + 8}">'
            f'<animate attributeName="width" begin="{self.t + 0.3:.2f}s" dur="{dur:.2f}s" fill="freeze" '
            f'calcMode="discrete" values="{widths}" keyTimes="{keys}"/></rect></clipPath>'
            f'<text class="t" x="{x}" y="{self.y}" clip-path="url(#{cid})">{esc(cmd)}</text>')
        self.y += LH
        self.t += 0.3 + dur + 0.2

    def bar(self, x, pct, color, width=330):
        w = max(2.0, width * pct / 100)
        self.out.append(self._at(
            f'<rect x="{x}" y="{self.y - 11}" width="{width}" height="8" rx="4" fill="{self.th["track"]}"/>'
            f'<rect class="grow" style="animation-delay:{self.t:.2f}s" x="{x}" y="{self.y - 11}" width="{w:.1f}" height="8" rx="4" fill="{color}"/>'))

    def prompt_cursor(self):
        x = X0 + len(PROMPT) * CH
        self.out.append(self._at(f'<text class="t" x="{X0}" y="{self.y}">{esc(PROMPT)}</text>'
                                 f'<rect class="cursor" x="{x + 1}" y="{self.y - SIZE + 2}" width="{CH:.1f}" height="{SIZE + 3}" fill="{self.th["dim"]}"/>'))
        self.y += LH

    def svg(self, title, bottom=6):
        return window(self.th, self.y - PAD + bottom, title, "\n  ".join(self.out))


def header(th, d):
    t = Term(th)
    t.text(f"Last login: {d['now']:%a %b %d %H:%M:%S} on ttys000", "dim")
    t.blank()
    t.command("whoami")
    t.text(NAME, "bold", True)
    t.blank()
    t.command("cat about.txt")
    for line in ABOUT:
        t.text(line)
    t.blank()
    t.command("cat highlights.txt")
    for label, text, color in HIGHLIGHTS:
        t.spans([(f"{label:<12}", color), (text, "fg")])
    t.blank()
    t.command("ls hobbies")
    parts = []
    for i, (h, c) in enumerate(HOBBIES):
        parts += [(h, c)] + ([("    ", "fg")] if i < len(HOBBIES) - 1 else [])
    t.spans(parts)
    if d["commit"]:
        sha, repo, msg, when = d["commit"]
        msg = msg if len(msg) <= 52 else msg[:51] + "…"
        t.blank()
        t.command("git log -1 --oneline")
        t.spans([(sha, "yellow"), (" ", "fg"), (f"({repo})", "blue"), (f" {msg}", "fg"), (f" · {when}", "dim")])
    t.blank()
    t.prompt_cursor()
    return t.svg("shivam — -zsh — 100×30")


def stats(th, d):
    t = Term(th)
    t.command(f"gh stats {USER}")
    rows = d["stats"] or [(k, "—") for k in ("Contributions (1y)", "Commits (1y)", "Pull requests (1y)", "Stars earned",
                                               "Current streak", "Longest streak (1y)", "Public repos", "Followers")]
    for i in range(4):
        (k1, v1), (k2, v2) = rows[i], rows[i + 4]
        t.spans([(f"{k1:<22}", "dim"), (f"{v1!s:<12}", "bold", True), (f"{k2:<22}", "dim"), (str(v2), "bold", True)], gap=0.06)
    t.blank()
    t.command("gh langs --top 6")
    langs = d["langs"] or []
    if not langs:
        t.text("—", "dim")
    for name, pct, color in langs:
        t.bar(X0 + 15 * CH, pct, color)
        t.out.append(t._at(f'<text class="t" x="{X0 + 15 * CH + 345}" y="{t.y}" fill="{th["dim"]}">{pct:5.1f}%</text>'))
        t.spans([(f"{name:<14}", "fg")])
    return t.svg("shivam — gh — 100×18", bottom=14)


def footer(th, d):
    t = Term(th)
    t.command("exit")
    t.blank()
    for line, gap in (("Saving session...", .25), ("...copying shared history...", .25),
                      ("...saving history...truncating history files...", .25), ("...completed.", .4)):
        t.text(line, gap=gap)
    t.blank()
    t.text("[Process completed]", "dim")
    return t.svg("shivam — -zsh — 100×24", bottom=0)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    d = fetch()
    for name, th in THEMES.items():
        for kind, fn in (("header", header), ("stats", stats), ("footer", footer)):
            with open(f"{OUT}/{kind}-{name}.svg", "w") as f:
                f.write(fn(th, d))
    print("built", "with live data" if d["stats"] else "without live data")
