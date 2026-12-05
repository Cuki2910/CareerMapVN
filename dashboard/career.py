"""Career match: CV / form -> best-fitting roles and a skill roadmap, from the job-ad skill statistics.

Pure functions (no Streamlit) so they can be tested. Skill detection reuses analysis/skills.tsv, the same
regex dictionary that labelled the postings, so a CV is read with the same yardstick as the ads.
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd

SKILLS_TSV = Path(__file__).resolve().parents[1] / "analysis" / "skills.tsv"
TOP_K = 12          # a role is described by its K most-demanded skills
PHASES = [("1. Must-have (in ≥ 40% of ads)", 0.40), ("2. Important (15–40%)", 0.15), ("3. Nice-to-have (5–15%)", 0.05)]


def load_patterns():
    t = pd.read_csv(SKILLS_TSV, sep="\t")
    return {s: re.compile(p) for s, p in zip(t.skill, t.pattern)}


def detect_skills(text, patterns=None):
    """Skills (names without the sk_ prefix) mentioned in free text, e.g. a pasted CV."""
    text = unicodedata.normalize("NFC", str(text).lower())
    return sorted(s for s, p in (patterns or load_patterns()).items() if p.search(text))


def pdf_text(file):
    from pypdf import PdfReader  # optional dependency, only needed for PDF upload
    return "\n".join(page.extract_text() or "" for page in PdfReader(file).pages)


def role_profiles(df, skill_cols, min_n):
    """Per role: ad count, share of ads naming each skill, median experience and salary."""
    rows = []
    for role, g in df.groupby("role"):
        if len(g) < min_n or role == "other":
            continue
        sal = g.salary_avg[g.salary_avg.between(1, 200)]
        rows.append({"role": role, "n": len(g), "exp": g.experience_years.median(),
                     "salary": sal.median() if len(sal) >= 10 else float("nan"),
                     "share": g[skill_cols].mean().rename(lambda c: c[3:])})
    return rows


def rank_roles(profiles, have):
    """Score = cosine(your skills, role skill-demand vector), 0-1. Missing/matched list the role's top-K skills."""
    have = set(have)
    out = []
    for p in profiles:
        top = p["share"].nlargest(TOP_K)
        s = p["share"]
        score = float(s[s.index.isin(have)].sum() / ((len(have) * (s**2).sum()) ** 0.5 or 1))
        out.append({**p, "score": score, "top": top,
                    "missing": top[~top.index.isin(have)], "matched": top[top.index.isin(have)]})
    return sorted(out, key=lambda r: -r["score"])


def roadmap(missing):
    """Group missing skills (Series share-of-ads, sorted desc) into learning phases."""
    steps = []
    for i, (title, lo) in enumerate(PHASES):
        hi = PHASES[i - 1][1] if i else 2
        part = missing[(missing >= lo) & (missing < hi)]
        if len(part):
            steps.append((title, part))
    return steps


if __name__ == "__main__":
    pats = load_patterns()
    cv = "Kỹ năng: Python, SQL, Power BI, thống kê. Sử dụng Pandas và scikit-learn."
    got = detect_skills(cv, pats)
    assert {"Python", "SQL", "Power BI", "Pandas / NumPy", "Scikit-learn"} <= set(got), got
    prof = [{"role": "a", "n": 50, "exp": 1, "salary": 10, "share": pd.Series({"SQL": .9, "Python": .5, "Spark": .1})},
            {"role": "b", "n": 50, "exp": 1, "salary": 10, "share": pd.Series({"Spark": .8, "Kafka / streaming": .6})}]
    r = rank_roles(prof, ["SQL", "Python"])
    assert r[0]["role"] == "a" and r[0]["score"] > 0.9 and r[1]["score"] == 0.0
    steps = roadmap(r[0]["missing"].combine_first(pd.Series({"X": .5, "Y": .2, "Z": .06})).sort_values(ascending=False))
    assert [t[0][0] for t in steps] == ["1", "2", "3"], steps
    print("career ok")
