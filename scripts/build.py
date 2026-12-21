import json
import os
import sys
import textwrap
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
CONFIG = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))

BG, PANEL, INK, MUTED, RULE, RED = "#0e0d0c", "#171513", "#f1e9da", "#948b7d", "#3a352f", "#e5533d"
HEAT = ["#201d1a", "#4a3029", "#7d3b2e", "#b3462f", "#ff6a4d"]
SERIF = "Georgia, 'Times New Roman', serif"
MONO = "Consolas, 'Liberation Mono', Menlo, monospace"

STYLE = """
.in{animation:rise .8s ease-out both}
.draw{animation:draw 1.2s ease-out both;transform-box:fill-box;transform-origin:left}
.grow{animation:draw 1.6s .4s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box;transform-origin:left}
.blink{animation:blink 1.4s steps(1) infinite}
.ticker{animation:ticker 30s linear infinite}
.press{animation:press 9s linear infinite}
.cell{animation:ink 9s linear infinite}
@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
@keyframes draw{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes blink{50%{opacity:.15}}
@keyframes press{from{transform:translateX(0)}to{transform:translateX(832px)}}
@keyframes ink{0%{opacity:1}4%{opacity:.25}12%{opacity:1}100%{opacity:1}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name url description isFork stargazerCount forkCount
        primaryLanguage { name }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } }
      }
    }
    pinnedItems(first: 4, types: REPOSITORY) {
      nodes { ... on Repository { name url description stargazerCount forkCount primaryLanguage { name } } }
    }
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { contributionCount date } } }
    }
  }
}
"""


def fetch():
    token = os.environ["GITHUB_TOKEN"]
    body = json.dumps({"query": QUERY, "variables": {"login": CONFIG["login"]}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise SystemExit(json.dumps(payload["errors"], indent=2))
    return payload["data"]["user"]


def text(x, y, value, size, font=SERIF, fill=INK, anchor="start", extra=""):
    return f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" {extra}>{escape(str(value))}</text>'


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" {extra}/>'


def group(body, delay=0.0):
    return f'<g class="in" style="animation-delay:{delay}s">{"".join(body)}</g>'


def save(name, width, height, body, label):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
        f"<style>{STYLE}</style>{rect(0, 0, width, height, BG)}{''.join(body)}</svg>"
    )
    (ASSETS / name).write_text(svg, encoding="utf-8")


def compact(number):
    return f"{number / 1000:.1f}K" if number >= 1000 else str(number)


def masthead(data, stars, updated):
    repos = data["repositories"]["totalCount"]
    total = data["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    body = [
        rect(30, 20, 840, 4, INK, 'class="draw"'),
        rect(30, 29, 840, 1, INK, 'class="draw"'),
        f'<circle class="blink" cx="35" cy="46" r="4" fill="{RED}"/>',
        text(46, 50, f"UPDATED {updated}", 12, MONO, MUTED),
        text(870, 50, "THE DEVOPS EDITION", 12, MONO, RED, "end"),
        group([text(450, 122, CONFIG["title"], 64, anchor="middle", extra='font-weight="bold"')], 0.2),
        rect(30, 144, 840, 1, INK, 'class="draw"'),
        rect(30, 149, 840, 4, INK, 'class="draw"'),
        group([text(30, 200 + i * 42, line, 36) for i, line in enumerate(CONFIG["headline"])], 0.5),
        group([text(30, 288 + i * 23, line, 16, fill=MUTED) for i, line in enumerate(CONFIG["intro"])], 0.8),
        rect(590, 174, 1, 160, RULE),
    ]
    for i, (key, value) in enumerate(CONFIG["brief"]):
        y = 190 + i * 52
        body.append(group([text(615, y, key.upper(), 11, MONO, RED), text(615, y + 22, value, 17)], 0.9 + i * 0.2))
    body.append(rect(30, 356, 840, 1, RULE))
    stats = [(compact(total), "CONTRIBUTIONS, LAST YEAR"), (repos, "PUBLIC REPOSITORIES"), (stars, "STARS EARNED"), (data["followers"]["totalCount"], "FOLLOWERS")]
    for i, (value, label) in enumerate(stats):
        x = 135 + i * 210
        body.append(group([text(x, 402, value, 34, anchor="middle", fill=RED if i == 0 else INK), text(x, 424, label, 10, MONO, MUTED, "middle")], 1.2 + i * 0.15))
    save("masthead.svg", 900, 444, body, f"{CONFIG['name']}: {total} contributions, {repos} repositories")


def ticker():
    step = 8.4
    items, x = [], 0.0
    for word in CONFIG["ticker"]:
        items.append((x, word))
        x += len(word) * step + 48
    span = x
    repeats = int(900 // span) + 1
    half = span * repeats
    body = []
    for n in range(repeats * 2):
        for offset, word in items:
            left = n * span + offset
            body.append(text(f"{left:.0f}", 27, word, 14, MONO, BG, extra=f'font-weight="bold" textLength="{len(word) * step:.0f}"'))
            body.append(rect(f"{left + len(word) * step + 20:.0f}", 18, 7, 7, BG))
    motion = f"<style>@keyframes ticker{{from{{transform:translateX(0)}}to{{transform:translateX(-{half:.0f}px)}}}}</style>"
    strip = f'{motion}<g class="ticker" style="animation-duration:{half / 40:.0f}s">{"".join(body)}</g>'
    save("ticker.svg", 900, 42, [rect(0, 0, 900, 42, RED), strip], ", ".join(CONFIG["ticker"]))


def lead():
    story = CONFIG["lead"]
    body = [
        rect(30, 16, 840, 3, INK, 'class="draw"'),
        text(30, 44, "LEAD STORY", 12, MONO, RED),
        group([text(30, 84, story["title"], 29, extra='font-weight="bold"')], 0.2),
        group([text(30, 118 + i * 24, line, 16, fill=MUTED) for i, line in enumerate(story["lines"])], 0.5),
    ]
    y = 118 + len(story["lines"]) * 24
    stages = story["stages"]
    body.append(rect(100, y + 24, 700, 2, RULE))
    body.append(f'<circle r="5" cy="{y + 25}" cx="100" fill="{RED}"><animate attributeName="cx" values="100;800" dur="5s" repeatCount="indefinite"/></circle>')
    for i, stage in enumerate(stages):
        x = 100 + i * 175
        body.append(rect(x - 6, y + 19, 12, 12, BG, f'stroke="{INK}"'))
        body.append(text(x, y + 52, stage, 11, MONO, INK, "middle"))
    body += [rect(30, y + 72, 840, 1, RULE), text(30, y + 94, story["tech"], 12, MONO, MUTED)]
    save("lead.svg", 900, y + 112, body, story["title"])


def section(name, title, note):
    body = [rect(30, 14, 840, 3, INK, 'class="draw"'), text(30, 42, title, 18, fill=INK, extra='font-weight="bold"'), text(870, 42, note, 11, MONO, MUTED, "end"), rect(30, 54, 840, 1, RULE)]
    save(name, 900, 62, body, title)


def card(index, repo):
    language = (repo.get("primaryLanguage") or {}).get("name") or "Repository"
    lines = textwrap.wrap(repo.get("description") or "No description yet.", 46)
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = lines[-1][:43].rstrip() + "..."
    name = repo["name"] if len(repo["name"]) <= 26 else repo["name"][:23] + "..."
    body = [
        rect(6, 6, 438, 168, PANEL, f'stroke="{RULE}"'),
        rect(6, 6, 438, 3, RED, f'class="draw" style="animation-delay:{index * 0.2}s"'),
        group([
            text(24, 34, f"PLATE {index + 1} / {language.upper()}", 10, MONO, RED),
            text(24, 66, name, 21, extra='font-weight="bold"'),
            *[text(24, 92 + i * 19, line, 13, fill=MUTED) for i, line in enumerate(lines)],
            text(24, 158, f"STARS {repo['stargazerCount']}   FORKS {repo['forkCount']}", 10, MONO, MUTED),
        ], 0.2 + index * 0.2),
    ]
    save(f"repo-{index + 1}.svg", 450, 180, body, repo["name"])


def languages(data):
    sizes = {}
    for repo in data["repositories"]["nodes"]:
        if repo["isFork"]:
            continue
        for edge in repo["languages"]["edges"]:
            language = edge["node"]["name"]
            if language not in CONFIG["exclude_languages"]:
                sizes[language] = sizes.get(language, 0) + edge["size"]
    total = sum(sizes.values()) or 1
    top = sorted(sizes.items(), key=lambda item: item[1], reverse=True)[:6]
    body = []
    for i, (language, size) in enumerate(top):
        y = 14 + i * 30
        share = size / total
        body += [
            text(30, y + 14, language, 14),
            rect(200, y + 3, 590, 13, PANEL),
            rect(200, y + 3, max(3, round(590 * share)), 13, RED if i == 0 else INK, 'class="grow"'),
            text(870, y + 14, f"{share:.1%}", 12, MONO, MUTED, "end"),
        ]
    save("languages.svg", 900, 24 + max(1, len(top)) * 30, body, "Most used languages")


def contributions(data):
    weeks = data["contributionsCollection"]["contributionCalendar"]["weeks"][-52:]
    peak = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0) or 1
    body = []
    for x, week in enumerate(weeks):
        for day in week["contributionDays"]:
            row = datetime.strptime(day["date"], "%Y-%m-%d").isoweekday() % 7
            count = day["contributionCount"]
            level = 0 if count == 0 else min(4, 1 + int(3 * (count / peak) ** 0.5))
            body.append(rect(34 + x * 16, 22 + row * 16, 12, 12, HEAT[level], f'class="cell" style="animation-delay:{x * 9 / 52:.2f}s"'))
    body.append(f'<g class="press">{rect(32, 14, 3, 126, RED)}{rect(27, 10, 13, 5, RED)}{rect(27, 139, 13, 5, RED)}</g>')
    total = data["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    body += [text(30, 168, "THE PRESS RUN", 11, MONO, RED), text(870, 168, f"{total} CONTRIBUTIONS", 11, MONO, MUTED, "end")]
    save("contributions.svg", 900, 182, body, f"{total} contributions in the last year")


def stack():
    body = []
    y = 14
    for row, (area, tools) in enumerate(CONFIG["stack"]):
        accent = row < 2
        chips = []
        x, line = 270, 0
        for tool in tools:
            width = round(len(tool) * 7.8) + 22
            if x + width > 870:
                x, line = 270, line + 1
            top = y + line * 32
            chips.append(rect(x, top, width, 24, RED if accent else PANEL, f'stroke="{RED if accent else RULE}"'))
            chips.append(text(x + width / 2, top + 16, tool, 13, MONO, BG if accent else INK, "middle", f'textLength="{width - 22}" lengthAdjust="spacingAndGlyphs"'))
            x += width + 8
        height = (line + 1) * 32
        body.append(group([text(30, y + 16, f"{row + 1:02d}", 11, MONO, RED), text(62, y + 17, area, 16, extra='font-weight="bold"'), *chips], row * 0.15))
        body.append(rect(30, y + height + 2, 840, 1, RULE))
        y += height + 14
    save("stack.svg", 900, y, body, "Technical stack: " + ", ".join(tool for _, tools in CONFIG["stack"] for tool in tools))


def selected_repos(data):
    nodes = data["repositories"]["nodes"]
    by_name = {repo["name"]: repo for repo in nodes}
    chosen = [by_name[n] for n in CONFIG["featured"] if n in by_name]
    if not chosen:
        chosen = [repo for repo in data["pinnedItems"]["nodes"] if repo]
    if not chosen:
        chosen = [r for r in nodes if not r["isFork"] and r["name"].lower() != CONFIG["login"].lower()]
    return chosen[:4]


def readme(repos):
    def image(name, alt, width="100%"):
        return f'<img src="assets/{name}" width="{width}" alt="{escape(alt)}">'

    cards = "".join(f'<a href="{repo["url"]}">{image(f"repo-{i + 1}.svg", repo["name"], "50%")}</a>' for i, repo in enumerate(repos))
    parts = [
        image("masthead.svg", CONFIG["name"]),
        image("ticker.svg", "Toolbox"),
        image("lead.svg", CONFIG["lead"]["title"]),
        image("section-stack.svg", "Technical stack"),
        image("stack.svg", "Technical stack"),
        image("section-repos.svg", "Selected repositories"),
        f"<p>{cards}</p>",
        image("section-languages.svg", "Languages"),
        image("languages.svg", "Most used languages"),
        image("section-activity.svg", "Contribution activity"),
        image("contributions.svg", "Contribution activity"),
        "### Credentials",
        "\n".join(f"- {item}" for item in CONFIG["credentials"]),
        " · ".join(f"[{label}]({url})" for label, url in CONFIG["links"].items()),
    ]
    (ROOT / "README.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")


def build(data):
    ASSETS.mkdir(exist_ok=True)
    stars = sum(r["stargazerCount"] for r in data["repositories"]["nodes"] if not r["isFork"])
    updated = datetime.now(timezone.utc).strftime("%d %b %Y").upper()
    repos = selected_repos(data)
    masthead(data, stars, updated)
    ticker()
    lead()
    section("section-stack.svg", "TECHNICAL STACK", "DEVSECOPS AND CLOUD")
    stack()
    section("section-repos.svg", "SELECTED REPOSITORIES", f"{len(repos)} PLATES")
    for index, repo in enumerate(repos):
        card(index, repo)
    section("section-languages.svg", "LANGUAGES", "BY BYTES OF PUBLIC CODE")
    languages(data)
    section("section-activity.svg", "CONTRIBUTION ACTIVITY", "LAST 52 WEEKS")
    contributions(data)
    readme(repos)


if __name__ == "__main__":
    build(json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else fetch())
