<div class="title">

# CareerMapVN

## Data Skills in the Vietnamese Job Market: Where, in Which Industries, and at What Pay

**DATA2010 – Data Science Programming, Fall 2026 · VinUniversity**

**Team:** CareerMapVN

**Members:** Đặng Tuấn Kiệt · Phan Minh Duc · Dung Le

**Repository:** <https://github.com/Cuki2910/CareerMapVN>

**Live dashboard (bonus):** <https://careermapvn.streamlit.app>

**Regenerate this report:** `make report`

</div>

<div class="pb"></div>

## 1. Introduction

### 1.1 Motivation

Students and career-changers in Vietnam keep hearing that "every job now needs data skills", but there is little
public evidence on *which* skills Vietnamese employers actually ask for, *where* those jobs are, and *what they pay*.
Job portals show individual ads, not the market. CareerMapVN turns tens of thousands of Vietnamese job ads into one
analysis-ready table, answers four questions about data-skill demand, and puts the results in an interactive dashboard
so a job seeker can explore them by province, role, industry and salary.

### 1.2 Datasets

| | VietJobs (base) | CareerMapVN crawl |
|---|---|---|
| Origin | Public HuggingFace dataset `dinhieufam/VietJobs` (Pham-Dinh, Nguyen Huy & El-Haj, LREC 2026) | Our crawler (`crawling/`) on public topcv.vn job pages, structured with an LLM |
| Period | July–October 2025 | November 2026 |
| Raw size | 48,092 ads, 16 occupational categories | 3,347 ads (pinned snapshot) |
| Access / licence | Revision `ea14051`, SHA-256 checked; no licence stated, used for non-commercial research | Low-rate crawl (≥10 s per page); TopCV content belongs to TopCV and employers; no candidate data; raw HTML not published |

Both sources share one 15-column schema (title, location, salary text, experience, qualifications, technical and soft
skills, languages, contract type, benefits, category…). After cleaning and de-duplication the project has
**38,787 unique postings** (`all_jobs.csv`) of which **2,668 are data-related** (`data_jobs.csv`, 93 columns: 27
descriptive and 66 binary skill flags). A posting is data-related if it is either

- **Tier A – a data role** (546): data/BI analyst, data scientist/ML engineer, data engineer, business analyst,
  DBA/governance, quant/risk; or
- **Tier B – another job that names a concrete data skill** (2,122): e.g. a marketer using Google Analytics or an
  accountant using Power BI. Plain "office software" or "data entry" does not count.

Key derived variables: `salary_avg` (midpoint, million VND/month), `experience_years`, `provinces`/`regions` (34
provinces after the July 2025 merger), `tier`, `role`, `domain` (hiring company's industry), and `sk_*` flags for
55 skills. The full data dictionary is in `data/README.md`.

### 1.3 Limitations

Salaries are *advertised* ranges and 31% of postings say "Thoả thuận" (negotiable), so pay is missing not at random.
The two sources differ in portal and period, so we never read their difference as a time trend and we control for
`source`. Labels come from one LLM (validated below), and the keyword filter misses some tier B ads, so tier B counts
are a lower bound.

### 1.4 Objectives and research questions

- **Q1 – Location.** Where in Vietnam are data-related jobs concentrated, and which roles dominate each hub?
- **Q2 – Industry.** Which data skills does each employer industry ask for, and is the difference driven by the roles it hires?
- **Q3 – Occupational category.** How common are data-related jobs in each job category, and which skills do they require?
- **Q4 – Salary.** How much does required experience explain advertised salary once role, region and industry are controlled for?

## 2. Data Collection and Preparation

The pipeline is a chain of scripts driven by the `Makefile` (details in `docs/data_pipeline.md`):

| Step | Script | Result |
|---|---|---|
| 1 Fetch | `analysis/01_fetch.py` | Pinned VietJobs revision, checksum verified (48,092 rows) |
| 2 Prepare | `analysis/02_prepare.py` | Unicode NFC, salary re-parsed from text (the numeric columns truncate decimals; VND converted to millions; "Thoả thuận" → missing, never 0), experience → years, 225 location aliases → 34 provinces → 6 regions, reposts merged on (title, description): 51,478 → **38,787** postings |
| 3 Candidates | `analysis/03_candidates.py` | High-recall regex on titles and skills → 3,756 candidates + 591 audit rows |
| 4 Label | `analysis/04_llm_label.py` | One LLM assigns `tier`, `role`, `domain`, validated by a pydantic schema; answers cached in `llm_labels.jsonl` |
| 5 Skills | `analysis/06_skills.py` | 55 regex skills with Vietnamese synonyms → 0/1 matrix (**2,668** rows) |
| 6 Export | `analysis/export.py` | Flat CSVs, `data_quality.md`, compact dashboard data |

Cleaning evidence: merging reposts removed 12,691 duplicate rows (24% of postings had copies); 99.6% of postings
map to a province; salary is known for 69.1% (52.7% missing on TopCV vs 28.9% on VietJobs); experience is known
for 99.8%. No value is imputed.

**Label validation.** Two team members blind-labelled 150 stratified postings. Human–human Cohen's κ is 0.85 for
tier and 0.81 for role, but only 0.36 for domain. On the 135 rows where both humans agree, the LLM's precision for
"data-related" is 0.99, recall 1.00 and tier accuracy 0.96. A random audit of 300 rejected postings found 8
data-related ones (mostly marketing), giving an estimated filter recall of 74% (95% interval 60–85%).

**Exploratory summary** (`scripts/00_eda.ipynb`). The data-related table has no duplicate ids. 84% of rows come from
VietJobs. Marketing/digital (972) and software/IT (462) are the largest roles; data/BI analyst (188) and business
analyst (149) lead tier A. Median advertised salary is 15 M VND/month (IQR 11.5–21.5, max 115), the median
requirement is 2 years of experience, and a posting names 2.5 dictionary skills on average.

## 3. Q1 – Where Are Data-Related Jobs Concentrated?

**Introduction.** Location is the first filter a job seeker applies, and regional concentration matters for
students outside the two largest cities. Features: `provinces`, `regions`, `country`, `tier`, `role`.

**Approach.** We removed 86 overseas postings (2,582 remain), recovered three missing provinces from the raw
`location` text, and exploded multi-location ads so each listed province is counted once (2,653 mentions in 28
provinces). We report counts and shares separately for tier A and tier B, because pooling would let marketing
dominate. Stacked horizontal bars suit ranked categorical counts; a 100% stacked bar compares the two tiers' geography.

**Analysis** (`scripts/01_job_distribution.ipynb`).

<figure><img src="../outputs/01_job_distribution/top10_provinces.png" style="width:72%"><figcaption>Figure 1. Top 10 provinces by data-related job mentions, split by tier.</figcaption></figure>

| Hub | Tier A (core data) | Tier B (data-related) |
|---|---|---|
| Hà Nội | 367 (67.3%) | 1,133 (53.7%) |
| Hồ Chí Minh | 144 (26.4%) | 763 (36.2%) |
| Other provinces | 34 (6.2%) | 212 (10.1%) |

Hà Nội and Hồ Chí Minh City hold **90.7%** of all mentions and **93.8%** of core data roles; Đà Nẵng is a distant
third (59). Within tier A, Hà Nội dominates business analyst (77%) and data engineer (78%) postings, while data/BI
analyst roles are more evenly split (57% Hà Nội, 37% HCMC). In tier B, HCMC slightly outnumbers Hà Nội for sales and
operations roles, and engineering/manufacturing is the only role where other provinces hold a third of postings.

**Discussion.** Data work in Vietnam is a two-city market, and core data roles are even more concentrated than
data-skill jobs, which spread a little more into manufacturing provinces. Multi-location ads count once per province, and the listed
location is where the ad says the job is, not necessarily where the person will work. Outside the top three
provinces every group has fewer than 30 postings, so we do not rank smaller provinces.

## 4. Q2 – Which Data Skills Does Each Industry Ask For?

**Introduction.** A student choosing electives wants to know whether "data skills" means SQL, Google Analytics or
Power BI, and that depends on the industry they target. Features: `domain`, `tier`, `role`, `sk_*`.

**Approach.** We removed overseas jobs and the 32% of domestic postings whose industry is `unknown` (1,769 remain),
pooled tiers A and B (tier A alone has only three industries with ≥30 postings) and kept industries with ≥30
postings. Generic skills (plain Excel, Google Sheets, "data analysis") were dropped. A heatmap shows skill shares
with Wilson 95% intervals in the exported table. Because an industry can differ only because it hires different
roles, we also compared the same role across industries with χ² tests and Benjamini–Hochberg correction, and reran
everything on VietJobs only.

**Analysis** (`scripts/02_skills_by_industry.ipynb`).

<figure><img src="../outputs/02_skills_by_industry/skills_by_industry_heatmap.png" style="width:86%"><figcaption>Figure 2. Share of data-related postings naming each skill, by employer industry (n ≥ 30).</figcaption></figure>

Industries fall into clear skill profiles: **banking & finance (SQL 50%, Python 23%) looks like tech (SQL 44%,
Python 22%)**; retail, education, healthcare and hospitality are led by **Google Analytics** (22–35%); media agencies
and real estate by **LLM/GenAI tools** (32% and 23%); manufacturing by **advanced Excel (21%) and Power BI (19%)**; and
logistics by a reporting mix (SQL 40%, dashboards 30%). Outside tech only 19% of these postings are data roles and
37% are digital-marketing jobs. Holding the role fixed, 4 of 35 role–skill tests differ clearly (adjusted p < 0.05):
A/B testing in marketing jobs (35% in tech vs 4% in hospitality), advanced Excel in finance jobs (67% retail vs 10%
banking), GenAI in marketing jobs, and SQL for business analysts (50% banking vs 17% tech).

**Discussion.** Most of the industry differences come from *which jobs* an industry advertises: Google Analytics
"leads" in retail because retail's data-related ads are mostly marketing jobs. The within-role tests show a few
genuine industry effects. The A/B-testing and GenAI gaps survive the VietJobs-only rerun; the SQL-for-BA result
cannot be checked there (only 14 banking BA ads). Industry labels are the weakest field (human κ 0.36), and dropping
`unknown` industries removes more VietJobs than TopCV ads, so the analysed postings are not a random subset.

## 5. Q3 – How Common Are Data-Related Jobs in Each Occupational Category?

**Introduction.** Q2 only looks *within* data-related jobs. Q3 asks how much of each occupation's market they
represent, which needs a denominator. Features: VietJobs `category` (16 labels), `tier`, `sk_*`, and all 38,787
postings in `all_jobs.csv` for totals.

**Approach.** Only VietJobs has categories, so TopCV is excluded (2,163 data-related of 35,316 domestic VietJobs
ads). For each category we report the data-related share with a Wilson 95% interval, then skill shares for the eight
categories with ≥30 data-related ads. Sensitivity checks: ranking by data roles only (Spearman ρ), and a correction
for the keyword filter's misses using the audit sample.

**Analysis** (`scripts/03_skills_by_category.ipynb`).

<figure><img src="../outputs/03_skills_by_category/data_related_share_by_category.png" style="width:72%"><figcaption>Figure 3. Share of postings in each VietJobs category that are data-related (95% Wilson CI).</figcaption></figure>

Only **6.1%** of domestic VietJobs ads are data-related, and IT and marketing hold 68% of them. **IT has the highest
share (31.6%, CI 29.3–34.0%)** and marketing is second (17.3%) but has the most ads (997 vs 465). Finance, HR, design
and sales follow at 3–4%. Skill profiles differ sharply: IT ads ask for SQL (63%), Python (25%), NoSQL (24%) and ML
(18%); marketing for Google Analytics (39%), GenAI (16%) and A/B testing (10%); finance for advanced Excel (38%), SQL
(20%) and Power BI (18%); logistics for Power BI (30%) and advanced Excel (28%).

**Discussion.** Data skills are concentrated, not universal: in most occupations fewer than 1 ad in 25 names one.
The ranking is fairly robust (ρ = 0.74 when only data roles are counted), but the filter audit found 6 of 36
rejected marketing ads were data-related, so marketing's true share may be about **31% (24–44%)**, as high as IT.
That correction rests on few ads. Neighbouring small categories differ by under a point and should not be ranked.

## 6. Q4 – How Does Experience Relate to Advertised Salary?

**Introduction.** Salary expectations are the most common question from job seekers. We ask how much a year of
required experience adds once role, region and industry are held fixed. Features: `salary_avg`, `experience_years`,
`role`, `regions`, `domain`, `period`, `skill_count`.

**Approach.** We kept domestic postings with a disclosed salary and experience (**n = 1,568**; 1,014 negotiable ads
excluded). Small role, region and domain groups were merged to avoid unstable estimates. Model 1 is a simple OLS of
salary on experience; Model 2 adds role, region, domain, period and skill count. Models 3–5 test a log salary, a
quadratic term and an experience × tier interaction. Breusch–Pagan tests showed heteroscedasticity, so every model
uses HC3 robust standard errors; we checked VIF, residuals and Cook's distance, and compared models by 10-fold
cross-validation on the million-VND scale (log predictions back-transformed with Duan's smearing).

**Analysis** (`scripts/04_salary.ipynb`; a parallel log-salary OLS and gradient boosting check is in `analysis/08_salary.py`).

<figure><img src="../outputs/04_salary/predicted_salary.png" style="width:66%"><figcaption>Figure 4. Model 2 predicted salary by required experience for a data/BI analyst (tech) and a digital marketer, Hà Nội, 2 skills (95% CI).</figcaption></figure>

| Model | Adj. R² | CV R² | CV MAE (M VND) | Experience effect |
|---|---|---|---|---|
| M1 simple linear | 0.393 | 0.391 | 5.26 | +5.16 M/yr |
| **M2 multiple linear** | **0.466** | **0.446** | **4.96** | **+4.77 M/yr (CI 4.32–5.22)** |
| M3 log-linear | 0.486 (log) | 0.401 | 5.11 | +34% /yr |
| M4 quadratic | 0.468 | 0.446 | 4.95 | quadratic term p = 0.21 |
| M5 exp × tier A | 0.470 | 0.448 | 4.96 | interaction p = 0.06 |

Median salary rises from 8 M VND with no experience to 17 M at two years and 32 M at five. In Model 2 each required
year adds **4.8 M VND/month**; HCMC ads pay 1.3 M less than Hà Nội and other provinces 1.7 M less; each extra listed
skill adds 0.5 M; period (2025 vs 2026) has no effect (p = 0.93). Experience is by far the strongest block (Type-II
ANOVA F = 847), followed by role (F = 6.4). Maximum VIF is 1.65, no observation has Cook's D > 0.5, and trimming
salaries above 60 M or experience above 5 years only lowers the slope to 4.4 M.

**Discussion.** We chose Model 2: the log, quadratic and interaction variants do not improve out-of-sample error, and
Model 2 is directly interpretable in VND. Experience explains about 39% of advertised pay on its own and controls
add about 7 points; the remaining half reflects company, seniority wording and negotiation we cannot observe.
Residuals are right-skewed, so intervals for very high salaries are less reliable. The model describes ads that
disclose pay (69% of postings overall), which may differ systematically from negotiable ones, and is
associative, not causal.

## 7. Conclusion

Data-skill demand in Vietnam is real but narrow and concentrated. About 6% of ads qualify; nine in ten are in Hà Nội
or HCMC; and IT and marketing supply two-thirds of them. "Data skills" mean different things by context: SQL and
Python in tech and banking, Google Analytics and GenAI tools in marketing-heavy industries, advanced Excel and Power BI
in manufacturing, finance and logistics. Most industry differences reflect the jobs each industry hires, with a few
genuine within-role gaps. Experience is the dominant driver of advertised pay (~4.8 M VND per year), with a
Hà Nội premium and a small reward for broader skill lists.

For a student this suggests: learn SQL first for tech/finance, add web analytics and experimentation for marketing,
and expect advertised entry-level pay of about 8–14 M VND/month (median for 0–1 year), rising
about 4–5 M per year of experience. **Extensions:** repeat the TopCV crawl
over several months for a genuine trend, add a second LLM or human labels for `domain`, model salary with company
fixed effects, and link skills to job-seeker CVs (prototyped as *Career Match* in the dashboard).

## 8. Lifecycle Reflection

| Phase | What we did |
|---|---|
| 1 Problem definition | Four questions on location, industry, category and salary, framed for job seekers (§1.4) |
| 2 Data collection | Pinned public dataset + our own polite TopCV crawler with resumable JSON state; provenance and terms in `data/README.md` |
| 3 Cleaning & preparation | Unicode normalisation, salary/experience parsing, province mapping, repost merging, LLM labelling with schema checks, two-annotator validation (§2) |
| 4 EDA | `00_eda.ipynb`: missingness, duplicates, types, distributions |
| 5 Modelling & analysis | Proportions with Wilson CIs, χ² with BH correction, Spearman rank checks, OLS with HC3 and 10-fold CV, GBM check |
| 6 Visualisation | Labelled bar charts, heatmaps and CI plots in `outputs/`, interactive charts in the dashboard |
| 7 Deployment | Pilot: `make analysis` runs the pipeline and all notebooks end to end; `make test` checks parsers and the app; bonus: public Streamlit dashboard |

**Reproducibility.** All inputs are pinned (VietJobs revision + SHA-256, crawl id snapshot, committed LLM label
cache), random seeds are fixed (2010, 42), package versions are pinned, and paths are relative. From a fresh clone,
`make setup && make report` rebuilds every table, figure and this PDF without API keys; `make docker` does the
data steps in a container.

<div class="pb"></div>

## Team Information and Contribution Statement

**Team leader:** Đặng Tuấn Kiệt *(DRAFT – confirm)*

| Member | Role | Main contributions (evidence in commit history) |
|---|---|---|
| Đặng Tuấn Kiệt | Team leader; data engineering and deployment | TopCV crawler and LLM extraction (`crawling/`), preparation and labelling pipeline (`analysis/01–06`), annotator 1 in label validation, `Makefile`/Docker, Streamlit dashboard, report assembly |
| Phan Minh Duc | Analyst – location and salary | EDA, Q1 notebook (`01_job_distribution.ipynb`), province clean-up for Hà Nội, Q4 regression models and diagnostics (`04_salary.ipynb`) |
| Dung Le (dung2929) | Analyst – skills | First VietJobs EDA, Q2 and Q3 notebooks (`02_skills_by_industry.ipynb`, `03_skills_by_category.ipynb`), README, notebook clean-up |

**Annotators:** annotator 1 Đặng Tuấn Kiệt; annotator 2 *(DRAFT – fill in)*.

**Commit counts.** The history shows about 33 commits by Kiệt, 12 by Dung and 6 by Duc. The difference reflects the
type of work rather than effort: the crawler, pipeline and dashboard were built and versioned in many small steps
from mid-November, while each analysis notebook was developed locally and committed in a few larger steps once its
data source was stable (Dung from 6 December, Duc from 9 December). All three members committed their own work.
Commits by `dinhieufam` / Pham Dinh Hieu come from the upstream VietJobs repository this project was forked from
and are not team contributions. No member issues to report. *(DRAFT – the team should confirm this statement.)*

<div class="pb"></div>

## Individual Reflections

*DRAFTS ONLY – each member must rewrite their reflection in their own words before submission.*

### Đặng Tuấn Kiệt

I led the team and owned data collection, preparation and deployment. I built the TopCV crawler with resumable
state and LLM extraction, which collected 3,386 postings, then wrote the pipeline that merges them with VietJobs,
parses salaries and provinces, removes 12,691 reposts and labels data-related jobs with one LLM. I also designed the
blind validation, labelled 150 rows as annotator 1, and built the Streamlit dashboard. The hardest problem was label
quality: an early run that rotated between four LLM providers gave very different tier B rates, so I relabelled
everything with one model, cached the answers and measured agreement with two humans. I learned that
reproducibility has to be designed in from the start: pinning data, caching non-deterministic steps and freezing
the crawl snapshot. In teamwork, I learned that a clear hand-off file and data dictionary save more time than
meetings. Next time I would hand the analysts a stable dataset earlier, so the notebooks did not have to be rerun
after each data refresh.

### Phan Minh Duc

I was responsible for exploratory analysis, the location question (Q1) and the salary question (Q4). For Q1, I
removed overseas postings, recovered missing provinces and exploded multi-location ads, then showed that Hà Nội and
Hồ Chí Minh City hold 90.7% of data-related job mentions. For Q4, I fitted five regression models with robust
standard errors, compared them with 10-fold cross-validation and checked residuals, VIF and Cook's distance. The
main challenge was that salary is skewed and heteroscedastic and many ads hide pay, so I had to justify HC3 errors,
test a log model and state clearly that results only cover ads with a disclosed salary. I learned how to choose a
model by out-of-sample error rather than R², and how to explain coefficients in VND for a non-technical reader. In
the team, I learned to adapt my code when the shared dataset changed. Next time I would agree on the final dataset
version earlier and commit my work in smaller steps.

### Dung Le

I worked on exploratory analysis and the two skills questions: skills by industry (Q2) and by occupational category
(Q3). I computed skill shares with Wilson confidence intervals, compared the same role across industries with
chi-square tests and Benjamini–Hochberg correction, and checked whether the results held with VietJobs data only.
I also maintained parts of the README and cleaned the notebooks before submission. The biggest challenge was that
industry labels were unreliable and a third of postings had no industry, so I added a label check and caveats
instead of over-claiming. Another challenge was that the keyword filter missed some marketing jobs, which I
corrected for using the audit sample. I learned that a clear denominator matters as much as the numbers, and that
sensitivity checks make findings more trustworthy. In teamwork, I learned to keep notebooks consistent when the data
changes. Next time I would write the findings text from the executed outputs so they never go stale.

<div class="pb"></div>

## References

1. Pham-Dinh, H., Nguyen Huy, H., & El-Haj, M. (2026). *VietJobs: A Vietnamese job advertisement dataset.* Proceedings of LREC 2026. <https://huggingface.co/datasets/dinhieufam/VietJobs>
2. TopCV. Job listings, <https://www.topcv.vn> (accessed November 2026).
3. thanglequoc. *vietnamese-provinces-database* (MIT). <https://github.com/thanglequoc/vietnamese-provinces-database>
4. Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37–46.
5. Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *JASA*, 22(158), 209–212.
6. Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate. *JRSS B*, 57(1), 289–300.
7. MacKinnon, J. G., & White, H. (1985). Some heteroskedasticity-consistent covariance matrix estimators. *Journal of Econometrics*, 29(3), 305–325.
8. Duan, N. (1983). Smearing estimate: a nonparametric retransformation method. *JASA*, 78(383), 605–610.
9. Seabold, S., & Perktold, J. (2010). statsmodels: Econometric and statistical modeling with Python. *Proc. 9th Python in Science Conference.*
10. Pedregosa, F. et al. (2011). Scikit-learn: Machine learning in Python. *JMLR*, 12, 2825–2830.

<div class="pb"></div>

## Appendix – Additional Figures

<figure><img src="../outputs/01_job_distribution/core_roles_by_location.png" style="width:60%"><figcaption>Figure A1. Core data roles (tier A) by location.</figcaption></figure>

<figure><img src="../outputs/03_skills_by_category/skills_by_category_heatmap.png" style="width:78%"><figcaption>Figure A2. Skill shares within data-related postings, by VietJobs category.</figcaption></figure>

<figure><img src="../outputs/04_salary/residual_diagnostics.png" style="width:72%"><figcaption>Figure A3. Model 2 residuals vs fitted values and residual histogram.</figcaption></figure>

<div class="pb"></div>

## Bonus – Interactive Deployment

The CareerMapVN dashboard (`dashboard/app.py`, Streamlit) is deployed at <https://careermapvn.streamlit.app> and
runs locally with `make dashboard`. It reads compact files written by `make export`, so it always shows the same
numbers as this report (2,582 domestic data-related postings; 2,668 including jobs abroad).

- **Map & Market Explorer:** a map of the 34 post-merger provinces; selecting a province filters the views.
- **Roles & Industries, Skills, Salary:** interactive versions of Q1–Q4, comparing regions, roles, industries and
  job categories (groups under 30 postings are not compared).
- **Salary Estimator:** an OLS model fitted in the app on the same data, cross-validated, returning a predicted
  salary for a chosen profile.
- **Career Match & Learning Roadmap:** paste a CV or try the sample CV to rank matching roles and list missing skills.
- **Explore Postings:** a filterable table of postings with an "Include jobs abroad" toggle.
- **About the Data:** provenance and limitations. Optional AI features (CV parsing, learning plan) are disabled
  without an API key; everything else works without one.

Engineering: `dashboard/test_app.py` runs in `make test`; a `Dockerfile` and `.devcontainer` make the environment
reproducible; no secrets are committed (`.env.example` only). We will demonstrate the deployed app during
presentation week.
