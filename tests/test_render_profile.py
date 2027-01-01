import copy, datetime as dt, unittest, xml.etree.ElementTree as ET
from scripts.render_profile import parse_profile, render, monthly_totals
START=dt.date(2026,1,2)
END=dt.date(2027,1,1)
def payload():
    days=[{"date":(START+dt.timedelta(days=i)).isoformat(),"contributionCount":(2 if i==0 else 1 if i==364 else 0)} for i in range(365)]
    return {"data":{"user":{"login":"SamuelOliveiraMartel","createdAt":"2024-01-23T14:34:39Z","repositories":{"totalCount":3},"contributionsCollection":{"restrictedContributionsCount":1,"totalPullRequestContributions":1,"totalIssueContributions":0,"contributionCalendar":{"totalContributions":3,"weeks":[{"contributionDays":days}]}}}}}
def repos():
    return [{"name":"capod","private":False,"fork":True,"language":None,"owner":{"login":"SamuelOliveiraMartel"}},{"name":"pokemon-tcg-sdk-dart","private":False,"fork":True,"language":"Dart","owner":{"login":"SamuelOliveiraMartel"}}]
def parse(p=None,r=None):return parse_profile(payload() if p is None else p,repos() if r is None else r,START,END)
class ProfileTests(unittest.TestCase):
    def test_calendar_totals(self):
        p=parse(); self.assertEqual(p["total"],3); self.assertEqual(p["restricted"],1);self.assertEqual(len(p["days"]),365);self.assertEqual(sum(n for _,n in monthly_totals(p["days"])),3)
    def test_missing_date(self):
        p=payload();p["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"][0]["contributionDays"].pop()
        with self.assertRaises(ValueError):parse(p)
    def test_duplicate_date(self):
        p=payload(); d=p["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"][0]["contributionDays"];d[1]["date"]=d[0]["date"]
        with self.assertRaises(ValueError):parse(p)
    def test_bad_count(self):
        for bad in [True,-1,1.5,"2"]:
            p=payload();p["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"][0]["contributionDays"][0]["contributionCount"]=bad
            with self.subTest(bad=bad),self.assertRaises(ValueError):parse(p)
    def test_wrong_total(self):
        p=payload();p["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]=4
        with self.assertRaises(ValueError):parse(p)
    def test_private_record_refused(self):
        r=repos();r.append({"name":"SECRET_REPO","private":True,"owner":{"login":"SamuelOliveiraMartel"},"fork":False,"language":"x"})
        with self.assertRaises(ValueError):parse(r=r)
    def test_extra_payload_not_rendered(self):
        p=payload();p["data"]["user"]["secret"]="SECRET_REPO";r=repos();r[0]["description"]="SECRET_DETAILS"
        svg=render(parse(p,r),END);self.assertNotIn("SECRET_REPO",svg);self.assertNotIn("SECRET_DETAILS",svg);self.assertNotIn("https://",svg.replace('http://www.w3.org/2000/svg',''));self.assertEqual(ET.fromstring(svg).tag,"{http://www.w3.org/2000/svg}svg")
    def test_invalid_repo_name(self):
        r=repos();r[0]["name"]="<script>"
        with self.assertRaises(ValueError):parse(r=r)
    def test_errors_fail_closed(self):
        p=payload();p["errors"]=[{"message":"fictional failure"}]
        with self.assertRaises(ValueError):parse(p)
    def test_zero_activity_truthful(self):
        p=payload();c=p["data"]["user"]["contributionsCollection"];c["restrictedContributionsCount"]=c["totalPullRequestContributions"]=c["contributionCalendar"]["totalContributions"]=0
        for d in c["contributionCalendar"]["weeks"][0]["contributionDays"]:d["contributionCount"]=0
        s=render(parse(p),END);self.assertIn("No contributions in this calendar period",s);self.assertNotIn("Illustrative",s)
    def test_no_secret_query(self):
        from scripts.render_profile import QUERY
        self.assertNotIn("repositoryContributions",QUERY);self.assertNotIn("repositoriesContributedTo",QUERY);self.assertIn("privacy:PUBLIC",QUERY)
    def test_console_is_readable_and_real_chart_labels(self):
        svg=render(parse(),END)
        root=ET.fromstring(svg)
        self.assertEqual(root.attrib["width"],"840")
        self.assertNotIn("profile / README.md",svg)
        self.assertIn("SamuelOliveiraMartel / Profile",svg)
        self.assertNotIn("samuel / profile",svg)
        self.assertIn("2026-01-02: 2 contributions",svg)
        self.assertIn("Monthly contributions",svg)
        self.assertIn("More activity",svg)

    def test_grid_spacing_and_chart_mark_bounds(self):
        root=ET.fromstring(render(parse(),END))
        ns="{http://www.w3.org/2000/svg}"
        labels={node.text:node.attrib for node in root.iter(ns+"text")}
        for name,x in (("Contributions","32"),("Public repositories","296"),
                       ("Visible public activity","560"),("Public work","56"),
                       ("Languages and tools","456")):
            self.assertEqual(labels[name]["x"],x)
        cells=[node for node in root.iter(ns+"rect")
               if node.find(ns+"title") is not None and
               len(node.find(ns+"title").text.split(":")[0])==10]
        self.assertEqual(len(cells),365)
        locations=set()
        for cell in cells:
            x,y,w,h=map(float,(cell.attrib["x"],cell.attrib["y"],cell.attrib["width"],cell.attrib["height"]))
            self.assertTrue(48<=x and x+w<=792 and 312<=y and y+h<=408)
            self.assertEqual((w,h),(12,12))
            self.assertEqual((x-48)%14,0)
            self.assertEqual((y-312)%14,0)
            self.assertNotIn((x,y),locations)
            locations.add((x,y))

    def test_only_semantic_decorative_icons(self):
        root=ET.fromstring(render(parse(),END))
        icons=[node for node in root.iter() if "data-icon" in node.attrib]
        self.assertEqual([node.attrib["data-icon"] for node in icons],
                         ["calendar","repositories","code"])
        self.assertTrue(all(node.attrib["aria-hidden"]=="true" for node in icons))

    def test_technology_strip_has_eight_recognizable_accessible_marks(self):
        root=ET.fromstring(render(parse(),END))
        marks=[node for node in root.iter() if "data-tool-icon" in node.attrib]
        self.assertEqual([node.attrib["data-tool-icon"] for node in marks],
                         ["Rust","Go","Python","Swift","C#","PostgreSQL","GitHub",
                          "OpenAI (ChatGPT and Codex)"])
        for node in marks:
            self.assertEqual(node.attrib["aria-label"],node.attrib["data-tool-icon"])
            self.assertIsNotNone(node.find("{http://www.w3.org/2000/svg}svg"))
        self.assertNotIn("Rust · Go",render(parse(),END))

    def test_profile_copy_is_short_and_existing_stats_preserved(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        readme=(root/"README.md").read_text()
        self.assertNotIn("The Console refreshes daily",readme)
        self.assertLess(len(readme),400)
        self.assertIn("profile/statistics.md",readme)
        details=(root/"profile/statistics.md").read_text()
        self.assertEqual(details.count("../profile-summary-card-output/nord_dark/"),5)
        self.assertIn("anonymized",details)

if __name__=="__main__":unittest.main()
