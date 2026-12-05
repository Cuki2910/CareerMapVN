# Validation report

n = 150 (stratified; 30 from the recall-audit pool)

| field | human-human κ | LLM vs annotator 1 κ | LLM vs annotator 2 κ |
|---|---|---|---|
| tier | 0.62 | 0.62 | 0.89 |
| role | 0.60 | 0.62 | 0.90 |
| domain | 0.36 | 0.32 | 0.79 |

Gold rows (humans agree on tier): 113/150
LLM data-related (A|B) precision 0.98, recall 1.00
LLM tier accuracy 0.96

Confusion (rows = gold, cols = LLM):

```
tier   A   B  none
tier              
A     29   0     0
B      4  27     0
none   0   1    52
```

Rule-filter miss rate (LLM on 300 random non-candidates): 2.3% -> ~831 of 35622 non-candidates may be data-related