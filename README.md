# CareerMapVN

[Open the live dashboard](https://careermapvn.streamlit.app) · [Final report](report/report.pdf) · [Data dictionary](data/README.md) · [Pipeline](docs/data_pipeline.md)

VinUniversity DATA2010, Fall 2026. Which skills do employers request in Vietnam, and how does demand vary by location, industry and occupation?

We combined VietJobs (2025) and TopCV (2026). Of 38,787 distinct postings, 546 were data roles and 2,122 were other jobs requiring data skills. Both sources come from TopCV, but they cover different periods and were collected differently, so these counts cannot establish a year-on-year trend.

## Run the pilot

Use Python 3.12 and GNU Make from the repository root. The first run downloads a checksum-verified VietJobs snapshot. The pinned crawl and cached labels require no API keys.

```bash
git clone https://github.com/Cuki2910/CareerMapVN.git
cd CareerMapVN
make setup
make analysis
make test
make dashboard
```

Open http://localhost:8501 to explore the map, select a province, compare skills, estimate salaries or try Career Match with the sample CV. The dashboard compares regions, roles, industries and job categories using the compact data in `dashboard/`, including `market_by_category.csv`. Its statistics cover 2,582 domestic postings. In Explore Postings, enable **Include jobs abroad** to see all 2,668. The optional AI integration is disabled without credentials.

## Research questions

Start with [exploratory analysis](scripts/00_eda.ipynb). Each notebook writes its tables and figures under [outputs](outputs/).

| Question | Notebook | Result for the pinned sample |
|---|---|---|
| Where are data-related jobs concentrated? | [Q1 · Location](scripts/01_job_distribution.ipynb) | Hà Nội and Hồ Chí Minh City lead the province counts. Multi-location ads can count in both. |
| How common are data-related jobs in each occupational category, and which skills do they require? | [Q2 · Category](scripts/03_skills_by_category.ipynb) | Among domestic VietJobs ads, 31.6% of IT ads and 17.3% of marketing ads met the criteria. TopCV lacks category labels. |
| How does experience relate to advertised salary? | [Q3 · Salary](scripts/04_salary.ipynb) | Compare regression predictions and residuals for jobs with disclosed pay. |

## Reproduce the results

- `make data` rebuilds the tables in [data/analysis/export](data/analysis/export/) and refreshes the dashboard data.
- `make analysis` includes that step, runs the descriptive and salary analyses in [analysis](analysis/), then executes all five notebooks. Executed copies, supplementary tables and the salary model summary go to `data/analysis/results/`.
- `make report` reruns the analysis and renders [report/report.md](report/report.md) to `report/report.pdf` (needs Chrome or Chromium).
- `make validation-report` compares the cached labels with the two human annotations.
- [Crawler instructions](crawling/README.md) cover optional collection. Keep the pinned snapshot for reproduction.

## Contributions

Group 3, led by Le Huy Dung.

| Member | Role |
|---|---|
| Le Huy Dung | Team leader; data analysis: EDA and skills by job category (Q2) |
| Đặng Tuấn Kiệt | Data engineering: crawler, preparation pipeline and dashboard |
| Bui Duy Linh | Data engineering: [BERTopic exploration](https://github.com/longlinh123456/dsp_project); annotator 1 in label validation |
| Phan Minh Duc | Data analysis: EDA, location (Q1) and salary (Q3) |
| Nguyen Tien Khoi Nguyen | Report and deliverables lead; annotator 2 in label validation |

In the [commit history](https://github.com/Cuki2910/CareerMapVN/commits/main/), dung2929 and dung2903 are both Le Huy Dung.

## Credits and license

Province boundaries: simplified from
[thanglequoc/vietnamese-provinces-database](https://github.com/thanglequoc/vietnamese-provinces-database) (MIT).

The base dataset is **VietJobs** (Hieu Pham-Dinh, Hung Nguyen Huy, Mo El-Haj, LREC 2026;
[HuggingFace](https://huggingface.co/datasets/dinhieufam/VietJobs),
[GitHub](https://github.com/dinhieufam/vietjobs)). This repository started as a fork of
the [VinNLP repository](https://github.com/VinNLP/VietJobs).
Code is licensed under the MIT License; see [LICENSE](LICENSE).
