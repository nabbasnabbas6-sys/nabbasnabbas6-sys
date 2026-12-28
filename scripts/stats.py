"""Génère assets/stats.svg et assets/langages.svg avec l'API GitHub (sans service externe).
Variables d'environnement : GITHUB_TOKEN, USERNAME."""
import json, os, urllib.request
from html import escape

TOKEN, USER = os.environ["GITHUB_TOKEN"], os.environ["USERNAME"]
BG, TITLE, TEXT, ICON, MUTED = "#1a1b26", "#7aa2f7", "#c0caf5", "#bb9af7", "#787c99"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', sans-serif"


def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": f"Bearer {TOKEN}", "User-Agent": "profil-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit(data["errors"])
    return data["data"]["user"]


def repos():
    cursor = None
    while True:
        page = gql(
            """query($u:String!,$c:String){user(login:$u){repositories(first:100,after:$c,
            ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){pageInfo{hasNextPage endCursor}
            nodes{stargazerCount languages(first:20){edges{size node{name color}}}}}}}""",
            u=USER, c=cursor)["repositories"]
        yield from page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return
        cursor = page["pageInfo"]["endCursor"]


def card(width, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="195" viewBox="0 0 {width} 195" '
            f'role="img" aria-label="{escape(title)}" font-family="{FONT}">'
            f'<rect width="{width}" height="195" rx="6" fill="{BG}"/>'
            f'<text x="25" y="36" font-size="18" font-weight="600" fill="{TITLE}">{escape(title)}</text>{body}</svg>\n')


def fmt(n):
    return f"{n:,}".replace(",", "\u202f")


depots = list(repos())
base = gql("""query($u:String!){user(login:$u){pullRequests{totalCount}
    contributionsCollection{contributionYears}}}""", u=USER)
commits = total = 0
for year in base["contributionsCollection"]["contributionYears"]:
    c = gql("""query($u:String!,$a:DateTime!,$b:DateTime!){user(login:$u){contributionsCollection(from:$a,to:$b){
        totalCommitContributions contributionCalendar{totalContributions}}}}""",
            u=USER, a=f"{year}-01-01T00:00:00Z", b=f"{year}-12-31T23:59:59Z")["contributionsCollection"]
    commits += c["totalCommitContributions"]
    total += c["contributionCalendar"]["totalContributions"]

rows = [("Contributions", total), ("Commits", commits), ("Pull requests", base["pullRequests"]["totalCount"]),
        ("Dépôts publics", len(depots)), ("Étoiles reçues", sum(d["stargazerCount"] for d in depots))]
body = "".join(
    f'<circle cx="31" cy="{63 + i * 26}" r="4" fill="{ICON}"/>'
    f'<text x="46" y="{68 + i * 26}" font-size="14" fill="{TEXT}">{label}</text>'
    f'<text x="375" y="{68 + i * 26}" font-size="14" font-weight="700" text-anchor="end" fill="{TEXT}">{fmt(value)}</text>'
    for i, (label, value) in enumerate(rows))
stats = card(400, "Mes stats GitHub", body)

sizes, colors = {}, {}
for d in depots:
    for e in d["languages"]["edges"]:
        name = e["node"]["name"]
        sizes[name] = sizes.get(name, 0) + e["size"]
        colors[name] = e["node"]["color"] or MUTED
top = sorted(sizes.items(), key=lambda kv: -kv[1])[:6]
somme = sum(v for _, v in top) or 1
x, bar, legend = 25.0, "", ""
for i, (name, size) in enumerate(top):
    w = 300 * size / somme
    bar += f'<rect x="{x:.2f}" y="56" width="{w:.2f}" height="10" fill="{colors[name]}"/>'
    x += w
    lx, ly = 25 + (i % 2) * 155, 98 + (i // 2) * 30
    pct = f"{100 * size / somme:.1f}".replace(".", ",")
    legend += (f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{colors[name]}"/>'
               f'<text x="{lx + 17}" y="{ly}" font-size="12.5" fill="{TEXT}">{escape(name)} '
               f'<tspan fill="{MUTED}">{pct} %</tspan></text>')
langs = card(350, "Langages les plus utilisés",
             f'<clipPath id="b"><rect x="25" y="56" width="300" height="10" rx="5"/></clipPath>'
             f'<g clip-path="url(#b)">{bar}</g>{legend}')

os.makedirs("assets", exist_ok=True)
for path, svg in (("assets/stats.svg", stats), ("assets/langages.svg", langs)):
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)
print(rows, top)
