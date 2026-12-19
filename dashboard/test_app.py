"""Smoke test: the dashboard renders with default, narrowed and province filters, without exceptions,
and its default view matches the notebooks in scripts/."""
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).with_name("app.py"))

at = AppTest.from_file(APP, default_timeout=120).run()
assert not at.exception, at.exception
assert at.metric[0].value == "2,136", at.metric[0].value                 # Vietnam only, as in scripts/Q1.ipynb


def check(step):
    at.run()
    assert not at.exception, (step, at.exception)


def table(*cols):
    """The first table on the page that has all these columns."""
    return next(d.value for d in at.dataframe if set(cols) <= set(d.value.columns))


def widget(kind, label):
    return next(w for w in getattr(at, kind) if w.label == label)


def same_shares(ours, csv, rename=lambda c: c):
    """Every share in a notebook CSV ("47% (42%–52%)") is within 1.5 points of the dashboard's heatmap."""
    want = pd.read_csv(csv, index_col=0).drop(columns="Postings")
    ours = ours.set_index("skill").rename(columns=lambda c: c.split(" (n=")[0])
    n = 0
    for group, row in want.iterrows():
        for skill in row.index.intersection(ours.index):
            assert abs(float(row[skill].split("%")[0]) / 100 - ours.loc[skill, rename(group)]) <= 0.015, (group, skill)
            n += 1
    assert n >= 80, n


# Q1: roles by location
hubs = table("role", "Hà Nội", "Other provinces").set_index("role")
assert list(hubs.loc["Data / BI analyst"]) == [109, 70, 12], hubs
assert list(hubs.loc["Data engineer"]) == [55, 13, 3], hubs

# Skills by category / industry. Finance and real estate have one posting fewer than in the notebooks.
OUT = Path(__file__).resolve().parents[1] / "outputs"
want = pd.read_csv(OUT / "skills_by_category/data_related_share_by_category.csv", index_col=0)
cats = next(d.value for d in at.dataframe if "group" in d.value.columns
            and "IT & digital technology" in set(d.value.group)).set_index("group")
assert (cats.share - want.Share).abs().max() < 0.001 and len(cats) == len(want) == 16, cats

compare = widget("selectbox", "Compare by")
compare.set_value("Job category"); check("compare by category")
same_shares(next(d.value for d in at.dataframe if any(c.startswith("IT & digital") for c in d.value.columns)),
            OUT / "skills_by_category/skills_by_category.csv")
widget("selectbox", "Compare by").set_value("Company industry"); check("compare by industry")
heat = next(d.value for d in at.dataframe if any(c.startswith("Education (n=") for c in d.value.columns))
assert not [c for c in heat.columns if c.startswith("Unknown")], heat.columns
INDUSTRY = {"ecommerce retail fmcg": "E-commerce, retail & FMCG", "tech software telecom": "Tech, software & telecom",
            "banking finance insurance": "Banking, finance & insurance", "education": "Education",
            "manufacturing industrial": "Manufacturing & industrial", "media marketing agency": "Media & agencies",
            "real estate construction": "Real estate & construction", "healthcare pharma": "Healthcare & pharma",
            "consulting outsourcing services": "Consulting & outsourcing", "logistics transport": "Logistics & transport",
            "hospitality tourism": "Hospitality & tourism"}
same_shares(heat, OUT / "Q2/skills_by_industry.csv", INDUSTRY.get)

# Jobs abroad: listed on request, counted nowhere else
assert len(table("Job title")) == 2136
widget("toggle", "Include jobs abroad").set_value(True); check("abroad")
assert len(table("Job title", "Country")) == 2222 and at.metric[0].value == "2,136"
widget("toggle", "Include jobs abroad").set_value(False); check("abroad off")

province = at.sidebar.selectbox[0]
province.set_value("Đà Nẵng"); check("province")                         # same path as a map click
assert "Đà Nẵng" in at.metric[0].label
province.set_value("Lai Châu"); check("tiny province")                   # 0 postings -> info, no crash
province.set_value("All of Vietnam"); check("reset")

at.sidebar.multiselect[0].set_value(["Data role"]); check("tier")
for metric in ["Number of postings", "Share requiring a skill", "Median advertised salary"]:
    at.selectbox[0].set_value(metric); check(metric)                     # map colour metric

# Career match tab: pasted CV -> detected skills -> ranked roles
at.text_area[0].set_value("Python, SQL, Power BI, machine learning"); check("cv")
mine = next(m for m in at.multiselect if m.label == "Your skills")
assert {"Python", "SQL", "Power BI", "Machine learning"} <= set(mine.value), mine.value
next(b for b in at.button if b.label == "Try a sample CV").click(); check("sample cv")
mine = next(m for m in at.multiselect if m.label == "Your skills")
assert {"SQL", "Power BI", "A/B testing"} <= set(mine.value), mine.value
assert not [c for c in at.checkbox if "AI" in c.label], "AI option must be hidden without an API key"
at.sidebar.multiselect[3].set_value(["Qlik", "PyTorch", "SAS"]); check("empty")  # empty -> warning
assert at.warning, "expected an empty-filter warning"
print("dashboard ok")
