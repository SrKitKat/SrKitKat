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
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise
        except (KeyError, TypeError):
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
    if not os.environ.get("GH_TOKEN"):
        raise RuntimeError("Configure o segredo STATS_TOKEN no GitHub Actions")
    account = get(f"{API}/user")
    if account["login"].lower() != LOGIN.lower():
        raise RuntimeError("STATS_TOKEN precisa pertencer ao dono do perfil")

    user = get(f"{API}/users/{LOGIN}")
    repos = []
    for page in range(1, 101):
        batch = get(f"{API}/users/{LOGIN}/repos?per_page=100&page={page}")
        repos.extend(repo for repo in batch if not repo["private"] and not repo["fork"])
        if len(batch) < 100:
            break
    language_repos = {repo["id"]: repo for repo in repos}
    for page in range(1, 101):
        batch = get(f"{API}/user/repos?visibility=all&affiliation=owner&per_page=100&page={page}")
        for repo in batch:
            if repo["owner"]["login"].lower() == LOGIN.lower() and not repo["fork"]:
                language_repos[repo["id"]] = repo
        if len(batch) < 100:
            break
    private_count = sum(repo["private"] for repo in language_repos.values())
    public_count = len(language_repos) - private_count
    print(f"Repositórios encontrados (sem forks): {public_count} públicos, {private_count} privados.", flush=True)
    if not private_count:
        print("Aviso: STATS_TOKEN não retornou repositórios privados próprios. Confira a seleção de repositórios.", flush=True)

    languages = {}
    for repo in language_repos.values():
        for name, count in get(repo["languages_url"]).items():
            languages[name] = languages.get(name, 0) + count
    days, pulls = calendar()
    return dict(repos=user["public_repos"], followers=user["followers"], following=user["following"],
                stars=sum(repo["stargazers_count"] for repo in repos), languages=languages, days=days,
                pulls=pulls)

def write_svg(name, width, height, title, content):
    markup = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img"><title>{html.escape(title)}</title>{content}</svg>'
    )
    ET.fromstring(markup)
    (ASSETS / name).write_text(markup, encoding="utf-8")


def label(x, y, value, size=16, color=INK, weight=400):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
            f'font-family="Segoe UI,DejaVu Sans,Arial,sans-serif">{html.escape(str(value))}</text>')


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


def render_dashboard(data):
    from collections import Counter

    days = [(dt.date.fromisoformat(date), count, level) for date, count, level in data["days"]]
    total = sum(count for _, count, _ in days)
    active = sum(count > 0 for _, count, _ in days)
    month_labels = "Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez".split()
    month_counts = Counter()
    for date, count, _ in days:
        month_counts[date.strftime("%Y-%m")] += count
    ordered_months = sorted(month_counts)[-12:]
    peak = max(1, *(month_counts[key] for key in ordered_months))
    palette = ["#272036","#453161","#69469d","#9d63df","#dbabff"]
    lime = "#96f2db"
    colors = ["#c69af8","#78daca","#84a3ff","#f29bbf"]
    defs = ('<defs><linearGradient id="shell" x2="1" y2="1"><stop stop-color="#1c142c"/>'
            '<stop offset="1" stop-color="#100f1c"/></linearGradient><linearGradient id="bar" x2="0" y2="1">'
            '<stop stop-color="#c692ff"/><stop offset="1" stop-color="#57368c"/></linearGradient></defs>')

    def rect(x,y,w,h,fill,rx=8,stroke=None):
        edge = f' stroke="{stroke}"' if stroke else ""
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{edge}/>'

    def format_number(n):
        return f"{n:,}".replace(",", ".")

    def platane_calendar(x, y, width, height):
        source = ET.fromstring((ASSETS / "platane-calendar.svg").read_bytes())
        namespace = "{http://www.w3.org/2000/svg}"
        if source.tag != namespace + "svg" or "viewBox" not in source.attrib:
            raise ValueError("Invalid Platane calendar")
        style = source.find(namespace + "style")
        if style is None or not style.text:
            raise ValueError("Platane calendar lacks animation")
        style.text = re.sub(r"--cs:[^;}]+", "--cs:#ba82ff", style.text)
        style.text, replacements = re.subn(r"\b(\d+)ms\b", lambda match: f"{int(match[1]) * 2}ms", style.text)
        if not replacements:
            raise ValueError("Platane calendar lacks a millisecond animation duration")
        if any(node.tag not in {namespace + name for name in ("svg", "rect", "g", "desc", "style")}
               for node in source.iter()):
            raise ValueError("Unexpected element in the Platane calendar")
        if any(attr.rsplit("}", 1)[-1].lower().startswith(("on", "href"))
               for node in source.iter() for attr in node.attrib):
            raise ValueError("Unexpected link or event handler in the Platane calendar")
        ET.register_namespace("", namespace[1:-1])
        source.attrib.update(x=str(x), y=str(y), width=str(width), height=str(height),
                             preserveAspectRatio="xMidYMid meet")
        return ET.tostring(source, encoding="unicode")

    def month_panel(x,y,w):
        body=rect(x,y,w,168,"#171326",13,"#453654")
        body+=label(x+15,y+27,"Atividade por mês",17,INK,700)
        g=(w-34)/len(ordered_months)
        for i,key in enumerate(ordered_months):
            count=month_counts[key]
            h=max(2,round(count/peak*66))
            gx=x+18+i*g
            bar=rect(gx,y+124-h,g-7,h,"url(#bar)",3)
            body+=bar.replace("/>",f"><title>{key} · {count} contribuições</title></rect>")
            body+=label(gx,y+144,month_labels[int(key[-2:])-1],9,MUTED)
            if count==peak:
                body+=label(gx,y+121-h,format_number(count),10,lime,700)
        return body

    counts = sorted(data["languages"].items(), key=lambda item: (-item[1], item[0]))
    denominator = sum(value for _, value in counts)
    language_panel_height = max(168, 55 + 21 * len(counts))

    def languages(x,y,w):
        body=rect(x,y,w,language_panel_height,"#171326",13,"#453654")
        body+=label(x+15,y+27,"Linguagens utilizadas",17,INK,700)
        if not denominator:
            return body+label(x+15,y+90,"Sem código classificado",15,MUTED)
        for i,(name,count) in enumerate(counts):
            left=x+15
            yy=y+58+21*i
            portion=count/denominator
            bar=w-192
            color=colors[i % len(colors)]
            body+=label(left,yy,name,12,color,700)
            body+=rect(left+142,yy-8,bar,6,"#2c223f",3)
            body+=rect(left+142,yy-8,max(1,round(portion*bar,2)) if count else 0,6,color,3)
            percent = "<0,1%" if 0 < portion < 0.001 else f"{portion * 100:.1f}".removesuffix(".0").replace(".", ",") + "%"
            body+=label(x+w-39,yy,percent,9,INK)
        return body

    for mobile in (False,True):
        width, language_y = (418, 508) if mobile else (960, 390)
        height = language_y + language_panel_height + (21 if mobile else 23)
        body=defs+rect(1,1,width-2,height-2,"url(#shell)",17,"#614777")
        body+='<path d="M21 2H133l9 7h63l9-7h75" fill="none" stroke="#ac79e2" stroke-width="2"/>'
        body+=label(22,33,"ATIVIDADE NO GITHUB",13,"#cda4f5",700)
        body+=label(20,87,format_number(total),48,"#f0e1ff",700)
        body+=label(22,111,f"Contribuições públicas · {format_number(active)} dias ativos",15,lime,600)
        facts=[("Repositórios",data["repos"]),("Seguidores",data["followers"]),("Seguindo",data["following"]),("Estrelas",data["stars"])]
        chipw=90 if mobile else 104
        for n,(caption,amount) in enumerate(facts):
            tx=(22+n*94) if mobile else (487+n*111)
            ty=150 if mobile else 49
            body+=rect(tx,ty,chipw,53,"#211833",9,"#514061")
            body+=label(tx+10,ty+25,format_number(amount),20,"#edd4ff",700)
            body+=label(tx+10,ty+43,caption,10,MUTED)
        if mobile:
            body+=label(22,229,"Calendário de contribuições",14,INK,700)
            body+=platane_calendar(12,233,394,90)
            charts_y=333
            body+=month_panel(17,charts_y,width-34)+languages(17,language_y,width-34)
        else:
            body+=label(22,154,"Calendário de contribuições",17,INK,700)
            body+=platane_calendar(21,157,917,200)
            legend_x=760
            body+=label(legend_x,369,"Menos",10,MUTED)
            for i,color in enumerate(palette):
                body+=rect(legend_x+39+i*14,359,11,11,color,2)
            body+=label(legend_x+114,369,"Mais",10,MUTED)
            body+=month_panel(21,390,452)+languages(486,language_y,453)
        write_svg("perfil-atividade-mobile.svg" if mobile else "perfil-atividade.svg",width,height,
                  f"{total} contribuições públicas em {active} dias ativos.",body)


def render(data):
    render_dashboard(data)


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    snapshot = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    try:
        data = json.loads(snapshot.read_text(encoding="utf-8")) if snapshot and snapshot.exists() else fetch()
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            sys.exit(f"GitHub recusou a autenticação ou o acesso de STATS_TOKEN (HTTP {error.code}).")
        sys.exit(f"A API do GitHub retornou HTTP {error.code} durante a coleta de estatísticas.")
    if snapshot and not snapshot.exists():
        snapshot.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    render(data)
