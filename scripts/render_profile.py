"""Render public GitHub profile aggregates as an original purple Console SVG."""
import calendar
import datetime as dt
import html
import hashlib
import xml.etree.ElementTree as ET
import json
import os
from pathlib import Path
import re
import tempfile
import urllib.request

LOGIN = "SamuelOliveiraMartel"
QUERY = """query($from:DateTime!,$to:DateTime!) {
 user(login:"SamuelOliveiraMartel") {
   login createdAt repositories(privacy:PUBLIC,ownerAffiliations:OWNER){totalCount}
   contributionsCollection(from:$from,to:$to) {
     restrictedContributionsCount totalPullRequestContributions totalIssueContributions
     contributionCalendar {totalContributions weeks {contributionDays {date contributionCount}}}
   }
 }
}"""

def integer(value):
    if type(value) is not int or not 0 <= value <= 10**9:
        raise ValueError("Invalid aggregate count")
    return value

def parse_profile(payload, repos, start, end):
    if not isinstance(payload, dict) or payload.get("errors"):
        raise ValueError("GitHub aggregate query failed")
    try:
        user = payload["data"]["user"]
        if user["login"] != LOGIN or (end-start).days != 364:
            raise ValueError("Unexpected profile or calendar range")
        year = dt.datetime.fromisoformat(user["createdAt"].replace("Z","+00:00")).year
        counts = user["contributionsCollection"]
        cal = counts["contributionCalendar"]
        days = {}
        for week in cal["weeks"]:
            for item in week["contributionDays"]:
                date = dt.date.fromisoformat(item["date"])
                count = integer(item["contributionCount"])
                if date in days or not start <= date <= end:
                    raise ValueError("Duplicate or out-of-range calendar date")
                days[date] = count
        total = integer(cal["totalContributions"])
        restricted = integer(counts["restrictedContributionsCount"])
        if len(days)!=365 or sum(days.values())!=total or restricted>total:
            raise ValueError("Incomplete or inconsistent aggregates")
        public = []
        if not isinstance(repos,list) or len(repos)>100:
            raise ValueError("Invalid public repo response")
        for r in repos:
            name=r["name"]
            if r["private"] is not False or r["owner"]["login"] != LOGIN:
                raise ValueError("Nonpublic or unexpected repository record")
            if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",name):
                raise ValueError("Invalid repository name")
            if type(r["fork"]) is not bool:
                raise ValueError("Invalid repository fork flag")
            if name.casefold()==LOGIN.casefold():
                continue
            lang=r.get("language")
            if lang is not None and (not isinstance(lang,str) or len(lang)>35 or not re.fullmatch(r"[A-Za-z0-9 +#_.-]+",lang)):
                lang=None
            public.append((name,lang,r["fork"]))
        return {"year":year,"repos":integer(user["repositories"]["totalCount"]),"total":total,
                "restricted":restricted,"prs":integer(counts["totalPullRequestContributions"]),
                "issues":integer(counts["totalIssueContributions"]),"days":sorted(days.items()),
                "featured":sorted(public,key=lambda r:r[0].casefold())[:2]}
    except (KeyError,TypeError,AttributeError) as exc:
        raise ValueError("Invalid GitHub aggregate response") from exc

def monthly_totals(days):
    totals={}
    for date,count in days:
        key=date.strftime("%Y-%m")
        totals[key]=totals.get(key,0)+count
    return sorted(totals.items())

BG,FG,MUTED,ACCENT,CARD,LINE,SOFT = "#1c1c1e","#f5f5f7","#bcbcc2","#c1a9ed","#252527","#3b3b40","#343039"
SANS="-apple-system,BlinkMacSystemFont,SF Pro Text,Segoe UI,Helvetica Neue,Arial,sans-serif"
DISPLAY="Iowan Old Style,Georgia,Times New Roman,serif"
MONO="Menlo,Consolas,monospace"

TECHNOLOGY_ICONS = (
    ("Rust", "95a291d8887610d103704adcc5c5f2cbfa4c80a96f8e72b00531d5691beb67a8"),
    ("Go", "36a745fe15584bf138d02ae6abcbdd155bc1cd4f4976634ad34861b2059db559"),
    ("Python", "71493b4a732f0532b3a03a7a95da3ee11a65766367c8303b901ffbe7bf91a3a2"),
    ("Swift", "46b6e4abd3ab12c589b8e276295f9439e2869bc4788d918efbc6e76147e8a06e"),
    ("C#", "7093478d0888e22a224b6fa832da6c9ffd14c433de8bd14aab0c1cb50925f3ee"),
    ("PostgreSQL", "f220a436258ed014c512ba4f9c0de6b9e5c2c4b55331a0a29f8c7a1a12c36443"),
    ("GitHub", "3bf8cceead820aec50d4ee825a3fd02c5a1cd6665cc9cf4cbf3d9c8861a204bb"),
    ("OpenAI (ChatGPT and Codex)", "01d158767c4eec0e47bd617e67759c33da0accd1438be1a8d29dfdb99ce87285"),
)
def technology_icons():
    """Render pinned, self-contained marks; no external requests or scripts."""
    source=Path(__file__).resolve().parents[1]/"profile"/"technology-icons.json"
    rows=json.loads(source.read_text(encoding="utf-8"))
    if len(rows)!=len(TECHNOLOGY_ICONS):
        raise ValueError("Technology icon inventory changed")
    namespace="http://www.w3.org/2000/svg"
    ET.register_namespace("",namespace)
    built=[]
    for i,((name,want),row) in enumerate(zip(TECHNOLOGY_ICONS,rows)):
        raw=row["svg"]
        if row["name"]!=name or row["sha256"]!=want or hashlib.sha256(raw.encode()).hexdigest()!=want:
            raise ValueError("Technology icon source changed")
        root=ET.fromstring(raw)
        allowed={"svg","path","g","linearGradient","radialGradient","stop","defs","circle","rect","title","desc"}
        if root.tag!="{"+namespace+"}svg" or "viewBox" not in root.attrib:
            raise ValueError("Invalid technology icon")
        for node in root.iter():
            if node.tag.rsplit("}",1)[-1] not in allowed:
                raise ValueError("Unsupported SVG tag")
            for k,v in node.attrib.items():
                if k.rsplit("}",1)[-1].lower().startswith(("on","href")) or ("url(" in v and not re.fullmatch(r"url\(#[A-Za-z0-9_.-]+\)",v)):
                    raise ValueError("Unsafe SVG attribute")
        # Fixed source geometry, fixed position; only size and approved colors
        # for monochrome icons change. The official Blossom retains its viewBox.
        size=56 if i==7 else 30
        root.set("x",str(432+44*i if i<7 else 732))
        root.set("y",str(660 if i==7 else 673))
        root.set("width",str(size));root.set("height",str(size))
        color={"Rust":"#f5f5f7","Go":"#00ADD8","GitHub":"#f5f5f7"}.get(name)
        if color:root.set("fill",color)
        built.append(f'<g data-tool-icon="{html.escape(name,quote=True)}" role="img" aria-label="{html.escape(name,quote=True)}"><title>{html.escape(name)}</title>{ET.tostring(root,encoding="unicode")}</g>')
    return "".join(built)

def render(p, as_of):
    a=['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="808" viewBox="0 0 840 808" role="img" aria-labelledby="title desc">']
    a.append('<title id="title">Samuel Oliveira Martel — GitHub profile</title>')
    a.append(f'<desc id="desc">{p["repos"]} public repositories; {p["total"]} calendar contributions in 365 days, including {p["restricted"]} anonymized restricted contributions; {p["prs"]} visible pull requests and {p["issues"]} visible issues. Refreshed {as_of.isoformat()} UTC. Technology icons identify selected tools and languages. Daily and monthly marks contain accessible count labels.</desc>')
    def rect(x,y,w,h,fill,stroke="none",radius=0,label=None):
        tag=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}"'
        a.append(tag+f'><title>{html.escape(label)}</title></rect>' if label else tag+'/>')
    def line(x,y,x2,y2,stroke=LINE):
        a.append(f'<path d="M{x} {y} L{x2} {y2}" stroke="{stroke}" fill="none"/>')
    def txt(x,y,s,size=15,weight=400,fill=FG,font=SANS,anchor="start"):
        a.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" font-variant-numeric="tabular-nums" fill="{fill}" text-anchor="{anchor}">{html.escape(str(s))}</text>')
    def heading(x,y,s):txt(x,y,s,21,650)
    def icon(kind,x,y):
        # Purpose-built monochrome marks; labels remain the primary identifiers.
        glyphs={
            "calendar": '<rect x="1.5" y="3.5" width="13" height="11" rx="2"/><path d="M1.5 7h13M5 1.5v4M11 1.5v4"/>',
            "repositories": '<path d="M4 4v8M4 8h5a3 3 0 0 0 3-3V4"/><circle cx="4" cy="3" r="1.5"/><circle cx="4" cy="13" r="1.5"/><circle cx="12" cy="3" r="1.5"/>',
            "code": '<path d="M5.5 4.5 2 8l3.5 3.5M10.5 4.5 14 8l-3.5 3.5M9.5 2l-3 12"/>',
        }
        a.append(f'<g data-icon="{kind}" aria-hidden="true" transform="translate({x} {y})" fill="none" stroke="{ACCENT}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{glyphs[kind]}</g>')
    rect(0,0,840,808,BG,radius=16)
    # Native-inspired hierarchy: neutral chrome, one accent, no faux controls.
    rect(32,32,4,24,ACCENT,radius=2)
    txt(48,48,"SamuelOliveiraMartel / Profile",13,500,ACCENT,MONO)
    txt(32,88,"Samuel Oliveira Martel",35,500,FG,DISPLAY)
    txt(32,116,"Software developer · Systems and tools",16,400,MUTED)
    txt(808,48,f"GitHub since {p['year']}",13,500,MUTED,SANS,"end")
    line(32,136,808,136)
    txt(32,160,"Contributions",14,550,MUTED)
    txt(32,208,f"{p['total']:,}",43,650,ACCENT)
    txt(32,232,"Past 365 days",13,400,MUTED)
    txt(296,160,"Public repositories",14,550,MUTED)
    txt(296,200,f"{p['repos']:,}",30,650)
    txt(560,160,"Visible public activity",14,550,MUTED)
    txt(560,200,f"{p['prs']:,} PRs · {p['issues']:,} issues",19,600)
    txt(560,224,"Excludes private details",12,400,MUTED)
    rect(32,248,776,200,CARD,radius=12)
    icon("calendar",48,264);heading(72,280,"Contribution calendar")
    txt(792,280,f"{p['days'][0][0].isoformat()} – {p['days'][-1][0].isoformat()}",12,400,MUTED,SANS,"end")
    scale=["#38363c","#55466a","#76599a","#a182d0","#c1a9ed"]
    peak=max(n for _,n in p["days"])
    start=p["days"][0][0];offset=(start.weekday()+1)%7
    last_month=None;last_x=-100.0
    for i,(day,n) in enumerate(p["days"]):
        week,row=divmod(i+offset,7);x=48+week*14; y=312+row*14
        value=0 if n==0 else min(4,1+(n*3)//max(1,peak))
        rect(round(x,2),round(y,2),12,12,scale[value],radius=2,label=f"{day.isoformat()}: {n} contributions")
        if day.month!=last_month:
            if x-last_x>=29 and x<776:
                txt(round(x,2),304,calendar.month_abbr[day.month],11,400,MUTED)
                last_x=x
            last_month=day.month
    txt(48,432,f"{p['restricted']:,} anonymous private contributions" if p["restricted"] else "No anonymized private contributions returned",12,400,MUTED)
    txt(600,432,"Less",11,400,MUTED)
    for i,col in enumerate(scale):rect(636+i*14,420,12,12,col,radius=2)
    txt(720,432,"More activity",11,400,MUTED)
    heading(32,480,"Monthly contributions")
    series=monthly_totals(p["days"]); peak_month=max(n for _,n in series)
    x0=72;width=736;top=504;bottom=592
    # Three gridlines and an origin; readable units without decorative axes.
    step=1
    if peak_month:
        magnitude=10**max(0,len(str(peak_month))-1)
        step=max(1,((peak_month+magnitude-1)//magnitude*magnitude+1)//2)
    top_value=2*step
    for i in range(3):
        yy=bottom-i*(bottom-top)/2
        line(x0,round(yy,2),808,round(yy,2))
        txt(64,round(yy+4,2),f"{i*step:,}",11,400,MUTED,SANS,"end")
    if peak_month:
        for i,(month,n) in enumerate(series):
            cell=width/len(series);h=(bottom-top)*n/top_value
            if n:
                rect(round(x0+i*cell+4,2),round(bottom-h,2),round(cell-8,2),round(h,2),ACCENT,radius=3,label=f"{month}: {n} contributions")
            txt(round(x0+i*cell+cell/2,2),608,calendar.month_abbr[int(month[-2:])],11,400,MUTED,SANS,"middle")
    else:
        txt(440,552,"No contributions in this calendar period",13,400,MUTED,SANS,"middle")
    line(32,624,808,624)
    icon("repositories",32,640);heading(56,656,"Public work")
    icon("code",432,640);heading(456,656,"Languages and tools")
    for i,(name,lang,fork) in enumerate(p["featured"]):
        yy=688+i*40
        txt(32,yy,name if len(name)<=35 else name[:32]+"…",15,600)
        txt(32,yy+16,("Fork" if fork else "Public repo")+(f" · {lang}" if lang else ""),12,400,MUTED)
    if not p["featured"]:txt(32,688,"No other public repositories returned",13,400,MUTED)
    a.append(technology_icons())
    line(32,768,808,768)
    txt(32,792,f"Updated {as_of.isoformat()} UTC",12,400,MUTED)
    txt(808,792,"GitHub activity · public aggregates only",12,400,MUTED,SANS,"end")
    a.append("</svg>")
    return "".join(a)

def request_json(url, *, data=None, headers=None):
    req=urllib.request.Request(url,data=data,headers={"User-Agent":"Samuel-Profile-Console","Accept":"application/vnd.github+json",**(headers or {})})
    with urllib.request.urlopen(req,timeout=30) as res:
        return json.loads(res.read(4*1024*1024))

def fetch(today, token):
    now=dt.datetime.now(dt.timezone.utc)
    start=today-dt.timedelta(days=364)
    variables={"from":start.isoformat()+"T00:00:00Z","to":now.isoformat(timespec="seconds").replace("+00:00","Z")}
    payload=request_json("https://api.github.com/graphql",data=json.dumps({"query":QUERY,"variables":variables}).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    # Deliberately anonymous public-only REST endpoint, never authenticated.
    repos=request_json(f"https://api.github.com/users/{LOGIN}/repos?per_page=100")
    return parse_profile(payload,repos,start,today)

def main():
    token=os.environ.get("GITHUB_TOKEN")
    if not token: raise SystemExit("GITHUB_TOKEN required; no refresh performed")
    today=dt.datetime.now(dt.timezone.utc).date()
    try:
        profile=fetch(today,token);svg=render(profile,today)
    except (ValueError,OSError,RuntimeError):
        raise SystemExit("GitHub profile refresh failed; previous SVG retained")
    dest=Path(__file__).resolve().parents[1]/"profile"/"console.svg"
    dest.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",dir=dest.parent,encoding="utf-8",delete=False) as f:
        f.write(svg+"\n");temp=Path(f.name)
    temp.replace(dest)
    print("Refreshed aggregate profile SVG")
if __name__=="__main__":main()
