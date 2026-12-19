"""Career match: CV / form -> best-fitting roles and a skill roadmap, from the job-ad skill statistics.

Pure functions (no Streamlit) so they can be tested. Skill detection reuses analysis/skills.tsv, the same
regex dictionary that labelled the postings, so a CV is read with the same yardstick as the ads.
"""
import html
import re
import unicodedata
from pathlib import Path

import pandas as pd

SKILLS_TSV = Path(__file__).resolve().parents[1] / "analysis" / "skills.tsv"
TOP_K = 12          # a role is described by its K most-demanded skills
PHASES = [("1. Must-have (in ≥ 40% of ads)", 0.40), ("2. Important (15–40%)", 0.15), ("3. Nice-to-have (5–15%)", 0.05)]


def skill_groups():
    """skill -> group key (e.g. 'bi_viz') from the same dictionary."""
    t = pd.read_csv(SKILLS_TSV, sep="\t")
    return dict(zip(t.skill, t.group))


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


def milestones(profile, have, steps):
    """Skill match after finishing each phase: [(before, after), ...] aligned with steps."""
    have, out = set(have), []
    for _, part in steps:
        before = rank_roles([profile], have)[0]["score"]
        have |= set(part.index)
        out.append((before, rank_roles([profile], have)[0]["score"]))
    return out


# Categorical slots 1-8 of the dataviz reference palette; a group's colour is fixed by its position in
# LANE_ORDER (never by rank), groups past the 8th share neutral grey. Lane names are always printed.
LANE_COLORS = ["#ffaa33", "#5ca4d6", "#46b87b", "#e08e45", "#c973b8", "#3ea89c", "#8f7ce6", "#e05a47"]
LANE_ORDER = ["programming", "database", "bi_viz", "spreadsheet", "web_product_analytics", "statistics",
              "ml_ai", "data_engineering", "big_data", "cloud", "quant_risk"]
PHASE_HEAD = ["#26221d", "#593e1b", "#9e671e", "#ffaa33"]  # obsidian -> amber progression: later phase = deeper skills


def _lane_color(group):
    i = LANE_ORDER.index(group) if group in LANE_ORDER else 99
    return LANE_COLORS[i] if i < len(LANE_COLORS) else "#8a8984"


def _ink(bg):
    r, g, b = (int(bg[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return "#191919" if 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] > 0.3 else "#ffffff"


def gantt_html(matched, steps, marks, group_of, group_label, hints=None):
    """Swimlane roadmap: columns = You have + phases, rows = skill groups, bars = skills.
    Returns self-contained HTML (all text escaped). `hints`: optional {skill: tooltip text}."""
    e, hints = html.escape, hints or {}
    cols = [("You have", "already covered", PHASE_HEAD[0], [(k, v) for k, v in matched.items()])]
    for (title, part), c in zip(steps, PHASE_HEAD[1:]):
        name, _, note = title.partition(" (")
        cols.append((name.split(". ", 1)[-1], note.rstrip(")"), c, [(k, v) for k, v in part.items()]))
    lanes = sorted({group_of.get(k, "other") for _, _, _, items in cols for k, _ in items},
                   key=lambda g: LANE_ORDER.index(g) if g in LANE_ORDER else 99)
    n = len(cols)
    out = ['<style>.rm{overflow-x:auto;font:13px/1.35 "Manrope",sans-serif;background:#141311;border:1px solid #26231f;border-radius:10px;padding:12px;color:#faf7f2}'
           f'.rm .g{{display:grid;grid-template-columns:150px repeat({n},minmax(150px,1fr));gap:4px;min-width:{150 + 160 * n}px}}'
           '.rm .h{padding:9px 8px;text-align:center;font-weight:600;border-radius:6px;border:1px solid rgba(255,255,255,0.06)}'
           '.rm .h small{display:block;font-weight:400;opacity:.88}'
           '.rm .l{padding:8px 10px;font-weight:600;font-size:12px;border-radius:6px;display:flex;align-items:center}'
           '.rm .l.ms{background:#201e1b;color:#a69f94;border:1px solid #26231f}'
           '.rm .c{background:#1b1916;border:1px solid #26231f;border-radius:6px;padding:5px;display:flex;flex-direction:column;gap:4px;min-height:38px}'
           '.rm .b{padding:6px 9px;border-radius:5px;display:flex;justify-content:space-between;gap:8px;font-weight:600;font-size:12.5px}'
           '.rm .b i{font-style:normal;opacity:.85}.rm .have span::before{content:"\\2713  "}'
           '.rm .m{background:#181715;border:1px solid #26231f;border-radius:6px;color:#a69f94;font-size:12px;text-align:center;padding:7px 4px;display:flex;align-items:center;justify-content:center;gap:4px}'
           '.rm .m b{color:#ffd580}'
           '</style><div class="rm" role="table" aria-label="Skill roadmap"><div class="g">',
           '<div></div>'] + [f'<div class="h" style="background:{c};color:{_ink(c)}">{e(t)}<small>{e(s)}</small></div>'
                             for t, s, c, _ in cols]
    out.append('<div class="l ms">Milestone</div><div class="m">your starting point</div>')
    out += [f'<div class="m">★ match {a:.0%} → <b>{b:.0%}</b></div>' for a, b in marks]
    for g in lanes:
        color = _lane_color(g)
        out.append(f'<div class="l" style="background:{color};color:{_ink(color)}">{e(group_label.get(g, g))}</div>')
        for ci, (_, _, _, items) in enumerate(cols):
            bars = "".join(
                f'<div class="b{" have" if ci == 0 else ""}" style="background:{color};color:{_ink(color)}" '
                f'title="{e(hints.get(k, f"Named in {v:.0%} of these ads"))}"><span>{e(k)}</span><i>{v:.0%}</i></div>'
                for k, v in items if group_of.get(k, "other") == g)
            out.append(f'<div class="c">{bars}</div>')
    out.append("</div></div>")
    return "".join(out)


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
    mk = milestones(r[1], ["Spark"], [("p", pd.Series({"Kafka / streaming": .6}))])
    assert mk[0][1] > mk[0][0], mk
    page = gantt_html(pd.Series({"SQL": .9}), [("1. Must-have (in ≥ 40% of ads)", pd.Series({"<script>x": .5}))],
                      [(0.1, 0.5)], {"SQL": "database", "<script>x": "ml_ai"}, {"database": "DB", "ml_ai": "ML"})
    assert "<script>" not in page and "&lt;script&gt;x" in page and "0.1" not in page and "10% → <b>50%</b>" in page
    print("career ok")
