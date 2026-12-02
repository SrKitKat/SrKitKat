"""Refresh public profile metrics and contribution art."""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
LOGIN = "SrKitKat"
API = "https://api.github.com"
INK, MUTED, ACCENT = "#f0ecff", "#bfb3d3", "#c084fc"
HEAT = ["#222033", "#35235b", "#583696", "#854be7", "#c084fc"]


def get(url, query=None):
    headers = {"User-Agent": "SrKitKat-profile-assets"}
    token = os.environ.get("GH_TOKEN")
    if token and url.startswith(API + "/"):
        headers["Authorization"] = "Bearer " + token
    body = json.dumps({"query": query}).encode() if query else None
    if body:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=25) as response:
        raw = response.read().decode()
        return json.loads(raw) if url.startswith(API + "/") else raw


def calendar():
    if os.environ.get("GH_TOKEN"):
        try:
            query = """
            query {
              user(login: "SrKitKat") {
                contributionsCollection {
                  totalPullRequestContributions
                  contributionCalendar {
                    weeks { contributionDays { date contributionCount contributionLevel } }
                  }
                }
              }
            }
            """
            collection = get(API + "/graphql", query)["data"]["user"]["contributionsCollection"]
            levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
            days = [
                (day["date"], day["contributionCount"], levels.index(day["contributionLevel"]))
                for week in collection["contributionCalendar"]["weeks"]
                for day in week["contributionDays"]
            ]
            if days:
                return sorted(days), collection["totalPullRequestContributions"]
        except (urllib.error.HTTPError, KeyError, TypeError):
            pass
    # GitHub serves the same public calendar to signed-out visitors.
    page = get(f"https://github.com/users/{LOGIN}/contributions")
    tips = dict(re.findall(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contributions? on', page))
    days = []
    for date, key, level in re.findall(r'data-date="([\d-]+)"\s+id="([^"]+)"\s+data-level="([0-4])"', page):
        raw = tips[key]
        days.append((date, 0 if raw == "No" else int(raw.replace(",", "")), int(level)))
    if len(days) < 300:
        raise ValueError("Incomplete public contribution calendar")
    return sorted(days), None


def fetch():
    user = get(f"{API}/users/{LOGIN}")
    repos = []
    for page in range(1, 101):
        batch = get(f"{API}/users/{LOGIN}/repos?per_page=100&page={page}")
        repos.extend(repo for repo in batch if not repo["private"] and not repo["fork"])
        if len(batch) < 100:
            break
    languages = {}
    for repo in repos:
        for name, count in get(repo["languages_url"]).items():
            languages[name] = languages.get(name, 0) + count
    days, pulls = calendar()
    profile_repo = next((repo for repo in repos if repo["name"].lower() == LOGIN.lower()), None)
    return dict(repos=user["public_repos"], followers=user["followers"], following=user["following"],
                stars=sum(repo["stargazers_count"] for repo in repos), languages=languages, days=days,
                pulls=pulls, profile_repo=profile_repo and {
                    k: profile_repo[k] for k in ("stargazers_count", "forks_count", "html_url")
                })


def write_svg(name, width, height, title, content):
    markup = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img"><title>{html.escape(title)}</title>{content}</svg>'
    )
    ET.fromstring(markup)
    (ASSETS / name).write_text(markup, encoding="utf-8")


def label(x, y, value, size=16, color=INK, weight=400):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
            f'font-family="system-ui,sans-serif">{html.escape(str(value))}</text>')


def panel(title):
    return ('<rect x=".5" y=".5" width="319" height="179" rx="14" fill="#12111e" stroke="#3e305a"/>'
            + label(17, 30, title, 18, INK, 700))


def cells(days, step, x, y, width=53):
    first = dt.date.fromisoformat(days[0][0])
    origin = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    offsets = [(dt.date.fromisoformat(date) - origin).days for date, _, _ in days]
    overflow = max(0, offsets[-1] // 7 + 1 - width)
    return {(offset // 7 - overflow, offset % 7): (x + (offset // 7 - overflow) * step,
            y + offset % 7 * step, level, count) for offset, (_, count, level) in zip(offsets, days)
            if offset // 7 >= overflow}


def draw_cells(grid, size):
    return "".join(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="1.5" fill="{HEAT[level]}"/>'
                   for x, y, level, _ in grid.values())


def runners(days, name, pacman):
    grid = cells(days, 16, 28, 54)
    cols = sorted(set(col for col, _ in grid))
    route = [grid[col, row] for col in cols for row in
             (range(7) if col % 2 == 0 else range(6, -1, -1)) if (col, row) in grid]
    path = "M" + "L".join(f"{x+6},{y+6}" for x, y, _, _ in route)
    runner = '<path fill="#ffcf70" d="M0 0L7 -5A8 8 0 1 0 7 5Z"/>' if pacman else (
        '<rect x="-7" y="-7" width="14" height="14" rx="3" fill="#7ff2c8"/>'
        '<path d="M2-4h2v2H2zm0 6h2v2H2z" fill="#161220"/>')
    duration = 45
    length = [0.0]
    for a, b in zip(route, route[1:]):
        length.append(length[-1] + ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5)
    effects = []
    for instant, (x, y, level, _) in zip(length, route):
        if not level:
            continue
        fraction = instant / length[-1]
        start = max(.0001, fraction)
        end = min(.9999, start + .012)
        if end <= start:
            continue
        burst = min(.99998, start + .004)
        effects.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2" fill="#222033" opacity="0">'
                       f'<animate attributeName="opacity" values="0;0;1;1;0" keyTimes="0;{start:.6f};'
                       f'{end:.6f};.99999;1" dur="{duration}s" repeatCount="indefinite"/></rect>'
                       f'<circle cx="{x+6}" cy="{y+6}" r="2" fill="#f3bfff" opacity="0">'
                       f'<animate attributeName="opacity" values="0;0;1;0;0" keyTimes="0;{start:.6f};'
                       f'{burst:.6f};{end:.6f};1" dur="{duration}s" repeatCount="indefinite"/></circle>')
    tails = "" if pacman else "".join(
        f'<rect x="-5" y="-5" width="10" height="10" rx="2" fill="#4bd4ae" opacity="{1-i*.14}">'
        f'<animateMotion path="{path}" begin="{i*.17}s" dur="{duration}s" repeatCount="indefinite"/></rect>'
        for i in range(4, 0, -1))
    write_svg(name, 900, 184, "Pac-Man no calendário público" if pacman else "Snake no calendário público",
              '<rect width="900" height="184" rx="16" fill="#12111e"/>'
              + label(28, 32, "PAC-MAN / CALENDÁRIO" if pacman else "SNAKE / CALENDÁRIO", 18, ACCENT, 700)
              + draw_cells(grid, 12) + "".join(effects) + tails
              + f'<g>{runner}<animateMotion id="cycle" path="{path}" rotate="auto" dur="{duration}s" repeatCount="indefinite"/></g>')


def render(data):
    days = data["days"]
    total = sum(day[1] for day in days)
    stats = panel("Perfil público")
    rows = [("Repositórios", data["repos"]), ("Seguidores", data["followers"]),
            ("Seguindo", data["following"]), ("Estrelas recebidas", data["stars"]),
            ("Contribuições no período", total)]
    if data["pulls"] is not None:
        rows.append(("PRs no período", data["pulls"]))
    for index, (name, value) in enumerate(rows):
        y = 54 + index * 20
        stats += label(17, y, name, 13, MUTED) + label(258, y, value, 13, ACCENT, 700)
    langs = panel("Linguagens públicas")
    items = sorted(data["languages"].items(), key=lambda row: -row[1])
    total_bytes = sum(value for _, value in items)
    if total_bytes:
        shown = items[:4] + ([("Outras", sum(v for _, v in items[4:]))] if len(items) > 4 else [])
        for index, (name, value) in enumerate(shown):
            y = 58 + index * 22
            percent = 100 * value / total_bytes
            width = max(1, 83 * percent / 100)
            langs += label(17, y, name[:19], 12, MUTED) + label(252, y, f"{percent:.1f}%", 12, INK)
            langs += f'<rect x="155" y="{y-7}" width="83" height="5" rx="2" fill="#2a2340"/>'
            langs += (f'<rect x="155" y="{y-7}" width="{width}" height="5" rx="2" fill="{HEAT[index%4+1]}">'
                      f'<animate attributeName="width" from="0" to="{width}" dur=".9s"/></rect>')
    else:
        langs += label(17, 70, "Sem código público classificado", 15, MUTED)
        langs += label(17, 98, "Projetos privados não entram no cálculo.", 12, MUTED)
    chart = panel("Contribuições")
    chart += draw_cells(cells(days, 5.3, 18, 63), 4.2)
    chart += label(17, 130, f"{total:,} contribuições no calendário público".replace(",", "."), 13, MUTED)
    chart += label(17, 152, f"{days[0][0]}  →  {days[-1][0]}", 12, ACCENT)
    for vertical in (False, True):
        width, height = (320, 564) if vertical else (984, 180)
        parts = [stats, langs, chart]
        body = "".join(
            f'<g transform="translate({0 if vertical else i*332} {i*192 if vertical else 0})">{part}</g>'
            for i, part in enumerate(parts)
        )
        write_svg("dashboard-mobile.svg" if vertical else "dashboard.svg", width, height,
                  f"Painéis públicos de {LOGIN}. {total} contribuições no período.", body)
    for name, pacman in [("snake.svg", False), ("pacman.svg", True)]:
        runners(days, name, pacman)
    repo = data["profile_repo"]
    if repo:
        title = f"SrKitKat: {repo['stargazers_count']} estrelas e {repo['forks_count']} forks"
        write_svg("profile-repo.svg", 320, 56, title,
                  '<rect x=".5" y=".5" width="319" height="55" rx="12" fill="#12111e" stroke="#3e305a"/>'
                  + label(14, 23, "SrKitKat / README", 15, INK, 700)
                  + label(14, 43, f"{repo['stargazers_count']} estrelas  ·  {repo['forks_count']} forks", 12, MUTED))


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    snapshot = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    data = json.loads(snapshot.read_text(encoding="utf-8")) if snapshot and snapshot.exists() else fetch()
    if snapshot and not snapshot.exists():
        snapshot.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    render(data)


