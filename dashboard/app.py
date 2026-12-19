"""CareerMapVN dashboard: data roles and data skills in Vietnamese job ads.

Run locally:  streamlit run dashboard/app.py
Data: dashboard/data_jobs.csv.gz, market_by_province.csv, market_by_category.csv (written by `make export`) and
vn_provinces.geojson (34 provinces after the 2025 merger, simplified from
thanglequoc/vietnamese-provinces-database, MIT; includes Hoàng Sa and Trường Sa).
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import statsmodels.formula.api as smf
import streamlit as st

import career
import llm

HERE = Path(__file__).parent
REPO = "https://github.com/Cuki2910/CareerMapVN"
MIN_N = 30          # smallest group shown in comparisons / kept as its own model level
SEED = 2010

ROLE = {
    "da_bi": "Data / BI analyst", "ds_ml_ai": "Data scientist / ML-AI engineer", "de": "Data engineer",
    "ba": "Business analyst", "dba_governance": "DBA / data governance", "quant_risk": "Quant / risk modelling",
    "software_it": "Software & IT", "marketing_digital": "Marketing & digital", "finance_accounting": "Finance & accounting",
    "operations_supply_chain": "Operations & supply chain", "sales_business": "Sales & business",
    "hr_admin": "HR & admin", "research_education": "Research & education",
    "engineering_manufacturing": "Engineering & manufacturing", "ai_applied": "Applied AI (content, AI trainer)",
    "other": "Other",
}
DOMAIN = {
    "banking_finance_insurance": "Banking, finance & insurance", "ecommerce_retail_fmcg": "E-commerce, retail & FMCG",
    "tech_software_telecom": "Tech, software & telecom", "manufacturing_industrial": "Manufacturing & industrial",
    "logistics_transport": "Logistics & transport", "real_estate_construction": "Real estate & construction",
    "healthcare_pharma": "Healthcare & pharma", "education": "Education", "media_marketing_agency": "Media & agencies",
    "consulting_outsourcing_services": "Consulting & outsourcing", "energy_agriculture": "Energy & agriculture",
    "hospitality_tourism": "Hospitality & tourism", "public_sector": "Public sector", "other": "Other",
    "unknown": "Unknown",
}
CATEGORY = {  # job category, VietJobs only (same names as scripts/skills_by_category.ipynb)
    "công_nghệ_thông_tin_kỹ_thuật_số": "IT & digital technology",
    "marketing_truyền_thông_quảng_cáo_nội_dung": "Marketing, media & content",
    "tài_chính_kế_toán_ngân_hàng_bảo_hiểm": "Finance, accounting, banking & insurance",
    "nhân_sự_hành_chính_pháp_chế_tư_vấn": "HR, admin, legal & consulting",
    "giáo_dục_đào_tạo_nghiên_cứu": "Education, training & research",
    "logistics_vận_tải_chuỗi_cung_ứng": "Logistics, transport & supply chain",
    "thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí": "Design, arts, entertainment & press",
    "kỹ_thuật_điện_điện_tử_viễn_thông": "Electrical, electronics & telecom",
    "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng": "Sales & customer service",
    "sản_xuất_lao_động_phổ_thông_cơ_khí": "Production, manual work & mechanics",
    "nông_nghiệp_năng_lượng_môi_trường": "Agriculture, energy & environment",
    "ngôn_ngữ_dịch_thuật": "Languages & translation",
    "xây_dựng_kiến_trúc_bất_động_sản": "Construction, architecture & real estate",
    "du_lịch_nhà_hàng_khách_sạn_dịch_vụ": "Tourism, restaurants, hotels & services",
    "y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học": "Healthcare, pharma & biotech",
    "nhóm_nghề_khác": "Other jobs",
}
GROUP = {
    "grp_database": "Databases (SQL, NoSQL, data modelling)", "grp_programming": "Programming (Python, R, Scala)",
    "grp_bi_viz": "BI & dashboards (Power BI, Tableau, Looker)", "grp_spreadsheet": "Spreadsheets (Excel, VBA)",
    "grp_web_product_analytics": "Web/product analytics (GA4, A/B tests)",
    "grp_statistics": "Statistics (SPSS, regression, forecasting)", "grp_ml_ai": "ML / AI (scikit-learn, PyTorch, LLMs)",
    "grp_big_data": "Big data (Spark, Hadoop, Kafka)", "grp_data_engineering": "Data engineering (ETL, Airflow, DWH)",
    "grp_cloud": "Cloud (AWS, GCP, Azure)", "grp_quant_risk": "Quant & risk models",
}
TIER = {"A": "Data role", "B": "Data-skill job"}
TIER_COLOR = {"Data role": "#2a78d6", "Data-skill job": "#eb6834"}
HUB_COLOR = {"Hà Nội": "#4a3aa7", "Hồ Chí Minh": "#1baf7a", "Other provinces": "#cfcec8"}
SEQ = ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]
ALL = "All of Vietnam"
NO_DATA = "#ecebe6"
SOURCES = {"vietjobs": "VietJobs (Jul–Oct 2025)", "topcv_crawl": "TopCV crawl (Nov 2026)"}
NOT_CONCRETE = {"sk_Excel", "sk_Google Sheets", "sk_Data analysis (generic)"}
GRID = "#e6e5e0"
# Locations the pipeline could not map to a province (same fix as scripts/Q1.ipynb).
FIX_PROVINCE = {"ho chi minh city": ("Hồ Chí Minh", "Hồ Chí Minh"), "ngọc lặc": ("Thanh Hóa", "Miền Bắc"),
                "cái răng": ("Cần Thơ", "Miền Nam")}
AI_PER_SESSION = 4
SAMPLE_CV = """Nguyễn Văn A - Business Intelligence Analyst
Kinh nghiệm: 2 năm tại một công ty thương mại điện tử.
- Viết truy vấn SQL (PostgreSQL) và Python (pandas) để làm sạch dữ liệu bán hàng.
- Xây dựng dashboard bằng Power BI cho ban giám đốc, báo cáo doanh thu hàng tuần bằng Excel nâng cao (VBA).
- Phân tích A/B test cho chiến dịch khuyến mãi; dùng Google Analytics theo dõi hành vi khách hàng.
Học vấn: Cử nhân Kinh tế, môn Thống kê ứng dụng."""

st.set_page_config(page_title="CareerMapVN", page_icon="📊", layout="wide")


# ---------- data ----------
@st.cache_data
def load():
    df = pd.read_csv(HERE / "data_jobs.csv.gz", dtype={"id": str})
    skills = [c for c in df.columns if c.startswith("sk_")]
    for place, (prov, region) in FIX_PROVINCE.items():
        df.loc[df.provinces.isna() & df.location.str.lower().str.strip().eq(place), ["provinces", "regions"]] = prov, region
    # Same rule as scripts/Q1.ipynb; a missing country is always a Vietnamese province.
    df["country"] = df.country.fillna("Việt Nam")
    df["abroad"] = df.country.ne("Việt Nam") | df.provinces.eq("Nước ngoài")
    df["region_list"] = df.regions.fillna("").map(lambda s: [r for r in s.split("; ") if r])
    df["province_list"] = df.provinces.fillna("").map(lambda s: [p for p in s.split("; ") if p])
    df["tier_label"] = df.tier.map(TIER)
    df["role_label"] = df.role.map(ROLE).fillna(df.role)
    df["domain_label"] = df.domain.map(DOMAIN).fillna(df.domain)
    df["category_label"] = df.category.map(CATEGORY)
    df["source_label"] = df.source.map(SOURCES)
    # VietJobs writes negotiable pay as "0.0 triệu"; show it as the portal does.
    df["salary"] = df.salary.where(df.salary_avg.notna() | ~df.salary.fillna("").str.match(r"^0(\.0)? triệu$"),
                                   "Thoả thuận")
    names = np.array([s[3:] for s in skills])
    df["skill_list"] = [", ".join(names[row == 1]) for row in df[skills].to_numpy()]
    market = pd.read_csv(HERE / "market_by_province.csv")
    categories = pd.read_csv(HERE / "market_by_category.csv")
    geo = json.loads((HERE / "vn_provinces.geojson").read_text(encoding="utf-8"))
    return df, market, categories, skills, geo


def region3(regions):
    vn = [r for r in regions if r != "Nước ngoài"]
    if not vn:
        return None
    return "Hà Nội" if "Hà Nội" in vn else "Hồ Chí Minh" if "Hồ Chí Minh" in vn else "Other Vietnam"


def wilson(k, n, z=1.96):
    p = k / n
    centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    return centre - half, centre + half


def salary_rows(df):
    """Disclosed, plausible monthly salaries for jobs in Vietnam."""
    out = df[df.salary_avg.between(1, 200)].copy()
    out["region3"] = out.region_list.map(region3)
    return out[out.region3.notna()]


@st.cache_resource
def salary_model(_df):
    """Log-salary OLS on all disclosed salaries; returns fit, training rows, 5-fold CV MAE."""
    d = salary_rows(_df)
    d["exp"] = d.experience_years.clip(upper=10)
    d["role_m"] = d.role.where(d.role.map(d.role.value_counts()) >= MIN_N, "other")
    d["domain_m"] = d.domain.where(d.domain.map(d.domain.value_counts()) >= MIN_N, "other")
    d["y"] = np.log(d.salary_avg)
    groups = [g for g in GROUP if g in d.columns]
    formula = ("y ~ C(role_m) + C(region3) + exp + I(exp ** 2) + C(domain_m) + C(source) + " + " + ".join(groups))
    folds = np.random.default_rng(SEED).integers(0, 5, len(d))
    errors = []
    for k in range(5):
        part = smf.ols(formula, d[folds != k]).fit()
        test = d[folds == k]
        errors.append(np.abs(np.exp(part.predict(test)) - test.salary_avg))
    return smf.ols(formula, d).fit(), d, groups, float(pd.concat(errors).mean())


# ---------- chart helpers ----------
def style(fig, height=None):
    fig.update_layout(margin=dict(l=8, r=8, t=56, b=8), font=dict(size=13), legend_title_text="",
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", hoverlabel=dict(font_size=13),
                      title_font_size=16, **({"height": height} if height else {}))
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def show(fig, table, key, height=None):
    st.plotly_chart(style(fig, height), width="stretch", key=key)
    with st.expander("Table view"):
        st.dataframe(table, hide_index=True, width="stretch")


def share_bars(t, title, key, axis):
    """Horizontal share bars with a Wilson 95% CI; t is indexed by group with columns n (hits) and total."""
    t = t.assign(share=t.n / t.total).sort_values("share")
    t["ci_low"], t["ci_high"] = wilson(t.n, t.total)
    fig = px.bar(t, x="share", y=t.index, orientation="h", title=title, labels={"share": axis},
                 error_x=t.ci_high - t.share, error_x_minus=t.share - t.ci_low, custom_data=["n", "total"])
    fig.update_traces(marker_color="#2a78d6", error_x_color="#52514e", error_x_thickness=1,
                      hovertemplate="%{y}: %{x:.1%}<br>%{customdata[0]:,} of %{customdata[1]:,} postings<extra></extra>")
    fig.update_xaxes(tickformat=".0%", rangemode="tozero")
    fig.update_yaxes(title="")
    show(fig, t.iloc[::-1].rename(columns={"n": "postings"}).reset_index(names="group").round(4), key,
         height=30 * len(t) + 130)


def million(x):
    return f"{x:,.1f}M ₫"


# ---------- filters ----------
everywhere, market, market_cat, SKILLS, GEO = load()
df = everywhere[~everywhere.abroad]  # every statistic is about Vietnam; jobs abroad only appear in Explore postings
PROVINCES = sorted(f["id"] for f in GEO["features"])
st.session_state.setdefault("province", ALL)


def pick_province():
    """Map click: select that province, or clear when the selected one is clicked again."""
    points = st.session_state["vn_map"].selection.points
    if not points:
        return
    name = points[0].get("location") or points[0].get("customdata")
    name = name[0] if isinstance(name, list) else name
    if name in PROVINCES:
        st.session_state.province = ALL if name == st.session_state.province else name


def clear_province():
    st.session_state.province = ALL


st.title("CareerMapVN: data skills in Vietnamese job ads")
st.caption(f"{len(df):,} postings in Vietnam that are data roles or require concrete data skills, from "
           f"{df.source.eq('vietjobs').sum():,} VietJobs ads (2025) and {df.source.eq('topcv_crawl').sum():,} "
           f"TopCV ads (2026). Click a province on the map to focus the dashboard on it. "
           f"{everywhere.abroad.sum()} jobs abroad are listed under Explore postings only. "
           f"[Code & data]({REPO})")

with st.sidebar:
    st.header("Filters")
    st.selectbox("Province", [ALL] + PROVINCES, key="province", help="Or click a province on the map.")
    tiers = st.multiselect("Posting type", list(TIER.values()), default=list(TIER.values()),
                           help="Data role = the job is a data job. Data-skill job = another occupation whose "
                                "ad names a concrete data skill (SQL, Power BI, GA4, statistics, advanced Excel…).")
    role_opts = sorted(df[df.tier_label.isin(tiers)].role_label.unique())
    roles = st.multiselect("Role", role_opts, placeholder="All roles")
    domains = st.multiselect("Company industry", sorted(df.domain_label.unique()), placeholder="All industries")
    sources = st.multiselect("Source", list(SOURCES.values()), default=list(SOURCES.values()))
    exp_range = st.slider("Required experience (years)", 0, 10, (0, 10), help="10 means 10 or more.")
    must = st.multiselect("Must require all of these skills", sorted(s[3:] for s in SKILLS), placeholder="Any skills")

# `base` = every filter except province (drives the map); `f` = base narrowed to the selected province.
def apply_filters(d):
    d = d[d.tier_label.isin(tiers) & d.source_label.isin(sources)
          & d.experience_years.fillna(0).clip(upper=10).between(*exp_range)]
    if roles:
        d = d[d.role_label.isin(roles)]
    if domains:
        d = d[d.domain_label.isin(domains)]
    for s in must:
        d = d[d[f"sk_{s}"] == 1]
    return d


base = apply_filters(df)
if base.empty:
    st.warning("No postings match these filters. Remove a filter in the sidebar.")
    st.stop()

province = st.session_state.province
f = base if province == ALL else base[base.province_list.map(lambda p: province in p)]
scope = province if province != ALL else "Vietnam"

sal = salary_rows(f)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric(f"Postings · {scope}", f"{len(f):,}")
c2.metric("Data roles", f"{(f.tier == 'A').sum():,}")
c3.metric("Median advertised salary", million(sal.salary_avg.median()) if len(sal) else "–",
          help="Midpoint of the advertised range, million VND per month.")
c4.metric("Salary disclosed", f"{len(sal) / len(f):.0%}" if len(f) else "–",
          help="Others say 'Thoả thuận' (negotiable).")
c5.metric("Median skills per ad", f"{f.skill_count.median():.0f}" if len(f) else "–")

map_tab, overview, skills_tab, salary_tab, estimator, matcher, explore, about = st.tabs(
    ["Map", "Roles & industries", "Skills", "Salary", "Salary estimator", "Career match", "Explore postings",
     "About the data"])

# ---------- map ----------
CONCRETE = [s for s in SKILLS if s not in NOT_CONCRETE]


def province_table(data, metric, skill):
    """One row per province: postings, all ads, share, chosen skill share, median salary."""
    ex = data.explode("province_list")
    ex = ex[ex.province_list.isin(PROVINCES)]
    by = ex.groupby("province_list")
    denom = market[market.source.isin([k for k, v in SOURCES.items() if v in sources])] \
        .groupby("province").n_postings.sum()
    t = pd.DataFrame(index=pd.Index(PROVINCES, name="province"))
    t["postings"] = by.size().reindex(t.index).fillna(0).astype(int)
    t["all_ads"] = denom.reindex(t.index).fillna(0).astype(int)
    t["share_of_all_ads"] = t.postings / t.all_ads.where(t.all_ads > 0)
    sal_ex = ex[ex.salary_avg.between(1, 200)].groupby("province_list").salary_avg
    t["median_salary"] = sal_ex.median().reindex(t.index)
    t["salary_n"] = sal_ex.size().reindex(t.index).fillna(0).astype(int)
    t[f"share_{skill}"] = by[f"sk_{skill}"].mean().reindex(t.index)
    return t


METRICS = {
    "Share of all job ads": ("share_of_all_ads", ".1%"),
    "Number of postings": ("postings", ",d"),
    "Share requiring a skill": (None, ".0%"),
    "Median advertised salary": ("median_salary", ".1f"),
}

with map_tab:
    left, right = st.columns([3, 2], gap="large")
    with left:
        m1, m2 = st.columns(2)
        metric = m1.selectbox("Colour provinces by", list(METRICS),
                              help="Share of all job ads = matching postings ÷ all deduplicated ads in that "
                                   "province (selected sources). It removes the effect of market size.")
        skill = m2.selectbox("Skill", [s[3:] for s in CONCRETE], index=[s[3:] for s in CONCRETE].index("SQL"),
                             disabled=metric != "Share requiring a skill")
        col, fmt = METRICS[metric]
        col = col or f"share_{skill}"
        t = province_table(base, metric, skill)
        has = t[col].notna() & (t.postings > 0)
        z = np.log10(t.loc[has, col]) if col == "postings" else t.loc[has, col]

        hover = ("<b>%{location}</b><br>" + metric + ": %{customdata[0]}<br>"
                 "Matching postings: %{customdata[1]:,}<br>All ads in province: %{customdata[2]:,}"
                 "<extra></extra>")
        shown = t.loc[has, col].map(lambda v: f"{v:{fmt}}" + (" M ₫" if col == "median_salary" else ""))
        fig = go.Figure()
        fig.add_trace(go.Choropleth(  # every province, so ones without data still show (in grey)
            geojson=GEO, locations=PROVINCES, z=[0] * len(PROVINCES), showscale=False,
            colorscale=[[0, NO_DATA], [1, NO_DATA]], marker_line_color="#ffffff", marker_line_width=0.6,
            customdata=np.c_[["no matching postings"] * len(t), t.postings, t.all_ads],
            hovertemplate=hover))
        colorbar = dict(title="", thickness=12, len=0.6, tickformat=fmt if col != "postings" else None)
        if col == "postings":
            top = int(np.ceil(z.max())) if len(z) else 1
            colorbar.update(tickvals=list(range(top + 1)), ticktext=[f"{10 ** i:,}" for i in range(top + 1)])
        fig.add_trace(go.Choropleth(
            geojson=GEO, locations=t.index[has], z=z, colorscale=SEQ, marker_line_color="#ffffff",
            marker_line_width=0.6, colorbar=colorbar,
            customdata=np.c_[shown, t.postings[has], t.all_ads[has]], hovertemplate=hover))
        if province != ALL:  # outline the selected province
            fig.add_trace(go.Choropleth(
                geojson=GEO, locations=[province], z=[0], showscale=False, hoverinfo="skip",
                colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                marker_line_color="#0b0b0b", marker_line_width=2.5))
        fig.update_geos(fitbounds="locations", visible=False, projection_type="mercator")
        fig.update_layout(height=660, margin=dict(l=0, r=0, t=8, b=0), dragmode=False,
                          paper_bgcolor="rgba(0,0,0,0)", geo_bgcolor="rgba(0,0,0,0)",
                          hoverlabel=dict(font_size=13), clickmode="event+select")
        st.plotly_chart(fig, width="stretch", key="vn_map", on_select=pick_province, selection_mode="points",
                        config={"scrollZoom": False, "displayModeBar": False})
        st.caption("Grey = no matching postings. Ads listing several provinces count in each. "
                   + ("Colour is on a log scale. " if col == "postings" else "")
                   + "Hoàng Sa (Đà Nẵng) and Trường Sa (Khánh Hòa) are part of Vietnam's territory.")
        with st.expander("Table view: all provinces"):
            st.dataframe(t.reset_index().sort_values(col, ascending=False, na_position="last"),
                         hide_index=True, width="stretch",
                         column_config={"share_of_all_ads": st.column_config.NumberColumn(format="percent"),
                                        f"share_{skill}": st.column_config.NumberColumn(format="percent"),
                                        "median_salary": st.column_config.NumberColumn(format="%.1f")})

    with right:
        st.subheader(province if province != ALL else ALL)
        if province != ALL:
            st.button("Show all of Vietnam", on_click=clear_province, icon=":material/close:")
        if f.empty:
            st.info("No postings in this province match the filters.")
        else:
            nat_share = len(base) / t.all_ads.sum()
            row_share = t.loc[province, "share_of_all_ads"] if province != ALL else nat_share
            nat_sal = salary_rows(base).salary_avg.median()
            k1, k2 = st.columns(2)
            k1.metric("Share of all job ads", f"{row_share:.1%}",
                      delta=f"{(row_share - nat_share) * 100:+.1f} pts vs Vietnam" if province != ALL else None,
                      delta_color="off")
            if len(sal):
                k2.metric("Median salary", million(sal.salary_avg.median()),
                          delta=f"{sal.salary_avg.median() - nat_sal:+.1f}M vs Vietnam" if province != ALL else None,
                          delta_color="off", help=f"{len(sal):,} postings with a disclosed salary.")

            prof = pd.DataFrame({"here": f[CONCRETE].mean(), "vietnam": base[CONCRETE].mean()})
            prof = prof.sort_values("here", ascending=False).head(10).iloc[::-1]
            prof.index = [s[3:] for s in prof.index]
            fig = go.Figure()
            fig.add_bar(x=prof.here, y=prof.index, orientation="h", name=scope, marker_color="#2a78d6",
                        hovertemplate="%{y}: %{x:.0%}<extra>" + scope + "</extra>")
            if province != ALL:
                fig.add_scatter(x=prof.vietnam, y=prof.index, mode="markers", name="Vietnam",
                                marker=dict(symbol="line-ns", size=16, line=dict(width=3, color="#0b0b0b")),
                                hovertemplate="%{y}: %{x:.0%}<extra>Vietnam</extra>")
            fig.update_xaxes(tickformat=".0%")
            fig.update_layout(title=f"Top skills in {scope}" + (" vs Vietnam (black tick)" if province != ALL else ""),
                              legend=dict(orientation="h", y=-0.15))
            show(fig, prof.reset_index(names="skill").round(3), "prov_skills", height=400)

            mix = f.role_label.value_counts().head(8).iloc[::-1]
            fig = px.bar(x=mix.values, y=mix.index, orientation="h", text=mix.values,
                         title=f"Most common roles in {scope}", labels={"x": "Postings", "y": ""})
            fig.update_traces(marker_color="#2a78d6", textposition="outside", cliponaxis=False)
            show(fig, mix.rename_axis("role").rename("postings").reset_index().iloc[::-1], "prov_roles", height=340)
            st.caption(f"Based on {len(f):,} postings. Small provinces have few ads, so read their shares "
                       "with care.")

    st.subheader("Which roles are concentrated where?")
    hubs = base.explode("province_list", ignore_index=True)
    hubs = hubs[hubs.province_list.isin(PROVINCES)]
    hubs["hub"] = hubs.province_list.where(hubs.province_list.isin(["Hà Nội", "Hồ Chí Minh"]), "Other provinces")
    in_big2 = hubs.hub.ne("Other provinces").groupby(hubs.tier_label).agg(["mean", "size"])
    st.write(f"Hà Nội and Hồ Chí Minh hold **{hubs.hub.ne('Other provinces').mean():.0%}** of matching postings ("
             + ", ".join(f"{in_big2['mean'][k]:.0%} of {k.lower()}s" for k in TIER.values() if k in in_big2.index) + ").")
    kind = st.radio("Show", [k for k in TIER.values() if k in in_big2.index], horizontal=True, key="hub_kind")
    split = pd.crosstab(hubs.role_label[hubs.tier_label == kind], hubs.hub[hubs.tier_label == kind]) \
        .reindex(columns=list(HUB_COLOR), fill_value=0)
    split = split[split.sum(axis=1) >= 10]
    split = split.loc[split.sum(axis=1).sort_values().index]
    if split.empty:
        st.info("No role has 10 or more matching postings.")
    else:
        n = split.sum(axis=1)
        fig = go.Figure()
        for hub, colour in HUB_COLOR.items():
            share = split[hub] / n
            fig.add_bar(x=share, y=[f"{r} (n={n[r]})" for r in split.index], orientation="h", name=hub,
                        marker=dict(color=colour, line=dict(color="#ffffff", width=2)), customdata=split[hub],
                        text=[f"{v:.0%}" if v >= 0.06 else "" for v in share], textposition="inside", textangle=0,
                        insidetextanchor="middle", textfont_color="#ffffff" if hub == "Hà Nội" else "#191919",
                        hovertemplate="%{y}<br>" + hub + ": %{x:.0%} (%{customdata:,} postings)<extra></extra>")
        fig.update_layout(barmode="stack", title=f"Where each role is hired: {kind.lower()}s",
                          legend=dict(orientation="h", y=-0.12, x=0, traceorder="normal"))
        fig.update_xaxes(tickformat=".0%", range=[0, 1.01])
        show(fig, split.iloc[::-1].reset_index(names="role"), "role_hubs", height=34 * len(split) + 150)
        st.caption("Compares all of Vietnam, so it ignores the selected province but follows the other filters. An ad "
                   "listing several provinces counts in each. Roles with fewer than 10 postings are hidden.")

if f.empty:
    for tab in (overview, skills_tab, salary_tab, estimator, explore):
        tab.info("No postings in this province match the filters.")
    st.stop()

# ---------- roles & industries ----------
with overview:
    roles_t = f.groupby(["tier_label", "role_label"]).size().rename("postings").reset_index() \
        .sort_values("postings")
    fig = px.bar(roles_t, x="postings", y="role_label", color="tier_label", orientation="h", text="postings",
                 color_discrete_map=TIER_COLOR, title=f"Postings by role · {scope}",
                 labels={"role_label": "", "postings": "Postings", "tier_label": "Type"})
    fig.update_traces(textposition="outside", cliponaxis=False)
    show(fig, roles_t.rename(columns={"tier_label": "type", "role_label": "role"}), "roles",
         height=max(360, 28 * len(roles_t) + 120))

    dom_t = f.groupby(["domain_label", "tier_label"]).size().rename("postings").reset_index()
    order = dom_t.groupby("domain_label").postings.sum().sort_values().index
    fig = px.bar(dom_t, x="postings", y="domain_label", color="tier_label", orientation="h",
                 category_orders={"domain_label": list(order)}, color_discrete_map=TIER_COLOR,
                 title=f"Postings by hiring company's industry · {scope}",
                 labels={"domain_label": "", "postings": "Postings"})
    show(fig, dom_t.rename(columns={"domain_label": "industry", "tier_label": "type"}), "domains",
         height=max(360, 26 * len(order) + 120))

    known = f[~f.domain.isin(["unknown", "other"])]
    ind = known.groupby("domain_label").tier.agg(n=lambda s: (s == "A").sum(), total="size")
    ind = ind[ind.total >= MIN_N]
    if len(tiers) == 2 and len(ind) >= 2:
        share_bars(ind, f"Which industries hire for data roles, not just data skills? · {scope}", "data_role_share",
                   "Share of data-related postings that are data roles (95% CI)")
        st.caption(f"Industries with fewer than {MIN_N} matching postings, or unknown, are hidden.")

    st.subheader("How common are data-related jobs in each job category?")
    only_a = st.radio("Count", ["Data roles and data-skill jobs", "Data roles only"], horizontal=True) == "Data roles only"
    vj = df[df.category_label.notna()]
    cat = market_cat.assign(category=market_cat.category.map(CATEGORY)).set_index("category") \
        .rename(columns={"n_postings": "total"})
    cat["n"] = (vj[vj.tier == "A"] if only_a else vj).category_label.value_counts().reindex(cat.index).fillna(0).astype(int)
    st.write(f"Across all categories, **{cat.n.sum() / cat.total.sum():.1%}** of job ads are "
             + ("data roles." if only_a else "data-related."))
    share_bars(cat, "Share of all job ads in the category that are " + ("data roles" if only_a else "data-related"),
               "category_share", "Share of all job ads in the category (95% CI)")
    st.caption("All of Vietnam, VietJobs ads only (Jul–Oct 2025); TopCV ads have no job category. This chart ignores the "
               "sidebar filters." + ("" if only_a else " Shares are probably too low, above all in marketing, where "
                                     "our keyword filter misses the most data-skill jobs."))

# ---------- skills ----------
with skills_tab:
    concrete = st.toggle("Hide generic skills (plain Excel, Google Sheets, 'data analysis')", value=True)
    pool = [s for s in SKILLS if not (concrete and s in NOT_CONCRETE)]
    top_n = st.slider("Number of skills", 5, 30, 15)
    k = f[pool].sum().sort_values(ascending=False).head(top_n)
    lo, hi = wilson(k.values, len(f))
    sk_t = pd.DataFrame({"skill": [s[3:] for s in k.index], "postings": k.values, "share": k.values / len(f),
                         "ci_low": lo, "ci_high": hi}).iloc[::-1]
    fig = px.bar(sk_t, x="share", y="skill", orientation="h", text=sk_t.share.map("{:.0%}".format),
                 error_x=sk_t.ci_high - sk_t.share, error_x_minus=sk_t.share - sk_t.ci_low,
                 hover_data={"postings": True, "share": ":.1%"},
                 title=f"Most requested skills ({len(f):,} postings, 95% CI)", labels={"share": "Share of postings",
                                                                                         "skill": ""})
    fig.update_traces(marker_color="#2a78d6", textposition="inside", insidetextanchor="start",
                      textfont_color="#ffffff", error_x_color="#52514e", error_x_thickness=1)
    fig.update_xaxes(tickformat=".0%")
    show(fig, sk_t.iloc[::-1].round(3), "top_skills", height=28 * top_n + 140)

    st.subheader("Compare skill demand across groups")
    dims = {"Region": "region3", "Posting type": "tier_label", "Role": "role_label",
            "Company industry": "domain_label", "Job category": "category_label", "Source": "source_label"}
    dim = st.selectbox("Compare by", list(dims), index=0)
    g = f.copy()
    if dim == "Region":
        g = g.explode("region_list")
        g["region3"] = g.region_list.where(g.region_list.isin(["Hà Nội", "Hồ Chí Minh"]), "Other Vietnam")
        g = g[g.region_list.notna() & (g.region_list != "Nước ngoài")]
    elif dim == "Company industry":
        g = g[g.domain != "unknown"]
    col = dims[dim]
    sizes = g.groupby(col).size()
    keep = sizes[sizes >= MIN_N].index
    if len(keep) < 2:
        st.info(f"Need at least two groups with {MIN_N}+ postings to compare. Loosen the filters.")
    else:
        g = g[g[col].isin(keep)]
        top = g[pool].mean().sort_values(ascending=False).head(15).index
        heat = g.groupby(col)[list(top)].mean().T
        heat.index = [s[3:] for s in heat.index]
        heat.columns = [f"{c} (n={sizes[c]})" for c in heat.columns]
        st.write(f"Share of postings requiring each skill, by {dim.lower()}:")
        fig = px.imshow(heat.T, text_auto=".0%", aspect="auto", color_continuous_scale=SEQ, zmin=0,
                        labels=dict(color="Share", x="", y=""))
        fig.update_coloraxes(colorbar_tickformat=".0%")
        fig.update_xaxes(side="top", tickangle=-35)
        show(fig, heat.reset_index(names="skill").round(3), "heat", height=40 * len(keep) + 180)
        st.caption(f"Groups with fewer than {MIN_N} postings are hidden. Shares are descriptive; "
                   "differences between small groups can be noise."
                   + (" Job categories cover VietJobs ads only." if dim == "Job category" else ""))
    if dim == "Company industry":
        mk = df[(df.role == "marketing_digital") & ~df.domain.isin(["unknown", "other"])]
        mk = mk[mk.domain.map(mk.domain.value_counts()) >= 20].groupby("domain_label")
        gaps = []
        for s in ("A/B testing", "LLM / GenAI"):
            v = mk[f"sk_{s}"].mean()
            gaps.append(f"{s} is named in {v.max():.0%} of their ads in {v.idxmax()} but {v.min():.0%} in {v.idxmin()}")
        st.info("**For digital marketers, the industry matters.** " + "; ".join(gaps)
                + ". (All of Vietnam. Some of these industries have only about 20 such ads, so treat the figures as rough.)")

    who = f[~f.domain.isin(["unknown", "tech_software_telecom"])]
    common = f.loc[f.domain != "unknown", CONCRETE].mean().nlargest(12).index
    common = [s for s in common if who[s].sum() >= MIN_N]
    if common and who.role.nunique() > 1:
        st.subheader("Who asks for each skill?")
        rows = []
        for s in common:
            counts = who.role_label[who[s] == 1].value_counts()
            rows.append({"skill": f"{s[3:]} (n={counts.sum()})", "role": counts.index[0], "share": counts.iloc[0] / counts.sum()})
        own = pd.DataFrame(rows).sort_values("share")
        fig = go.Figure()
        fig.add_bar(x=own.share, y=own.skill, orientation="h", name="Most common role", marker_color="#2a78d6",
                    customdata=own.role, hovertemplate="%{y}<br>%{customdata}: %{x:.0%}<extra></extra>",
                    text=own.share.map("{:.0%}".format), textposition="inside", insidetextanchor="start",
                    textfont_color="#ffffff")
        fig.add_bar(x=1 - own.share, y=own.skill, orientation="h", name="All other roles", marker_color=NO_DATA,
                    hovertemplate="%{y}<br>All other roles: %{x:.0%}<extra></extra>")
        fig.add_scatter(x=[1.01] * len(own), y=own.skill, mode="text", text=own.role, textposition="middle right",
                        hoverinfo="skip", showlegend=False)
        fig.update_layout(barmode="stack", title=f"The role that asks for each skill most often, outside tech · {scope}",
                          legend=dict(orientation="h", y=-0.1, x=0, traceorder="normal"))
        fig.update_xaxes(tickformat=".0%", range=[0, 1.35], tickvals=[0, .2, .4, .6, .8, 1])
        fig.update_yaxes(showgrid=False)  # grid lines would run through the role names
        show(fig, own.iloc[::-1].round(3), "skill_owner", height=34 * len(own) + 150)
        st.caption("A long bar means the skill mostly belongs to one job; a short bar means many jobs use it. Tech companies "
                   f"and unknown industries are left out, as are skills with fewer than {MIN_N} such postings.")

# ---------- salary ----------
with salary_tab:
    if len(sal) < 10:
        st.info("Fewer than 10 postings with a disclosed salary match the filters.")
    else:
        st.caption(f"{len(sal):,} postings with a disclosed salary range in Vietnam. Salary = midpoint of the "
                   "advertised range, million VND per month. Ads saying 'Thoả thuận' are not included.")
        counts = sal.role_label.value_counts()
        rs = sal[sal.role_label.isin(counts[counts >= 10].index)]
        order = rs.groupby("role_label").salary_avg.median().sort_values(ascending=False).index
        fig = px.box(rs, x="salary_avg", y="role_label", color="tier_label", points=False,
                     category_orders={"role_label": list(order)}, color_discrete_map=TIER_COLOR,
                     title="Advertised salary by role (roles with 10+ disclosed salaries)",
                     labels={"salary_avg": "Million VND / month", "role_label": ""})
        fig.update_xaxes(range=[0, min(100, rs.salary_avg.quantile(0.98) * 1.1)])
        tbl = rs.groupby(["tier_label", "role_label"]).salary_avg.describe()[["count", "25%", "50%", "75%"]] \
            .round(1).reset_index()
        show(fig, tbl, "sal_role", height=34 * len(order) + 140)

        left, right = st.columns(2)
        sal["exp_bucket"] = pd.cut(sal.experience_years.clip(upper=10), [-0.1, 0.5, 1, 2, 3, 5, 10],
                                   labels=["<6 mo", "1 yr", "2 yrs", "3 yrs", "4–5 yrs", "6+ yrs"])
        ex = sal.groupby(["exp_bucket", "tier_label"], observed=True).salary_avg.agg(["median", "count"]) \
            .reset_index()
        ex = ex[ex["count"] >= 5]
        fig = px.line(ex, x="exp_bucket", y="median", color="tier_label", markers=True,
                      color_discrete_map=TIER_COLOR, hover_data={"count": True},
                      title="Median salary by required experience",
                      labels={"median": "Million VND / month", "exp_bucket": "Required experience"})
        fig.update_traces(line_width=2, marker_size=8)
        with left:
            show(fig, ex.round(1), "sal_exp")
        rg = sal.groupby("region3").salary_avg.agg(["median", "count"]).reset_index()
        fig = px.bar(rg, x="region3", y="median", text=rg["median"].map("{:.1f}".format),
                     hover_data={"count": True}, title="Median salary by region",
                     labels={"median": "Million VND / month", "region3": ""})
        fig.update_traces(marker_color="#2a78d6", textposition="outside", cliponaxis=False)
        with right:
            show(fig, rg.round(1), "sal_region")

        rows = []
        for s in (s for s in SKILLS if s not in NOT_CONCRETE):
            has = sal[s] == 1
            if has.sum() >= 15:
                rows.append({"skill": s[3:], "with skill": sal.salary_avg[has].median(),
                             "without": sal.salary_avg[~has].median(), "n with skill": int(has.sum())})
        if rows:
            prem = pd.DataFrame(rows)
            prem["difference"] = prem["with skill"] - prem["without"]
            prem = prem.sort_values("difference")
            fig = px.bar(prem, x="difference", y="skill", orientation="h",
                         hover_data={"with skill": ":.1f", "without": ":.1f", "n with skill": True},
                         title="Median salary of ads that require a skill minus ads that do not (raw, uncontrolled)",
                         labels={"difference": "Million VND / month", "skill": ""})
            fig.update_traces(marker_color=np.where(prem.difference >= 0, "#2a78d6", "#a3a29c"))
            show(fig, prem.round(1), "sal_skill", height=26 * len(prem) + 140)
            st.caption("Raw differences mix the effect of the skill with role, seniority and location. "
                       "The Salary estimator tab controls for those.")

# ---------- estimator ----------
with estimator:
    fit, train, groups, mae = salary_model(df)
    st.write("Estimate a typical advertised salary from role, location, experience, industry and skills. "
             f"Linear model on log salary, trained on {len(train):,} disclosed salaries "
             f"(R² {fit.rsquared:.2f}, 5-fold cross-validated mean error ±{mae:.1f}M ₫).")
    role_levels = sorted(train.role_m.unique(), key=lambda r: ROLE.get(r, r))
    dom_levels = sorted(train.domain_m.unique(), key=lambda d: DOMAIN.get(d, d))
    a, b = st.columns(2)
    with a:
        role_in = st.selectbox("Role", role_levels, format_func=lambda r: ROLE.get(r, r),
                               index=role_levels.index("da_bi") if "da_bi" in role_levels else 0)
        region_in = st.selectbox("Location", ["Hà Nội", "Hồ Chí Minh", "Other Vietnam"])
        exp_in = st.slider("Years of experience required", 0.0, 10.0, 2.0, 0.5)
    with b:
        dom_in = st.selectbox("Company industry", dom_levels, format_func=lambda d: DOMAIN.get(d, d),
                              index=dom_levels.index("unknown") if "unknown" in dom_levels else 0)
        skills_in = st.multiselect("Skill areas the job requires", groups, format_func=GROUP.get,
                                   default=[g for g in ("grp_database", "grp_bi_viz") if g in groups])
    row = pd.DataFrame([{"role_m": role_in, "region3": region_in, "exp": exp_in, "domain_m": dom_in,
                         "source": "topcv_crawl", **{g: int(g in skills_in) for g in groups}}])
    pred = fit.get_prediction(row).summary_frame(alpha=0.2).iloc[0]
    m1, m2 = st.columns(2)
    m1.metric("Typical advertised salary (2026 market)", million(np.exp(pred["mean"])))
    m2.metric("80% of similar ads fall between",
              f"{np.exp(pred.obs_ci_lower):,.0f} – {np.exp(pred.obs_ci_upper):,.0f}M ₫")

    ci = fit.conf_int()
    eff = pd.DataFrame({"skill area": [GROUP[g] for g in groups], "effect": np.expm1(fit.params[groups]).values,
                        "low": np.expm1(ci.loc[groups, 0]).values, "high": np.expm1(ci.loc[groups, 1]).values,
                        "p_value": fit.pvalues[groups].values}).sort_values("effect")
    eff["significant"] = np.where(eff.p_value < 0.05, "p < 0.05", "not significant")
    fig = px.scatter(eff, x="effect", y="skill area", color="significant",
                     error_x=eff.high - eff.effect, error_x_minus=eff.effect - eff.low,
                     color_discrete_map={"p < 0.05": "#2a78d6", "not significant": "#a3a29c"},
                     title="Salary difference linked to each skill area, holding role, location, experience "
                           "and industry fixed (95% CI)",
                     labels={"effect": "Change in advertised salary", "skill area": ""})
    fig.add_vline(x=0, line_color="#8a8984", line_width=1)
    fig.update_traces(marker_size=10)
    fig.update_xaxes(tickformat="+.0%")
    show(fig, eff.round(3), "effects", height=40 * len(groups) + 140)
    st.caption("Associations in advertised salaries, not causal effects. Ads that hide their salary are not "
               "in the model, and 2026 TopCV is used as the reference market.")

# ---------- career match ----------
with matcher:
    st.write("Upload or paste your CV, or just pick your skills. We compare them with what Vietnamese employers ask "
             "for in each role and show the best fits plus a learning roadmap. Uses all postings in Vietnam, ignoring the "
             "sidebar filters. Your CV is processed in memory and never stored; it only leaves the app if you tick the AI option.")
    try:
        api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
    except Exception:  # no secrets file
        api_key = os.environ.get("GEMINI_API_KEY")
    st.button("Try a sample CV", on_click=lambda: st.session_state.update(cv_text=SAMPLE_CV))
    up = st.file_uploader("CV (PDF or TXT)", type=["pdf", "txt"])
    cv = st.text_area("…or paste CV text", height=120, key="cv_text")
    if up is not None:
        try:
            cv = up.getvalue().decode("utf-8", "ignore") if up.name.endswith(".txt") else career.pdf_text(up)
        except Exception as e:  # missing pypdf or unreadable PDF: fall back to pasted text
            st.warning(f"Could not read the file ({type(e).__name__}); paste the text instead.")
    names = sorted(s[3:] for s in SKILLS)
    cv_id = hash(cv)
    use_ai = False
    if api_key:
        use_ai = st.checkbox("Use AI (Google Gemini) to read my CV and write my roadmap",
                             help="Emails, phone numbers and links are removed first, but names and employers are "
                                  "not. Don't include anything you wouldn't want a third party to see. Off = "
                                  "keyword matching only, nothing leaves this app.")
    ai = st.session_state.get("ai_cv", {})
    if use_ai and cv.strip() and ai.get("id") != cv_id and st.session_state.get("ai_calls", 0) < AI_PER_SESSION:
        if st.button("Read my CV with AI"):
            st.session_state.ai_calls = st.session_state.get("ai_calls", 0) + 1
            with st.spinner("Reading your CV…"):
                got = llm.parse_cv(api_key, cv, names)
            if got:
                st.session_state.ai_cv = ai = {"id": cv_id, **got}
            else:
                st.warning("AI is unavailable right now; using keyword matching instead.")
    ai = ai if ai.get("id") == cv_id else {}
    detected = ai["skills"] if ai else career.detect_skills(cv) if cv.strip() else []
    if cv.strip():
        st.caption(f"Detected {len(detected)} skills from the CV ({'AI' if ai else 'keywords'}). "
                   "Edit the list below if something is missing.")
    a, b = st.columns([3, 1])
    have = a.multiselect("Your skills", names, default=detected, key=f"have_{cv_id}_{bool(ai)}")
    my_exp = b.number_input("Years of experience", 0.0, 30.0, float(ai.get("years") or 0.0), 0.5,
                            key=f"exp_{cv_id}_{bool(ai)}")
    if not have:
        st.info("Add at least one skill to see matches.")
    else:
        ranked = career.rank_roles(career.role_profiles(df, SKILLS, MIN_N), have)
        top = pd.DataFrame({"Role": [ROLE.get(r["role"], r["role"]) for r in ranked],
                            "Match": [r["score"] for r in ranked], "Ads": [r["n"] for r in ranked]})
        fig = px.bar(top.head(8).iloc[::-1], x="Match", y="Role", text=top.head(8).iloc[::-1].Match.map("{:.0%}".format),
                     title="How well your skills cover what each role asks for")
        fig.update_xaxes(tickformat=".0%", range=[0, 1])
        show(fig, top.round(3), "match", height=420)
        pick = st.selectbox("Roadmap for", [r["role"] for r in ranked], format_func=lambda r: ROLE.get(r, r))
        r = next(x for x in ranked if x["role"] == pick)
        m1, m2, m3 = st.columns(3)
        m1.metric("Skill match", f"{r['score']:.0%}")
        m2.metric("Typical experience asked", f"{r['exp']:.1f} yrs",
                  f"{my_exp - r['exp']:+.1f} yrs vs you", delta_color="normal")
        m3.metric("Median advertised salary", million(r["salary"]) if pd.notna(r["salary"]) else "–")
        if len(r["matched"]):
            st.success("You already have: " + ", ".join(f"{k} ({v:.0%})" for k, v in r["matched"].items()))
        steps = career.roadmap(r["missing"])
        if not steps:
            st.balloons() if r["score"] > 0.99 else st.info("No major skill gaps for this role.")
        facts = (f"Target role: {ROLE.get(pick, pick)}. Skill match: {r['score']:.0%}. "
                 f"Typical experience asked: {r['exp']:.1f} years; the user has {my_exp:.1f}. "
                 f"Median advertised salary: {million(r['salary']) if pd.notna(r['salary']) else 'n/a'}. "
                 "Skills the user has (share of ads naming it): "
                 + ", ".join(f"{k} {v:.0%}" for k, v in r["matched"].items()) + ". Missing skills by phase: "
                 + " | ".join(f"{t}: " + ", ".join(f"{k} {v:.0%}" for k, v in part.items()) for t, part in steps))
        missing_skills = [k for _, part in steps for k in part.index]
        plan = {}
        if use_ai and steps:
            fid = (facts, "vi")
            if st.session_state.get("ai_plan", (None,))[0] != fid and st.session_state.get("ai_calls", 0) < AI_PER_SESSION:
                if st.button("Add AI tips to my roadmap"):
                    st.session_state.ai_calls = st.session_state.get("ai_calls", 0) + 1
                    with st.spinner("Writing your roadmap…"):
                        got = llm.plan(api_key, facts, missing_skills)
                    if got:
                        st.session_state.ai_plan = (fid, got)
                    else:
                        st.warning("AI is unavailable right now; the roadmap below is computed from the data.")
            if st.session_state.get("ai_plan", (None,))[0] == fid:
                plan = st.session_state.ai_plan[1]
            elif st.session_state.get("ai_calls", 0) >= AI_PER_SESSION:
                st.caption("AI limit for this session reached; everything else still works.")
        if plan.get("summary"):
            st.info(plan["summary"])
        if steps or len(r["matched"]):
            marks = career.milestones(r, list(r["matched"].index) + [h for h in have if h not in r["top"].index], steps)
            st.html(career.gantt_html(r["matched"], steps, marks, career.skill_groups(),
                                      {k[4:]: v for k, v in GROUP.items()}, plan.get("hints")))
            st.caption("Columns are learning phases, ordered by how many ads name each skill (the % on each bar). "
                       "Hover a bar for details" + (" and AI tips (written by AI; the percentages come from the ads)."
                                                     if plan else ".") + " ★ shows your skill match after each phase.")
        st.caption(f"Based on the {r['n']:,} {ROLE.get(pick, pick)} ads in the dataset. Skills are detected "
                   "by keyword, so a skill phrased unusually on your CV may be missed; add it by hand. This is a "
                   "guide to what employers ask for, not a prediction of hiring outcomes.")

# ---------- explore ----------
with explore:
    q = st.text_input("Search job titles", placeholder="e.g. data analyst, kế toán, marketing")
    view = f
    abroad = province == ALL and st.toggle("Include jobs abroad", help="Mostly US software jobs, few with a salary. They "
                                           "are not counted in any other tab.")
    if abroad:
        view = pd.concat([f, apply_filters(everywhere[everywhere.abroad])])
    if q:
        view = view[view.job_title.str.contains(q, case=False, regex=False, na=False)]
    cols = {"job_title": "Job title", "tier_label": "Type", "role_label": "Role", "provinces": "Province",
            "domain_label": "Industry", "salary": "Salary (as advertised)", "salary_avg": "Salary midpoint (M ₫)",
            "experience_years": "Experience (yrs)", "skill_list": "Skills detected", "source_label": "Source"}
    if abroad:
        cols = {"job_title": "Job title", "country": "Country", **cols}
    out = view[list(cols)].rename(columns=cols)
    st.caption(f"{len(out):,} postings")
    st.dataframe(out, hide_index=True, width="stretch", height=520,
                 column_config={"Salary midpoint (M ₫)": st.column_config.NumberColumn(format="%.1f"),
                                "Experience (yrs)": st.column_config.NumberColumn(format="%.1f")})
    st.download_button("Download these postings (CSV)", out.to_csv(index=False).encode("utf-8-sig"),
                       "careermapvn_postings.csv", "text/csv")

# ---------- about ----------
with about:
    st.markdown(f"""
**What is counted.** Each Vietnamese job ad is classified as a **data role** (data/BI analyst, data scientist/ML-AI,
data engineer, business analyst, DBA/data governance, quant/risk) or a **data-skill job** (any other occupation whose
ad names a concrete data skill such as SQL, Power BI, Python, Google Analytics, statistics or advanced Excel).
Ads that only mention office software or "data entry" are excluded.

**Sources.** [VietJobs](https://huggingface.co/datasets/dinhieufam/VietJobs) (48,092 ads, Jul–Oct 2025, pinned
revision) and ads crawled from TopCV in Nov 2026. Reposted ads are merged, so each posting counts once.
All statistics cover jobs in Vietnam; {everywhere.abroad.sum()} jobs abroad can be shown under Explore postings.
Province boundaries: 34 provinces after the 2025 merger, from
[vietnamese-provinces-database](https://github.com/thanglequoc/vietnamese-provinces-database) (MIT).

**Method.** A broad keyword filter finds candidate ads. One LLM labels type, role and company industry, and two
people check a blind sample. Skills come from a 55-entry dictionary with Vietnamese synonyms.

**Limits.** Salaries are advertised ranges; about 30–50% of ads hide them. The keyword filter misses some
data-skill jobs, so their counts are a lower bound. The two sources differ by year and job portal.

Full provenance, data dictionary and code: [{REPO}]({REPO}) (see `data/README.md`).
""")
