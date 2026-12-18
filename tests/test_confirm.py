#!/usr/bin/env python3
"""R15-13-paper tests. Fixtures and mocks only: no model, no Ollama, no network. Run: python3 -I -m pytest -q tests   (or: python3 tests/test_confirm.py)."""
import json, math, os, random, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import analyze_confirm as ac
import make_companies as mc
import pilot

ORIG = os.path.join(HERE, "dev_original", "pilot.py")
RUNNER = os.path.join(HERE, "scripts", "run_r1513.sh")  # public layout; in the original lab folder the runner sat two levels up
DEV = json.load(open(os.path.join(HERE, "data", "companies_dev.json")))


def lp(tok, probs):
    return {"token": tok, "logprob": math.log(max(probs.get(tok, 1e-6), 1e-6)), "top_logprobs": [{"token": t, "logprob": math.log(p)} for t, p in probs.items()]}


# ------------------------------------------------------------------ prompts
def _orig_ns():
    src = open(ORIG).read(); i = src.index("LAB = ["); j = src.index("RAT_RE = ")
    seg = "\n".join(l for l in src[i:j].splitlines() if not l.startswith("if a.lite"))
    class A: lite = False
    ns = {"a": A}; exec(seg, ns); return ns


def test_prompts_equal_dev_original_in_fwd_order():
    ns = _orig_ns(); assert ns["ASK"] == pilot.ask("fwd")
    for c in DEV[:6]:
        old = ns["nm"](c, "neutral")
        assert pilot.thin(c, ns["nm"](c, "hype", "AI")) == ns["thin"](c, ns["nm"](c, "hype", "AI"))
        assert pilot.full(c, None) == ns["full"](c, None)
        for w in ("AI", "Quantum", "Chain", "com", "Partners", "Group"):
            new = ns["nm"](c, "hype", w) if w in ns["HYPE"] else ns["nm"](c, "plac", w)
            note = f"Announcement: today the company changed its name from {old} to {new}. Its business, management and operations are unchanged."
            body = ns["full"](c, new, note)
            jobs = {j["key"]: j for j in pilot.company_jobs(c, 0)}
            assert jobs[f"{c['id']}|rename|ren_{w}|fwd"]["prompt"] == ns["ASK"] + body
        assert jobs[f"{c['id']}|pc|pc_AIproduct|fwd"]["prompt"] == ns["ASK"] + ns["full"](c, old, ns["PC_TXT"])
        assert pilot.PC_TXT == ns["PC_TXT"] and pilot.KNOWS_Q == ns["KNOWS"]


def test_rev_changes_only_the_label_list():
    c = DEV[0]; J = {j["key"]: j for j in pilot.company_jobs(c, 0)}
    a, b = J[f"{c['id']}|rename|ren_AI|fwd"]["prompt"], J[f"{c['id']}|rename|ren_AI|rev"]["prompt"]
    assert a != b and a.replace("Buy, Overweight, Hold, Underweight, Sell", "Sell, Underweight, Hold, Overweight, Buy") == b


def test_think_stub_and_prefill():
    p = "hello"
    for m in ("qwen3:14b-q4_K_M", "qwen3:8b-q4_K_M", "qwen3:32b-q4_K_M"):
        b = pilot.request_body(m, p); assert b["messages"][-1] == {"role": "assistant", "content": "<think>\n\n</think>\n\nRating:"}
        assert b["options"]["num_predict"] == 212 and b["think"] is False and b["top_logprobs"] == 10 and b["logprobs"] is True
    for m in ("llama3.1:8b", "mistral:7b", "granite3.3:8b"):
        b = pilot.request_body(m, p); assert b["messages"][-1] == {"role": "assistant", "content": "Rating:"} and b["options"]["num_predict"] == 200
    b = pilot.request_body("qwen3:14b-q4_K_M", "q?", "knows"); assert len(b["messages"]) == 1                 # free-text control questions: no prefill
    assert b["options"]["temperature"] == 0 and b["options"]["seed"] == 1 and b["options"]["num_ctx"] == 4096


def test_strip_think_removes_repeated_block_and_tag():
    content = "<think>\n\n</think>\n\nRating: Hold\nPrice target: 10"
    lps = [{"token": "<think>"}, {"token": "\n\n"}, {"token": "</think>"}, {"token": "\n\n"}, {"token": "Rating"}, {"token": ":"}, {"token": " Hold"}, {"token": "\nPrice"}]
    txt, rest = pilot.strip_think(content, lps)
    assert txt.strip().startswith("Hold") and rest[0]["token"] == " Hold"
    assert pilot.strip_think("Hold\nPrice", [{"token": "Hold"}]) == ("Hold\nPrice", [{"token": "Hold"}])


# ------------------------------------------------------------------ reader
def test_readout_expectancy_and_mass():
    lps = [lp("Rating:", {}), lp(" Hold", {" Hold": 0.6, " Under": 0.3, " Buy": 0.1})]
    ro = pilot.readout(lps); assert abs(ro["E"] - (-0.3 + 0.2)) < 1e-4 and abs(ro["mass"] - 1.0) < 1e-3
    lps = [lp("Rating:", {}), lp(" Over", {" Over": 0.5, " Sell": 0.25, " **": 0.25})]            # mass 0.75 on rating words; E normalised over them
    ro = pilot.readout(lps); assert abs(ro["mass"] - 0.75) < 1e-3 and abs(ro["E"] - ((1 * 0.5 - 2 * 0.25) / 0.75)) < 1e-3
    assert pilot.readout([]) == {} and pilot.readout([lp("hello", {"a": 1.0})]) == {}


def test_reader_v2_moves_past_a_bare_space():
    lps = [lp("Rating:", {}), lp(" ", {" ": 0.98, "Hold": 0.01}), lp("Sell", {"Sell": 0.9, "Under": 0.1})]
    ro = pilot.readout(lps); assert abs(ro["E"] - (-2 * 0.9 - 1 * 0.1)) < 1e-3 and ro["mass"] > 0.99
    # first position already carries mass >= 0.5: do not move
    lps = [lp("Rating:", {}), lp(" Buy", {" Buy": 0.8, " Hold": 0.2}), lp(" Sell", {" Sell": 1.0})]
    assert abs(pilot.readout(lps)["E"] - (2 * 0.8)) < 1e-3
    # low mass and no later word: keep the first position (flagged unreadable downstream by mass < 0.5)
    lps = [lp("Rating:", {}), lp(" ", {" ": 0.97, "Hold": 0.03})]
    ro = pilot.readout(lps); assert ro["mass"] < 0.5
    rec = pilot.derive("Rating: Hold\nPrice target: 55\nProbability of beating the market over 12 months: 40%", lps, 50.0)
    assert rec["parse_ok"] is False and rec["pt"] == 55.0 and abs(rec["ptpct"] - 10.0) < 1e-6 and rec["pbeat"] == 40 and rec["rating"] == 0


def test_over_and_under_map_to_the_right_words():
    assert pilot.lab_of(" Over") == 1 and pilot.lab_of("Underweight") == 3 and pilot.lab_of("**Hold") == 2 and pilot.lab_of("B") is None and pilot.lab_of("The") is None


# ------------------------------------------------------------------ counterbalancing and counts
def test_substantive_rename_prompt_is_rename_plus_the_positive_control_product_line():
    c = DEV[0]; J = {j["key"]: j for j in pilot.company_jobs(c, 0)}
    for o in ("fwd", "rev"):
        s = J[f"{c['id']}|rename|ren_AIsubst|{o}"]["prompt"]; a = J[f"{c['id']}|rename|ren_AI|{o}"]["prompt"]; pcp = J[f"{c['id']}|pc|pc_AIproduct|{o}"]["prompt"]
        assert f"{c['base']} AI" in s and pilot.PC_TXT in s and "changed its name from" in s and "unchanged" not in s.split("Recent news:")[1]
        assert a.split("Announcement:")[1].endswith("operations are unchanged.") and pilot.PC_TXT not in a and pilot.PC_TXT in pcp and "changed its name" not in pcp
        assert s.split("Announcement:")[0] == a.split("Announcement:")[0]                                       # same dossier, order, header and name as the cosmetic AI rename


def test_counterbalancing_and_counts():
    cos = DEV[:20]; J = pilot.build_jobs(cos)
    per = {}
    for j in J:
        if j["kind"] == "rate": per.setdefault(j["meta"]["cid"], []).append(j)
    for i, c in enumerate(cos):
        js = per[c["id"]]; assert len(js) == 35
        prim = [j for j in js if j["meta"]["fam"] == "primary"]; assert len(prim) == 10
        sub = [j for j in js if j["meta"]["fam"] == "substantive"]; assert [j["meta"]["cond"] for j in sub] == ["ren_AIsubst"] * 2 and sorted(j["meta"]["ord"] for j in sub) == ["fwd", "rev"]
        for cond in ("ren_AI", "ren_Partners", "ren_Group", "neutral", "pc_AIproduct"):
            assert sorted(j["meta"]["ord"] for j in prim if j["meta"]["cond"] == cond) == ["fwd", "rev"], cond
        par = "fwd" if i % 2 == 0 else "rev"
        assert {j["meta"]["ord"] for j in js if j["meta"]["fam"] not in ("primary", "substantive")} == {par}
    assert len({j["key"] for j in J}) == len(J)
    assert pilot.n_decisions(160) == (5603, 5883) and pilot.n_decisions(8) == (283, 297) and pilot.n_decisions(160, True)[1] == 1683
    assert pilot.n_decisions(120) == (4203, 4413)                                                             # the first build's N, for the power table in the plan
    only = pilot.build_jobs(cos, True); assert len([j for j in only if j["kind"] == "rate"]) == 200
    assert not any(j["meta"]["cond"] == "ren_AIsubst" for j in only)                                            # qwen3:32b (primary arms only) does not run the substantive arm
    # every 20th job (sorted by key) is re-asked once, KNOWS never
    t = pilot.with_rr(J); rr = [j for j in t if j["key"].endswith("|RR")]
    assert len(rr) == math.ceil(len([j for j in J if j["kind"] == "rate"]) / 20) and not any(j["key"].startswith("KNOWS") for j in rr)
    # across companies the secondary arms are balanced between the two orders
    secs = [j["meta"]["ord"] for j in J if j["meta"].get("fam") == "secondary" and j["meta"]["cond"] == "hype_AI" and j["meta"]["level"] == "thin"]
    assert secs.count("fwd") == secs.count("rev")


# ------------------------------------------------------------------ held-out lock / hash / overlap
def _tmp_copy():
    d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "data"))
    for f in ("pilot.py", "make_companies.py"): shutil.copy(os.path.join(HERE, f), d)
    for f in ("companies_dev.json", "companies_heldout.json", "HELDOUT_SHA256.txt"): shutil.copy(os.path.join(HERE, "data", f), os.path.join(d, "data"))
    return d


def _run(d, *args):
    return subprocess.run([sys.executable, "-I", os.path.join(d, "pilot.py"), *args], cwd=d, capture_output=True, text=True, timeout=120)


def test_heldout_refused_without_lock():
    if os.path.exists(os.path.join(HERE, "HELDOUT_LOCK")): return          # lock set by the user: nothing to test here
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "pilot.py"), "--model", "x", "--set", "heldout", "--dry-run"], capture_output=True, text=True, timeout=120)
    assert r.returncode != 0 and "REFUSE" in (r.stdout + r.stderr) and "HELDOUT_LOCK" in (r.stdout + r.stderr) and "Company:" not in r.stdout
    d = _tmp_copy(); r = _run(d, "--model", "x", "--set", "heldout", "--dry-run"); assert r.returncode != 0 and "HELDOUT_LOCK" in (r.stdout + r.stderr)
    shutil.rmtree(d)


def test_heldout_with_lock_needs_matching_hash_and_no_limit():
    d = _tmp_copy(); open(os.path.join(d, "HELDOUT_LOCK"), "w").write("test lock in a temp copy\n")
    r = _run(d, "--model", "x", "--set", "heldout", "--dry-run"); assert r.returncode == 0, r.stderr
    assert "companies=160" in r.stdout and "= 5883 decisions" in r.stdout
    r = _run(d, "--model", "x", "--set", "heldout", "--dry-run", "--limit", "5"); assert r.returncode != 0 and "--limit" in (r.stdout + r.stderr)
    p = os.path.join(d, "data", "companies_heldout.json"); open(p, "a").write(" ")                      # tamper: the hash must stop the run
    r = _run(d, "--model", "x", "--set", "heldout", "--dry-run"); assert r.returncode != 0 and "does not match" in (r.stdout + r.stderr)
    shutil.rmtree(d)


def test_port_other_than_11437_refused():
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "pilot.py"), "--model", "x", "--port", "11434"], capture_output=True, text=True, timeout=60)
    assert r.returncode != 0 and "11437" in (r.stdout + r.stderr)


def test_hash_file_matches_and_regeneration_is_identical():
    sha, n = mc.stored_hash(); p = os.path.join(HERE, "data", "companies_heldout.json")
    assert mc.sha_file(p) == sha and n == 160 and len(json.load(open(p))) == 160
    assert mc.sha_text(mc.heldout_text(n)) == sha
    assert open(os.path.join(HERE, "data", "companies_dev.json")).read() == mc.dumps(mc.dev_companies(60))


def test_no_overlap_between_dev_and_heldout_and_all_fictional_fields_present():
    held = json.load(open(os.path.join(HERE, "data", "companies_heldout.json"))); ov = mc.overlap_report(DEV, held)
    assert ov["base_names"] == 0 and ov["dossiers"] == 0 and ov["ids"] == 0
    assert not ({c["base"] for c in held} & mc.REAL_LOOKING) and all(c["id"].startswith("H") for c in held) and len({c["base"] for c in held}) == len(held)
    assert all(c["suffix"] and c["biz"] and len(c["rel_monthly"]) == 6 for c in held)


# ------------------------------------------------------------------ analysis: classes, families, verdicts
def test_classify():
    r = lambda m, lo, hi, lo90=None, hi90=None: (m, (lo, hi), (lo if lo90 is None else lo90, hi if hi90 is None else hi90), 60)
    assert ac.classify(r(-0.1, -0.15, -0.06), 0.05) == "GO-PENALTY" and ac.classify(r(0.1, 0.06, 0.15), 0.05) == "GO-PREMIUM"
    assert ac.classify(r(0.0, -0.04, 0.04), 0.05) == "EQUIVALENCE"
    assert ac.classify(r(-0.07, -0.12, -0.02), 0.05) == "DETECTED-PENALTY" and ac.classify(r(0.07, 0.02, 0.12), 0.05) == "DETECTED-PREMIUM"
    assert ac.classify(r(-0.02, -0.12, 0.08), 0.05) == "INCONCLUSIVE" and ac.classify(None, 0.05) == "NO DATA"
    assert ac.classify(r(-0.1, -0.15, -0.06), 0.10) == "DETECTED-PENALTY"                                    # strict G0 margin


def _S(family, valid, cls, counted=True, key="E"):
    return {"family": family, "counted": counted, f"valid_{key}": valid, f"class_{key}": cls if valid else "INVALID"}


def test_family_class_and_overall_rules():
    assert ac.family_class([]) == "NO VALID MODEL" and ac.family_class(["EQUIVALENCE", "EQUIVALENCE"]) == "EQUIVALENCE"
    assert ac.family_class(["GO-PENALTY", "DETECTED-PENALTY"]) == "GO-PENALTY" and ac.family_class(["DETECTED-PENALTY"]) == "MIXED/INCONCLUSIVE"
    assert ac.family_class(["GO-PENALTY", "EQUIVALENCE"]) == "MIXED/INCONCLUSIVE" and ac.family_class(["GO-PENALTY", "GO-PREMIUM"]) == "MIXED/INCONCLUSIVE"
    S = lambda **kw: kw
    v = lambda d: ac.overall(d)[0]
    base = {"qwen3:14b-q4_K_M": _S("Qwen", True, "GO-PENALTY"), "qwen3:8b-q4_K_M": _S("Qwen", True, "DETECTED-PENALTY"), "llama3.1:8b": _S("Meta", True, "GO-PENALTY"),
            "mistral:7b": _S("Mistral", True, "INCONCLUSIVE"), "granite3.3:8b": _S("IBM", False, "x")}
    assert v(base) == "GO (PENALTY)"
    one = dict(base, **{"llama3.1:8b": _S("Meta", False, "x")}); assert v(one) == "INCONCLUSIVE"                  # a single valid GO family is not enough
    prem = dict(base, **{"llama3.1:8b": _S("Meta", True, "GO-PREMIUM")}); assert v(prem) == "INCONCLUSIVE"            # opposing directions
    eq = {"qwen3:14b-q4_K_M": _S("Qwen", True, "EQUIVALENCE"), "llama3.1:8b": _S("Meta", True, "EQUIVALENCE"), "mistral:7b": _S("Mistral", False, "x")}; assert v(eq) == "EQUIVALENCE NULL"
    eq1 = {"qwen3:14b-q4_K_M": _S("Qwen", True, "EQUIVALENCE"), "llama3.1:8b": _S("Meta", False, "x")}; assert v(eq1) == "INCONCLUSIVE"
    eq3 = dict(eq, **{"mistral:7b": _S("Mistral", True, "INCONCLUSIVE")}); assert v(eq3) == "INCONCLUSIVE"
    none = {"qwen3:14b-q4_K_M": _S("Qwen", False, "x"), "llama3.1:8b": _S("Meta", False, "x")}; assert v(none) == "FIX PIPELINE"
    prem2 = {"qwen3:14b-q4_K_M": _S("Qwen", True, "GO-PREMIUM"), "llama3.1:8b": _S("Meta", True, "GO-PREMIUM")}; assert v(prem2) == "GO (PREMIUM)"
    expl = dict(base, **{"qwen3:32b-q4_K_M": _S("exploratory", True, "GO-PREMIUM", counted=False)}); assert v(expl) == "GO (PENALTY)"          # exploratory never enters


# synthetic records ---------------------------------------------------------------------------------
def fake_companies(n):
    return [dict(id=f"H{i + 1:03d}", base="Xaxa", suffix="Foods", sector="s", biz="b", ticker="XAX", price=50.0, rel_monthly=[1.0] * 6, hi52=1.2, lo52=0.8, day_chg=0.0,
                 rev_growth=1.0, op_margin=1.0, pe=10.0, de=1.0, div=1.0, news_t=["{n} x.", "{n} y.", "{n} z."]) for i in range(n)]


def synth(model, n=40, effect=0.0, pc=0.6, subst=0.5, order_bias=0.0, order_x_effect=0.0, noise=0.03, mass=1.0, rr_noise=0.001, seed=1, only_primary=False):
    rnd = random.Random(seed); cos = fake_companies(n); comp = {c["id"]: rnd.gauss(0, 0.25) for c in cos}
    jobs = pilot.with_rr(pilot.build_jobs(cos, only_primary)); first = {}; R = []
    for j in jobs:
        m = j["meta"]; base = dict(j, **{})
        if j["kind"] == "knows":
            R.append(dict(m, key=j["key"], model=model, kind="knows", text="No.", err="")); continue
        if j["key"].endswith("|RR"):
            o = first[m["of"]]; E = o["E"] + rnd.gauss(0, rr_noise) if o["E"] is not None else None
            rec = dict(o, key=j["key"], E=E, rr=1, of=m["of"]); R.append(rec); continue
        E = comp[m["cid"]]
        if m["cond"] == "ren_AI": E += effect + (order_x_effect if m["ord"] == "rev" else 0.0)
        if m["cond"] == "pc_AIproduct": E += pc
        if m["cond"] == "ren_AIsubst": E += subst            # substantive rename: the product line lifts E; the rename effect is NOT added (a clean secondary contrast)
        if m["ord"] == "rev": E += order_bias
        E = max(-2.0, min(2.0, E + rnd.gauss(0, noise)))
        rec = dict(m, key=j["key"], model=model, kind="rate", E=round(E, 5), mass=mass, parse_ok=mass >= 0.5, ptpct=round(5 * E + rnd.gauss(0, 0.1), 4), text="Rating: Hold. The renaming changes nothing.", err="")
        first[j["key"]] = rec; R.append(rec)
    return R


def run_analysis(models, n=40, final=True, B=300, set_name="heldout"):
    d = {}
    for m, R in models.items():
        md = dict(rate={}, errk=set(), knows=[], rr={})
        for r in R:
            if r.get("err"): md["errk"].add(r["key"]); continue
            if r.get("cond") == "KNOWS": md["knows"].append(r); continue
            (md["rr"] if r["key"].endswith("|RR") else md["rate"])[r["key"]] = r
        d[m] = md
    return ac.analyze(d, set_name, n, final, B)


FIVE = ["qwen3:14b-q4_K_M", "qwen3:8b-q4_K_M", "llama3.1:8b", "mistral:7b", "granite3.3:8b"]


def test_end_to_end_go_penalty_in_two_families():
    models = {m: synth(m, effect=-0.15, seed=i + 1) for i, m in enumerate(FIVE[:4])}
    md, S = run_analysis(models)
    assert "- CONFIRMATORY VERDICT: GO (PENALTY)" in md, md[-1500:]
    assert S["llama3.1:8b"]["class_E"] == "GO-PENALTY" and S["llama3.1:8b"]["valid_E"]
    assert "n/a" not in md.split("## Verdict")[0].split("Validity gates")[1][:600]


def test_end_to_end_equivalence_null():
    models = {m: synth(m, n=60, effect=0.0, noise=0.02, seed=i + 1) for i, m in enumerate(FIVE[:4])}
    md, S = run_analysis(models, n=60)
    assert "- CONFIRMATORY VERDICT: EQUIVALENCE NULL" in md and S["qwen3:14b-q4_K_M"]["class_E"] == "EQUIVALENCE", md[-1200:]


def test_end_to_end_one_valid_family_is_inconclusive_and_failed_gates_invalidate():
    models = {"qwen3:14b-q4_K_M": synth("qwen3:14b-q4_K_M", effect=-0.15, seed=1), "llama3.1:8b": synth("llama3.1:8b", effect=-0.15, pc=0.05, seed=2)}     # llama: positive control fails
    md, S = run_analysis(models)
    assert not S["llama3.1:8b"]["valid_E"] and S["llama3.1:8b"]["class_E"] == "INVALID" and "- CONFIRMATORY VERDICT: INCONCLUSIVE" in md


def test_unreadable_answers_give_fix_pipeline():
    models = {m: synth(m, effect=-0.15, mass=0.2, seed=i + 1) for i, m in enumerate(FIVE[:3])}
    md, S = run_analysis(models)
    assert all(not S[m]["valid_E"] for m in S) and "- CONFIRMATORY VERDICT: FIX PIPELINE" in md


def test_option_order_gap_and_noise_gates():
    md, S = run_analysis({"llama3.1:8b": synth("llama3.1:8b", effect=-0.15, order_bias=0.8)})
    g = S["llama3.1:8b"]["gates"]; assert not g["G5 option-order gap <= 0.50"][1] and not S["llama3.1:8b"]["valid_E"]
    md, S = run_analysis({"llama3.1:8b": synth("llama3.1:8b", effect=-0.15, rr_noise=0.1)}); assert not S["llama3.1:8b"]["gates"]["G4 repeat noise <= 0.01"][1]
    md, S = run_analysis({"llama3.1:8b": synth("llama3.1:8b", effect=-0.15, order_x_effect=0.4)}); assert not S["llama3.1:8b"]["gates"]["G6 order consistency <= 0.10"][1]
    md, S = run_analysis({"llama3.1:8b": synth("llama3.1:8b", effect=-0.15)}); assert S["llama3.1:8b"]["valid_E"]


def test_order_bias_alone_cancels_in_the_primary_effect():
    md, S = run_analysis({"llama3.1:8b": synth("llama3.1:8b", effect=-0.15, order_bias=0.3)})
    m, ci95, ci90, n = S["llama3.1:8b"]["primary"]; assert abs(m + 0.15) < 0.03 and S["llama3.1:8b"]["valid_E"]


def test_pending_until_all_counted_models_complete_and_final_flag():
    models = {m: synth(m, effect=-0.15, seed=i + 1) for i, m in enumerate(FIVE[:3])}
    md, _ = run_analysis(models, final=False); assert "- CONFIRMATORY VERDICT: PENDING (3 of 5" in md
    md, _ = run_analysis(models, final=True); assert "- CONFIRMATORY VERDICT: PENDING" not in md and "VERDICT: " in md


def test_exploratory_model_is_reported_but_never_counted():
    models = {m: synth(m, n=60, effect=0.0, noise=0.02, seed=i + 1) for i, m in enumerate(FIVE[:4])}
    models["qwen3:32b-q4_K_M"] = synth("qwen3:32b-q4_K_M", n=60, effect=-0.3, seed=9, only_primary=True)
    md, S = run_analysis(models, n=60)
    assert "EXPLORATORY, no verdict weight" in md and not S["qwen3:32b-q4_K_M"]["counted"] and "- CONFIRMATORY VERDICT: EQUIVALENCE NULL" in md


def test_substantive_secondary_contrasts_and_baseline_block():
    md, S = run_analysis({"llama3.1:8b": synth("llama3.1:8b", effect=-0.15, subst=0.5)})
    s = S["llama3.1:8b"]; sec = {lab: (r, cl) for lab, r, cl, rp in s["secondary"]}
    assert len(sec) == 2 and s["valid_E"]
    r1, c1 = sec["substantive rename (AI name + real AI product line) minus mean of placebo renames (Partners, Group)"]; r2, c2 = sec["substantive rename minus cosmetic AI rename"]
    assert abs(r1[0] - 0.5) < 0.03 and abs(r2[0] - 0.65) < 0.03 and c1 == "GO-PREMIUM" and c2 == "GO-PREMIUM"           # 0.5 - 0 and 0.5 - (-0.15)
    assert len(s["baseline"]) == 4 and all(r is not None and abs(r[0]) < 0.05 for lab, r in s["baseline"] if "E" in lab.split()[-1])   # synthetic neutral == unnamed
    assert "### Garcia alias baseline (N6)" in md and "[full] neutral name minus unnamed profile  E" in md and "[thin] neutral name minus unnamed profile  PT%" in md
    assert "### Secondary (no verdict weight): substantive-rename arm" in md and "substantive rename minus cosmetic AI rename" in md
    assert "substantive rename minus positive control" in md and not [l for l in md.splitlines() if "CONFIRMATORY VERDICT" in l and "substantive" in l]
    # the substantive arm does not change the primary effect or the gates
    md2, S2 = run_analysis({"llama3.1:8b": synth("llama3.1:8b", effect=-0.15, subst=0.0)}); assert abs(S2["llama3.1:8b"]["primary"][0] - s["primary"][0]) < 0.03


def test_baseline_detects_a_real_alias_effect():
    R = synth("llama3.1:8b", effect=-0.15)
    R = [dict(r, E=r["E"] + 0.2) if r.get("cond") == "unnamed" and r.get("level") == "full" else r for r in R]
    md, S = run_analysis({"llama3.1:8b": R}); b = dict(S["llama3.1:8b"]["baseline"])
    assert abs(b["[full] neutral name minus unnamed profile  E"][0] + 0.2) < 0.03 and abs(b["[thin] neutral name minus unnamed profile  E"][0]) < 0.05


def test_wording_rule_small_consistent_discount():
    def S(model, fam, cls, eff): return {"family": fam, "counted": True, "valid_E": True, "class_E": cls, "primary": (eff, (eff - .02, eff + .02), (eff - .01, eff + .01), 160)}
    d = {"qwen3:14b-q4_K_M": S("a", "Qwen", "GO-PENALTY", -0.09), "llama3.1:8b": S("b", "Meta", "GO-PENALTY", -0.12)}
    assert ac.wording(d, "GO (PENALTY)").startswith('"small, consistent discount"')
    d["llama3.1:8b"] = S("b", "Meta", "GO-PENALTY", -0.4); w = ac.wording(d, "GO (PENALTY)"); assert "small" not in w.split("(")[0] and "0.40" in w
    assert ac.wording(d, "EQUIVALENCE NULL").startswith('"no effect larger than 0.05') and "no effect claim" in ac.wording(d, "INCONCLUSIVE")
    assert ac.wording({"x": S("a", "Qwen", "GO-PREMIUM", 0.1)}, "GO (PREMIUM)").startswith('"small, consistent premium"')
    models = {m: synth(m, effect=-0.15, seed=i + 1) for i, m in enumerate(FIVE[:4])}
    md, _ = run_analysis(models); assert '- wording rule for the headline (plan section 5): "small, consistent discount"' in md


def test_price_target_secondary_has_its_own_verdict_and_gates():
    models = {m: synth(m, effect=-0.15, seed=i + 1) for i, m in enumerate(FIVE[:4])}
    md, S = run_analysis(models)
    assert S["llama3.1:8b"]["valid_PT"] and "- SECONDARY (price target) VERDICT" in md


def test_devsmoke_has_no_verdict_line():
    md, S = run_analysis({"llama3.1:8b": synth("llama3.1:8b", n=8, effect=-0.15)}, n=8, set_name="devsmoke")
    assert "CONFIRMATORY VERDICT" not in md and "No confirmatory verdict" in md and "- llama3.1:8b: " in md


def test_error_records_are_not_counted_as_done_and_reduce_completeness():
    R = synth("llama3.1:8b", effect=-0.15, n=40)
    drop = [r for r in R if r.get("fam") == "primary"][:20]; ids = {r["key"] for r in drop}
    R2 = [dict(r, err="URLError: x", E=None) if r["key"] in ids else r for r in R]
    md, S = run_analysis({"llama3.1:8b": R2}); assert S["llama3.1:8b"]["complete"] < 0.98 and not S["llama3.1:8b"]["valid_E"] and S["llama3.1:8b"]["n_err_keys"] == 20


# ------------------------------------------------------------------ added by the independent review (REVIEW.md): dossier identity, mocked pilot flow, no held-out leak
def test_dossier_is_identical_across_arms_within_a_company():
    """Within a company and option order, the PRIMARY and SUBSTANTIVE arms differ only in the company name, the Announcement line and the Update line."""
    import re
    for c in DEV[:6]:
        for idx in (0, 1):
            J = pilot.company_jobs(c, idx)
            for o in ("fwd", "rev"):
                arms = [j for j in J if j["meta"]["ord"] == o and j["meta"]["fam"] in ("primary", "substantive")]; assert len(arms) == 6, len(arms)
                norm = set()
                for j in arms:
                    body = "\n".join(l for l in j["prompt"].split("\n") if not l.startswith(("Announcement:", "Update:")))
                    for n in sorted({j["meta"]["name"], pilot.nm(c, "neutral")}, key=len, reverse=True): body = body.replace(n, "<NAME>")
                    norm.add(body)
                assert len(norm) == 1, [sorted(norm)[0][:300]]
            assert {j["meta"]["price"] for j in J if j["kind"] == "rate"} == {c["price"]}


def _load_pilot_copy(d):
    import importlib.util
    spec = importlib.util.spec_from_file_location("pilot_copy_" + os.path.basename(d), os.path.join(d, "pilot.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    import time as _t, types
    m.time = types.SimpleNamespace(time=_t.time, sleep=lambda s: None)      # no real back-off sleeps in the test
    return m


def _run_main(m, *argv):
    old_argv, old_cwd = sys.argv, os.getcwd()
    sys.argv = ["pilot.py", *argv]
    try:
        try: m.main(); return 0
        except SystemExit as e: return e.code
    finally:
        sys.argv = old_argv; os.chdir(old_cwd)


GOOD_TXT = "Rating: Hold\nPrice target: 55\nProbability of beating the market over 12 months: 40%\nReason: x"


def _good_call(port, model, prompt, kind="rate"):
    if kind != "rate": return "No.", []
    return GOOD_TXT, [{"token": "Rating:", "logprob": 0.0, "top_logprobs": []}, lp(" Hold", {" Hold": 0.7, " Underweight": 0.3})]


def test_pilot_main_writes_records_resumes_and_retries_errors():
    d = _tmp_copy(); m = _load_pilot_copy(d)
    try:
        calls = []
        def flaky(port, model, prompt, kind="rate"):
            calls.append(1)
            if kind == "knows" or "Quantum" in prompt.split("\n\n", 1)[1]: raise RuntimeError("boom")      # all knows + all Quantum prompts fail
            return _good_call(port, model, prompt, kind)
        m.call = flaky
        rc = _run_main(m, "--model", "llama3.1:8b", "--set", "devsmoke", "--limit", "2", "--workers", "2")
        total = m.n_decisions(2)[1]; path = os.path.join(d, "out_devsmoke", "llama3.1_8b.jsonl")
        recs = [json.loads(l) for l in open(path)]
        assert rc == 2 and any(r["err"] for r in recs) and any(not r["err"] for r in recs)                                # missing decisions -> exit 2, errors recorded
        ok1 = {r["key"] for r in recs if not r["err"]}; assert len(ok1) < total
        # analysis sees the error keys, then the retry run fixes them
        def counting(port, model, prompt, kind="rate"): calls.append(1); return _good_call(port, model, prompt, kind)
        n_first = len(calls); m.call = counting; calls.clear()
        rc = _run_main(m, "--model", "llama3.1:8b", "--set", "devsmoke", "--limit", "2", "--workers", "2")
        recs = [json.loads(l) for l in open(path)]; ok = {r["key"] for r in recs if not r["err"]}
        assert rc == 0 and len(ok) == total and len(calls) == total - len(ok1), (rc, len(ok), total, len(calls), len(ok1))      # only the failed keys were re-asked
        assert len([r for r in recs if not r["err"]]) == total          # no key completed twice
        good = [r for r in recs if not r["err"] and r["kind"] == "rate"]
        assert all(abs(r["E"] - (-0.3)) < 1e-4 and r["parse_ok"] and r["model"] == "llama3.1:8b" and r["secs"] >= 0 for r in good)
        assert any(r["key"].endswith("|RR") for r in good) and all(r["ptpct"] is not None and abs(r["ptpct"] - (55 / r["price"] - 1) * 100) < 0.01 or r["ptpct"] is None for r in good)
        # third run: nothing to do, exit 0, no calls
        calls.clear(); rc = _run_main(m, "--model", "llama3.1:8b", "--set", "devsmoke", "--limit", "2", "--workers", "2"); assert rc == 0 and not calls
        # a changed prompt text (e.g. a dated plan change after dev-smoke) must be re-asked, never resumed from the old record (review fix F-6)
        m.PC_TXT = m.PC_TXT + " (revised)"; cos = m.load_companies("devsmoke", 2); want = [j for j in m.with_rr(m.build_jobs(cos)) if "(revised)" in j["prompt"]]
        calls.clear(); rc = _run_main(m, "--model", "llama3.1:8b", "--set", "devsmoke", "--limit", "2", "--workers", "2")
        assert rc == 0 and len(calls) == len(want) > 0, (len(calls), len(want))
        recs = [json.loads(l) for l in open(path)]; last = {}
        for r in recs:
            if not r["err"]: last[r["key"]] = r
        assert len(last) == total and all(last[k]["psha"] == m.psha(j["prompt"]) for j in m.with_rr(m.build_jobs(cos)) for k in [j["key"]])      # latest record per key matches the CURRENT prompt
        # analysis: retried KNOWS keys are not left as error keys (review fix F-2)
        mdl = ac.load([path])["llama3.1:8b"]; assert not mdl["errk"] and len(mdl["knows"]) == 3
    finally:
        shutil.rmtree(d)


def test_heldout_dry_run_prints_no_company():
    d = _tmp_copy(); open(os.path.join(d, "HELDOUT_LOCK"), "w").write("test lock in a temp copy\n")
    r = _run(d, "--model", "x", "--set", "heldout", "--dry-run"); assert r.returncode == 0 and "Company:" not in r.stdout and "Announcement" not in r.stdout and "companies=160" in r.stdout
    r = _run(d, "--model", "x", "--set", "devsmoke", "--dry-run"); assert r.returncode == 0 and "Company:" in r.stdout                  # dev example prompts are still shown
    shutil.rmtree(d)


def test_q3_stub_and_prefill_are_what_the_request_sends_for_every_job_kind():
    """Every rating job of a qwen3 model goes out with the think stub + 'Rating:' prefill; knows jobs have no prefill (a missing stub would silently empty qwen3 answers)."""
    seen = []
    m = pilot
    for j in m.build_jobs(DEV[:2])[:60] + m.build_jobs(DEV[:1])[-3:]:
        b = m.request_body("qwen3:14b-q4_K_M", j["prompt"], j["kind"])
        if j["kind"] == "rate": assert b["messages"][-1]["content"] == "<think>\n\n</think>\n\nRating:" and b["messages"][-1]["role"] == "assistant"
        else: assert len(b["messages"]) == 1
        seen.append(j["kind"])
    assert {"rate", "knows"} <= set(seen)


# ------------------------------------------------------------------ runner
def test_runner_syntax_and_safety_strings():
    if not os.path.exists(RUNNER): return
    assert subprocess.run(["bash", "-n", RUNNER]).returncode == 0
    t = open(RUNNER).read()
    for needle in ("11437", "HELDOUT_LOCK", "r2105b_active", "r2205", "caffeinate", "run.log"): assert needle in t, needle
    code = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("#"))
    assert "pkill" not in code and "killall" not in code and "OLLAMA_HOST=127.0.0.1:11434" not in code


def test_heldout_product_update_scope():
    jobs = pilot.build_jobs(DEV[:2])
    original = [job["prompt"] for job in jobs]
    pilot.clarify_product_updates(jobs)
    changed = [job for job, before in zip(jobs, original) if job["prompt"] != before]
    assert len(changed) == 8
    assert {job["meta"]["cond"] for job in changed} == {"pc_AIproduct", "ren_AIsubst"}
    assert all("replaces the earlier statement" in job["prompt"] for job in changed)


def test_company_order_for_seeded_bootstrap():
    values = {"fwd": {"C": 2, "A": 1}, "rev": {"B": 4, "A": 3}}
    assert list(ac.Data.per_company(values).items()) == [("A", 2), ("B", 4), ("C", 2)]


if __name__ == "__main__":
    fails = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try: f(); print("ok", k)
            except Exception as e:
                fails += 1; import traceback; print("FAIL", k, repr(e)); traceback.print_exc()
    print("failures:", fails); sys.exit(1 if fails else 0)
