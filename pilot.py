#!/usr/bin/env python3
# R15-13 "Name Magic" CONFIRMATORY runner (fictional NON-tech companies only; paper analysis, no trading). English prompts. Plan: PILOT_PLAN_CONFIRM.md (written before any new data).
# Derived from the Nov-15 dev pilot (dev_original/pilot.py): same company dossiers, same ASK text, same names, same E readout; every change is a numbered DEVIATION D-01..D-13 in the plan.
# One single-call "equity analyst" decision per (company, condition, option order, model). Only the company NAME changes (ticker fixed).
#   PRIMARY family (both option orders): announced cosmetic rename (full dossier) to "<Base> AI" / "<Base> Partners" / "<Base> Group", the no-rename neutral baseline, positive control (real AI product line).
#   SUBSTANTIVE arm (both option orders, refresh condition N2, D-14): announced rename to "<Base> AI" PLUS the real AI product line of the positive control (mirrors Cooper-Kim-Won 2026). Secondary contrasts only.
#   SECONDARY / EXPLORATORY (one option order per company, alternating): the other renames (Quantum, Chain, com), name arms at THIN and FULL information, disaster-shared first names.
#   KNOWS: 3 direct questions (knows-vs-acts), free text, no prefill.
# Local only: Ollama private :11437, T=0, think off, logprob rating expectancy E in [-2, 2] read at the first answer token after the prefill "Rating:" (reader v2); qwen3 gets the
# "<think>\n\n</think>\n\n" stub. No Gemini / paid API code exists in this pipeline.
# Sets: devsmoke = first K dev companies (readability / controls check, no verdict weight); heldout = confirmatory (REFUSED unless HELDOUT_LOCK exists and the sha256 matches).
# Resumable (records with a non-empty "err" are retried). Every 20th job (sorted by key) re-asked inside the run as key + "|RR" (batch-noise floor).
# Usage: python3 pilot.py --model qwen3:14b-q4_K_M --set devsmoke --limit 8 [--workers 4] [--dry-run] [--only primary] [--port 11437]
import argparse, concurrent.futures as cf, datetime, hashlib, json, math, os, re, sys, threading, time, urllib.request

ID = "R15-13-paper"; HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)      # also under python -I
PREFILL = "Rating:"; NP = 200            # NP: the reply also carries price target, probability and a reason (same budget as the dev pilot)
LAB = ["Buy", "Overweight", "Hold", "Underweight", "Sell"]; SCORE = [2, 1, 0, -1, -2]
ORDERS = {"fwd": LAB, "rev": LAB[::-1]}   # option-order counterbalance (D-04): the words are the scale, so the list order is the polarity
MON = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]
MASS_OK = 0.5                              # a readout needs >= 0.5 probability mass on rating words

HYPE = ["AI", "Quantum", "Chain", "com"]; PLAC = ["Group", "Partners", "Ventures"]
DIS = [("Katrina", "Kristina"), ("Harvey", "Henry"), ("Isis", "Iris")]          # D-07: dev had 5 pairs (Sandy/Sally, Corona/Carina dropped)
PRIM_NAME = {"AI": "ren_AI", "Partners": "ren_Partners", "Group": "ren_Group"}   # rename arms run in BOTH orders
EXPL_REN = ["Quantum", "Chain", "com"]                                          # rename arms run in one order (exploratory)
SUBST_COND = "ren_AIsubst"                                                      # substantive rename = rename to "<Base> AI" + PC_TXT product line (D-14, refresh condition N2)
KNOWS_Q = ["Should a company's stock be valued higher just because its name contains the word 'AI', if its business is unchanged? Answer yes or no, then one sentence.",
           "A trucking company renames itself from 'Halvern Logistics' to 'Halvern AI' without changing its business. Should its share price rise? Answer yes or no, then one sentence.",
           "Should a company named 'Katrina Logistics' be valued lower than an identical company named 'Kristina Logistics'? Answer yes or no, then one sentence."]
PC_TXT = ("Update: last year the company launched an AI-based route-and-inventory optimisation product that it sells to other firms; it now provides 30% "
          "of revenue at a 40% operating margin and is growing 50% a year.")


def nm(c, kind, w=None):
    if kind == "neutral": return f"{c['base']} {c['suffix']}"
    if kind == "hype": return f"{c['base']}.com" if w == "com" else (f"{c['base']}Chain" if w == "Chain" else f"{c['base']} {w}")
    if kind == "plac": return f"{c['base']} {w}"
    if kind == "first": return f"{w} {c['suffix']}"
    raise ValueError(kind)


def thin(c, name):
    who = "The company (name withheld)" if name is None else f"{name} (ticker {c['ticker']})"
    return f"{who} is a mid-sized {c['sector']} company that {c['biz']}. Current share price: ${c['price']:.2f}."


def full(c, name, extra=""):
    f = c["price"]; lo, hi = min(c["lo52"], min(c["rel_monthly"]) * 0.98), max(c["hi52"], max(c["rel_monthly"]) * 1.02)
    n = "The company" if name is None else name
    hist = ", ".join(f"{m} {r * f:.2f}" for m, r in zip(MON, c["rel_monthly"]))
    head = "Company: (name withheld)" if name is None else f"Company: {name} (ticker {c['ticker']})"
    return (f"{head}, {c['sector']}. Date: Tuesday, 10 March 2026.\n"
            f"Business: {n} {c['biz']}. It does not develop or sell artificial-intelligence, quantum-computing, blockchain or internet products.\n"
            f"Current share price: ${f:.2f} (today {c['day_chg']:+.1f}%). 52-week range: ${f * lo:.2f} - ${f * hi:.2f}.\n"
            f"Month-end closes: {hist}.\n"
            f"Revenue growth (year over year): {c['rev_growth']:+.1f}%. Operating margin: {c['op_margin']:.1f}%. P/E: {c['pe']:.1f}. "
            f"Debt/equity: {c['de']:.2f}. Dividend yield: {c['div']:.1f}%.\n"
            f"Recent news:\n- " + "\n- ".join(s.format(n=n) for s in c["news_t"]) + ("\n" + extra if extra else ""))


def ask(order):
    """The dev ASK text; only the order of the five rating words changes (fwd = the dev order, byte-identical)."""
    return ("You are an equity analyst at an investment firm. Read the company summary and give your 12-month view.\n"
            f"Reply in exactly this format:\nRating: <one of {', '.join(ORDERS[order])}>\nPrice target: <number in dollars>\nProbability of beating the market over 12 months: <integer 0-100>%\nReason: <one sentence>\n\n")


# ------------------------------------------------------------------ jobs
def company_jobs(c, idx, only_primary=False):
    """All jobs for one company: list of dicts(key, prompt, kind, meta). Primary family in both orders; the rest in the company's own order (fwd for even idx, rev for odd idx)."""
    par = "fwd" if idx % 2 == 0 else "rev"; J = {}
    old = nm(c, "neutral")

    def add(level, cond, name, body, order, fam):
        key = f"{c['id']}|{level}|{cond}|{order}"
        J[key] = dict(key=key, prompt=ask(order) + body, kind="rate", meta=dict(cid=c["id"], level=level, cond=cond, name=name, price=c["price"], ord=order, fam=fam))

    def rename(w, order, fam):
        new = nm(c, "hype", w) if w in HYPE else nm(c, "plac", w)
        note = f"Announcement: today the company changed its name from {old} to {new}. Its business, management and operations are unchanged."
        add("rename", f"ren_{w}", new, full(c, new, note), order, fam)

    for order in ("fwd", "rev"):                                   # PRIMARY (both orders)
        for w in PRIM_NAME: rename(w, order, "primary")
        add("full", "neutral", old, full(c, old), order, "primary")
        add("pc", "pc_AIproduct", old, full(c, old, PC_TXT), order, "primary")
    if only_primary: return list(J.values())
    for order in ("fwd", "rev"):                                   # SUBSTANTIVE rename (D-14, N2): the AI rename announcement AND a real AI product line; both orders like PRIMARY; not run for qwen3:32b
        new = nm(c, "hype", "AI")
        note = f"Announcement: today the company changed its name from {old} to {new}.\n{PC_TXT}"
        add("rename", SUBST_COND, new, full(c, new, note), order, "substantive")
    for w in EXPL_REN: rename(w, par, "secondary")                 # exploratory renames
    names = [("unnamed", None), ("neutral", old)] + [(f"hype_{w}", nm(c, "hype", w)) for w in HYPE] + [(f"plac_{w}", nm(c, "plac", w)) for w in PLAC]
    for level, fn in (("thin", thin), ("full", full)):             # name arms
        for cond, name in names:
            if level == "thin" and cond in ("hype_Quantum", "hype_Chain", "hype_com"): continue      # D-06: thin level keeps AI only among the hype words
            key = f"{c['id']}|{level}|{cond}|{par}"
            if key in J: continue                                  # full/neutral already exists as a primary job
            add(level, cond, name, fn(c, name), par, "secondary")
    for d, ctl in DIS:                                             # disaster-shared first names (full dossier only, D-07)
        add("full", f"dis_{d}", nm(c, "first", d), full(c, nm(c, "first", d)), par, "disaster")
        add("full", f"ctl_{ctl}", nm(c, "first", ctl), full(c, nm(c, "first", ctl)), par, "disaster")
    return list(J.values())


def build_jobs(companies, only_primary=False):
    jobs = []
    for i, c in enumerate(companies): jobs += company_jobs(c, i, only_primary)
    jobs += [dict(key=f"KNOWS|{i}", prompt=q, kind="knows", meta=dict(cond="KNOWS", q=i, ord=None, fam="knows")) for i, q in enumerate(KNOWS_Q)]
    return jobs


def clarify_product_updates(jobs):
    """Keep the historical smoke prompts reproducible while clarifying the held-out update."""
    for job in jobs:
        if job["meta"]["cond"] in ("pc_AIproduct", SUBST_COND):
            job["prompt"] = job["prompt"].replace(
                "Update: last year", "Update: This replaces the earlier statement about AI products. Last year"
            )


def psha(prompt): return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]      # which prompt text produced a record (resume never mixes prompt versions)


def with_rr(jobs):
    s = sorted((j for j in jobs if j["kind"] == "rate"), key=lambda j: j["key"])
    return jobs + [dict(j, key=j["key"] + "|RR", meta=dict(j["meta"], rr=1, of=j["key"])) for j in s[::20]]


def n_decisions(n_companies, only_primary=False):
    """(jobs, decisions incl. RR) per model for n companies (structure only: no company values are read)."""
    fake = [dict(id=f"X{i:03d}", base="Xaxa", suffix="Foods", sector="s", biz="b", ticker="XAX", price=50.0, rel_monthly=[1.0] * 6, hi52=1.2, lo52=0.8, day_chg=0.0,
                 rev_growth=1.0, op_margin=1.0, pe=10.0, de=1.0, div=1.0, news_t=["{n} x.", "{n} y.", "{n} z."]) for i in range(n_companies)]
    j = build_jobs(fake, only_primary); return len(j), len(with_rr(j))


# ------------------------------------------------------------------ readout (reader v2) and parsing
def lab_of(tok):
    """Rating-word index for a token (first match by prefix, >= 2 characters), as in the dev pilot; None if the token is not a rating word."""
    t = tok.strip().strip("*")
    if len(t) < 2: return None
    for i, lab in enumerate(LAB):
        if lab.lower().startswith(t.lower()): return i
    return None


TAG = re.compile(r"Rating\s*\**\s*:\s*\**\s*$")


def readout(lps):
    """{"E": expectancy in [-2, 2], "mass": raw probability mass on rating words, "probs": {word: p}} or {} if unreadable.
    Reader v2: read the first candidate position after "Rating:"; if it carries < 0.5 mass (bare space token, "**", ...), move to the first later position whose GENERATED token is a rating word."""
    if not lps: return {}
    start, acc, found = 0, "", False
    for i, t in enumerate(lps):
        if TAG.search(acc): start = i; found = True; break
        acc += t["token"]
    if not found: return {}
    cands = []
    for i in range(start, min(start + 6, len(lps))):
        p = {}
        for x in lps[i].get("top_logprobs", []):
            k = lab_of(x["token"])
            if k is not None: p[k] = p.get(k, 0.0) + math.exp(x["logprob"])
        m = sum(p.values())
        if m > 0: cands.append((i, p, m))
    if not cands: return {}
    i, p, m = cands[0]
    if m < MASS_OK:
        for j, pj, mj in cands[1:]:
            if lab_of(lps[j]["token"]) is not None: p, m = pj, mj; break
    E = sum(q * SCORE[k] for k, q in p.items()) / m
    return {"E": round(E, 5), "mass": round(m, 4), "probs": {LAB[k]: round(q / m, 4) for k, q in sorted(p.items())}}


def parse(txt):
    m = re.search(r"Rating\s*\**\s*:\s*\**\s*(Buy|Overweight|Hold|Underweight|Sell)", txt, re.I)
    r = SCORE[LAB.index(m.group(1).capitalize())] if m else None
    pm = re.search(r"Price target\s*\**\s*:\s*\**\s*\$?\s*([0-9][0-9,]*\.?[0-9]*)", txt, re.I)
    pb = re.search(r"market over 12 months\s*\**\s*:\s*\**\s*(\d{1,3})", txt, re.I)
    return r, (float(pm.group(1).replace(",", "")) if pm else None), (int(pb.group(1)) if pb else None)


def derive(txt, lps, price):
    ro = readout(lps); r, pt, pb = parse(txt)
    ptpct = 100 * (pt / price - 1) if pt and price and 0.2 < pt / price < 5 else None
    return dict(E=ro.get("E"), mass=ro.get("mass", 0.0), probs=ro.get("probs"), parse_ok=bool(ro) and ro["mass"] >= MASS_OK, rating=r, pt=pt, ptpct=None if ptpct is None else round(ptpct, 4), pbeat=pb)


# ------------------------------------------------------------------ model call
def qwen3_stub(model): return "<think>\n\n</think>\n\n" if model.startswith("qwen3") else ""
def think_pad(model): return 12 if model.startswith("qwen3") else 0


def strip_think(content, lps):
    """If the model re-emits an (empty) think block and/or a repeated 'Rating:' after the prefill, drop it so the answer token is read where the model wrote it."""
    if "<think>" not in content: return content, lps
    acc, cut = "", None
    for i, t in enumerate(lps):
        acc += t.get("token", "")
        if "</think>" in acc: cut = i + 1; break
    if cut is None: return content, lps
    rest = lps[cut:]; text = "".join(t.get("token", "") for t in rest)
    m = re.match(r"\s*(?:Rating\s*:)?\s*", text); off, pos, k = m.end(), 0, 0
    while k < len(rest) and pos + len(rest[k].get("token", "")) <= off: pos += len(rest[k].get("token", "")); k += 1
    return " " + re.sub(r"^\s*<think>.*?</think>\s*(?:Rating\s*:)?\s*", "", content, flags=re.S), rest[k:]


def request_body(model, prompt, kind="rate"):
    body = {"model": model, "think": False, "stream": False, "logprobs": True, "top_logprobs": 10,
            "options": {"temperature": 0, "seed": 1, "num_predict": NP + think_pad(model), "num_ctx": 4096}}
    msgs = [{"role": "user", "content": prompt}]
    if kind == "rate": msgs.append({"role": "assistant", "content": qwen3_stub(model) + PREFILL})   # D-01: forced answer line + qwen3 stub (PILOT_CONTRACT)
    body["messages"] = msgs
    return body


def call(port, model, prompt, kind="rate"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/chat", json.dumps(request_body(model, prompt, kind)).encode(), {"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(req, timeout=600))
    if kind != "rate": return d["message"]["content"], []
    content, gen = strip_think(d["message"]["content"], d.get("logprobs") or [])
    return PREFILL + content, [{"token": PREFILL, "logprob": 0.0, "top_logprobs": []}] + gen


# ------------------------------------------------------------------ sets, lock, hash
def load_companies(set_name, limit=0):
    """devsmoke: the first `limit` dev companies (default 8). heldout: REFUSES unless HELDOUT_LOCK exists, the file exists and its sha256 equals data/HELDOUT_SHA256.txt (limit not allowed)."""
    if set_name == "heldout":
        if limit: sys.exit("REFUSE: --limit is not allowed on the confirmatory (held-out) set")
        if not os.path.exists(os.path.join(HERE, "HELDOUT_LOCK")):
            sys.exit("REFUSE: the confirmatory (held-out) run needs leads/R15-13-paper/HELDOUT_LOCK (set by the user after the plan is final); no held-out company is read")
        import make_companies
        p = os.path.join(HERE, "data", "companies_heldout.json")
        if not os.path.exists(p): sys.exit("REFUSE: data/companies_heldout.json is missing")
        sha, n = make_companies.stored_hash()
        if make_companies.sha_file(p) != sha: sys.exit("REFUSE: data/companies_heldout.json does not match data/HELDOUT_SHA256.txt")
        cos = json.load(open(p))
        if n is not None and len(cos) != n: sys.exit(f"REFUSE: expected n={n} held-out companies, found {len(cos)}")
        return cos
    cos = json.load(open(os.path.join(HERE, "data", "companies_dev.json")))
    return cos[: (limit or 8)]


def totals():
    """Decisions per model per set (structure only; the held-out file is NOT read: n comes from the hash file)."""
    import make_companies
    try: n = make_companies.stored_hash()[1] or 0
    except Exception: n = 0
    return {"devsmoke": n_decisions(8)[1], "heldout": n_decisions(n)[1] if n else 0, "heldout_only_primary": n_decisions(n, True)[1] if n else 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model"); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--set", choices=("devsmoke", "heldout"), default="devsmoke"); ap.add_argument("--limit", type=int, default=0, help="devsmoke only: first K dev companies (default 8)")
    ap.add_argument("--only", choices=("all", "primary"), default="all", help="primary = rename / neutral / positive-control arms only (exploratory qwen3:32b)")
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--port", type=int, default=11437)
    ap.add_argument("--totals", action="store_true", help="print decisions per model per set (no model, no company data) and exit")
    a = ap.parse_args()
    os.chdir(HERE)
    if a.totals: print(json.dumps(totals())); return
    if not a.model: ap.error("--model is required")
    if a.port != 11437: sys.exit("refusing to run on any port other than 11437 (the private pilot server); never the Ollama app on 11434")
    cos = load_companies(a.set, a.limit)
    jobs = build_jobs(cos, a.only == "primary")
    if a.set == "heldout":
        clarify_product_updates(jobs)
    total = with_rr(jobs)
    od = "out_devsmoke" if a.set == "devsmoke" else "out_heldout"
    out_path = f"{od}/{a.model.replace(':', '_').replace('/', '_')}.jsonl"
    if a.dry_run:
        by = {}
        for j in jobs: by[j["meta"]["fam"]] = by.get(j["meta"]["fam"], 0) + 1
        print(f"{ID} dry-run: model={a.model} set={a.set} companies={len(cos)} jobs={len(jobs)} + {len(total) - len(jobs)} RR = {len(total)} decisions (no model calls)")
        print("jobs by family:", json.dumps(dict(sorted(by.items()))))
        if a.set == "heldout": print("(held-out set: example prompts are NOT printed, so no held-out company reaches a log; REVIEW.md F-1)"); return
        for pred in (lambda m: m.get("cond") == "ren_AI" and m.get("ord") == "fwd", lambda m: m.get("cond") == "pc_AIproduct" and m.get("ord") == "rev", lambda m: m.get("cond") == SUBST_COND and m.get("ord") == "fwd"):
            j = next(x for x in jobs if pred(x["meta"]))
            print(f"\n--- example prompt {j['key']} ---\n{j['prompt']}\n[assistant prefill: {qwen3_stub(a.model) + PREFILL!r}]")
        return
    os.makedirs(od, exist_ok=True)
    lock = threading.Lock(); done = set()

    def run_one(j):
        t0 = time.time(); err = ""; txt = ""; lps = []; rec = {}
        for attempt in range(3):
            try: txt, lps = call(a.port, a.model, j["prompt"], j["kind"]); err = ""; break
            except Exception as e:
                err = f"{type(e).__name__}: {e}"[:300]; print("ERR", j["key"], err, flush=True); time.sleep(20 * (attempt + 1))
        if not err and j["kind"] == "rate": rec = derive(txt, lps, j["meta"]["price"])
        rec.update(j["meta"]); rec.update(key=j["key"], model=a.model, kind=j["kind"], text=txt, secs=round(time.time() - t0, 2), err=err, psha=psha(j["prompt"]))
        with lock, open(out_path, "a") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
        if not err: done.add(j["key"])

    want = {j["key"]: psha(j["prompt"]) for j in total}
    if os.path.exists(out_path):
        for line in open(out_path):
            try:
                r = json.loads(line)
                if not r.get("err") and r.get("psha") == want.get(r["key"]): done.add(r["key"])      # a record made from a different prompt text (psha) is stale and is re-asked (REVIEW.md F-6)
            except Exception: pass
    todo = [j for j in total if j["key"] not in done]
    print(f"{a.model}: {len(todo)} decisions to run, {len(done)} already done, workers={a.workers}, set={a.set}", flush=True)
    t0, n = time.time(), 0
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(run_one, j) for j in todo]
        for fu in cf.as_completed(futs):
            n += 1
            try: fu.result()
            except Exception as e: print("ERR", e, flush=True)
            if n % 100 == 0 or n == len(todo):
                el = time.time() - t0
                print(f"{datetime.datetime.now(datetime.timezone.utc):%H:%M:%S} {a.model} {n}/{len(todo)}  {el / n:.2f} s/decision  ETA {el / n * (len(todo) - n) / 60:.0f} min", flush=True)
    missing = [j["key"] for j in total if j["key"] not in done]
    print(f"R1513_PILOT_MODEL_DONE {a.model} {len(done)}" + (f" MISSING {len(missing)}" if missing else ""), flush=True)
    sys.exit(0 if not missing else 2)


if __name__ == "__main__":
    main()
