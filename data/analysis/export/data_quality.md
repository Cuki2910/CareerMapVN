# Data-quality report

## Row counts per stage

| stage | rows |
|---|---|
| VietJobs raw (HF revision ea14051) | 48092 |
| TopCV crawl rows pinned in crawl_snapshot_ids.txt | 3347 |
| unique postings after merging + dedup on (title, description) | 38787 |
| rule-filter candidates (step 3) | 3756 |
| + earlier audit rows still outside the filter | 291 |
| + random non-candidates for the recall audit | 300 |
| data-related postings (tier A + B) | 2668 |
| tier A (data roles) | 546 |
| tier B (other occupations requiring data skills) | 2122 |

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

LLM labels: {('openai', 'cx/gpt-6.2-sol'): 4347}; tier counts {'B': 2122, 'none': 1679, 'A': 546}.
Human agreement: see data/analysis/validation/report.md (two annotators, 150 rows).

## Known limitations

- Salary is the advertised range midpoint (million VND/month); 'Thoả thuận' postings have no salary.
- Rule filter is recall-oriented, but tier B is a lower bound (recall audit in labels: 8/300 random non-candidates were data-related).
- Both sources come from TopCV but differ in period (2025 vs 2026) and collection method; keep `source` as a control.
