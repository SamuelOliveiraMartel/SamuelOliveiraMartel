"""Render public GitHub profile aggregates as an original purple Console SVG."""
import calendar
import datetime as dt
import html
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

BG,FG,MUTED,ACCENT,CARD,LINE,SOFT = "#181620","#f3eef9","#c0b8cc","#bea5ff","#24212e","#3a3548","#393144"
SANS="system-ui,-apple-system,Segoe UI,Helvetica,sans-serif"
MONO="Menlo,Consolas,monospace"
SERIF="Georgia,serif"
def render(p, as_of):
    a=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="950" viewBox="0 0 1200 950" role="img" aria-labelledby="title desc">']
    a.append('<title id="title">Samuel Oliveira Martel — GitHub Console</title>')
    a.append(f'<desc id="desc">{p["repos"]} public repositories, {p["total"]} calendar contributions in the last 365 days, {p["prs"]} visible pull requests, {p["issues"]} visible issues. Refreshed {as_of.isoformat()} UTC. Anonymous contribution counts only.</desc>')
    def rect(x,y,w,h,fill,stroke="none",radius=0):
        a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>')
    def line(x,y,x2,y2):
        a.append(f'<path d="M{x} {y} L{x2} {y2}" stroke="{LINE}" fill="none"/>')
    def txt(x,y,s,size=16,weight=400,fill=FG,font=SANS,anchor="start"):
        a.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{html.escape(str(s))}</text>')
    def panel(x,y,w,h):rect(x,y,w,h,CARD,LINE,15)
    def mono(x,y,s,size=14,anchor="start"):txt(x,y,s,size,650,ACCENT,MONO,anchor)
    def title(x,y,s,size=26):txt(x,y,s,size,500,FG,SERIF)
    rect(0,0,1200,950,BG)
    panel(30,24,1140,203)
    for i,col in enumerate(("#e2797a","#d9a84e","#62bd8b")):
        a.append(f'<circle cx="{55+i*19}" cy="47" r="5.5" fill="{col}"/>')
    txt(600,52,"profile / README.md",12,500,MUTED,MONO,"middle");line(30,68,1170,68)
    mono(56,101,"❯ whoami",15);title(54,151,"Samuel Oliveira Martel",43)
    txt(58,186,"Software development · Systems, data & automation",17,400,MUTED)
    mono(58,208,f"Public profile  /  Member since {p['year']}",12)
    panel(30,242,1140,105)
    for i,(number,label) in enumerate(((p["repos"],"Public repositories"),(p["total"],"Contributions"),(p["prs"],"Visible pull requests"),(p["issues"],"Visible issues"))):
        x=54+i*285;mono(x,298,f"{number:,}",36);txt(x,326,label,13,600)
        if i<3:line(x+255,262,x+255,327)
    panel(30,362,749,233);mono(54,394,"❯ contributions --calendar",16)
    mono(751,394,"365 DAYS",11,"end")
    max_count=max((n for _,n in p["days"]),default=0)
    scale=["#393144","#514667","#78619d","#a78add","#bea5ff"]
    start=p["days"][0][0];offset=(start.weekday()+1)%7
    for i,(date,n) in enumerate(p["days"]):
        j=i+offset;week,row=divmod(j,7);v=0 if n==0 else min(4,1+(n*3)//max(1,max_count))
        rect(round(54+week*13.25,2),421+row*17,11,12,scale[v],radius=2)
    txt(54,553,f"{start.isoformat()} – {p['days'][-1][0].isoformat()}",12,400,MUTED)
    label=(f"{p['restricted']:,} anonymized restricted contributions" if p["restricted"] else "No anonymized restricted contributions returned")
    txt(54,575,label,12,400,MUTED)
    panel(794,362,376,233);mono(818,394,"❯ activity --monthly",15)
    series=monthly_totals(p["days"]); peak=max(n for _,n in series)
    txt(818,419,"Calendar-month totals",12,400,MUTED)
    line(818,545,1146,545)
    if peak:
        for i,(_,n) in enumerate(series):
            if n:
                width=328/len(series);height=108*n/peak
                rect(round(818+i*width+2,2),round(545-height,2),round(width-4,2),round(height,2),ACCENT,radius=3)
        mono(1146,441,f"Peak {peak:,}",11,"end")
    else:txt(982,493,"No contributions in this calendar period",12,400,MUTED,SANS,"middle")
    txt(818,575,series[0][0],12,400,MUTED);txt(1146,575,series[-1][0],12,400,MUTED,SANS,"end")
    panel(30,610,749,264);title(54,651,"Selected public work");mono(751,650,"02 / PUBLIC",11,"end");line(54,666,751,666)
    for i,(name,lang,fork) in enumerate(p["featured"]):
        yy=707+i*86;mono(54,yy,f"{i+1:02d}",13);txt(95,yy,name if len(name)<=34 else name[:31]+"…",19,650)
        txt(95,yy+25,("Public fork" if fork else "Public repository")+(f" · {lang}" if lang else ""),14,400,MUTED)
        if i==0:line(54,751,751,751)
    if not p["featured"]:txt(54,709,"No other public repositories returned",14,400,MUTED)
    panel(794,610,376,264);title(818,651,"Toolbox")
    for i,(n,tag) in enumerate((("Rust / Go","Systems"),("Swift / C#","Applications"),("Python / SQL","Data"),("GitHub / AI","Automation"))):
        yy=699+i*45;txt(818,yy,n,15,650,FG,MONO);txt(1146,yy,tag,13,400,MUTED,SANS,"end")
        if i<3:line(818,yy+13,1146,yy+13)
    txt(30,902,f"Refreshed {as_of.isoformat()} UTC · GitHub calendar, public repositories and visible activity",13,500,MUTED)
    txt(30,925,"Private contribution counts appear only if GitHub shares them anonymously. No private repository details.",12,400,MUTED)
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

