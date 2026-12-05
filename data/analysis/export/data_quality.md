# Data-quality report

## Row counts per stage

| stage | rows |
|---|---|
| VietJobs raw (HF revision ea14051) | 48092 |
| TopCV crawl rows pinned in crawl_snapshot_ids.txt | 3347 |
| unique postings after merging + dedup on (title, description) | 38787 |
| rule-filter candidates (step 3) | 3165 |
| + random non-candidates for the recall audit | 300 |
| data-related postings (tier A + B) | 2222 |
| tier A (data roles) | 545 |
| tier B (other occupations requiring data skills) | 1677 |

## Coverage of parsed fields (all unique postings)

| field | non-missing | note |
|---|---|---|
| salary_avg | 69.1% | missing = 'Thoả thuận' or one-sided/ambiguous range |
| experience_years | 99.8% | 'Không yêu cầu' = 0 |
| province | 99.6% | unmapped: 'Toàn quốc', foreign cities, rare districts |
| in Vietnam | 99.7% | |
| reposted ads merged | 24.0% of postings had duplicates | |

## Missingness by source (share of empty values)

```
             salary_avg  experience_years  technical_skills  qualifications  category
source                                                                               
topcv_crawl       0.527             0.018             0.106           0.090       1.0
vietjobs          0.289             0.000             0.115           0.007       0.0
```

## Label provenance

LLM labels: {('openai', 'cx/gpt-6.2-sol'): 3465}; tier counts {'B': 1677, 'none': 1243, 'A': 545}.
Human agreement: see data/analysis/validation/report.md once both annotators finish.

## Known limitations

- Salary is the advertised range midpoint (million VND/month); 'Thoả thuận' postings have no salary.
- Rule filter is recall-oriented, but tier B is a lower bound (recall audit in labels: 7/300 random non-candidates were data-related).
- The two sources differ in period (2025 vs 2026) and portal; keep `source` as a control.
