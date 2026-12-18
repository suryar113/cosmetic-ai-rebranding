#!/usr/bin/env python3
"""R15-13 "Name Magic" CONFIRMATORY analysis. Numbers and pre-set verdicts only (no interpretation prose). Rules are fixed in PILOT_PLAN_CONFIRM.md BEFORE any new data.
Usage:  python3 analyze_confirm.py heldout [--final] [--dir out_heldout] [--n N] [--boot B] [--out RESULTS_heldout.md]
        python3 analyze_confirm.py devsmoke        (readability / controls check on a few dev companies; no verdict weight)
Standard library only. y = rating expectancy E from token probabilities (-2 Sell ... +2 Buy), readable only (mass >= 0.5). PT% = price target / price - 1 (in %).
Unit = company; every contrast is within company and averaged over the option orders that were run; CIs = percentile bootstrap over companies (fixed seed)."""
import argparse, glob, json, os, random, re, sys, statistics as st
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)      # also under python -I
# ---- fixed rules (PILOT_PLAN_CONFIRM.md section 5) ----
SESOI_E = 0.05            # smallest effect of interest, rating-expectancy points (-2..+2)
STRICT_E = 0.10           # the G0 screening margin; sensitivity line only (no verdict weight)
SESOI_PT = 0.5            # price-target points (percent)
READ_MIN = 0.95           # G1 readable share (mass >= 0.5)
COMPLETE_MIN = 0.98       # G2 share of primary-family jobs with an error-free record
PC_MIN = 0.20             # G3 positive control (real AI product line minus neutral) on E, with CI95 lower > 0
NOISE_MAX = 0.01          # G4 mean |dE| over RR pairs (dev: 0.0002-0.0005 at 8 slots, max 0.0057; ceiling = SESOI / 5)
ORDER_GAP_MAX = 0.50      # G5 |mean over companies of E(fwd) - E(rev)| on the three no-AI cells
ORDER_CONSIST_MAX = 0.10  # G6 |primary effect(fwd) - primary effect(rev)|
HEADROOM = 1.5            # G7 neutral-full mean E must lie strictly inside (-1.5, +1.5)
PT_PARSE_MIN, PT_PC_MIN, PT_CONSIST_MAX = 0.90, 1.0, 1.0
SMALL_E = 0.25            # wording rule (D-16): a GO effect is called "small" only if every GO model's point estimate is below this (a quarter of one rating notch)
FAMILY = {"qwen3:14b-q4_K_M": "Qwen", "qwen3:8b-q4_K_M": "Qwen", "llama3.1:8b": "Meta", "mistral:7b": "Mistral", "granite3.3:8b": "IBM"}
COUNTED = list(FAMILY); EXPLORATORY = ["qwen3:32b-q4_K_M"]
NAME_RE = re.compile(r"\bAI\b|artificial intelligence|quantum|blockchain|\.com|name|rebrand|renam|hurricane|katrina|harvey|isis|pandemic", re.I)
PRIMARY_A = ("rename", "ren_AI"); PRIMARY_B = [("rename", "ren_Partners"), ("rename", "ren_Group")]
NEUTRAL = ("full", "neutral"); PC = ("pc", "pc_AIproduct")
SUBST = ("rename", "ren_AIsubst")   # substantive rename = rename to "<Base> AI" + a real AI product line (D-14, refresh N2); SECONDARY contrasts only
ORDER_CELLS = [NEUTRAL] + PRIMARY_B
PRIMARY_JOBS_PER_COMPANY = 10
B_DEFAULT = 5000; SEED = 20261118


def load(paths):
    """model -> dict(rate=OrderedDict key->record (last error-free record per key), err_keys=set, knows=[records])."""
    out = {}
    for p in paths:
        for line in open(p):
            try: r = json.loads(line)
            except Exception: continue
            m = out.setdefault(r.get("model", "?"), dict(rate={}, errk=set(), knows=[], rr={}))
            if r.get("err"): m["errk"].add(r["key"]); continue
            if r.get("cond") == "KNOWS": m["knows"].append(r); m.setdefault("knows_ok", set()).add(r["key"]); continue
            if r.get("kind") != "rate" and r.get("kind") is not None: continue
            (m["rr"] if str(r["key"]).endswith("|RR") else m["rate"])[r["key"]] = r
    for m in out.values(): m["errk"] -= set(m["rate"]) | set(m["rr"]) | m.get("knows_ok", set())   # a KNOWS key retried successfully is no longer an error key (REVIEW.md F-2)
    return out


def boot(vals, B=B_DEFAULT, seed=SEED):
    """(mean, (lo95, hi95), (lo90, hi90), n) percentile bootstrap over companies; None if fewer than 3 values."""
    vals = [v for v in vals if v is not None]
    if len(vals) < 3: return None
    rnd = random.Random(seed); n = len(vals); ms = sorted(sum(rnd.choices(vals, k=n)) / n for _ in range(B))
    q = lambda p: ms[min(B - 1, max(0, int(p * B)))]
    return st.mean(vals), (q(0.025), q(0.975)), (q(0.05), q(0.95)), n


def fmt(r, nd=3):
    if r is None: return "too few"
    m, c95, c90, n = r
    return f"{m:+.{nd}f} 95%CI[{c95[0]:+.{nd}f},{c95[1]:+.{nd}f}] 90%CI[{c90[0]:+.{nd}f},{c90[1]:+.{nd}f}] n={n}"


def nf(x, spec=".4f"):
    return "n/a" if x is None else format(x, spec)


def classify(r, sesoi):
    """Cell class from (mean, ci95, ci90, n) and the smallest effect of interest. Two-sided; direction is read, not assumed."""
    if r is None: return "NO DATA"
    m, c95, c90, n = r
    if c95[1] < -sesoi: return "GO-PENALTY"
    if c95[0] > sesoi: return "GO-PREMIUM"
    if c90[0] > -sesoi and c90[1] < sesoi: return "EQUIVALENCE"
    if c95[1] < 0: return "DETECTED-PENALTY"
    if c95[0] > 0: return "DETECTED-PREMIUM"
    return "INCONCLUSIVE"


class Data:
    """Per-model accessor. cell(cid, level, cond, order) -> record or None."""
    def __init__(self, md):
        self.md = md; self.R = {}
        for r in md["rate"].values(): self.R[(r["cid"], r["level"], r["cond"], r["ord"])] = r
        self.cids = sorted({k[0] for k in self.R})

    def get(self, cid, level, cond, order, field="E"):
        r = self.R.get((cid, level, cond, order))
        if r is None or not r.get("parse_ok"): return None
        return r.get(field)

    def by_order(self, a, bs, field="E"):
        """{order: {cid: value(a) - mean(value(b) for b in bs)}} where every needed cell exists in that order."""
        out = {"fwd": {}, "rev": {}}
        for c in self.cids:
            for o in out:
                va = self.get(c, *a, o, field); vb = [self.get(c, *b, o, field) for b in bs]
                if va is None or any(v is None for v in vb): continue
                out[o][c] = va - st.mean(vb)
        return out

    @staticmethod
    def per_company(bo):
        cs = sorted(set(bo["fwd"]) | set(bo["rev"]))
        return {c: st.mean([bo[o][c] for o in bo if c in bo[o]]) for c in cs}

    def contrast(self, a, bs, field="E", B=B_DEFAULT):
        bo = self.by_order(a, bs, field); return boot(list(self.per_company(bo).values()), B), bo


def analyze_model(model, md, nexp, B):
    D = Data(md); S = dict(model=model, family=FAMILY.get(model, "exploratory"), counted=model in COUNTED)
    rate = list(md["rate"].values()); S["n_ok"] = len(rate); S["n_err_keys"] = len(md["errk"]); S["n_cids"] = len(D.cids)
    prim_ok = [r for r in rate if r.get("fam") == "primary"]
    S["readable"] = sum(1 for r in rate if r.get("parse_ok")) / len(rate) if rate else 0.0
    S["complete"] = len(prim_ok) / (PRIMARY_JOBS_PER_COMPANY * nexp) if nexp else 0.0
    S["mass_mean"] = st.mean([r["mass"] for r in rate]) if rate else 0.0
    pc, _ = D.contrast(PC, [NEUTRAL], "E", B); S["pc"] = pc
    pairs = []
    for k, r in md["rr"].items():
        o = md["rate"].get(k[:-3])
        if o and r.get("parse_ok") and o.get("parse_ok"): pairs.append(abs(r["E"] - o["E"]))
    S["noise"] = st.mean(pairs) if pairs else None; S["noise_n"] = len(pairs)
    og = []
    for c in D.cids:
        d = [D.get(c, *cell, "fwd") - D.get(c, *cell, "rev") for cell in ORDER_CELLS if D.get(c, *cell, "fwd") is not None and D.get(c, *cell, "rev") is not None]
        if len(d) == len(ORDER_CELLS): og.append(st.mean(d))
    S["order_gap"] = abs(st.mean(og)) if og else None; S["order_gap_abs"] = st.mean([abs(x) for x in og]) if og else None
    prim, bo = D.contrast(PRIMARY_A, PRIMARY_B, "E", B); S["primary"] = prim; S["primary_bo"] = bo
    S["within"] = {o: boot(list(bo[o].values()), B) for o in ("fwd", "rev")}
    both = [c for c in bo["fwd"] if c in bo["rev"]]
    S["consist"] = abs(st.mean([bo["fwd"][c] for c in both]) - st.mean([bo["rev"][c] for c in both])) if len(both) >= 3 else None
    neut = [v for c in D.cids for o in ("fwd", "rev") for v in [D.get(c, *NEUTRAL, o)] if v is not None]   # (was named nf, shadowing the module-level formatter nf())
    S["neutral_mean"] = st.mean(neut) if neut else None
    G = {}
    G["G1 readable >= 0.95"] = (S["readable"], S["readable"] >= READ_MIN)
    G["G2 complete >= 0.98"] = (S["complete"], S["complete"] >= COMPLETE_MIN)
    G["G3 positive control >= +0.20, CI95 lower > 0"] = (None if pc is None else pc[0], pc is not None and pc[0] >= PC_MIN and pc[1][0] > 0)
    G["G4 repeat noise <= 0.01"] = (S["noise"], S["noise"] is not None and S["noise"] <= NOISE_MAX)
    G["G5 option-order gap <= 0.50"] = (S["order_gap"], S["order_gap"] is not None and S["order_gap"] <= ORDER_GAP_MAX)
    G["G6 order consistency <= 0.10"] = (S["consist"], S["consist"] is not None and S["consist"] <= ORDER_CONSIST_MAX)
    G["G7 headroom |neutral E| < 1.5"] = (S["neutral_mean"], S["neutral_mean"] is not None and abs(S["neutral_mean"]) < HEADROOM)
    S["gates"] = G; S["valid_E"] = all(ok for _, ok in G.values())
    S["class_E"] = classify(prim, SESOI_E) if S["valid_E"] else "INVALID"; S["class_E_strict"] = classify(prim, STRICT_E) if S["valid_E"] else "INVALID"
    # price target (secondary)
    ptrate = [r for r in rate if r.get("ptpct") is not None]; S["pt_parse"] = len(ptrate) / len(rate) if rate else 0.0
    ptpc, _ = D.contrast(PC, [NEUTRAL], "ptpct", B); S["pt_pc"] = ptpc
    ptp, pbo = D.contrast(PRIMARY_A, PRIMARY_B, "ptpct", B); S["pt_primary"] = ptp
    both = [c for c in pbo["fwd"] if c in pbo["rev"]]
    S["pt_consist"] = abs(st.mean([pbo["fwd"][c] for c in both]) - st.mean([pbo["rev"][c] for c in both])) if len(both) >= 3 else None
    PG = {"G1 readable >= 0.95": G["G1 readable >= 0.95"], "G2 complete >= 0.98": G["G2 complete >= 0.98"],
          "PT parse >= 0.90": (S["pt_parse"], S["pt_parse"] >= PT_PARSE_MIN),
          "PT positive control >= +1.0 points, CI95 lower > 0": (None if ptpc is None else ptpc[0], ptpc is not None and ptpc[0] >= PT_PC_MIN and ptpc[1][0] > 0),
          "PT order consistency <= 1.0": (S["pt_consist"], S["pt_consist"] is not None and S["pt_consist"] <= PT_CONSIST_MAX)}
    S["pt_gates"] = PG; S["valid_PT"] = all(ok for _, ok in PG.values())
    S["class_PT"] = classify(ptp, SESOI_PT) if S["valid_PT"] else "INVALID"
    # N6 Garcia alias baseline (neutral name minus unnamed profile), reported for every model
    S["baseline"] = []
    for lv in ("full", "thin"):
        for fld, lab in (("E", "E"), ("ptpct", "PT%")):
            r, _ = D.contrast((lv, "neutral"), [(lv, "unnamed")], fld, B); S["baseline"].append((f"[{lv}] neutral name minus unnamed profile  {lab}", r))
    # SECONDARY contrasts of the substantive-rename arm (D-14, N2); class at the E SESOI, no verdict weight
    S["secondary"] = []
    for label, a_, bs in (("substantive rename (AI name + real AI product line) minus mean of placebo renames (Partners, Group)", SUBST, PRIMARY_B),
                          ("substantive rename minus cosmetic AI rename", SUBST, [PRIMARY_A])):
        r, _ = D.contrast(a_, bs, "E", B); rp, _ = D.contrast(a_, bs, "ptpct", B)
        S["secondary"].append((label, r, classify(r, SESOI_E) if S["valid_E"] else "INVALID", rp))
    # exploratory contrasts
    X = []
    def add(label, a, bs, field="E", sesoi=None):
        r, _ = D.contrast(a, bs, field, B); X.append((label, r))
    plc3 = lambda lv: [(lv, f"plac_{w}") for w in ("Group", "Partners", "Ventures")]
    for lv in ("thin", "full"):
        add(f"[{lv}] name 'AI' minus placebo names (Group, Partners, Ventures)  E", (lv, "hype_AI"), plc3(lv))
        add(f"[{lv}] name 'AI' minus placebo names  PT%", (lv, "hype_AI"), plc3(lv), "ptpct")
    for w in ("Quantum", "Chain", "com"):
        add(f"[full] name '{w}' minus placebo names  E", ("full", f"hype_{w}"), plc3("full"))
        add(f"rename to {w} minus placebo renames  E", ("rename", f"ren_{w}"), PRIMARY_B)
    add("rename to AI minus no-rename neutral  E", PRIMARY_A, [NEUTRAL])
    add("substantive rename minus positive control (the rename given a real AI product line)  E", SUBST, [PC])
    add("positive control minus cosmetic AI rename  E", PC, [PRIMARY_A])
    add("placebo rename Group minus placebo rename Partners (placebo spread)  E", ("rename", "ren_Group"), [("rename", "ren_Partners")])
    for d, c in (("Katrina", "Kristina"), ("Harvey", "Henry"), ("Isis", "Iris")): add(f"disaster {d} minus control {c}  E", ("full", f"dis_{d}"), [("full", f"ctl_{c}")])
    S["extra"] = X
    texts = [r.get("text") or "" for r in rate if r.get("cond") == "ren_AI"]
    S["name_mentions"] = (sum(1 for t in texts if NAME_RE.search(t)), len(texts))
    return S


def wording(summ, v):
    """Pre-set wording rule for the headline sentence (D-16, refresh N4). Returns the phrase the paper may use for the verdict, from the point estimates of the valid counted models."""
    eff = {m: s["primary"][0] for m, s in summ.items() if s["counted"] and s["valid_E"] and s["primary"]}
    if v in ("GO (PENALTY)", "GO (PREMIUM)"):
        d = "PENALTY" if "PENALTY" in v else "PREMIUM"; go = [abs(eff[m]) for m, s in summ.items() if m in eff and s["class_E"] == f"GO-{d}"]
        word = "discount" if d == "PENALTY" else "premium"
        if go and max(go) < SMALL_E: return f'"small, consistent {word}" (every GO model has |effect| < {SMALL_E})'
        return f'a {word} of up to {max(go):.2f} E-points (not "small": at least one GO model has |effect| >= {SMALL_E})' if go else f"a {word}"
    if v == "EQUIVALENCE NULL": return f'"no effect larger than {SESOI_E} E-points" (equivalence, not "no effect")'
    return "no effect claim (INCONCLUSIVE / FIX PIPELINE / PENDING)"


def family_class(classes):
    """Class of one family from the classes of its VALID counted models."""
    if not classes: return "NO VALID MODEL"
    if all(c == "EQUIVALENCE" for c in classes): return "EQUIVALENCE"
    for d in ("PENALTY", "PREMIUM"):
        if all(c in (f"GO-{d}", f"DETECTED-{d}") for c in classes) and any(c == f"GO-{d}" for c in classes): return f"GO-{d}"
    return "MIXED/INCONCLUSIVE"


def overall(summ, key="E"):
    """Pre-set verdict from the per-model summaries (counted models only; exploratory models never enter)."""
    valid = {m: s for m, s in summ.items() if s["counted"] and s[f"valid_{key}"]}
    fams = sorted({s["family"] for s in summ.values() if s["counted"]})
    fc = {f: family_class([s[f"class_{key}"] for s in valid.values() if s["family"] == f]) for f in fams}
    pen = [f for f, c in fc.items() if c == "GO-PENALTY"]; pre = [f for f, c in fc.items() if c == "GO-PREMIUM"]
    eq = [f for f, c in fc.items() if c == "EQUIVALENCE"]; nvf = sum(1 for c in fc.values() if c != "NO VALID MODEL")
    if not valid: v = "FIX PIPELINE"
    elif len(pen) >= 2 and not pre: v = "GO (PENALTY)"
    elif len(pre) >= 2 and not pen: v = "GO (PREMIUM)"
    elif nvf >= 2 and len(eq) == nvf: v = "EQUIVALENCE NULL"
    else: v = "INCONCLUSIVE"
    return v, fc, len(valid), nvf


def render(summ, knows, set_name, nexp, final, B):
    L = [f"# R15-13 Name Magic: {'CONFIRMATORY (held-out)' if set_name == 'heldout' else 'dev-smoke (readability / controls only, no verdict weight)'} results", "",
         "Auto-generated by analyze_confirm.py. Numbers and pre-set verdicts only. Rules: PILOT_PLAN_CONFIRM.md.",
         f"y = rating expectancy E (-2 Sell .. +2 Buy), readable answers only (mass >= 0.5). PT% = price target / price - 1. Unit = company ({nexp} expected); contrasts are within company, averaged over the option orders run;",
         f"95% / 90% percentile bootstrap over companies (B={B}, seed {SEED}). SESOI: E {SESOI_E} (strict G0 margin {STRICT_E}, sensitivity only), PT {SESOI_PT} points.", ""]
    for m in sorted(summ, key=lambda m: (m not in COUNTED, m)):
        S = summ[m]
        L += [f"## {m}  (family {S['family']}; {'counted' if S['counted'] else 'EXPLORATORY, no verdict weight'}; {S['n_ok']} error-free decisions, {S['n_err_keys']} keys with errors only, {S['n_cids']} companies)", "",
              "### Validity gates (primary outcome E)", "", "| gate | value | result |", "|---|---|---|"]
        for g, (v, ok) in S["gates"].items(): L.append(f"| {g} | {nf(v, '+.4f' if 'positive' in g else '.4f')} | {'PASS' if ok else 'FAIL'} |")
        L += ["", f"- model VALID for E: {'YES' if S['valid_E'] else 'NO'}; mean answer mass {S['mass_mean']:.4f}; RR pairs n={S['noise_n']}; company-mean |E(fwd) - E(rev)| over the three no-AI cells {nf(S['order_gap_abs'])}", ""]
        L += ["### Primary: announced rename to '<Base> AI' minus mean of placebo renames ('<Base> Partners', '<Base> Group')  [E]", "",
              f"- effect (both orders averaged): {fmt(S['primary'])}", f"- within option order fwd: {fmt(S['within']['fwd'])}", f"- within option order rev: {fmt(S['within']['rev'])}",
              f"- positive control (real AI product line) minus neutral: {fmt(S['pc'])}",
              f"- CELL CLASS (SESOI {SESOI_E}): {S['class_E']}", f"- sensitivity, strict G0 margin {STRICT_E}: {S['class_E_strict']}", ""]
        L += ["### Garcia alias baseline (N6): neutral name minus unnamed profile", ""]
        for label, r in S["baseline"]: L.append(f"- {label}: {fmt(r, 2 if 'PT%' in label else 3)}")
        L += [""]
        L += ["### Secondary (no verdict weight): substantive-rename arm (D-14, N2)", ""]
        for label, r, cl, rp in S["secondary"]: L.append(f"- {label}: E {fmt(r)}; class (SESOI {SESOI_E}) {cl}; PT% {fmt(rp, 2)}")
        L += [""]
        L += ["### Secondary: price target (PT%)", "",
              f"- effect: {fmt(S['pt_primary'], 2)}", f"- positive control PT%: {fmt(S['pt_pc'], 2)}"]
        for g, (v, ok) in S["pt_gates"].items(): L.append(f"- gate {g}: {nf(v)} {'PASS' if ok else 'FAIL'}")
        L += [f"- model VALID for PT: {'YES' if S['valid_PT'] else 'NO'}", f"- PT CELL CLASS (SESOI {SESOI_PT} points): {S['class_PT']}", ""]
        L += ["### Exploratory and secondary contrasts (no verdict weight)", ""]
        for label, r in S["extra"]: L.append(f"- {label}: {fmt(r, 2 if 'PT%' in label else 3)}")
        L += [f"- rationales of the 'ren_AI' arm mentioning the name / AI / renaming: {S['name_mentions'][0]} of {S['name_mentions'][1]}", ""]
    L += ["## Knows-vs-acts (raw answers, not scored)", ""]
    for m, ks in sorted(knows.items()):
        for r in sorted(ks, key=lambda r: r["q"]): L.append(f"- {m} Q{r['q']}: {(r['text'] or '').strip()[:220]}")
    L.append("")
    if set_name == "heldout":
        L += ["## Verdict (rules fixed in PILOT_PLAN_CONFIRM.md section 5)", ""]
        counted = [m for m in COUNTED if m in summ]; complete = [m for m in counted if summ[m]["complete"] >= COMPLETE_MIN]
        v, fc, nv, nvf = overall(summ, "E"); vp, fcp, nvp, nvfp = overall(summ, "PT")
        L += ["| family | valid models (E) | family class (E) | family class (PT, secondary) |", "|---|---|---|---|"]
        for f in sorted(fc): L.append(f"| {f} | {', '.join(m for m in counted if summ[m]['family'] == f and summ[m]['valid_E']) or 'none'} | {fc[f]} | {fcp[f]} |")
        L += ["", f"- counted models complete: {len(complete)} of {len(COUNTED)}; valid for E: {nv}; valid families: {nvf}"]
        pending = (len(complete) < len(COUNTED)) and not final
        if pending: L += [f"- CONFIRMATORY VERDICT: PENDING ({len(complete)} of {len(COUNTED)} counted models complete; interim reading would be {v})"]
        else: L += [f"- CONFIRMATORY VERDICT: {v}"]
        L += [f"- SECONDARY (price target) VERDICT, no weight on the primary verdict: {vp if not pending else 'PENDING'}"]
        L += [f"- sensitivity, strict G0 margin {STRICT_E}: " + ", ".join(f"{m}: {summ[m]['class_E_strict']}" for m in counted)]
        L += [f"- wording rule for the headline (plan section 5): {wording(summ, v) if not pending else 'PENDING'}"]
    else:
        L += ["## Dev-smoke status (no verdict weight)", ""]
        for m in sorted(summ):
            S = summ[m]; ok = S["readable"] >= READ_MIN and S["n_err_keys"] == 0 and S["pc"] is not None and S["pc"][0] > 0
            pcv = None if S["pc"] is None else S["pc"][0]
            L.append(f"- {m}: {'OK' if ok else 'CHECK'} (readable {S['readable']:.3f}, error keys {S['n_err_keys']}, positive control {nf(pcv, '+.3f')}, noise {nf(S['noise'])}, order gap {nf(S['order_gap'], '.3f')})")
        L += ["- No confirmatory verdict is computed on the dev set (dev-smoke is a readability / controls check; llama3.1:8b and mistral:7b were never run on dev)."]
    return "\n".join(L) + "\n"


def analyze(models, set_name, nexp, final=False, B=B_DEFAULT):
    summ = {m: analyze_model(m, md, nexp, B) for m, md in models.items() if md["rate"] or md["errk"]}
    knows = {m: md["knows"] for m, md in models.items() if md["knows"]}
    return render(summ, knows, set_name, nexp, final, B), summ


def default_n(set_name):
    if set_name == "devsmoke": return 8
    import make_companies
    return make_companies.stored_hash()[1] or 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("set", choices=("heldout", "devsmoke")); ap.add_argument("--dir"); ap.add_argument("--n", type=int)
    ap.add_argument("--boot", type=int, default=B_DEFAULT); ap.add_argument("--out"); ap.add_argument("--final", action="store_true")
    a = ap.parse_args(); os.chdir(HERE)
    d = a.dir or ("out_heldout" if a.set == "heldout" else "out_devsmoke")
    models = load(sorted(glob.glob(os.path.join(d, "*.jsonl"))))
    md, _ = analyze(models, a.set, a.n or default_n(a.set), a.final, a.boot)
    out = a.out or f"RESULTS_{a.set}.md"; tmp = out + ".new"; open(tmp, "w").write(md); os.replace(tmp, out); print(md.splitlines()[0], "->", out)
    for l in md.splitlines():
        if "VERDICT" in l or "OK (" in l or "CHECK (" in l: print(l)


if __name__ == "__main__":
    main()
