"""Smoke test: every view renders cleanly across default, province, metric and skill filters,
and the default view matches the notebooks in scripts/."""
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).with_name("app.py"))

OUT = Path(__file__).resolve().parents[1] / "outputs"
at = AppTest.from_file(APP, default_timeout=120).run()
assert not at.exception, at.exception
assert any('Postings · Vietnam</div><div class="fm-kpi-val">2,582<' in h.value for h in at.html), \
    "expected 2,582 postings in Vietnam, as in scripts/01_job_distribution.ipynb"


def check(step):
    at.run()
    assert not at.exception, (step, at.exception)


def sidebar_nav(label):
    next(b for b in at.sidebar.button if b.label == label).click()
    check(f"nav:{label}")


def table(test):
    """The first table on the page for which test(dataframe) is true."""
    return next(d.value for d in at.dataframe if test(d.value))


def same_shares(ours, csv, rename=lambda c: c):
    """Every share in a notebook CSV ("47% (42%–52%)") is within 1.5 points of the dashboard's heatmap table."""
    want = pd.read_csv(csv, index_col=0).drop(columns="Postings")
    ours = ours.set_index("skill").rename(columns=lambda c: c.split(" (n=")[0])
    n = 0
    for group, row in want.iterrows():
        for skill in row.index.intersection(ours.index):
            assert abs(float(row[skill].split("%")[0]) / 100 - ours.loc[skill, rename(group)]) <= 0.015, (group, skill)
            n += 1
    assert n >= 80, n


INDUSTRY = {"ecommerce retail fmcg": "E-commerce, retail & FMCG", "tech software telecom": "Tech, software & telecom",
            "banking finance insurance": "Banking, finance & insurance", "education": "Education",
            "manufacturing industrial": "Manufacturing & industrial", "media marketing agency": "Media & agencies",
            "real estate construction": "Real estate & construction", "healthcare pharma": "Healthcare & pharma",
            "consulting outsourcing services": "Consulting & outsourcing", "logistics transport": "Logistics & transport",
            "hospitality tourism": "Hospitality & tourism"}

# 0. Notebook results. Finance and real estate have one posting fewer than in the category and industry notebooks.
hubs = table(lambda d: {"role", "Hà Nội", "Other provinces"} <= set(d.columns)).set_index("role")   # Q1, Map page
assert list(hubs.loc["Data / BI analyst"]) == [110, 70, 12], hubs
assert list(hubs.loc["Data engineer"]) == [55, 13, 3], hubs

sidebar_nav("Roles & Industries")
want = pd.read_csv(OUT / "03_skills_by_category/data_related_share_by_category.csv", index_col=0)
cats = table(lambda d: "group" in d.columns and "IT & digital technology" in set(d.group)).set_index("group")
assert (cats.share - want.Share).abs().max() < 0.001 and len(cats) == len(want) == 16, cats

sidebar_nav("Skills")
next(s for s in at.selectbox if s.label == "Compare by").set_value("Job category"); check("compare by category")
same_shares(table(lambda d: any(c.startswith("IT & digital") for c in d.columns)),
            OUT / "03_skills_by_category/skills_by_category.csv")
next(s for s in at.selectbox if s.label == "Compare by").set_value("Company industry"); check("compare by industry")
heat = table(lambda d: any(c.startswith("Education (n=") for c in d.columns))
assert not [c for c in heat.columns if c.startswith("Unknown")], heat.columns
same_shares(heat, OUT / "02_skills_by_industry/skills_by_industry.csv", INDUSTRY.get)

# Jobs abroad: listed on request in Explore Postings, counted nowhere else
sidebar_nav("Explore Postings")
assert len(table(lambda d: "Job title" in d.columns)) == 2582
next(t for t in at.toggle if t.label == "Include jobs abroad").set_value(True); check("abroad")
assert len(table(lambda d: "Country" in d.columns)) == 2668
next(t for t in at.toggle if t.label == "Include jobs abroad").set_value(False); check("abroad off")
sidebar_nav("Map")

# 1. Province dropdown in sidebar + reset (same path as clicking the map)
next(s for s in at.sidebar.selectbox if s.label == "Province").set_value("Đà Nẵng"); check("province")
assert any("Đà Nẵng" in h.value for h in at.html), "expected Đà Nẵng focus panel"
next(s for s in at.sidebar.selectbox if s.label == "Province").set_value("Lai Châu"); check("tiny province")
assert at.info, "expected empty-province info message"
next(s for s in at.sidebar.selectbox if s.label == "Province").set_value("All of Vietnam"); check("reset province")

# 2. Posting type dropdown in sidebar + Map metric switcher
next(s for s in at.sidebar.selectbox if s.label == "Posting type").set_value("Data role"); check("tier")
for metric in ["Number of postings", "Share requiring a skill", "Median advertised salary", "Share of all job ads"]:
    at.segmented_control[0].set_value(metric); check(metric)

# 3. Every secondary view
for page_label in ["Roles & Industries", "Skills", "Salary", "Salary Estimator", "Explore Postings", "About"]:
    sidebar_nav(page_label)

# 4. Career Match: pasted CV -> detected skills -> ranked roles & roadmap
sidebar_nav("Career Match")
at.text_area[0].set_value("Python, SQL, Power BI, machine learning"); check("cv")
mine = next(m for m in at.multiselect if m.label == "Your skills")
assert {"Python", "SQL", "Power BI", "Machine learning"} <= set(mine.value), mine.value
next(b for b in at.button if b.label == "Try a sample CV").click(); check("sample cv")
mine = next(m for m in at.multiselect if m.label == "Your skills")
assert {"SQL", "Power BI", "A/B testing"} <= set(mine.value), mine.value
assert not [c for c in at.checkbox if "AI" in c.label], "AI option must be hidden without an API key"

# 5. Impossible skill combination inside sidebar More filters -> warning without exception
sidebar_nav("Map")
next(m for m in at.sidebar.multiselect if m.label == "Must require all of these skills").set_value(
    ["Qlik", "PyTorch", "SAS"]
)
check("empty")
assert at.warning, "expected an empty-filter warning"
print("dashboard ok")
