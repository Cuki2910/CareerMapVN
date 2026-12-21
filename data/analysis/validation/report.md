# Validation report

n = 150 (stratified; 30 from the recall-audit pool)

| field | human-human κ | LLM vs annotator 1 κ | LLM vs annotator 2 κ |
|---|---|---|---|
| tier | 0.85 | 0.85 | 0.89 |
| role | 0.81 | 0.82 | 0.90 |
| domain | 0.36 | 0.32 | 0.79 |

Gold rows (humans agree on tier): 135/150
LLM data-related (A|B) precision 0.99, recall 1.00
LLM tier accuracy 0.96

Confusion (rows = gold, cols = LLM):

```
tier   A   B  none
tier              
A     31   0     0
B      4  47     0
none   0   1    52
```

Independent audit: 8/300 data-related in a random sample of 34740 non-candidates outside the earlier audit. Earlier audit: 1/291 data-related among remaining non-candidates.
Estimated rule-filter recall: 74.1% (2659 candidate positives, ~927 missed; approximate 95% sampling interval 59.7% to 84.9%).
Using the same estimated total, original filter recall was 61.8% (2215 candidate positives).
Estimated exported dataset recall (includes both audits): 74.4%.