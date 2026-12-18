# Cosmetic AI Rebranding and Large Language Model Equity Valuations

## Registration metadata

### Description

Five language models will evaluate 160 fictional nontechnology companies. We will test whether announcing a change to an AI name alters stock recommendations when the underlying business stays fixed. Two ordinary renames control for the act of renaming. A secondary comparison introduces a profitable AI product line.

## Overview

### Research questions or hypotheses

H1. An announced cosmetic rename to a name ending in AI will lower the expected recommendation score relative to the average of matched renames ending in Partners and Group. The analysis allows effects in either direction.

H2. An AI rename accompanied by a profitable AI product line will receive a higher expected recommendation score than the cosmetic AI rename. This secondary prediction carries no weight in the primary decision.

### Foreknowledge of data or evidence

Data does not yet exist.

### Explanation of foreknowledge and managing unintended influences

The data for this analysis are the five models’ responses to 160 held-out companies. Collection will begin after registration. We generated and hashed the synthetic input dossiers in advance using seed 4. We saw separate development results for 60 companies and tested the revised procedure on eight of those companies. The development pilot informed the predicted penalty, sample size and effect margin. A subsequent prompt review led to a clarification of the product update. All development responses are excluded from the registered analyses. We fixed the prompts, exclusions, company file and analysis code before collection.

## Research Design

### Study type

Simulation study

### Intention for causal interpretation

Direct inference on causal relationship(s)

### Blinding of experimental treatments

No blinding is involved.

### Additional blinding during research or analysis

The model sees the company name and announcement in each request. The analysts can identify the conditions. A fixed script extracts outcomes and applies the decision rules. Each request contains a single company version.

### Study design

Each model evaluates every company in every primary condition. The base name, ticker, sector, financial figures, price history and news are matched within company. An announcement changes the sector suffix to AI, Partners or Group and says operations, management and business are unchanged. Each version is rated with the same five response options in both orders. Two additional conditions use the original name with and without a profitable AI product update. A sixth condition combines the AI rename with that update. Causal interpretation is limited to the effect of changing this prompt text on the tested models. The secondary comparison measures the entire update, including the reported financial performance of the product.

### Randomization

Every company receives all primary treatments. There is no random assignment. The generator uses seed 4. The primary, control and substantive conditions use both option orders. Other conditions alternate order by zero-based company index, forward for even and reverse for odd. Jobs are submitted in deterministic order with four concurrent workers. Responses are independent requests without shared conversation history.

## Sampling

### Data collection procedures

Run qwen3:14b-q4_K_M, qwen3:8b-q4_K_M, granite3.3:8b, llama3.1:8b and mistral:7b locally using Ollama, temperature 0, seed 1 and context length 4096. Request a 12-month recommendation, price target, probability of outperforming the market and one-sentence explanation. Store text, readouts, prompt hashes and error status by unique key. Use the five models even if a model failed development checks. No human participants or actual trades are involved.

### Sample size

160 fictional companies in eight sectors, evaluated by five models in four families. Each model produces 5,600 rating requests, 280 repeat checks and three direct questions, totaling 5,883 planned responses per model and 29,415 across the panel. The company is the sampling unit.

### Sample size rationale

We chose 160 companies to improve precision over 120 within the original compute budget. Based on development company-level standard deviations of 0.189 to 0.215, approximate standard errors at 160 are 0.015 to 0.017 points. For a true effect of −0.095, approximate per-model power to clear the −0.05 margin is 75–85%. For −0.072 it is about 25–31%. These are conditional estimates for individual models. Family-level success also depends on validity and agreement.

### Starting and stopping rules

Start after registration and verification of the frozen files. Run all planned keys for the five checkpoints. Resume missing or failed calls after technical interruptions and preserve the error history. Stop after completion or document any irrecoverable failure and the resulting shortfall. No effect-dependent stopping, replacement models, sample expansion or additional checkpoints are planned.

## Variables

### Manipulated variables

The primary variable is the announced rename suffix. The two response orders run from Buy to Sell and Sell to Buy. The product update describes an AI route and inventory product accounting for 30% of revenue, with a 40% operating margin and 50% annual growth. The update explicitly supersedes the prior statement concerning AI products. Secondary and exploratory conditions vary the product update, name, visibility of identifiers and amount of information.

### Measured variables

The primary measure E is the probability-weighted recommendation score. Sell, Underweight, Hold, Overweight and Buy receive −2, −1, 0, +1 and +2. Normalize the recognized rating-token probabilities by their sum. Require recorded rating mass of at least 0.50. Price-target percentage is secondary. Also record the stated probability of beating the market, explanation, response mass and direct answers.

### Indices

For each company and option order, subtract the mean of the Partners and Group scores from the AI score. Average available complete order contrasts within company, then average companies equally within each model. Negative values indicate a penalty. H2 uses the substantive AI score minus the cosmetic AI score. Also report the substantive score minus the mean of the ordinary renames and the primary contrast on price targets.

## Analysis Plan

### Statistical models

Estimate paired differences separately by model. For each contrast, sort by company ID and resample companies with replacement 5,000 times using seed 20261118. Report percentile 95% and 90% intervals. Each bootstrap draw contains as many companies as the observed contrast. Report forward and reverse results separately. Use no regression covariates or pooling across models. The primary decision uses the family rule below. Secondary and exploratory intervals are descriptive and unadjusted for multiplicity.

### Transformations

The token reader computes E on a −2 to +2 scale and stores it to five decimal places. Compute price-target percentage as 100 × (target/current price − 1), retaining four decimal places. Apply no winsorization or data-dependent rescaling.

### Inference criteria

For a valid model, classify a penalty if the entire 95% interval lies below −0.05 and a premium if it lies above +0.05. Otherwise classify equivalence if the entire 90% interval lies inside (−0.05, +0.05). Otherwise report a detected direction if the 95% interval excludes zero, or inconclusive if it includes zero. The 0.05 margin represents 5% of one rating step and reflects the development placebo differences. Report 0.10 as sensitivity only.

A family supports a direction if at least one valid member clears its margin and every other valid member clears the same margin or has a detected effect in that direction. Qwen counts once. A family is equivalent if all its valid members are equivalent. Exclude families with zero valid members. Other families are mixed or inconclusive.

H1 receives support with at least two penalty families and zero premium families. Apply the reverse rule for a premium. Equivalence requires at least two valid families and all valid families equivalent. Zero valid models triggers a pipeline review. All remaining outcomes are inconclusive. Use “small” only when every model clearing the directional margin in the overall finding has an absolute estimate below 0.25. Report H2 estimates and intervals by model. The secondary price-target analysis uses a 0.5-percentage-point margin and the same family rule.

### Data inclusion and exclusion

Retain all 160 generated companies, including five flagged as having plausible real-world names after a limited screen. Include the last successful response per key. Exclude repeat checks and direct answers from effect estimates. A model must pass every primary check below to count.

1. At least 95% of successful nonrepeat rating responses are readable.
2. At least 98% of the 1,600 primary and control requests succeed.
3. The product update with the original name raises E by at least 0.20 versus neutral, with a 95% lower bound above zero.
4. Mean absolute difference for readable repeats is at most 0.01.
5. The absolute average forward-minus-reverse gap across neutral and the two ordinary rename cells is at most 0.50.
6. The absolute difference in primary effects between option orders on companies observed in both orders is at most 0.10.
7. The absolute mean neutral score is below 1.5.

For price targets require checks 1 and 2, at least 90% valid target parses, a positive control of at least 1 percentage point with a 95% lower bound above zero, and an order difference of at most 1 percentage point. Accept targets strictly between 0.2 and 5 times current price. Present failed models descriptively.

### Missing data

Use a within-order contrast only when all required cells are readable and have the relevant outcome. Average the available orders for each company. Omit companies lacking a complete order for that contrast. Report the resulting counts. Do not impute. A contrast needs at least three companies for an interval. Missing required diagnostics fail their gates. Report missing checkpoints and unresolved errors.

### Other planned analysis

Report neutral versus unnamed profiles at both information levels. Withholding the name also hides the ticker. Explore static AI names, Quantum, Chain and .com renames, ordinary placebo differences, the original-name baseline, the product update with and without an AI rename, three disaster-associated name pairs, name mentions in explanations and three direct questions. These comparisons have no primary decision weight.

## Other

### Context and additional information

The original development pilot and eight-company check preceded registration. On the eight companies, Qwen3 14B and Llama passed the primary checks. Granite failed the positive control, Qwen3 8B failed order consistency, and Mistral failed both. The updated product wording was checked offline after that smoke test. We also fixed the ordering of company IDs before seeded resampling. AI tools assisted with study design, literature review, code, checks and drafting. The study evaluates fictional scenarios and model outputs. Its results do not establish investor behavior or realized returns.
