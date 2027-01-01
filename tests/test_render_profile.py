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
if __name__=="__main__":unittest.main()

