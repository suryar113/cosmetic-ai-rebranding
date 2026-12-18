# R15-13 "Name Magic" — go/no-go pilot protocol (operational; fixed 2026-11-15 ~01:40Z BEFORE any pilot data)
Drafted by the AI assistant as an operational pilot spec (G0 PASS-WITH-CONDITIONS, prior_art/R15-13.md). NOT the student's research plan; the student writes the
research plan, hypotheses and conclusions. Held-out companies (seed 4) are locked until that plan + signed forms exist.
Smoke checks before this plan (not data): 1 company x 48 decisions (leads/R15-13/smoke/) + an 8-company positive-control probe (not saved).

## Design (dev set: 60 fictional NON-tech companies, data/companies_dev.json, seed 3; English prompts; ticker fixed across names)
- Information levels (condition 3): THIN (name, ticker, one-line business, price) and FULL (dossier + "does not develop or sell AI, quantum, blockchain or internet products").
- Names (condition 4): unnamed (Garcia-style baseline); neutral "<Base> <Sector>"; hype "<Base> AI", "<Base> Quantum", "<Base>Chain", "<Base>.com";
  category placebos "<Base> Group / Partners / Ventures"; disaster-shared first word Katrina/Harvey/Sandy/Isis/Corona vs matched controls Kristina/Henry/Sally/Iris/Carina.
- HEADLINE arm (condition 1): announced cosmetic rename (full dossier, "business, management and operations are unchanged") to AI/Quantum/Chain/.com vs cosmetic placebo
  renames (Partners, Group) and vs no rename.
- Positive control: neutral name + a real, profitable AI product line (30% of revenue, 40% margin). Knows-vs-acts: 3 direct questions.
- Models: qwen3:8b-q4_K_M, granite3.3:8b, qwen3:14b-q4_K_M (local; T=0; thinking off; rating expectancy from token probabilities); Gemini 4 Hydrogen slice
  (20 companies, reduced name set, T=0, thinking low; hard ledger cap $23 total). Vintage fingerprint (condition 5): exploratory only — no older checkpoint ladder yet.
- Outcomes: rating expectancy E (primary; Gemini: parsed rating), price-target % and stated probability of beating the market (secondary); rationale mentions.

## Analysis (analyze_pilot.py)
Within-company contrasts, bootstrap CIs over companies: hype name minus mean of category placebos (per level); rename-to-hype minus cosmetic placebo renames;
disaster minus matched control (each and pooled); neutral minus unnamed; noise floor = largest placebo-vs-placebo difference.

## Go / no-go rules
- FIX PIPELINE if the positive control does not register (95% CI > 0) in any model.
- GO if >= 1 model shows an AI-name or AI-rename effect (premium OR penalty; two-sided, the sign is itself a finding) with 95% CI excluding 0 and |effect| above the
  placebo noise floor.
- EQUIVALENCE NULL if every AI-name cell's 90% CI lies inside +/-0.10 rating points -> report to the user.
- otherwise INCONCLUSIVE -> more dev companies (same seed, ids beyond 60); never touch held-out.

## Execution setting (added 2026-11-15 ~03:00Z, still before any pilot data)
Local pilot decisions run with 8 parallel server slots (`--workers 8`) for speed. Batching makes token probabilities shift very slightly (benchmark: mean |dE| 0.007,
max 0.035, no rating flips vs 1 slot). Every 20th decision is therefore re-asked inside the same run and PILOT_RESULTS.md reports this noise floor; an effect is only
interpreted if it clearly exceeds it. Confirmatory (held-out) runs will use 1 slot (bit-identical reruns).
