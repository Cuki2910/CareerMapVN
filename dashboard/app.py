"""CareerMapVN dashboard: data roles and data skills in Vietnamese job ads.

Run locally:  streamlit run dashboard/app.py
Data: dashboard/data_jobs.csv.gz, market_by_province.csv, market_by_category.csv (written by `make export`) and
vn_provinces.geojson (34 provinces after the 2025 merger, simplified from
thanglequoc/vietnamese-provinces-database, MIT; includes Hoàng Sa and Trường Sa).
"""
import html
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
GROUP = {
    "grp_database": "Databases (SQL, NoSQL, data modelling)", "grp_programming": "Programming (Python, R, Scala)",
    "grp_bi_viz": "BI & dashboards (Power BI, Tableau, Looker)", "grp_spreadsheet": "Spreadsheets (Excel, VBA)",
    "grp_web_product_analytics": "Web/product analytics (GA4, A/B tests)",
    "grp_statistics": "Statistics (SPSS, regression, forecasting)", "grp_ml_ai": "ML / AI (scikit-learn, PyTorch, LLMs)",
    "grp_big_data": "Big data (Spark, Hadoop, Kafka)", "grp_data_engineering": "Data engineering (ETL, Airflow, DWH)",
    "grp_cloud": "Cloud (AWS, GCP, Azure)", "grp_quant_risk": "Quant & risk models",
}

CATEGORY = {  # job category, VietJobs only (same names as scripts/03_skills_by_category.ipynb)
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

AMBER = "#ffaa33"
AMBER_SOFT = "#ffd580"
INK = "#faf7f2"
MUTED = "#a69f94"
DIM = "#7c756b"
PANEL = "#181715"
ELEVATED = "#201e1b"
BORDER = "#26231f"
BORDER_STRONG = "#353028"
SEAM = "#0d0d0d"

TIER = {"A": "Data role", "B": "Data-skill job"}
TIER_ALL = "All postings"
TIER_COLOR = {"Data role": AMBER, "Data-skill job": "#5ca4d6"}
SEQ = ["#2b241b", "#593e1b", "#9e671e", "#e09128", AMBER, AMBER_SOFT]
ALL = "All of Vietnam"
NO_DATA = "#201e1b"
SOURCES = {"vietjobs": "VietJobs (Jul–Oct 2025)", "topcv_crawl": "TopCV crawl (Nov 2026)"}
SOURCE_ALL = "All sources"
NOT_CONCRETE = {"sk_Excel", "sk_Google Sheets", "sk_Data analysis (generic)"}
GRID = "#26231f"
HUB_COLOR = {"Hà Nội": "#8f7ce6", "Hồ Chí Minh": "#3aa872", "Other provinces": "#4a453d"}  # validated on PANEL
# Locations the pipeline could not map to a province (same fix as scripts/01_job_distribution.ipynb).
FIX_PROVINCE = {"ho chi minh city": ("Hồ Chí Minh", "Hồ Chí Minh"), "ngọc lặc": ("Thanh Hóa", "Miền Bắc"),
                "cái răng": ("Cần Thơ", "Miền Nam")}
AI_PER_SESSION = 4
EXPLORE_ITEMS = [
    ("map", "Map", ":material/map:"),
    ("overview", "Roles & Industries", ":material/work:"),
    ("skills", "Skills", ":material/auto_awesome:"),
    ("salary", "Salary", ":material/payments:"),
    ("explore", "Explore Postings", ":material/table_rows:"),
]
TOOL_ITEMS = [
    ("estimator", "Salary Estimator", ":material/calculate:"),
    ("matcher", "Career Match", ":material/target:"),
]
SAMPLE_CV = """Nguyễn Văn A - Business Intelligence Analyst
Kinh nghiệm: 2 năm tại một công ty thương mại điện tử.
- Viết truy vấn SQL (PostgreSQL) và Python (pandas) để làm sạch dữ liệu bán hàng.
- Xây dựng dashboard bằng Power BI cho ban giám đốc, báo cáo doanh thu hàng tuần bằng Excel nâng cao (VBA).
- Phân tích A/B test cho chiến dịch khuyến mãi; dùng Google Analytics theo dõi hành vi khách hàng.
Học vấn: Cử nhân Kinh tế, môn Thống kê ứng dụng."""

LOGO_SVG_PATH = HERE / "assets" / "logo-mark.svg"
st.set_page_config(page_title="CareerMapVN", page_icon=str(LOGO_SVG_PATH), layout="wide")


def inject_folio_css():
    st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Lora:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');

.block-container,
[data-testid="stMainBlockContainer"] {
    max-width: 100% !important;
    padding-top: 2.5rem !important;
    padding-bottom: 2.5rem !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
}
[data-testid="stHeader"] {
    background: transparent;
    backdrop-filter: none;
}
[data-testid="stSidebar"] {
    background-color: #141311;
    border-right: 1px solid #26231f;
}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
    gap: 0.28rem;
}

/* Sidebar brand & nav */
.folio-brand {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 2px 2px 14px;
    margin-bottom: 8px;
    border-bottom: 1px solid #26231f;
}
.folio-mark {
    width: 32px;
    height: 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.folio-mark svg {
    width: 32px;
    height: 32px;
    display: block;
}
.folio-brand-title {
    font-family: 'Lora', Georgia, serif;
    font-weight: 600;
    font-size: 1.05rem;
    color: #faf7f2;
    line-height: 1.15;
}
.folio-kicker {
    font-family: 'Manrope', sans-serif;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #7c756b;
    line-height: 1.2;
    margin: 14px 4px 12px;
}
.folio-rule {
    border-top: 1px solid #26231f;
    margin: 10px 0 6px;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-tertiary"],
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"],
[data-testid="stSidebar"] [data-testid="stBaseButton-tertiary"] > div,
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] > div {
    justify-content: flex-start !important;
    text-align: left !important;
    width: 100% !important;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-tertiary"] {
    color: #a69f94;
    padding: 5px 10px;
    min-height: 2.15rem;
    border-radius: 8px;
    font-weight: 500;
    font-size: 0.86rem;
    border: 1px solid transparent;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-tertiary"]:hover {
    background-color: #201e1b;
    color: #faf7f2;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
    background-color: #23201c !important;
    border: 1px solid #353028 !important;
    color: #faf7f2 !important;
    padding: 5px 10px;
    min-height: 2.15rem;
    border-radius: 8px;
    font-weight: 600;
    font-size: 0.86rem;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] [data-testid="stIconMaterial"] {
    color: #ffaa33 !important;
}
.folio-sidebar-foot {
    padding: 6px 8px 0;
    font-size: 0.78rem;
}
.folio-sidebar-foot a {
    color: #7c756b;
    text-decoration: none;
}
.folio-sidebar-foot a:hover {
    color: #ffaa33;
}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
    font-size: 0.78rem;
    color: #a69f94;
    font-weight: 600;
}
[data-testid="stSidebar"] [data-testid="stExpander"] {
    background-color: #181715;
    border: 1px solid #26231f;
    border-radius: 8px;
    margin-top: 4px;
}

/* Main workspace typography & headers */
.folio-page-head {
    margin: 2px 0 6px;
}
.folio-page-h2 {
    font-family: 'Lora', Georgia, serif;
    font-weight: 600;
    font-size: 1.55rem;
    line-height: 1.22;
    color: #faf7f2;
    margin: 0 0 3px;
    letter-spacing: -0.01em;
}
.folio-page-sub {
    color: #a69f94;
    font-size: 0.84rem;
    line-height: 1.4;
    margin: 0;
}
.folio-divider {
    border-top: 1px solid #26231f;
    margin: 8px 0 12px;
}

/* Main workspace buttons & popovers */
[data-testid="stMain"] [data-testid="stBaseButton-primary"] {
    background-color: #ffaa33;
    border: 1px solid #ffaa33;
    color: #0d0d0d;
    border-radius: 8px;
    font-weight: 700;
}
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:hover {
    background-color: #ffb94f;
    border-color: #ffb94f;
    color: #0d0d0d;
}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"],
[data-testid="stMain"] [data-testid="stPopover"] > button {
    background-color: #181715;
    border: 1px solid #26231f;
    color: #faf7f2;
    border-radius: 8px;
    font-weight: 600;
    font-size: 0.82rem;
    padding: 0.35rem 0.65rem;
    min-height: 2.15rem;
}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stMain"] [data-testid="stPopover"] > button:hover {
    background-color: #201e1b;
    border-color: rgba(255, 170, 51, 0.55);
    color: #ffd580;
}

/* Amber Thread segmented metric switcher */
[data-testid="stMain"] [data-testid="stButtonGroup"] {
    border-bottom: 1px solid #26231f;
    gap: 14px;
    background: transparent !important;
    padding-bottom: 0;
    justify-content: flex-end;
    flex-wrap: wrap;
}
[data-testid="stMain"] [data-testid="stBaseButton-segmented_control"],
[data-testid="stMain"] [data-testid="stBaseButton-segmented_controlActive"] {
    background: transparent !important;
    border: none !important;
    border-bottom: 2px solid transparent !important;
    border-radius: 0 !important;
    padding: 6px 2px 8px !important;
    font-size: 0.83rem !important;
    font-weight: 600 !important;
    box-shadow: none !important;
}
[data-testid="stMain"] [data-testid="stBaseButton-segmented_control"] {
    color: #a69f94 !important;
}
[data-testid="stMain"] [data-testid="stBaseButton-segmented_control"]:hover {
    color: #faf7f2 !important;
}
[data-testid="stMain"] [data-testid="stBaseButton-segmented_controlActive"] {
    color: #faf7f2 !important;
    border-bottom: 2px solid #ffaa33 !important;
}

/* Multiselect chips */
[data-baseweb="select"] div {
    max-height: none !important;
}
[data-baseweb="tag"] {
    background-color: #2b2214 !important;
    border: 1px solid rgba(255, 170, 51, 0.42) !important;
    color: #ffd580 !important;
    border-radius: 6px !important;
}
[data-baseweb="tag"] svg {
    fill: #ffd580 !important;
}

/* Cards, expanders & uploaders */
[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #181715;
    border-color: #26231f !important;
    border-radius: 12px !important;
}
[data-testid="stExpander"] {
    background-color: #141311;
    border: 1px solid #26231f;
    border-radius: 10px;
}
[data-testid="stFileUploaderDropzone"] {
    background-color: #141311;
    border: 1px dashed #353028;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)


inject_folio_css()


# ---------- data ----------
@st.cache_data
def load():
    df = pd.read_csv(HERE / "data_jobs.csv.gz", dtype={"id": str})
    skills = [c for c in df.columns if c.startswith("sk_")]
    for place, (prov, region) in FIX_PROVINCE.items():
        df.loc[df.provinces.isna() & df.location.str.lower().str.strip().eq(place), ["provinces", "regions"]] = prov, region
    # Same rule as scripts/01_job_distribution.ipynb; a missing country is always a Vietnamese province.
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


# ---------- chart & html helpers ----------
def style(fig, height=None, top=58, right=42):
    fig.update_layout(
        margin=dict(l=16, r=right, t=top, b=12),
        font=dict(family="Manrope, sans-serif", size=13, color=INK),
        title=dict(font=dict(family="Lora, Georgia, serif", size=15.5, color=INK), x=0, xanchor="left"),
        legend_title_text="",
        legend=dict(font=dict(color=MUTED, size=12), bgcolor="rgba(0,0,0,0)"),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor=ELEVATED, bordercolor=BORDER_STRONG,
                        font=dict(family="Manrope, sans-serif", size=13, color=INK)),
        **({"height": height} if height else {}),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True,
                     tickfont=dict(color=MUTED, size=12), title_font=dict(color=MUTED, size=12))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True,
                     tickfont=dict(color=MUTED, size=12), title_font=dict(color=MUTED, size=12))
    return fig


def show(fig, table, key, height=None, top=58, right=42):
    st.plotly_chart(style(fig, height, top=top, right=right), width="stretch", key=key,
                    config={"displayModeBar": False})
    with st.expander("Table view"):
        st.dataframe(table, hide_index=True, width="stretch")


def share_bars(t, title, key, axis, height=None):
    """Horizontal share bars with a Wilson 95% CI; t is indexed by group with columns n (hits) and total."""
    t = t.assign(share=t.n / t.total).sort_values("share")
    t["ci_low"], t["ci_high"] = wilson(t.n, t.total)
    fig = px.bar(t, x="share", y=t.index, orientation="h", title=title, labels={"share": axis},
                 error_x=t.ci_high - t.share, error_x_minus=t.share - t.ci_low, custom_data=["n", "total"])
    fig.update_traces(marker_color=AMBER, error_x_color=MUTED, error_x_thickness=1.2,
                      hovertemplate="%{y}: %{x:.1%}<br>%{customdata[0]:,} of %{customdata[1]:,} postings<extra></extra>")
    fig.update_xaxes(tickformat=".0%", rangemode="tozero")
    fig.update_yaxes(title="")
    show(fig, t.iloc[::-1].rename(columns={"n": "postings"}).reset_index(names="group").round(4), key,
         height=height or max(420, 30 * len(t) + 130), top=70, right=20)


def million(x):
    return f"{x:,.1f}M ₫"


def kpi_strip_html(cards):
    items = "".join(
        f'<div class="fm-kpi"><div class="fm-kpi-lbl">{html.escape(label)}</div>'
        f'<div class="fm-kpi-val">{html.escape(val)}</div></div>'
        for label, val in cards
    )
    return (
        "<style>"
        ".fm-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin:2px 0 14px;"
        "font-family:'Manrope',sans-serif}"
        ".fm-kpi{background:#181715;border:1px solid #26231f;border-radius:12px;padding:13px 16px}"
        ".fm-kpi-lbl{color:#a69f94;font-size:12px;font-weight:600;line-height:1.3;margin-bottom:6px}"
        ".fm-kpi-val{color:#ffd580;font-size:24px;font-weight:800;line-height:1.15;"
        "font-variant-numeric:tabular-nums;letter-spacing:-0.02em}"
        "@media (max-width:980px){.fm-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}"
        "</style>"
        f'<div class="fm-kpis">{items}</div>'
    )


def province_focus_html(province, scope, f, sal, base, t):
    """Folio Midnight Amber province summary panel with benchmark skill bars and common roles."""
    e = html.escape
    total_ads = int(t.loc[province, "all_ads"]) if province != ALL else int(t.all_ads.sum())
    nat_share = len(base) / t.all_ads.sum() if t.all_ads.sum() else 0.0
    row_share = t.loc[province, "share_of_all_ads"] if province != ALL else nat_share
    row_share = 0.0 if pd.isna(row_share) else float(row_share)
    nat_sal = salary_rows(base).salary_avg.median()

    if province != ALL:
        diff_pts = (row_share - nat_share) * 100
        delta_cls = "pos" if diff_pts >= 0 else "neg"
        share_val_html = f'<div class="fm-sub-val {delta_cls}">{diff_pts:+.1f} pts</div>'
        share_note = f"{row_share:.1%} vs {nat_share:.1%} national"
    else:
        share_val_html = f'<div class="fm-sub-val gold">{row_share:.1%}</div>'
        share_note = f"{len(base):,} of {total_ads:,} all ads"

    if len(sal):
        med_sal = sal.salary_avg.median()
        sal_val = million(med_sal)
        sal_note = (f"{med_sal - nat_sal:+.1f}M vs Vietnam ({nat_sal:.1f}M)"
                    if province != ALL and pd.notna(nat_sal) else f"{len(sal):,} ads with salary")
    else:
        sal_val = "–"
        sal_note = "No disclosed salaries"

    prof = pd.DataFrame({"here": f[CONCRETE].mean(), "vietnam": base[CONCRETE].mean()})
    prof = prof.sort_values("here", ascending=False).head(6)
    prof.index = [s[3:] for s in prof.index]
    max_x = max(float(prof[["here", "vietnam"]].max().max()), 0.30)

    bars_html = []
    for sk, row in prof.iterrows():
        w_here = min(100.0, float(row.here) / max_x * 100)
        w_vn = min(99.0, float(row.vietnam) / max_x * 100)
        val_txt = f"{row.here:.0%} (VN {row.vietnam:.0%})" if province != ALL else f"{row.here:.0%}"
        tick = f'<span class="fm-tick" style="left:{w_vn:.1f}%"></span>' if province != ALL else ""
        bars_html.append(
            f'<div class="fm-bar-row">'
            f'<div class="fm-bar-top"><span class="fm-bar-name">{e(sk)}</span>'
            f'<span class="fm-bar-pct">{e(val_txt)}</span></div>'
            f'<div class="fm-track"><div class="fm-fill" style="width:{w_here:.1f}%"></div>{tick}</div>'
            f'</div>'
        )

    mix = f.role_label.value_counts().head(5)
    roles_html = "".join(
        f'<div class="fm-role-row"><span>{e(str(r))}</span><b>{int(cnt):,}</b></div>'
        for r, cnt in mix.items()
    )
    tick_legend = '<span class="fm-tick-leg"><span></span>Vietnam tick</span>' if province != ALL else ""
    subtitle = f"{len(f):,} matching postings" + (f" · {total_ads:,} total ads" if total_ads else "")

    return (
        "<style>"
        ".fm-prov{font-family:'Manrope',sans-serif;color:#faf7f2}"
        ".fm-prov-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:12px}"
        ".fm-prov-name{font-family:'Lora',Georgia,serif;font-size:1.38rem;font-weight:600;color:#faf7f2;margin:0;line-height:1.2}"
        ".fm-prov-sub{color:#a69f94;font-size:12px;margin-top:3px}"
        ".fm-badge{background:#2b2214;border:1px solid rgba(255,170,51,0.45);color:#ffd580;border-radius:999px;"
        "padding:4px 10px;font-size:11px;font-weight:700;letter-spacing:0.04em;white-space:nowrap}"
        ".fm-subgrid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:16px}"
        ".fm-subcard{background:#141311;border:1px solid #26231f;border-radius:10px;padding:11px 13px}"
        ".fm-sub-lbl{color:#a69f94;font-size:11.5px;font-weight:600;margin-bottom:4px}"
        ".fm-sub-val{font-size:21px;font-weight:800;font-variant-numeric:tabular-nums;line-height:1.15}"
        ".fm-sub-val.pos{color:#46b87b}.fm-sub-val.neg{color:#e05a47}.fm-sub-val.gold{color:#ffd580}"
        ".fm-sub-note{color:#7c756b;font-size:11.5px;margin-top:3px}"
        ".fm-sec-head{display:flex;justify-content:space-between;align-items:center;margin:12px 0 8px}"
        ".fm-sec-title{font-family:'Lora',Georgia,serif;font-size:0.96rem;font-weight:600;color:#faf7f2}"
        ".fm-tick-leg{display:inline-flex;align-items:center;gap:6px;font-size:11.5px;color:#a69f94}"
        ".fm-tick-leg span{display:inline-block;width:2px;height:11px;background:#faf7f2}"
        ".fm-bar-row{margin-bottom:9px}"
        ".fm-bar-top{display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px}"
        ".fm-bar-name{color:#faf7f2;font-weight:600}.fm-bar-pct{color:#a69f94;font-variant-numeric:tabular-nums}"
        ".fm-track{position:relative;height:7px;background:#201e1b;border-radius:4px}"
        ".fm-fill{height:100%;background:#ffaa33;border-radius:4px}"
        ".fm-tick{position:absolute;top:-3px;width:2px;height:13px;background:#faf7f2;border-radius:1px}"
        ".fm-role-row{display:flex;justify-content:space-between;align-items:center;padding:6px 0;"
        "border-bottom:1px solid #23201b;font-size:12.5px;color:#faf7f2}"
        ".fm-role-row:last-child{border-bottom:none}"
        ".fm-role-row b{color:#ffd580;font-variant-numeric:tabular-nums}"
        "</style>"
        f'<div class="fm-prov">'
        f'<div class="fm-prov-head"><div><div class="fm-prov-name">{e(scope)}</div>'
        f'<div class="fm-prov-sub">{e(subtitle)}</div></div>'
        f'<div class="fm-badge">{row_share:.1%} OF ADS</div></div>'
        f'<div class="fm-subgrid">'
        f'<div class="fm-subcard"><div class="fm-sub-lbl">Share vs Vietnam</div>{share_val_html}'
        f'<div class="fm-sub-note">{e(share_note)}</div></div>'
        f'<div class="fm-subcard"><div class="fm-sub-lbl">Median salary</div>'
        f'<div class="fm-sub-val gold">{e(sal_val)}</div>'
        f'<div class="fm-sub-note">{e(sal_note)}</div></div>'
        f'</div>'
        f'<div class="fm-sec-head"><div class="fm-sec-title">Top skills vs Vietnam</div>{tick_legend}</div>'
        f'{"".join(bars_html)}'
        f'<div class="fm-sec-head"><div class="fm-sec-title">Most common roles</div></div>'
        f'{roles_html}'
        f'</div>'
    )


def filter_base(df):
    tier = st.session_state.f_tier
    source = st.session_state.f_source
    exp_range = st.session_state.f_exp
    roles = st.session_state.f_roles
    domains = st.session_state.f_domains
    must = st.session_state.f_must

    out = df[df.experience_years.fillna(0).clip(upper=10).between(*exp_range)]
    if tier != TIER_ALL:
        out = out[out.tier_label == tier]
    if source != SOURCE_ALL:
        out = out[out.source_label == source]
    if roles:
        out = out[out.role_label.isin(roles)]
    if domains:
        out = out[out.domain_label.isin(domains)]
    for s in must:
        out = out[out[f"sk_{s}"] == 1]
    return out


def active_filter_chips():
    chips = []
    if st.session_state.province != ALL:
        chips.append(f"Province: {st.session_state.province}")
    if st.session_state.f_tier != TIER_ALL:
        chips.append(f"Type: {st.session_state.f_tier}")
    if st.session_state.f_roles:
        chips.append(f"Roles: {len(st.session_state.f_roles)}")
    if st.session_state.f_domains:
        chips.append(f"Industries: {len(st.session_state.f_domains)}")
    if st.session_state.f_source != SOURCE_ALL:
        chips.append(f"Source: {st.session_state.f_source}")
    if st.session_state.f_exp != (0, 10):
        lo, hi = st.session_state.f_exp
        chips.append(f"Exp: {lo}–{hi} yrs")
    if st.session_state.f_must:
        chips.append("Skills: " + ", ".join(st.session_state.f_must))
    return chips


# ---------- state & callbacks ----------
everywhere, market, market_cat, SKILLS, GEO = load()
df = everywhere[~everywhere.abroad]  # every statistic is about Vietnam; jobs abroad only appear in Explore Postings
PROVINCES = sorted(f["id"] for f in GEO["features"])
CONCRETE = [s for s in SKILLS if s not in NOT_CONCRETE]

st.session_state.setdefault("page", "map")
st.session_state.setdefault("province", ALL)
st.session_state.setdefault("f_tier", TIER_ALL)
st.session_state.setdefault("f_roles", [])
st.session_state.setdefault("f_domains", [])
st.session_state.setdefault("f_source", SOURCE_ALL)
st.session_state.setdefault("f_exp", (0, 10))
st.session_state.setdefault("f_must", [])
st.session_state.setdefault("global_q", "")
st.session_state.setdefault("explore_q", "")
st.session_state.setdefault("map_metric", "Share of all job ads")
st.session_state.setdefault("map_skill", "SQL")


def set_page(page_id):
    st.session_state.page = page_id


def clear_province():
    st.session_state.province = ALL


def reset_filters():
    st.session_state.province = ALL
    st.session_state.f_tier = TIER_ALL
    st.session_state.f_roles = []
    st.session_state.f_domains = []
    st.session_state.f_source = SOURCE_ALL
    st.session_state.f_exp = (0, 10)
    st.session_state.f_must = []
    st.session_state.global_q = ""
    st.session_state.explore_q = ""


def on_global_search():
    q = st.session_state.global_q.strip()
    if not q:
        return
    ql = q.lower()
    exact = [p for p in PROVINCES if p.lower() == ql]
    partial = [p for p in PROVINCES if ql in p.lower()]
    if exact:
        st.session_state.province = exact[0]
        st.session_state.page = "map"
    elif len(partial) == 1:
        st.session_state.province = partial[0]
        st.session_state.page = "map"
    else:
        st.session_state.explore_q = q
        st.session_state.page = "explore"


def pick_province():
    """Map click: select that province, or clear when the selected one is clicked again."""
    points = st.session_state["vn_map"].selection.points
    if not points:
        return
    name = points[0].get("location") or points[0].get("customdata")
    name = name[0] if isinstance(name, list) else name
    if name in PROVINCES:
        st.session_state.province = ALL if name == st.session_state.province else name


MARKET_PAGES = {"map", "overview", "skills", "salary", "explore"}

# Preview counts for Province dropdown labels before rendering the sidebar.
base_preview = filter_base(df)
ex_prev = base_preview.explode("province_list")
prov_counts = ex_prev[ex_prev.province_list.isin(PROVINCES)].groupby("province_list").size().to_dict()
prov_options = [ALL] + sorted(PROVINCES, key=lambda p: (-int(prov_counts.get(p, 0)), p))

# ---------- left sidebar rail ----------
with st.sidebar:
    logo_svg = LOGO_SVG_PATH.read_text(encoding="utf-8")
    st.markdown(f"""
<div class="folio-brand">
  <div class="folio-mark">{logo_svg}</div>
  <div class="folio-brand-title">CareerMapVN</div>
</div>
""", unsafe_allow_html=True)

    cur_page = st.session_state.page
    st.markdown('<div class="folio-kicker">Explore</div>', unsafe_allow_html=True)
    for pid, label, icon in EXPLORE_ITEMS:
        st.button(label, key=f"nav_{pid}", icon=icon, width="stretch",
                  type="primary" if cur_page == pid else "tertiary",
                  on_click=set_page, args=(pid,))

    st.markdown('<div class="folio-kicker">Tools</div>', unsafe_allow_html=True)
    for pid, label, icon in TOOL_ITEMS:
        st.button(label, key=f"nav_{pid}", icon=icon, width="stretch",
                  type="primary" if cur_page == pid else "tertiary",
                  on_click=set_page, args=(pid,))

    st.markdown('<div class="folio-rule"></div><div class="folio-kicker">Filters</div>', unsafe_allow_html=True)
    st.selectbox(
        "Province", prov_options, key="province",
        format_func=lambda p: f"{p} ({len(base_preview):,})" if p == ALL else f"{p} ({int(prov_counts.get(p, 0)):,})",
        help="Or click a province on the map.",
    )
    st.selectbox(
        "Posting type", [TIER_ALL, *TIER.values()], key="f_tier",
        help="Data role = the job is a data job. Data-skill job = another occupation whose "
             "ad names a concrete data skill (SQL, Power BI, GA4, statistics, advanced Excel…).",
    )
    tier_df = df if st.session_state.f_tier == TIER_ALL else df[df.tier_label == st.session_state.f_tier]
    role_opts = sorted(tier_df.role_label.unique())
    st.session_state.f_roles = [r for r in st.session_state.f_roles if r in role_opts]
    extra_active = (
        len(st.session_state.f_roles)
        + len(st.session_state.f_domains)
        + (1 if st.session_state.f_source != SOURCE_ALL else 0)
        + (1 if st.session_state.f_exp != (0, 10) else 0)
        + len(st.session_state.f_must)
    )
    with st.expander(f"More filters ({extra_active})" if extra_active else "More filters", expanded=False):
        st.multiselect("Role", role_opts, key="f_roles", placeholder="All roles")
        st.multiselect("Company industry", sorted(df.domain_label.unique()), key="f_domains",
                       placeholder="All industries")
        st.selectbox("Source", [SOURCE_ALL, *SOURCES.values()], key="f_source")
        st.slider("Required experience (years)", 0, 10, key="f_exp", help="10 means 10 or more.")
        st.multiselect("Must require all of these skills", sorted(s[3:] for s in SKILLS),
                       key="f_must", placeholder="Any skills")
    if cur_page not in MARKET_PAGES:
        st.caption("Filters apply to Explore views.")

    st.markdown('<div class="folio-rule"></div>', unsafe_allow_html=True)
    st.button("About", key="nav_about", icon=":material/info:", width="stretch",
              type="primary" if cur_page == "about" else "tertiary",
              on_click=set_page, args=("about",))
    st.markdown(f'<div class="folio-sidebar-foot"><a href="{REPO}" target="_blank" '
                f'rel="noopener noreferrer">Code &amp; data &rarr;</a></div>', unsafe_allow_html=True)

# ---------- top utility bar ----------
u1, u2, u3 = st.columns([4.4, 0.85, 1.35], gap="small", vertical_alignment="center")
with u1:
    st.text_input("Quick search", key="global_q", label_visibility="collapsed",
                  placeholder="Search job titles, skills, provinces… (press Enter)",
                  on_change=on_global_search)
with u2:
    st.button("Reset", key="top_reset_btn", width="stretch", on_click=reset_filters,
              help="Reset all filters and province focus")
with u3:
    st.button("Career Match", key="top_matcher_btn", type="primary", icon=":material/target:",
              width="stretch", on_click=set_page, args=("matcher",))
st.markdown('<div class="folio-divider"></div>', unsafe_allow_html=True)

# ---------- page headers & KPI strip ----------
page = st.session_state.page

if page in MARKET_PAGES:
    base = filter_base(df)
    if page == "map":
        h_left, h_right = st.columns([1, 1.9], vertical_alignment="bottom")
        with h_left:
            st.markdown(
                f'<div class="folio-page-head"><div class="folio-page-h2">Map &amp; Market Explorer</div>'
                f'<div class="folio-page-sub">{len(base):,} job ads · VietJobs 2025 + TopCV 2026 · '
                f'34 provinces</div></div>',
                unsafe_allow_html=True,
            )
        with h_right:
            METRICS = {
                "Share of all job ads": ("share_of_all_ads", ".1%"),
                "Number of postings": ("postings", ",d"),
                "Share requiring a skill": (None, ".0%"),
                "Median advertised salary": ("median_salary", ".1f"),
            }
            METRIC_SHORT = {
                "Share of all job ads": "Share of all job ads",
                "Number of postings": "Number of postings",
                "Share requiring a skill": "Share requiring a skill",
                "Median advertised salary": "Median salary",
            }
            st.segmented_control("Colour provinces by", list(METRICS), key="map_metric",
                                 format_func=METRIC_SHORT.get, label_visibility="collapsed")
            metric = st.session_state.map_metric or "Share of all job ads"
            if metric == "Share requiring a skill":
                st.selectbox("Skill", [s[3:] for s in CONCRETE], key="map_skill", label_visibility="collapsed")
            skill = st.session_state.map_skill
    else:
        TITLES = {
            "overview": ("Roles & Industries", "Job distribution across data roles and hiring company industries."),
            "skills": ("Skills Intelligence", "Most requested data skills and cross-group demand comparisons."),
            "salary": ("Salary Distribution", "Monthly advertised salary midpoints in million VND across roles and regions."),
            "explore": ("Explore Postings", "Search and export deduplicated Vietnamese job ads matching your filters."),
        }
        title_txt, sub_txt = TITLES[page]
        st.markdown(
            f'<div class="folio-page-head"><div class="folio-page-h2">{title_txt}</div>'
            f'<div class="folio-page-sub">{sub_txt}</div></div>',
            unsafe_allow_html=True,
        )

    chips = active_filter_chips()
    if chips:
        chip_spans = "".join(
            f'<span style="display:inline-block;background:#2b2214;border:1px solid rgba(255,170,51,0.35);'
            f'color:#ffd580;border-radius:999px;padding:2px 9px;font-size:11.5px;font-weight:600">'
            f'{html.escape(c)}</span>'
            for c in chips
        )
        st.markdown(f'<div style="display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 8px">{chip_spans}</div>',
                    unsafe_allow_html=True)

    if base.empty:
        st.warning("No postings match these filters. Use Reset or adjust Filters in the sidebar.")
        st.stop()

    province = st.session_state.province
    f = base if province == ALL else base[base.province_list.map(lambda p: province in p)]
    scope = province if province != ALL else "Vietnam"
    sal = salary_rows(f)

    st.html(kpi_strip_html([
        (f"Postings · {scope}", f"{len(f):,}"),
        ("Data roles", f"{(f.tier == 'A').sum():,}"),
        ("Median advertised salary", million(sal.salary_avg.median()) if len(sal) else "–"),
        ("Salary disclosed", f"{len(sal) / len(f):.0%}" if len(f) else "–"),
        ("Median skills per ad", f"{f.skill_count.median():.0f}" if len(f) else "–"),
    ]))


def province_table(data, skill):
    """One row per province: postings, all ads, share, chosen skill share, median salary."""
    ex = data.explode("province_list")
    ex = ex[ex.province_list.isin(PROVINCES)]
    by = ex.groupby("province_list")
    active_sources = list(SOURCES.values()) if st.session_state.f_source == SOURCE_ALL else [st.session_state.f_source]
    denom = market[market.source.isin([k for k, v in SOURCES.items() if v in active_sources])] \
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


# ---------- page: map ----------
if page == "map":
    col, fmt = METRICS[metric]
    col = col or f"share_{skill}"
    t = province_table(base, skill)

    left, right = st.columns([1.3, 1], gap="medium")
    with left:
        with st.container(border=True):
            has = t[col].notna() & (t.postings > 0)
            z = np.log10(t.loc[has, col]) if col == "postings" else t.loc[has, col]
            hover = ("<b>%{location}</b><br>" + metric + ": %{customdata[0]}<br>"
                     "Matching postings: %{customdata[1]:,}<br>All ads in province: %{customdata[2]:,}"
                     "<extra></extra>")
            shown = t.loc[has, col].map(lambda v: f"{v:{fmt}}" + (" M ₫" if col == "median_salary" else ""))
            fig = go.Figure()
            fig.add_trace(go.Choropleth(  # every province, so ones without data still show (in charcoal)
                geojson=GEO, locations=PROVINCES, z=[0] * len(PROVINCES), showscale=False,
                colorscale=[[0, NO_DATA], [1, NO_DATA]], marker_line_color=SEAM, marker_line_width=0.7,
                customdata=np.c_[["no matching postings"] * len(t), t.postings, t.all_ads],
                hovertemplate=hover))
            colorbar = dict(title="", orientation="h", x=0.02, y=0.03, len=0.4, thickness=10,
                            tickformat=fmt if col != "postings" else None,
                            tickfont=dict(color=MUTED, size=11), outlinewidth=0)
            if col == "postings":
                top = int(np.ceil(z.max())) if len(z) else 1
                colorbar.update(tickvals=list(range(top + 1)), ticktext=[f"{10 ** i:,}" for i in range(top + 1)])
            fig.add_trace(go.Choropleth(
                geojson=GEO, locations=t.index[has], z=z, colorscale=SEQ, marker_line_color=SEAM,
                marker_line_width=0.7, colorbar=colorbar,
                customdata=np.c_[shown, t.postings[has], t.all_ads[has]], hovertemplate=hover))
            if province != ALL:  # outline the selected province
                fig.add_trace(go.Choropleth(
                    geojson=GEO, locations=[province], z=[0], showscale=False, hoverinfo="skip",
                    colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                    marker_line_color=AMBER_SOFT, marker_line_width=2.6))
            fig.update_geos(fitbounds="locations", visible=False, projection_type="mercator")
            fig.update_layout(height=540, margin=dict(l=0, r=0, t=6, b=0), dragmode=False,
                              paper_bgcolor="rgba(0,0,0,0)", geo_bgcolor="rgba(0,0,0,0)",
                              font=dict(family="Manrope, sans-serif", color=INK),
                              hoverlabel=dict(bgcolor=ELEVATED, bordercolor=BORDER_STRONG,
                                              font=dict(family="Manrope, sans-serif", size=13, color=INK)),
                              clickmode="event+select")
            st.plotly_chart(fig, width="stretch", key="vn_map", on_select=pick_province, selection_mode="points",
                            config={"scrollZoom": False, "displayModeBar": False})
            st.caption("Dark charcoal = no matching postings. Ads listing several provinces count in each. "
                       + ("Colour is on a log scale. " if col == "postings" else "")
                       + "Hoàng Sa (Đà Nẵng) & Trường Sa (Khánh Hòa) included.")
            with st.expander("Table view: all provinces"):
                st.dataframe(t.reset_index().sort_values(col, ascending=False, na_position="last"),
                             hide_index=True, width="stretch",
                             column_config={"share_of_all_ads": st.column_config.NumberColumn(format="percent"),
                                            f"share_{skill}": st.column_config.NumberColumn(format="percent"),
                                            "median_salary": st.column_config.NumberColumn(format="%.1f")})

    with right:
        with st.container(border=True):
            if province != ALL:
                st.button("Show all of Vietnam", on_click=clear_province, icon=":material/close:")
            if f.empty:
                st.subheader(province)
                st.info("No postings in this province match the filters.")
            else:
                st.html(province_focus_html(province, scope, f, sal, base, t))
                prof_tbl = pd.DataFrame({"here": f[CONCRETE].mean(), "vietnam": base[CONCRETE].mean()}) \
                    .sort_values("here", ascending=False).head(15).reset_index(names="skill").round(3)
                prof_tbl["skill"] = prof_tbl["skill"].str.slice(3)
                mix_tbl = f.role_label.value_counts().rename_axis("role").rename("postings").reset_index()
                st.caption(f"Based on {len(f):,} postings. Small provinces have few ads, so read shares with care.")
                with st.expander("Full province breakdown (skills & roles)"):
                    st.dataframe(prof_tbl, hide_index=True, width="stretch")
                    st.dataframe(mix_tbl, hide_index=True, width="stretch")

    with st.container(border=True):
        hubs = base.explode("province_list", ignore_index=True)
        hubs = hubs[hubs.province_list.isin(PROVINCES)]
        hubs["hub"] = hubs.province_list.where(hubs.province_list.isin(["Hà Nội", "Hồ Chí Minh"]), "Other provinces")
        in_big2 = hubs.hub.ne("Other provinces").groupby(hubs.tier_label).mean()
        st.markdown(f"**Which roles are concentrated where?** Hà Nội and Hồ Chí Minh hold "
                    f"**{hubs.hub.ne('Other provinces').mean():.0%}** of matching postings ("
                    + ", ".join(f"{in_big2[k]:.0%} of {k.lower()}s" for k in TIER.values() if k in in_big2.index) + ").")
        kinds = [k for k in TIER.values() if k in in_big2.index]
        kind = st.radio("Show", kinds, horizontal=True, key="hub_kind") if len(kinds) > 1 else kinds[0]
        sub = hubs[hubs.tier_label == kind]
        split = pd.crosstab(sub.role_label, sub.hub).reindex(columns=list(HUB_COLOR), fill_value=0)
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
                            marker=dict(color=colour, line=dict(color=PANEL, width=2)), customdata=split[hub],
                            text=[f"{v:.0%}" if v >= 0.06 else "" for v in share], textposition="inside", textangle=0,
                            insidetextanchor="middle", textfont_color=INK if hub == "Other provinces" else SEAM,
                            hovertemplate="%{y}<br>" + hub + ": %{x:.0%} (%{customdata:,} postings)<extra></extra>")
            fig.update_layout(barmode="stack", title=f"Where each role is hired · {kind.lower()}s",
                              legend=dict(orientation="h", y=-0.14, x=0, traceorder="normal"))
            fig.update_xaxes(tickformat=".0%", range=[0, 1.01])
            show(fig, split.iloc[::-1].reset_index(names="role"), "role_hubs", height=34 * len(split) + 160)
            st.caption("Compares all of Vietnam, so it ignores the selected province but follows the other filters. An ad "
                       "listing several provinces counts in each. Roles with fewer than 10 postings are hidden.")

# ---------- page: roles & industries ----------
elif page == "overview":
    if f.empty:
        st.info("No postings in this province match the filters.")
    else:
        c_left, c_right = st.columns(2, gap="medium")
        with c_left:
            with st.container(border=True):
                roles_t = f.groupby(["tier_label", "role_label"]).size().rename("postings").reset_index() \
                    .sort_values("postings")
                fig = px.bar(roles_t, x="postings", y="role_label", color="tier_label", orientation="h",
                             text="postings", color_discrete_map=TIER_COLOR, title=f"Postings by role · {scope}",
                             labels={"role_label": "", "postings": "Postings", "tier_label": "Type"})
                fig.update_traces(textposition="outside", textfont=dict(color=MUTED), cliponaxis=False)
                show(fig, roles_t.rename(columns={"tier_label": "type", "role_label": "role"}), "roles",
                     height=max(420, 28 * len(roles_t) + 120), right=52)
        with c_right:
            with st.container(border=True):
                dom_t = f.groupby(["domain_label", "tier_label"]).size().rename("postings").reset_index()
                order = dom_t.groupby("domain_label").postings.sum().sort_values().index
                fig = px.bar(dom_t, x="postings", y="domain_label", color="tier_label", orientation="h",
                             category_orders={"domain_label": list(order)}, color_discrete_map=TIER_COLOR,
                             title=f"Postings by industry · {scope}",
                             labels={"domain_label": "", "postings": "Postings"})
                show(fig, dom_t.rename(columns={"domain_label": "industry", "tier_label": "type"}), "domains",
                     height=max(420, 28 * len(order) + 120), right=24)

        c_left, c_right = st.columns(2, gap="medium")
        with c_left:
            with st.container(border=True):
                known = f[~f.domain.isin(["unknown", "other"])]
                ind = known.groupby("domain_label").tier.agg(n=lambda s: (s == "A").sum(), total="size")
                ind = ind[ind.total >= MIN_N]
                if st.session_state.f_tier != TIER_ALL:
                    st.info("Set Posting type to All postings to see which industries hire for data roles.")
                elif len(ind) < 2:
                    st.info(f"Need at least two industries with {MIN_N}+ matching postings. Loosen the filters.")
                else:
                    share_bars(ind, f"Which industries hire for data roles?<br><sup>Share of data-related postings "
                               f"that are data roles · {scope} · 95% CI</sup>", "data_role_share",
                               "Share that are data roles", height=620)
                    st.caption(f"Industries with fewer than {MIN_N} matching postings, or unknown, are hidden.")
        with c_right:
            with st.container(border=True):
                only_a = st.radio("Count", ["Data roles and data-skill jobs", "Data roles only"], horizontal=True,
                                  key="cat_count") == "Data roles only"
                vj = df[df.category_label.notna()]
                cat = market_cat.assign(category=market_cat.category.map(CATEGORY)).set_index("category") \
                    .rename(columns={"n_postings": "total"})
                cat["n"] = (vj[vj.tier == "A"] if only_a else vj).category_label.value_counts() \
                    .reindex(cat.index).fillna(0).astype(int)
                kind_txt = "data roles" if only_a else "data-related"
                share_bars(cat, f"How common are {kind_txt} jobs in each job category?<br><sup>"
                           f"{cat.n.sum() / cat.total.sum():.1%} of all job ads overall · 95% CI</sup>",
                           "category_share", "Share of all job ads in the category", height=620)
                st.caption("All of Vietnam, VietJobs ads only (Jul–Oct 2025); TopCV ads have no job category. This chart "
                           "ignores the sidebar filters." + ("" if only_a else " Shares are probably too low, above all "
                           "in marketing, where our keyword filter misses the most data-skill jobs."))

# ---------- page: skills ----------
elif page == "skills":
    if f.empty:
        st.info("No postings in this province match the filters.")
    else:
        with st.container(border=True):
            s1, s2, s3 = st.columns([2.1, 1.0, 1.1], gap="medium", vertical_alignment="center")
            concrete = s1.toggle("Hide generic skills (Excel, Google Sheets)", value=True)
            top_n = s2.slider("Number of skills", 5, 30, 15)
            dims = {"Region": "region3", "Posting type": "tier_label", "Role": "role_label",
                    "Company industry": "domain_label", "Job category": "category_label", "Source": "source_label"}
            dim = s3.selectbox("Compare by", list(dims), index=0)

        pool = [s for s in SKILLS if not (concrete and s in NOT_CONCRETE)]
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
        # Many long group names (industries, job categories) need the full width; otherwise side by side.
        sk_left, sk_right = (st.container(), st.container()) if len(keep) > 4 else \
            st.columns([1, 1.15], gap="medium")
        with sk_left:
            with st.container(border=True):
                k = f[pool].sum().sort_values(ascending=False).head(top_n)
                lo, hi = wilson(k.values, len(f))
                sk_t = pd.DataFrame({"skill": [s[3:] for s in k.index], "postings": k.values, "share": k.values / len(f),
                                     "ci_low": lo, "ci_high": hi}).iloc[::-1]
                fig = px.bar(sk_t, x="share", y="skill", orientation="h", text=sk_t.share.map("{:.0%}".format),
                             error_x=sk_t.ci_high - sk_t.share, error_x_minus=sk_t.share - sk_t.ci_low,
                             hover_data={"postings": True, "share": ":.1%"},
                             title=f"Most requested skills<br><sup>{len(f):,} postings · 95% CI</sup>",
                             labels={"share": "Share of postings", "skill": ""})
                fig.update_traces(marker_color=AMBER, textposition="inside", insidetextanchor="start",
                                  textfont_color="#0d0d0d", error_x_color=MUTED, error_x_thickness=1.2)
                fig.update_xaxes(tickformat=".0%")
                show(fig, sk_t.iloc[::-1].round(3), "top_skills", height=max(440, 28 * top_n + 140), top=70, right=20)

        with sk_right:
            with st.container(border=True):
                if len(keep) < 2:
                    st.info(f"Need at least two groups with {MIN_N}+ postings to compare. Loosen the filters.")
                else:
                    g = g[g[col].isin(keep)]
                    top = g[pool].mean().sort_values(ascending=False).head(15).index
                    heat = g.groupby(col)[list(top)].mean().T
                    heat_tbl = heat.copy()
                    heat_tbl.index = [s[3:] for s in heat_tbl.index]
                    heat_tbl.columns = [f"{c} (n={sizes[c]})" for c in heat_tbl.columns]
                    heat.index = [s[3:] for s in heat.index]
                    wide = len(keep) > 4  # many long group names: groups as rows, skills across the top
                    if wide:
                        heat = heat.T
                        heat.index = [f"{c} (n={sizes[c]:,})" for c in heat.index]
                    else:
                        heat.columns = [f"{c}<br><sup>n={sizes[c]:,}</sup>" for c in heat.columns]
                    fig = px.imshow(heat, text_auto=".0%", aspect="auto", color_continuous_scale=SEQ, zmin=0,
                                    title=f"Skill demand by {dim.lower()}",
                                    labels=dict(color="Share", x="", y=""))
                    fig.update_coloraxes(colorbar_tickformat=".0%", colorbar_tickfont=dict(color=MUTED))
                    fig.update_xaxes(side="top", tickangle=-35 if wide else 0)
                    fig.update_layout(title=dict(y=0.97, yanchor="top"))
                    show(fig, heat_tbl.reset_index(names="skill").round(3), "heat",
                         height=max(440, 36 * (len(keep) if wide else len(top)) + 230), top=150 if wide else 112,
                         right=16)
                    st.caption(f"Groups with fewer than {MIN_N} postings are hidden. Shares are descriptive."
                               + (" Job categories cover VietJobs ads only." if dim == "Job category" else ""))
                    if dim == "Company industry":
                        mk = df[(df.role == "marketing_digital") & ~df.domain.isin(["unknown", "other"])]
                        mk = mk[mk.domain.map(mk.domain.value_counts()) >= 20].groupby("domain_label")
                        gaps = []
                        for s in ("A/B testing", "LLM / GenAI"):
                            v = mk[f"sk_{s}"].mean()
                            gaps.append(f"{s} is named in {v.max():.0%} of their ads in {v.idxmax()} but "
                                        f"{v.min():.0%} in {v.idxmin()}")
                        st.info("**For digital marketers, the industry matters.** " + "; ".join(gaps)
                                + ". (All of Vietnam. Some of these industries have only about 20 such ads, so treat "
                                  "the figures as rough.)")

        who = f[~f.domain.isin(["unknown", "tech_software_telecom"])]
        common = f.loc[f.domain != "unknown", CONCRETE].mean().nlargest(12).index
        common = [s for s in common if who[s].sum() >= MIN_N]
        if common and who.role.nunique() > 1:
            with st.container(border=True):
                rows = []
                for s in common:
                    counts = who.role_label[who[s] == 1].value_counts()
                    rows.append({"skill": f"{s[3:]} (n={counts.sum()})", "role": counts.index[0],
                                 "share": counts.iloc[0] / counts.sum()})
                own = pd.DataFrame(rows).sort_values("share")
                fig = go.Figure()
                fig.add_bar(x=own.share, y=own.skill, orientation="h", name="Most common role", marker_color=AMBER,
                            customdata=own.role, hovertemplate="%{y}<br>%{customdata}: %{x:.0%}<extra></extra>",
                            text=own.share.map("{:.0%}".format), textposition="inside", insidetextanchor="start",
                            textfont_color=SEAM)
                fig.add_bar(x=1 - own.share, y=own.skill, orientation="h", name="All other roles",
                            marker_color=BORDER_STRONG, hovertemplate="%{y}<br>All other roles: %{x:.0%}<extra></extra>")
                fig.add_scatter(x=[1.01] * len(own), y=own.skill, mode="text", text=own.role,
                                textposition="middle right", textfont=dict(color=INK), hoverinfo="skip", showlegend=False)
                fig.update_layout(barmode="stack", title=f"Who asks for each skill?<br><sup>The role that asks for it "
                                  f"most often, outside tech · {scope}</sup>",
                                  legend=dict(orientation="h", y=-0.1, x=0, traceorder="normal"))
                fig.update_xaxes(tickformat=".0%", range=[0, 1.35], tickvals=[0, .2, .4, .6, .8, 1])
                fig.update_yaxes(showgrid=False)  # grid lines would run through the role names
                show(fig, own.iloc[::-1].round(3), "skill_owner", height=34 * len(own) + 170, top=70)
                st.caption("A long bar means the skill mostly belongs to one job; a short bar means many jobs use it. "
                           "Tech companies and unknown industries are left out, as are skills with fewer than "
                           f"{MIN_N} such postings.")

# ---------- page: salary ----------
elif page == "salary":
    if f.empty:
        st.info("No postings in this province match the filters.")
    elif len(sal) < 10:
        st.info("Fewer than 10 postings with a disclosed salary match the filters.")
    else:
        st.caption(f"{len(sal):,} postings with a disclosed salary range in Vietnam. Salary = midpoint of the "
                   "advertised range, million VND per month. Ads saying 'Thoả thuận' are not included.")
        with st.container(border=True):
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
            show(fig, tbl, "sal_role", height=34 * len(order) + 140, right=20)

        left, right = st.columns(2, gap="medium")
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
            with st.container(border=True):
                show(fig, ex.round(1), "sal_exp", right=20)
        rg = sal.groupby("region3").salary_avg.agg(["median", "count"]).reset_index()
        fig = px.bar(rg, x="region3", y="median", text=rg["median"].map("{:.1f}".format),
                     hover_data={"count": True}, title="Median salary by region",
                     labels={"median": "Million VND / month", "region3": ""})
        fig.update_traces(marker_color=AMBER, textposition="outside", textfont=dict(color=INK), cliponaxis=False)
        with right:
            with st.container(border=True):
                show(fig, rg.round(1), "sal_region", right=20)

        rows = []
        for s in (s for s in SKILLS if s not in NOT_CONCRETE):
            has = sal[s] == 1
            if has.sum() >= 15:
                rows.append({"skill": s[3:], "with skill": sal.salary_avg[has].median(),
                             "without": sal.salary_avg[~has].median(), "n with skill": int(has.sum())})
        if rows:
            with st.container(border=True):
                prem = pd.DataFrame(rows)
                prem["difference"] = prem["with skill"] - prem["without"]
                prem = prem.sort_values("difference")
                fig = px.bar(prem, x="difference", y="skill", orientation="h",
                             hover_data={"with skill": ":.1f", "without": ":.1f", "n with skill": True},
                             title="Raw salary difference by skill (with skill minus without, uncontrolled)",
                             labels={"difference": "Million VND / month", "skill": ""})
                fig.update_traces(marker_color=np.where(prem.difference >= 0, AMBER, "#5a544b"))
                show(fig, prem.round(1), "sal_skill", height=26 * len(prem) + 140, right=20)
                st.caption("Raw differences mix the effect of the skill with role, seniority and location. "
                           "The Salary Estimator controls for those.")

# ---------- page: estimator ----------
elif page == "estimator":
    fit, train, groups, mae = salary_model(df)
    st.markdown(
        f'<div class="folio-page-head"><div class="folio-page-h2">Salary Estimator</div>'
        f'<div class="folio-page-sub">Log-salary OLS model trained on {len(train):,} disclosed Vietnamese job ads '
        f'(R² {fit.rsquared:.2f} · 5-fold CV MAE ±{mae:.1f}M ₫).</div></div>',
        unsafe_allow_html=True,
    )
    e_left, e_right = st.columns([1, 1.35], gap="medium")
    with e_left:
        with st.container(border=True):
            role_levels = sorted(train.role_m.unique(), key=lambda r: ROLE.get(r, r))
            dom_levels = sorted(train.domain_m.unique(), key=lambda d: DOMAIN.get(d, d))
            role_in = st.selectbox("Role", role_levels, format_func=lambda r: ROLE.get(r, r),
                                   index=role_levels.index("da_bi") if "da_bi" in role_levels else 0)
            c_loc, c_dom = st.columns(2)
            region_in = c_loc.selectbox("Location", ["Hà Nội", "Hồ Chí Minh", "Other Vietnam"])
            dom_in = c_dom.selectbox("Company industry", dom_levels, format_func=lambda d: DOMAIN.get(d, d),
                                     index=dom_levels.index("unknown") if "unknown" in dom_levels else 0)
            exp_in = st.slider("Years of experience required", 0.0, 10.0, 2.0, 0.5)
            skills_in = st.multiselect("Skill areas the job requires", groups, format_func=GROUP.get,
                                       default=[g for g in ("grp_database", "grp_bi_viz") if g in groups])
            row = pd.DataFrame([{"role_m": role_in, "region3": region_in, "exp": exp_in, "domain_m": dom_in,
                                 "source": "topcv_crawl", **{g: int(g in skills_in) for g in groups}}])
            pred = fit.get_prediction(row).summary_frame(alpha=0.2).iloc[0]
            est_val = million(np.exp(pred["mean"]))
            est_band = f"{np.exp(pred.obs_ci_lower):,.0f} – {np.exp(pred.obs_ci_upper):,.0f}M ₫"
            st.html(
                "<style>"
                ".fm-est{background:#201e1b;border:1px solid rgba(255,170,51,0.4);border-radius:10px;padding:16px;"
                "margin-top:8px;font-family:'Manrope',sans-serif}"
                ".fm-est-lbl{color:#a69f94;font-size:12px;font-weight:600;margin-bottom:4px}"
                ".fm-est-val{color:#ffd580;font-size:30px;font-weight:800;font-variant-numeric:tabular-nums;"
                "line-height:1.15;margin-bottom:8px}"
                ".fm-est-band{color:#faf7f2;font-size:13px;font-weight:600}"
                ".fm-est-band span{color:#a69f94;font-weight:500}"
                "</style>"
                f'<div class="fm-est">'
                f'<div class="fm-est-lbl">Typical advertised salary (2026 market)</div>'
                f'<div class="fm-est-val">{html.escape(est_val)}</div>'
                f'<div class="fm-est-band"><span>80% of similar ads fall between </span>{html.escape(est_band)}</div>'
                f'</div>'
            )

    with e_right:
        with st.container(border=True):
            ci = fit.conf_int()
            eff = pd.DataFrame({"skill area": [GROUP[g] for g in groups], "effect": np.expm1(fit.params[groups]).values,
                                "low": np.expm1(ci.loc[groups, 0]).values, "high": np.expm1(ci.loc[groups, 1]).values,
                                "p_value": fit.pvalues[groups].values}).sort_values("effect")
            eff["significant"] = np.where(eff.p_value < 0.05, "p < 0.05", "not significant")
            fig = px.scatter(eff, x="effect", y="skill area", color="significant",
                             error_x=eff.high - eff.effect, error_x_minus=eff.effect - eff.low,
                             color_discrete_map={"p < 0.05": AMBER, "not significant": "#6e685f"},
                             title="Salary effect by skill area (95% CI)<br><sup>Holding role, location, experience &amp; industry fixed</sup>",
                             labels={"effect": "Change in advertised salary", "skill area": ""})
            fig.add_vline(x=0, line_color="#5a544b", line_width=1)
            fig.update_traces(marker_size=10)
            fig.update_xaxes(tickformat="+.0%")
            show(fig, eff.round(3), "effects", height=40 * len(groups) + 150, top=72, right=24)
            st.caption("Associations in advertised salaries, not causal effects. Ads hiding salary are excluded.")

# ---------- page: career match ----------
elif page == "matcher":
    st.markdown(
        '<div class="folio-page-head"><div class="folio-page-h2">Career Match &amp; Learning Roadmap</div>'
        '<div class="folio-page-sub">Compare your CV or skills with Vietnamese employer demand across all postings in Vietnam. '
        'Processed in memory only; nothing leaves the app unless you tick AI.</div></div>',
        unsafe_allow_html=True,
    )
    try:
        api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
    except Exception:  # no secrets file
        api_key = os.environ.get("GEMINI_API_KEY")

    m_left, m_right = st.columns([1, 1.15], gap="medium")
    with m_left:
        with st.container(border=True):
            st.button("Try a sample CV", type="primary", on_click=lambda: st.session_state.update(cv_text=SAMPLE_CV))
            up = st.file_uploader("CV (PDF or TXT)", type=["pdf", "txt"])
            cv = st.text_area("…or paste CV text", height=130, key="cv_text")
            if up is not None:
                try:
                    cv = up.getvalue().decode("utf-8", "ignore") if up.name.endswith(".txt") else career.pdf_text(up)
                except Exception as e:
                    st.warning(f"Could not read the file ({type(e).__name__}); paste the text instead.")
            names = sorted(s[3:] for s in SKILLS)
            cv_id = hash(cv)
            use_ai = False
            if api_key:
                use_ai = st.checkbox("Use AI (Google Gemini) to read my CV and write my roadmap",
                                     help="Emails, phone numbers and links are removed first, but names and employers are "
                                          "not. Off = keyword matching only, nothing leaves this app.")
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
            have = st.multiselect("Your skills", names, default=detected, key=f"have_{cv_id}_{bool(ai)}")
            my_exp = st.number_input("Years of experience", 0.0, 30.0, float(ai.get("years") or 0.0), 0.5,
                                     key=f"exp_{cv_id}_{bool(ai)}")

    with m_right:
        with st.container(border=True):
            if not have:
                st.info("Add at least one skill on the left — or click **Try a sample CV** — to rank matching roles.")
            else:
                ranked = career.rank_roles(career.role_profiles(df, SKILLS, MIN_N), have)
                top = pd.DataFrame({"Role": [ROLE.get(r["role"], r["role"]) for r in ranked],
                                    "Match": [r["score"] for r in ranked], "Ads": [r["n"] for r in ranked]})
                fig = px.bar(top.head(8).iloc[::-1], x="Match", y="Role",
                             text=top.head(8).iloc[::-1].Match.map("{:.0%}".format),
                             title="How well your skills cover what each role asks for")
                fig.update_traces(marker_color=AMBER, textposition="outside", textfont=dict(color=INK),
                                  cliponaxis=False)
                fig.update_xaxes(tickformat=".0%", range=[0, 1.08])
                show(fig, top.round(3), "match", height=340, right=44)
                pick = st.selectbox("Roadmap for", [r["role"] for r in ranked], format_func=lambda r: ROLE.get(r, r))
                r = next(x for x in ranked if x["role"] == pick)
                sal_txt = million(r["salary"]) if pd.notna(r["salary"]) else "–"
                exp_diff = f"{my_exp - r['exp']:+.1f} yrs vs you"
                st.html(
                    "<style>"
                    ".fm-rm-kpis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:8px 0;"
                    "font-family:'Manrope',sans-serif}"
                    ".fm-rm-k{background:#141311;border:1px solid #26231f;border-radius:10px;padding:11px 12px}"
                    ".fm-rm-kl{color:#a69f94;font-size:11.5px;font-weight:600;margin-bottom:4px}"
                    ".fm-rm-kv{color:#ffd580;font-size:20px;font-weight:800;font-variant-numeric:tabular-nums}"
                    ".fm-rm-kd{color:#7c756b;font-size:11.5px;margin-top:2px}"
                    "</style>"
                    f'<div class="fm-rm-kpis">'
                    f'<div class="fm-rm-k"><div class="fm-rm-kl">Skill match</div>'
                    f'<div class="fm-rm-kv">{r["score"]:.0%}</div></div>'
                    f'<div class="fm-rm-k"><div class="fm-rm-kl">Typical experience asked</div>'
                    f'<div class="fm-rm-kv">{r["exp"]:.1f} yrs</div>'
                    f'<div class="fm-rm-kd">{html.escape(exp_diff)}</div></div>'
                    f'<div class="fm-rm-k"><div class="fm-rm-kl">Median advertised salary</div>'
                    f'<div class="fm-rm-kv">{html.escape(sal_txt)}</div></div>'
                    f'</div>'
                )
                if len(r["matched"]):
                    st.success("You already have: " + ", ".join(f"{k} ({v:.0%})" for k, v in r["matched"].items()))

    if have:
        steps = career.roadmap(r["missing"])
        with st.container(border=True):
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

# ---------- page: explore ----------
elif page == "explore":
    if f.empty:
        st.info("No postings in this province match the filters.")
    else:
        with st.container(border=True):
            cols = {"job_title": "Job title", "tier_label": "Type", "role_label": "Role", "provinces": "Province",
                    "domain_label": "Industry", "salary": "Salary (as advertised)", "salary_avg": "Salary midpoint (M ₫)",
                    "experience_years": "Experience (yrs)", "skill_list": "Skills detected", "source_label": "Source"}
            e1, e2 = st.columns([3.2, 1.1], gap="medium", vertical_alignment="bottom")
            q = e1.text_input("Search job titles", key="explore_q", placeholder="e.g. data analyst, kế toán, marketing")
            view = f
            abroad = province == ALL and st.toggle(
                "Include jobs abroad", help="Mostly US software jobs, few with a salary. They are not counted anywhere else.")
            if abroad:
                view = pd.concat([f, filter_base(everywhere[everywhere.abroad])])
                cols = {"job_title": "Job title", "country": "Country", **cols}
            if q:
                view = view[view.job_title.str.contains(q, case=False, regex=False, na=False)]
            out = view[list(cols)].rename(columns=cols)
            e2.download_button("Download CSV", out.to_csv(index=False).encode("utf-8-sig"),
                               "careermapvn_postings.csv", "text/csv", type="primary", width="stretch")
            st.caption(f"{len(out):,} postings")
            st.dataframe(out, hide_index=True, width="stretch", height=540,
                         column_config={"Salary midpoint (M ₫)": st.column_config.NumberColumn(format="%.1f"),
                                        "Experience (yrs)": st.column_config.NumberColumn(format="%.1f")})

# ---------- page: about ----------
elif page == "about":
    st.markdown(
        '<div class="folio-page-head"><div class="folio-page-h2">About the Data</div>'
        '<div class="folio-page-sub">Classification rules, corpus provenance, skill dictionary, and known limits.</div></div>',
        unsafe_allow_html=True,
    )
    ab1, ab2 = st.columns(2, gap="medium")
    with ab1:
        with st.container(border=True):
            st.markdown("""
**What is counted.** Each Vietnamese job ad is classified as a **data role** (data/BI analyst, data scientist/ML-AI,
data engineer, business analyst, DBA/data governance, quant/risk) or a **data-skill job** (any other occupation whose
ad names a concrete data skill such as SQL, Power BI, Python, Google Analytics, statistics or advanced Excel).
Ads that only mention office software or "data entry" are excluded.
""")
        with st.container(border=True):
            st.markdown("""
**Method.** A broad keyword filter finds candidate ads. One LLM labels type, role and company industry, and two
people check a blind sample. Skills come from a 55-entry dictionary with Vietnamese synonyms.
""")
    with ab2:
        with st.container(border=True):
            st.markdown("""
**Sources.** [VietJobs](https://huggingface.co/datasets/dinhieufam/VietJobs) (48,092 ads, Jul–Oct 2025, pinned
revision) and ads crawled from TopCV in Nov 2026. Reposted ads are merged, so each posting counts once.
All statistics cover jobs in Vietnam; jobs abroad can be shown under Explore Postings.
Province boundaries: 34 provinces after the 2025 merger, from
[vietnamese-provinces-database](https://github.com/thanglequoc/vietnamese-provinces-database) (MIT).
""")
        with st.container(border=True):
            st.markdown("""
**Limits.** Salaries are advertised ranges; about 30–50% of ads hide them. The keyword filter misses some
data-skill jobs, so their counts are a lower bound. Both sources come from TopCV but differ by year and collection method.
""")
    st.caption(f"Full provenance, data dictionary and code: [{REPO}]({REPO}) (see `data/README.md`).")
