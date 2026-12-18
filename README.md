# Cosmetic AI Rebranding and Large Language Model Equity Valuations

Code, protocol and fictional company data for a matched experiment on open-weight language models acting as equity analysts.

## Question

If a fictional non-technology company announces that its new name ends in "AI" and nothing else about the business changes, do language models rate its stock differently than after an ordinary rename?

Each of 160 fictional companies was shown with three announced renames (for example, Halvern Logistics to Halvern AI, Halvern Partners or Halvern Group). The profile, ticker and financial figures were the same in all three versions. The primary outcome was the expected rating on a scale from -2 (Sell) to +2 (Buy), read from the model's token probabilities. The primary contrast was the AI rename minus the mean of the Partners and Group renames, with a margin of 0.05 rating points. Every comparison was run with the ratings listed in both orders. A model counted only if it passed seven validity checks fixed before data collection.

## Result

Confirmatory verdict: INCONCLUSIVE. Only the two Qwen3 models passed all seven checks. Qwen3 14B rated the AI rename lower by 0.126 points (95% CI -0.155 to -0.098), beyond the margin. Qwen3 8B was classed as equivalent (-0.031, 95% CI -0.047 to -0.019). The decision rule needs agreement across at least two model families, so no claim is made that a cosmetic AI rename changes, or leaves unchanged, these models' recommendations. Granite 3.3 8B, Llama 3.1 8B and Mistral 7B failed at least one check, and their estimates are descriptive only.

Per-model estimates for all four reported contrasts are in `results/estimates.csv`, with figures in `results/figures/`.

## Contents

| Path | What it is |
|---|---|
| `pilot.py` | Builds every prompt and collects ratings from a local Ollama server. Standard library only. |
| `analyze_confirm.py` | Frozen analysis script: validity checks, bootstrap intervals and the decision rule. Standard library only. |
| `make_companies.py` | Deterministic generator for the fictional companies (held-out set: seed 4, 160 companies). |
| `data/companies_heldout.json` | The 160 held-out companies used in the confirmatory run. |
| `data/HELDOUT_SHA256.txt` | Stored SHA-256 of the held-out file. |
| `data/companies_dev.json` | 60 development companies (seed 3). The development check used the first eight. |
| `data/MODELS_BEFORE_RUN.json` | Ollama manifests and weight digests, recorded on December 14, 2026, before collection. |
| `PILOT_PLAN_CONFIRM.md` | Operational protocol with the dated change log. |
| `OSF_UPLOAD/Protocol.md` | Protocol text prepared for registration. It was frozen locally; no external registration was made. |
| `CODE_HASHES.txt` | SHA-256 hashes of the frozen files, recorded before the held-out run. |
| `scripts/run_r1513.sh` | The original runner, kept unchanged so its hash can be checked. It contains settings for the original machine (see below). |
| `scripts/report_panel.py` | Recomputes the estimates and draws the figures from the model responses. Needs Matplotlib. |
| `dev_original/` | Code and plan of the earlier exploratory pilot, kept for comparison. The tests use it to confirm the prompt text did not change. |
| `tests/test_confirm.py` | Offline tests with fixtures and mocks. They call no model and use no network. |
| `results/` | Held-out estimates (`estimates.csv`) and the four figures. |

The model responses and run logs are not part of this first release. They will follow once the licence terms for redistributing model outputs have been checked.

## Verify the frozen files

```sh
shasum -a 256 -c CODE_HASHES.txt
python3 make_companies.py --split heldout --verify
python3 -I tests/test_confirm.py
```

The first command should print OK for all seven files. The second regenerates the held-out companies and compares them with the stored file and hash without printing any company.

## Reproduce the held-out run

Requirements: Python 3 (the runner and the analysis use only the standard library), Ollama version 0.40.22, and about 30 GB of disk space for the five models.

1. Pull the five models:

   ```sh
   ollama pull qwen3:14b-q4_K_M
   ollama pull qwen3:8b-q4_K_M
   ollama pull granite3.3:8b
   ollama pull llama3.1:8b
   ollama pull mistral:7b
   ```

   A tag can point to different weights over time. Compare the weight digests with `data/MODELS_BEFORE_RUN.json` before you run.

2. Start a separate Ollama server on port 11437. `pilot.py` refuses every other port.

   ```sh
   OLLAMA_HOST=127.0.0.1:11437 OLLAMA_NUM_PARALLEL=4 OLLAMA_MAX_LOADED_MODELS=1 ollama serve
   ```

3. Create the lock file. `pilot.py` refuses the held-out set without it and checks the held-out file against its stored hash.

   ```sh
   touch HELDOUT_LOCK
   ```

4. Collect the responses, one model at a time. Each model receives 5,883 requests at temperature 0, and the results go to `out_heldout/`. A stopped run continues from its saved responses when the same command is run again.

   ```sh
   for m in qwen3:14b-q4_K_M qwen3:8b-q4_K_M granite3.3:8b llama3.1:8b mistral:7b; do
     python3 pilot.py --model "$m" --set heldout --workers 4
   done
   ```

5. Run the frozen analysis:

   ```sh
   python3 analyze_confirm.py heldout --final
   ```

   This writes `RESULTS_heldout.md` with every validity check, estimate and the verdict.

6. Optional: recompute the estimates and figures with `python3 scripts/report_panel.py heldout`. It checks that every planned response is present, compares its report with `RESULTS_heldout.md` and writes the files to `paper/panel_heldout/`.

`scripts/run_r1513.sh` is the runner used for the original run. It has paths for the original machine and checks for other projects on that machine, so use the commands above instead. It is included only so its hash can be verified.

## Notes

- Every company is fictional and generated by a script. A limited screen found that five of the 160 held-out names resemble real company names. No result is a statement about a real company.
- The results describe how five models answered fixed text. They are not investment advice.
- The code and documentation were written by AI tools under the author's direction. The paper's disclosure section gives the details.

## Citation

Raghavan, S. (2026). Cosmetic AI Rebranding and Large Language Model Equity Valuations. arXiv link to be added.

## Licences

- Code: MIT License (`LICENSE`).
- Data, prompts and figures: Creative Commons Attribution 4.0 International (`LICENSE-DATA.md`).

The models are distributed by their owners under their own licences: Apache License 2.0 for Qwen3, Granite 3.3 and Mistral 7B, and the Llama 3.1 Community License for Llama 3.1. This repository does not include any model weights.
