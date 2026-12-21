"""Step 5: human validation of the LLM labels.

  sample: write a blind, stratified 150-row sheet for each of two annotators
          (data/analysis/validation/annotator_{1,2}.csv; LLM labels hidden).
  score:  after both sheets are filled, report human-human and LLM-human agreement
          (Cohen's kappa), LLM precision/recall for "data-related" (tier A or B),
          and the estimated number of data jobs the rule filter missed.
"""
import sys
from pathlib import Path

import pandas as pd
from statsmodels.stats.proportion import proportion_confint

sys.path.insert(0, str(Path(__file__).parent))
from importlib import import_module

_label = import_module("04_llm_label")  # single source of the label vocabulary
A_ROLES, B_ROLES, DOMAINS = _label.A_ROLES, _label.B_ROLES, _label.DOMAINS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/analysis"
VAL = DATA / "validation"
SEED = 2010
STRATA = {"A": 40, "B": 50, "none": 30}  # + 30 recall-audit rows = 150
N_AUDIT = 30
FIELDS = ["tier", "role", "domain"]


def kappa(a, b):
    """Cohen's kappa for two equal-length label sequences."""
    a, b = pd.Series(list(a), dtype=str), pd.Series(list(b), dtype=str)
    po = (a == b).mean()
    pe = sum(a.value_counts(normalize=True).get(k, 0) * p for k, p in b.value_counts(normalize=True).items())
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def sample():
    lab = pd.read_parquet(DATA / "labels.parquet")
    if lab.tier.isna().any():
        sys.exit("some rows are unlabelled; finish step 4 first")
    cand = lab[lab.is_candidate]
    parts = [cand[cand.tier == t].sample(n, random_state=SEED) for t, n in STRATA.items()]
    parts.append(lab[lab.recall_audit].sample(N_AUDIT, random_state=SEED))
    s = pd.concat(parts).sample(frac=1, random_state=SEED)
    sheet = s[["id", "job_title", "category", "technical_skills", "description", "requirements_text"]].copy()
    for f in FIELDS:
        sheet[f] = ""
    sheet["note"] = ""
    VAL.mkdir(parents=True, exist_ok=True)
    for k in (1, 2):
        out = VAL / f"annotator_{k}.csv"
        if out.exists():
            sys.exit(f"{out} exists; refusing to overwrite annotations")
        sheet.to_csv(out, index=False, encoding="utf-8-sig")  # utf-8-sig: Excel shows Vietnamese correctly
    print(f"wrote {len(sheet)} rows x 2 to {VAL}")


def score():
    lab = pd.read_parquet(DATA / "labels.parquet").set_index("id")
    h = [pd.read_csv(VAL / f"annotator_{k}.csv", dtype=str, encoding="utf-8-sig",
                     keep_default_na=False, na_values=[""]).set_index("id") for k in (1, 2)]
    allowed = {"tier": {"A", "B", "none"}, "role": set(A_ROLES + B_ROLES + ("none",)), "domain": set(DOMAINS)}
    for k, df in enumerate(h, 1):
        missing = (df[FIELDS].isna() | (df[FIELDS].apply(lambda c: c.str.strip()) == "")).any(axis=1).sum()
        if missing:
            sys.exit(f"annotator_{k}.csv: {missing} rows incomplete")
        for f in FIELDS:  # spreadsheets add spaces / change case; anything else is a typo to fix
            df[f] = df[f].str.strip().map(lambda v: v.upper() if v.upper() in ("A", "B") else v.lower())
            bad = df.loc[~df[f].isin(allowed[f]), f]
            if len(bad):
                sys.exit(f"annotator_{k}.csv: invalid {f} values {sorted(set(bad))[:5]} "
                         "(see data/analysis/validation/README.md)")
    if not h[0].index.equals(h[1].index):
        sys.exit("annotator files contain different rows; do not reorder or delete rows")
    ids = h[0].index
    llm = lab.loc[ids]
    agreed = h[0].tier == h[1].tier
    lines = ["# Validation report", "", f"n = {len(ids)} (stratified; {N_AUDIT} from the recall-audit pool)", "",
             "| field | human-human κ | LLM vs annotator 1 κ | LLM vs annotator 2 κ |", "|---|---|---|---|"]
    for f in FIELDS:
        lines.append(f"| {f} | {kappa(h[0][f], h[1][f]):.2f} | {kappa(llm[f], h[0][f]):.2f} | "
                     f"{kappa(llm[f], h[1][f]):.2f} |")

    # Gold = rows where both humans agree on tier.
    gold = h[0].tier[agreed]
    pred = llm.tier[agreed]
    pos_g, pos_p = gold.isin(["A", "B"]), pred.isin(["A", "B"])
    tp = (pos_g & pos_p).sum()
    lines += ["", f"Gold rows (humans agree on tier): {agreed.sum()}/{len(ids)}",
              f"LLM data-related (A|B) precision {tp / max(pos_p.sum(), 1):.2f}, recall {tp / max(pos_g.sum(), 1):.2f}",
              f"LLM tier accuracy {(gold == pred).mean():.2f}", "",
              "Confusion (rows = gold, cols = LLM):", "", "```\n" + pd.crosstab(gold, pred).to_string() + "\n```", ""]

    # The first audit informed the filter. Its remaining rows have known labels.
    if lab.tier.isna().any():
        sys.exit("some rows are unlabelled; finish step 4 first")
    audit = lab[lab.recall_audit]
    assert not (audit.prior_audit | audit.is_candidate).any(), "recall audit overlaps a reviewed group"
    n_outside = len(pd.read_parquet(DATA / "jobs.parquet", columns=["id"])) - lab.is_candidate.sum()
    prior_outside = lab.prior_audit & ~lab.is_candidate
    population = n_outside - prior_outside.sum()
    positive = lab.tier.isin(["A", "B"])
    known = positive[prior_outside].sum()
    found = positive[lab.is_candidate].sum()
    hits = positive[audit.index].sum()
    if not len(audit) or not found:
        sys.exit("filter recall needs labelled candidates and an audit sample")
    missed = known + population * hits / len(audit)
    original = lab.title_hit | (lab.skill_hits.str.len() > 0)
    previous_found = positive[original].sum()
    lo, hi = proportion_confint(hits, len(audit), method="wilson")
    lines += [f"Independent audit: {hits}/{len(audit)} data-related in a random sample of {population} "
              f"non-candidates outside the earlier audit. Earlier audit: {known}/{prior_outside.sum()} "
              "data-related among remaining non-candidates.",
              f"Estimated rule-filter recall: {found / (found + missed):.1%} "
              f"({found} candidate positives, ~{missed:.0f} missed; approximate 95% sampling interval "
              f"{found / (found + known + population * hi):.1%} to {found / (found + known + population * lo):.1%}).",
              f"Using the same estimated total, original filter recall was "
              f"{previous_found / (found + missed):.1%} ({previous_found} candidate positives).",
              f"Estimated exported dataset recall (includes both audits): "
              f"{positive.sum() / (found + missed):.1%}."]
    (VAL / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    {"sample": sample, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "sample"]()
