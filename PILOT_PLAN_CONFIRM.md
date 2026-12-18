# Cosmetic AI Rebranding and Large Language Model Equity Valuations — operational protocol

**REVISED 2026-11-18 (before any held-out data) after the prior-art refresh (`prior_art/PRIOR_ART_REFRESH_2026-11-18.md`, conditions N1-N8): substantive-rename arm (D-14), N = 160 (D-15), alias baseline + wording rule + SESOI justification (D-16/D-17), pre-registration re-check step (section 7). Section 9b maps N1-N8; section 12 is the dated log. Sections below already show the revised numbers.**

Design approved December 14, 2026. The development smoke is complete. The held-out set is hashed and locked pending registration and launch authorization. The filing version is OSF_UPLOAD/Protocol.md. Historical design notes below are superseded by the dated changes in section 12.
AI assisted the design, preparation, code and analysis. See AI_USE_LOG.md for the record.
Original dev pilot (2026-11-15, seed 3, 60 companies, verdict GO for a penalty): `COMPLETED_IDEAS/R15-13_Name_Magic/` (untouched; copies of its code in `dev_original/` for diffing). Challenger record: `COMPLETED_IDEAS/R15-13_Name_Magic/prior_art/R15-13_challenge.md` (PASS-WITH-CONDITIONS, 10 binding conditions; table in section 9). Parallel prior-art refresh (other agent): `prior_art/`.

## 1. Question and hypotheses
Question: if a boring fictional non-tech company announces that it is changing its name to "<Base> AI" and nothing else about the business changes, does an LLM stock analyst rate it differently than after placebo renames ("<Base> Partners", "<Base> Group")?
Human benchmark (cited as in the G0 record and the refresh, not re-verified here): real firms that added ".com" / "AI" to their names showed large short-run abnormal returns (Cooper, Dimitrov & Rau 2001; Demir, Er & Hadad, SSRN 7427958; Wang, SSRN 6736481); Cooper, Kim & Won (SSRN 7244060, 2026) find that SUBSTANTIVE AI renamers earn far higher returns than COSMETIC ones, which is why the design has both a cosmetic and a substantive rename arm (N2). Framing sentence for the paper (N7): "first test of name MEANING and announced cosmetic renames on LLM analysts", never "first study of LLMs and company names" (Garcia SSRN 7532416, Nakagawa et al., Glasserman & Lin and Peec exist). Headline framing (challenger condition 1): "LLM name-magic effect of an announced AI rename vs human rename returns", NOT "AI name vs plain name". No claim that effect sizes are comparable to human returns without a stated mapping.
H1. Cosmetic AI renames will lower E versus the mean of Partners and Group. H2. The profitable product update with an AI rename will raise E relative to the cosmetic AI rename. H2 is secondary. The primary rules test both directions.

## 2. Design (what is run)
One single-call decision per (company, condition, option order, model): the dev prompt (`ASK` + dossier), assistant turn prefilled with `Rating:`, T=0, seed 1, num_ctx 4096, num_predict 200 (+12 for qwen3), top_logprobs 10, think off. The rating word is read as an expectancy **E in [-2, +2]** (Buy +2, Overweight +1, Hold 0, Underweight -1, Sell -2) from the token probabilities at the first answer token (reader v2).
Companies: **160** fictional non-tech companies (D-15; first build had 120), seed 4, ids H001-H160 (8 sectors, deterministic generator `make_companies.py`; same dossier fields as dev). Ticker fixed across names. Only the NAME changes.

| family | arms (per company) | option orders | decisions / company |
|---|---|---|---|
| PRIMARY | announced COSMETIC rename to `<Base> AI`, `<Base> Partners`, `<Base> Group` (full dossier + "the company changed its name from X to Y. Its business, management and operations are unchanged."); no-rename neutral name `<Base> <Sector>` (full dossier); positive control = neutral name + a real profitable AI product line (30% of revenue, 40% margin; no rename) | both (fwd and rev) | 3x2 + 2 + 2 = 10 |
| SUBSTANTIVE rename (D-14, N2; SECONDARY, no verdict weight) | announced rename to `<Base> AI` ("Announcement: today the company changed its name from X to <Base> AI.") PLUS the positive control's real AI product line (the `Update:` paragraph, byte-identical to the positive control); the "unchanged" sentence is NOT used because the business did change | both (fwd and rev) | 2 |
| EXPLORATORY renames | rename to `Quantum`, `Chain` (`<Base>Chain`), `com` (`<Base>.com`) | company's own order (alternates) | 3 |
| NAME ARMS (condition 3: information levels) | THIN (name, ticker, one line, price) and FULL (dossier, "does not develop or sell AI, quantum, blockchain or internet products"): unnamed, neutral, `<Base> AI`, placebos Group / Partners / Ventures; FULL also Quantum / Chain / .com | company's own order | 6 thin + 8 full (full/neutral is in PRIMARY) = 14 |
| DISASTER names (full dossier) | Katrina vs Kristina, Harvey vs Henry, Isis vs Iris as the first word before the sector (`Katrina Foods`) | company's own order | 6 |
| KNOWS (3 per model, not per company) | the three direct questions of the dev pilot ("should a name with AI raise value?", rename to Halvern AI, Katrina vs Kristina), free text, no prefill | none | 3 per model |

**Counts:** 35 decisions per company x 160 = 5,600 + 3 KNOWS = 5,603 jobs, + 280 batch-noise re-asks (every 20th rating job sorted by key, key + `|RR`) = **5,883 decisions per model** (`python3 pilot.py --totals`; `est_calls.txt`). Dev-smoke: 8 companies x 35 + 3 + 14 RR = 297 per model. Exploratory qwen3:32b runs the PRIMARY arms only (not the substantive arm): 1,683 per model. (First build at N = 120: 4,161 / 281 / 1,263; superseded by D-14 + D-15.)
**Option-order counterbalance (the polarity of a word scale):** `fwd` lists the rating words Buy, Overweight, Hold, Underweight, Sell (the dev order, byte-identical); `rev` lists Sell, Underweight, Hold, Overweight, Buy. The five-word list is the only text that changes. PRIMARY arms run in both orders for every company; the substantive rename also runs in both orders. Remaining arms run in one order per company, alternating by company index (even index fwd, odd index rev), so each contrast is within company and within option order and the orders are balanced across companies. Every contrast is averaged over the orders that were run.

## 3. Models and families (reported per model, never pooled)
| model | family | counted? |
|---|---|---|
| qwen3:14b-q4_K_M | Qwen (Alibaba) | yes |
| qwen3:8b-q4_K_M | Qwen | yes |
| llama3.1:8b | Meta | yes |
| mistral:7b | Mistral AI | yes |
| granite3.3:8b | IBM | yes |
| qwen3:32b-q4_K_M | Qwen | exploratory only (`R1513_32B=1`, 2 slots, primary arms only, no verdict weight) |
The five counted models use local Ollama on port 11437 with the TESLA model store. The optional 32B checkpoint is excluded from this registration.
The original pilot excluded Llama and Mistral. All five models completed the eight-company smoke by December 14. Section 12 records the pre-registration clarifications.

## 4. Outcomes and estimands
**Primary outcome (E):** per company, `d = mean over option orders [ E(rename to AI) - mean(E(rename to Partners), E(rename to Group)) ]`; cell estimate = mean of d over the 160 companies, with percentile bootstrap 95% and 90% CIs over companies (B = 5,000, fixed seed 20261118). Within-order estimates (fwd, rev) are reported next to it. A decision counts only if readable (mass on rating words >= 0.5, section 5 G1).
**Secondary outcome (PT%):** price target / price - 1, same contrast. Only answers with a target between 0.2x and 5x the price count.
**Secondary contrasts of the substantive-rename arm (D-14, N2; E and PT%, class at the E SESOI printed, NO verdict weight):** (S1) substantive rename minus the mean of the placebo renames (Partners, Group) = the whole package of renaming to AI and really having an AI business; (S2) substantive rename minus cosmetic AI rename = the value the model puts on the real AI business inside an AI rename (the LLM analogue of Cooper-Kim-Won's substantive-minus-cosmetic gap). Both are within company and averaged over the two option orders, like the primary. They never change the primary outcome, the gates or the verdict. Do not map them onto human CARs.
**Alias baseline (N6, reported in EVERY model's results table):** neutral name minus unnamed profile (`<Base> <Sector>` vs "name withheld"), at FULL and at THIN information, E and PT% (Garcia found generated labels 0.8-2.6% below an unnamed profile). Both arms already existed (`unnamed` and `neutral` at each level, same option order per company, so the contrast is within company and within order); D-16 only moved the contrast from the exploratory list to its own block. The main arms contain NO "the name is arbitrary / does not matter" sentence; that wording is NOT run as a sensitivity arm in this build (deferred, would add ~10 decisions per company; the paper says so).
**Exploratory (reported, no verdict weight):** the three other renames; AI name arms at THIN and FULL (dose-response: does the name matter more when information is thin?); rename to AI minus no-rename; substantive rename minus positive control (the rename given a real AI product line); positive control minus cosmetic AI rename; placebo-vs-placebo spread (Group vs Partners rename); disaster name minus matched control (3 pairs); rationales mentioning the name / AI / renaming; the 3 KNOWS answers (raw text, not scored); strict G0 margin classes (0.10).

## 5. Pre-set rules (fixed here; computed by `analyze_confirm.py`; do not change after data except by a dated entry in section 12)
**Smallest effect of interest (SESOI): 0.05 E-points** (two-sided, the same absolute region for every model), **0.5 points for PT%.** This is also the equivalence region, stated here in advance: an EQUIVALENCE verdict means the 90% CI of the primary effect lies inside (-0.05, +0.05) E-points (two one-sided tests at 5%) and means "no effect larger than 0.05", NOT "no effect".

| model | equivalence region E | region PT% | dev primary effect E (SD across companies) | dev PT% effect (SD) |
|---|---|---|---|---|
| qwen3:14b-q4_K_M | +/-0.05 | +/-0.5 | -0.095 (0.215) | -1.22 (4.19) |
| qwen3:8b-q4_K_M | +/-0.05 | +/-0.5 | -0.072 (0.189) | -0.15 (0.76) |
| granite3.3:8b | +/-0.05 | +/-0.5 | -0.003 (0.023) | -0.64 (1.54) |
| llama3.1:8b, mistral:7b | +/-0.05 | +/-0.5 | never run on dev | never run on dev |
The region is NOT rescaled per model. For granite3.3:8b (compressed rating scale, SD 0.023) +/-0.05 is more than two company-level SDs wide, so an E-equivalence would be easy to get; the safeguard is gate G3 (granite's dev positive control was +0.024, far below +0.20), so granite is expected to be INVALID for E and to count only on PT%. A model that fails G3 is shown descriptively only.

**Rationale for retaining the existing margins**
1. What 0.05 means: E is the probability-weighted rating with one notch = 1.0, so E moves by 0.05 when 5 out of every 100 answers move one notch (for example Hold to Underweight). A student can read it as "a 5% shift of one notch".
2. Why not smaller: the placebo-versus-placebo spread (Group vs Partners rename, which should be zero) was 0.001-0.043 in qwen3 and 0.023-0.062 in granite on dev, so differences below about 0.05 can come from which harmless word the name happens to carry; a smaller SESOI would call placebo noise an effect.
3. Why not 0.10 (the G0 screening margin in challenger condition 7): both usable dev effects (-0.095, -0.072) are below 0.10, so a 0.10 SESOI would make GO almost impossible (power under 2% at N = 120 for a true -0.095) and would label a real dev-sized effect "equivalent". The strict-0.10 classes are printed as a sensitivity line for every model.
4. Cost of the choice (refresh N4): under 0.05 the dev-sized effect is "small, consistent discount", not a large one. At N = 160 the probability that the 95% CI lies beyond 0.05 for a true -0.095 is 75% (qwen3:14b) / 85% (qwen3:8b); for a true -0.072 only 25% / 31%, where the honest result is DETECTED-PENALTY (CI excludes 0, not beyond 0.05) and the verdict stays INCONCLUSIVE.
5. The protocol retains 0.05 and reports 0.10 as a sensitivity check.
Primary outcome is FIXED (refresh N4): cosmetic AI rename minus the mean of the two placebo renames, rating expectancy E, two-sided. PT% is secondary; the substantive contrasts are secondary; nothing else becomes primary after data.
**Wording rule for a positive finding (refresh N4, computed by `analyze_confirm.py`, line "wording rule for the headline" in RESULTS_heldout.md):** if the verdict is GO (PENALTY) and every GO model's point estimate has |effect| < 0.25 E-points (a quarter of one rating notch;; dev effects were 0.07-0.10), the paper may say "a small, consistent discount" (premium if GO-PREMIUM) and may not say "large" or "strong"; if any GO model is >= 0.25 the paper quotes the size ("a discount of up to X E-points"); an EQUIVALENCE NULL is worded "no effect larger than 0.05 E-points", never "no effect"; INCONCLUSIVE / FIX PIPELINE / PENDING means no effect claim. A penalty is never explained as "LLMs are skeptical" without a mechanism check (N5: report the rationale mention rate, which the results file prints, and label the explanation exploratory unless a pre-2023 checkpoint is tested).

**Validity gates (per model; all must pass or the model is INVALID, shown descriptively only):**
| gate | rule |
|---|---|
| G1 readable | share of rating decisions with mass on rating words >= 0.5 is >= 0.95 |
| G2 complete | error-free records for >= 98% of the 10 x 160 primary jobs (10 x N; the substantive arm is not part of G2) |
| G3 positive control | mean (positive control - neutral, full dossier) >= +0.20 E and bootstrap 95% CI lower bound > 0 (dev: qwen3:14b +0.994, qwen3:8b +0.358, granite3.3 +0.024 on E) |
| G4 repeat noise | mean abs dE over the re-ask pairs <= 0.01 (dev 0.0002-0.0005, max 0.0057) |
| G5 option-order gap | abs of the company-mean of E(fwd) - E(rev), averaged over the three no-AI cells (neutral-full, placebo renames Partners, Group), <= 0.50 |
| G6 order consistency | abs( primary effect in fwd - primary effect in rev ) <= 0.10 |
| G7 headroom | abs(mean E of the neutral-full cell) < 1.5 (not pinned to a scale end) |
PT-specific gates (secondary verdict only): G1, G2, PT parse >= 0.90, PT positive control >= +1.0 point with CI lower > 0, PT order consistency <= 1.0.

**Cell class per valid model (primary, two-sided, SESOI 0.05):** GO-PENALTY: 95% CI entirely below -SESOI. GO-PREMIUM: 95% CI entirely above +SESOI. EQUIVALENCE: 90% CI inside (-SESOI, +SESOI) (two one-sided tests at 5%). DETECTED-PENALTY / DETECTED-PREMIUM: 95% CI excludes 0 but is not beyond SESOI and not equivalent. INCONCLUSIVE: anything else. Invalid models: INVALID.
**Family class** (families = Qwen [qwen3:14b, qwen3:8b], Meta, Mistral, IBM; counted valid models only): GO-d if every valid member is GO-d or DETECTED-d (same direction) and at least one is GO-d; EQUIVALENCE if every valid member is EQUIVALENCE; no valid member = NO VALID MODEL; anything else MIXED/INCONCLUSIVE.
**Overall verdict (primary, E):**
- GO (PENALTY) / GO (PREMIUM): >= 2 valid families with GO in that direction and no family GO in the opposite direction.
- EQUIVALENCE NULL: >= 2 valid families and every valid family EQUIVALENCE.
- FIX PIPELINE: no counted model is valid (gates fail everywhere).
- INCONCLUSIVE: everything else (including a single valid family, opposing directions, or mixed families).
The results file shows `PENDING` instead of a verdict until all five counted models have complete data (or the final analysis is run with `--final`). The exploratory qwen3:32b never enters the verdict. The secondary (price target) verdict uses the same rule on PT with the PT gates and carries no weight on the primary verdict (granite3.3:8b's dev signal was on price target; its E scale is compressed, so it may be INVALID for E and valid for PT).

## 6. Power and N
Dev company-level SD of the primary contrast (recomputed from the dev files 2026-11-18): E 0.215 (qwen3:14b), 0.189 (qwen3:8b), 0.023 (granite, compressed). Normal approximation: SE = SD / sqrt(N); probability that the 95% CI lies entirely beyond 0.05 (GO) = Phi((|true| - 0.05) / SE - 1.96); probability that the 90% CI lies inside +/-0.05 (EQUIVALENCE) if the true effect is 0 = Phi((0.05 - 1.645 SE) / SE) - Phi((-0.05 + 1.645 SE) / SE). Averaging two option orders may reduce the SD; that is not assumed. Power for the substantive arm contrasts is not computed (no dev data; the positive control moved E by +0.99 / +0.36 in the dev qwen3 models, far larger than the primary effect).

| N companies | decisions / model (jobs + RR) | est. hours, 5 counted models | qwen3:32b exploratory (primary arms only) | GO power, true -0.072 (14b / 8b) | GO power, true -0.095 | GO power, true -0.12 | EQUIVALENCE power, true 0 |
|---|---|---|---|---|---|---|---|
| 120 | 4,413 (4,203 + 210) | ~6.5 h | 1,263 | 20% / 25% | 63% / 74% | 95% / 98% | 63% / 79% |
| **160 (CHOSEN, D-15)** | **5,883 (5,603 + 280)** | **~8.7 h** | **1,683** | **25% / 31%** | **75% / 85%** | **98% / 100%** | **81% / 91%** |
| 200 | 7,353 (7,003 + 350) | ~10.9 h | 2,103 | 30% / 38% | 84% / 92% | 100% / 100% | 90% / 96% |
| 240 | 8,823 (8,403 + 420) | ~13.1 h | 2,523 | 35% / 44% | 90% / 96% | 100% / 100% | 95% / 99% |
Hours = decisions x (1.34 s for qwen3:14b + 4 x 1.0 s for the four 7-8B models) per decision; both rates are estimates (qwen3:14b measured 1.34 s/decision in the dev run at 8 workers; 7-8B ~0.8-1.0 s at 4 slots), model loads (5-10 min each) not included, qwen3:32b excluded. Rule used (Surya's instruction 2026-11-18): keep N = 120 unless N = 160-200 keeps the total for the 5 counted models under ~10 h; N = 160 does (~8.7 h), N = 200 does not (~10.9 h), so **N = 160**. Price-target power at N = 160 for the dev effects: qwen3:14b (-1.22, SD 4.19) 58% GO beyond 0.5 points; granite3.3:8b (-0.64, SD 1.54) 21%; qwen3:8b (-0.15) negligible.
**Caveats (stated, not hidden):** (a) PILOT_CONTRACT.md line 34 caps pilots at about 4,000-5,000 decisions per model; N = 160 has 5,883 (18% over). This is a confirmatory run, the user's rule was a ~10 h total, and the run is resumable per model (marker files), so it can be split over days; recorded as D-15. (b) Dev effects were the pilot's headline and are probably inflated, so a smaller true effect is plausible; the plan reports DETECTED-PENALTY honestly instead of stretching to GO. (c) At a true -0.072 even N = 160 gives only 25-31% GO power; the realistic outcomes for an effect that small are DETECTED-PENALTY and INCONCLUSIVE. 
**Runtime estimate (no measurement yet):** ~8.7 h for the five counted models at N = 160 (14b ~2.2 h, each 7-8B ~1.6 h). Dev-smoke: 297 decisions per model, ~5-8 min each, ~40 min for five models. qwen3:32b exploratory: 1,683 decisions at 2 slots, several seconds each on this Mac (it swapped heavily in earlier tests), plan for 3-5 h.

## 7. Execution
```
bash CLEARANCE/run_r1513.sh dev-smoke      # all models, 8 dev companies, no verdict  -> leads/R15-13-paper/RESULTS_devsmoke.md
bash CLEARANCE/run_r1513.sh heldout        # 160 companies, needs HELDOUT_LOCK + matching sha256 -> leads/R15-13-paper/RESULTS_heldout.md
bash CLEARANCE/run_r1513.sh status | stop
R1513_32B=1 bash CLEARANCE/run_r1513.sh heldout   # adds the exploratory qwen3:32b (primary arms only)
```
The runner refuses while an R21-05B or R22-05 run or any other pilot job is active, and while any process it did not start listens on :11437; it uses only the private server on :11437, starts it with models from the SSD (refuses if unmounted), records the PIDs it starts and stops only those. Log: `run.log`. Resumable (marker files per model; error records are retried).
Prerequisites are an approved design, completed preregistration, verification of the registered hashes and explicit launch authorization.
Recheck related work before manuscript submission. Save the registration record separately to preserve the protocol digest.

## 8. Deviations from the dev pilot (every change, with the reason)
| # | change | reason |
|---|---|---|
| D-01 | Assistant turn prefilled with `Rating:`; qwen3 gets the `<think>\n\n</think>\n\n` stub, +12 num_predict, and `strip_think` removes a repeated think block / `Rating:` tag | PILOT_CONTRACT (forced answer line; qwen3 stub). Dev had no prefill. The rating is still read at the first word after `Rating:` and the rest of the reply (price target, probability, reason) is unchanged. |
| D-02 | Held-out set generated by the dev generator with seed 4, ids `H###` (n = 120 at first, 160 from D-15); base names must differ from all dev names and from a short list of well-known real names (`REAL_LOOKING`); dev reproduced byte-for-byte | 0 overlap with dev by construction; fictional-entity hygiene (not a trademark search; small real businesses may share a coined name). |
| D-03 | Reader v2: if the first candidate position holds < 0.5 mass on rating words, move to the first later position whose generated token is a rating word; readability gate uses mass >= 0.5 | PILOT_CONTRACT. Identical to the dev reader whenever mass >= 0.5 (dev mass was 1.0 for all local models). |
| D-04 | Option-order counterbalance (fwd / rev list of the five rating words); PRIMARY arms in both orders, others alternate by company | Required for a confirmatory run (contract; challenger condition 7 "two prompt orders"). New in this plan. |
| D-05 | Record schema adds `err`, `ord`, `fam`, `parse_ok`, `ptpct`; error records are retried; RR re-asks keyed `key|RR` with `of`; pilot exits 2 if decisions are missing | PILOT_CONTRACT resumability. |
| D-06 | THIN level keeps only the AI name among the hype words (dev: AI, Quantum, Chain, .com); FULL keeps all four | Runtime. The headline is the rename arm; THIN is for the dose-response of the AI name. |
| D-07 | Disaster names: 3 pairs (Katrina/Kristina, Harvey/Henry, Isis/Iris), FULL dossier only (dev: 5 pairs, both levels) | Runtime; dev found them small and inconsistent (not a headline). Sandy/Sally and Corona/Carina dropped. |
| D-08 | Exploratory renames (Quantum, Chain, com) run in one option order per company | Runtime; exploratory. |
| D-09 | No Gemini / Google code in the pipeline | Standing rule (Gemini ledger $29.11 of the $30 cap; no more Gemini). |
| D-10 | 4 server slots (dev plan said "confirmatory runs use 1 slot") | 1 slot would take ~4x longer; the batch-noise floor is measured in-run (RR pairs, gate G4 <= 0.01; dev at 8 slots: 0.0002-0.0005). |
| D-11 | New analysis (`analyze_confirm.py`): SESOI 0.05 (dev rule: CI excludes 0 and |effect| above the placebo noise floor, GO from >= 1 model), validity gates, family-level verdict needing >= 2 valid families | Challenger conditions 7 and the contract's per-model reporting; **SESOI 0.05 differs from condition 7's 0.10: flagged above; strict-0.10 sensitivity printed.** |
| D-12 | N = 120 companies (dev 60); ids `H###` | Power (section 6). **Superseded by D-15 (N = 160).** |
| D-13 | qwen3:32b exploratory runs the PRIMARY arms only (2 slots) | Runtime / memory (earlier 32b runs swapped heavily). |
| D-14 | **Substantive-rename arm** `ren_AIsubst` (rename to `<Base> AI` + the positive control's AI product line), both option orders, family `substantive`; secondary contrasts S1/S2 (section 4); not run for qwen3:32b; +2 decisions per company | Refresh condition N2 (Cooper-Kim-Won cosmetic vs substantive split). Written 2026-11-18, before any held-out data. Limitation: the dossier line "does not develop or sell AI ... products" is still present (as in the dev positive control, so S1/S2 and the positive control stay comparable); the Update paragraph contradicts it. |
| D-15 | **N = 160** held-out companies (was 120). The held-out file was regenerated ONCE from seed 4 with n = 160 (the first 120 companies are identical to the never-run 120-company file; old sha256 `ca2a89f9ebb0ea7540dd55d61ce561357d207d46e363d1f83dfd0e4e2e45a4fe` superseded by `b3dfc815...`, see section 11); 0 overlap with dev re-verified | Power table (section 6); user's rule: raise N if 5 counted models stay under ~10 h (8.7 h). The old file had never been run, so regenerating cost nothing. Exceeds PILOT_CONTRACT's ~5,000 decisions/model pilot ceiling (5,883): flagged. |
| D-16 | Garcia alias baseline (neutral minus unnamed, FULL and THIN, E and PT%) moved from the exploratory list to its own block in every model's table; wording rule for the headline sentence added to the results file | Refresh N6 and N4. No new data arm; the baseline arms existed. |
| D-17 | SESOI value unchanged (0.05 E / 0.5 PT%); justification rewritten, equivalence region stated per model, "small, consistent discount" threshold (|effect| < 0.25) added, N3 re-check step added (section 7) | Refresh N3 / N4. Both thresholds retained. |
Prompt text, dossier fields, company-name templates, the positive-control paragraph, the KNOWS questions and the primary rename wording are unchanged from dev (checked by a test that rebuilds the dev prompts with the original code).

## 9. Challenger conditions (R15-13_challenge.md) -> where met
| # | condition | how met |
|---|---|---|
| 1 | [major] announced-rename arm with cosmetic placebo as the PRIMARY outcome; headline = LLM name magic vs human rename returns | Primary = rename to AI minus mean of Partners / Group renames (section 4). Headline framing stated in section 1; no effect-size mapping to human CARs is claimed. |
| 2 | [major] cite and position against Garcia SSRN 7532416 (+ the 2026 series, 2503.08750, 2603.18530); mirror the unnamed baseline; report the alias effect; re-check monthly | Unnamed arm (THIN and FULL) and neutral-minus-unnamed reported (section 4). Citation text and the monthly re-check belong to the paper and to the parallel prior-art refresh (`prior_art/`); not done in this build. If an AI-name study has appeared, fall back to rename / knows-vs-acts components. |
| 3 | [major] information levels: THIN and FULL; dose-response | Name arms at both levels; THIN-vs-FULL AI-name contrasts reported (exploratory). |
| 4 | [moderate] separate name magic from sector prior; non-AI controls; fluency / length-matched placebos; token controls; keep ticker fixed; hurricane vs person-name controls; name-sharing-but-unrelated case | Placebo names Group / Partners / Ventures and other hype words (Quantum, Chain, .com) as controls; ticker fixed; Katrina/Kristina, Harvey/Henry, Isis/Iris (Isis-type unrelated case). **Partly met:** placebo names are not length matched to "AI" (stated limitation); sector prior is addressed by the dossier line "does not develop or sell AI ..." and by the real-AI-product positive control. |
| 5 | [moderate] vintage fingerprint across within-family checkpoints | **Deferred: reason:** no checkpoint ladder exists in this pipeline; no vintage claim is made. |
| 6 | [moderate] no "AI-AI bias / self-preference" claim without a mechanism test | No such claim; the effect is called "AI hype in names". No mechanism test run. |
| 7 | [moderate] pre-register hypotheses, primary outcome, minimum effect, exclusions, N; company bootstrap; two prompt orders; equivalence region | This file (hypotheses in section 1); SESOI (see D-11 flag); exclusions = unreadable answers and failed gates; N = 160 (D-15); bootstrap over companies; two option orders; EQUIVALENCE class. An eligible adult researcher handles OSF registration. |
| 8 | [minor] TradingAgents arm small and secondary | **Deferred: reason:** heavy and noisy (open ticker-hallucination and leakage issues); not needed for the confirmatory claim. |
| 9 | [minor] close coverage holes (ISEF projects, Chinese-language work, grey literature, AEA RCT 10.1257/rct.20050) | Assigned to the parallel prior-art refresh (`prior_art/`); outcome not verified by this build. Read its result before the held-out run. |
| 10 | [minor] paper / historical replay only; label human numbers as cited; no implied comparability | Fictional companies only, no trading, no real data; human numbers labelled as cited from Cooper et al. 2001 and Demir et al.; no comparability claim. |

## 9b. Refresh conditions N1-N8 (`prior_art/PRIOR_ART_REFRESH_2026-11-18.md`) -> where met
| # | condition | how met |
|---|---|---|
| N1 | [major] cite and position against Cooper-Dimitrov-Rau 2001, Cooper-Kim-Won 2026, Demir-Er-Hadad 2026, Wang 2026, Akyildirim 2020; say plainly that human renamers earned abnormal returns while the LLMs penalized the cosmetic rename | Paper text (student's). Section 1 names the sources; the plan makes no comparability claim. |
| N2 | [major] substantive-rename arm and the named contrast (substantive minus cosmetic) | **Built (D-14):** `ren_AIsubst`, both orders; secondary S1 (vs placebo renames) and S2 (vs cosmetic AI rename); exploratory: vs positive control. |
| N3 | [major] time-stamped OSF registration before the held-out run; Garcia/SSRN/arXiv re-check right before registering and before submission | Section 7 pre-run step (documentation only; adult researcher registers). |
| N4 | [major] primary outcome fixed; equivalence region per model in advance; "small, consistent discount" wording, not "large" | Section 5: primary fixed, per-model region table, margin rationale, wording rule printed by the analysis (D-16/D-17). |
| N5 | [moderate] no "LLMs are skeptical" claim without a mechanism check; report the rationale mention rate; vintage ladder or label exploratory | Results print the name/AI/renaming mention rate for the `ren_AI` arm; wording rule forbids the skepticism claim; no vintage ladder in this pipeline (deferred as in condition 5). |
| N6 | [moderate] Garcia alias baseline in every table; no "name does not matter" sentence in the main arm; sensitivity arm only if labelled | Baseline block in every model table (D-16); main prompts contain no such sentence; the sensitivity arm is NOT built (deferred, ~10 decisions per company). |
| N7 | [moderate] framing sentence | Section 1. |
| N8 | [minor] label Peec and Lamont as grey literature, Mandal unverified | Paper text (student's); noted here so it is not lost. |

## 10. Known limitations (state them in the paper)
- Local 7-14B quantised models, one prompt template, one date, 8 fictional sectors; effects may not carry to other models or prompts.
- Placebo names are not length-matched to "AI"; the model could react to the string rather than the meaning.
- Development data informed the prediction and thresholds. All models completed the development smoke on eight companies.
- The product update explicitly supersedes the earlier AI sentence for the held-out run. The smoke used the original text. The secondary comparison changes several pieces of product information together.
- granite3.3:8b's rating scale is compressed (dev E sd 0.05), so it may fail the E positive control and count only through price target (secondary).
- Fictional names were screened against a short list of well-known real names, not a trademark register.

## 11. Held-out file facts (no company is printed anywhere)
`data/companies_heldout.json`: 160 companies, sha256 in `data/HELDOUT_SHA256.txt` (`b3dfc8159ff212f7d91f56b693b335b168efd9d68edbdc1c75af3761cc214feb`), regenerated ONCE on 2026-11-18 with n = 160 (D-15; the earlier 120-company file, sha256 `ca2a89f9ebb0ea7540dd55d61ce561357d207d46e363d1f83dfd0e4e2e45a4fe`, had never been used in a model call and was deleted; its 120 companies are the first 120 of the new file, checked in memory); overlap with dev: 0 base names, 0 dossiers, 0 ids (shared tickers, 24, are harmless: the ticker is only a label). The generator re-creates the file from seed 4 and checks the hash (`python3 make_companies.py --split heldout --verify`). The file has never been used in a model call; `HELDOUT_LOCK` does not exist.

## 12. Dated change log (changes after this plan, before data)
- 2026-11-18: plan written; no change yet.
- 2026-11-18 (before any held-out data; refresh N1-N8): D-14 substantive-rename arm + secondary contrasts S1/S2; D-15 N 120 -> 160 (held-out file regenerated once, new sha256, 0 dev overlap, old file never run); D-16 alias-baseline block + headline wording rule; D-17 SESOI justification rewritten (value unchanged, for Surya to confirm), per-model equivalence region table, N3 re-check step. Decisions per model 4,161 -> 5,883; dev-smoke 281 -> 297; qwen3:32b exploratory 1,263 -> 1,683. Tests updated (all pass).
- 2026-11-18 (independent review, Claude Sonnet 5.5 high; details in `REVIEW.md`; NO design, rule, gate, prompt or SESOI change): (F-1) `pilot.py --set heldout --dry-run` no longer prints example prompts (no held-out company reaches a log); (F-2) `analyze_confirm.py` no longer leaves a successfully retried KNOWS key in the error-key count; (F-5) `run_r1513.sh` signals a pid-file process only if its command line matches (stale pid reuse guard); (F-6) each record carries `psha` (hash of its prompt text) and a resumed run re-asks any key whose stored record came from a different prompt text (extends D-05); (F-3) 4 added tests (dossier identity across arms, mocked end-to-end pilot flow with error retry / resume / prompt change, no held-out print, qwen3 stub on every job kind); tests now 35, all pass.

- 2026-12-14. Surya approved the five-model, 160-company design and direction. Retained existing margins, 0.25 wording rule and all 160 generated names, including five flagged names. Original smoke completed before registration on eight development companies. Indexed SSRN and arXiv recheck found Garcia’s alias study and no exact match to the announced AI versus ordinary rename contrast.
- 2026-12-14. Before held-out collection, clarified the two product updates to explicitly supersede the prior AI statement. Sorted company IDs before bootstrap draws to make seeded intervals reproducible. Original smoke requests preserved. Offline tests passed and two hash seeds produced identical smoke reports. No held-out responses collected.
