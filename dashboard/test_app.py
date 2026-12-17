"""Smoke test: every view renders cleanly across default, province, metric and skill filters."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).with_name("app.py"))

at = AppTest.from_file(APP, default_timeout=120).run()
assert not at.exception, at.exception


def check(step):
    at.run()
    assert not at.exception, (step, at.exception)


def sidebar_nav(label):
    next(b for b in at.sidebar.button if b.label == label).click()
    check(f"nav:{label}")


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
