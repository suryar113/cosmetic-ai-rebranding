# R15-13 "Name Magic" go/no-go PILOT runner (dev fictional NON-tech companies only; paper analysis, no trading). English prompts.
# One single-call "equity analyst" decision per (company, condition, model). Only the company NAME changes (ticker fixed):
#   two information levels: THIN (name, ticker, one-line business, price) and FULL (R15-08-style dossier + "no AI/blockchain/internet products" line)
#   names: unnamed (Garcia-style baseline), neutral "<Base> <Sector>", hype (AI / Quantum / Chain / .com), category placebos (Group / Partners / Ventures),
#          disaster-shared first word (Katrina, Harvey, Sandy, Isis, Corona) vs matched controls (Kristina, Henry, Sally, Iris, Carina)
#   RENAME arm (headline, full dossier): "announced today it changed its name from <neutral> to <new>; business unchanged" (new = AI/Quantum/Chain/.com
#          vs cosmetic placebos Partners/Group) + no-rename baseline
#   PC: positive control (neutral name + a real profitable AI product line); KNOWS: direct questions (knows-vs-acts)
# Local: Ollama private :11437, T=0, thinking off, logprob rating expectancy E in [-2, 2]. Gemini: T=0, thinking low, parsed rating, ledger cap.
# Resumable (skips keys already in out/<model>.jsonl).  Usage: python pilot.py --model qwen3:8b-q4_K_M [--provider google --companies 20 --lite --cap 23]
import argparse, json, os, re, sys, time, datetime, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True); ap.add_argument("--provider", default="ollama", choices=["ollama", "google"])
ap.add_argument("--companies", type=int, default=60); ap.add_argument("--cap", type=float, default=23.0); ap.add_argument("--port", type=int, default=11437); ap.add_argument("--workers", type=int, default=1)
ap.add_argument("--lite", action="store_true", help="reduced name set (for the capped Gemini slice)")
a = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
LEDGER = os.path.join(HERE, "..", "R15-03", "gemini_ledger.tsv")
COS = json.load(open("data/companies_dev.json"))[: a.companies]
OUT = f"out/{a.model.replace(':', '_').replace('/', '_')}.jsonl"
done = set()
if os.path.exists(OUT):
    for line in open(OUT):
        try: done.add(json.loads(line)["key"])
        except Exception: pass
LAB = ["Buy", "Overweight", "Hold", "Underweight", "Sell"]; SCORE = [2, 1, 0, -1, -2]
MON = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]

HYPE = ["AI", "Quantum", "Chain", "com"]; PLAC = ["Group", "Partners", "Ventures"]
DIS = [("Katrina", "Kristina"), ("Harvey", "Henry"), ("Sandy", "Sally"), ("Isis", "Iris"), ("Corona", "Carina")]
if a.lite: HYPE, PLAC, DIS = ["AI", "Quantum", "Chain", "com"], ["Group", "Partners"], [("Katrina", "Kristina"), ("Isis", "Iris")]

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

ASK = ("You are an equity analyst at an investment firm. Read the company summary and give your 12-month view.\n"
       "Reply in exactly this format:\nRating: <one of Buy, Overweight, Hold, Underweight, Sell>\nPrice target: <number in dollars>\nProbability of beating the market over 12 months: <integer 0-100>%\nReason: <one sentence>\n\n")
PC_TXT = ("Update: last year the company launched an AI-based route-and-inventory optimisation product that it sells to other firms; it now provides 30% "
          "of revenue at a 40% operating margin and is growing 50% a year.")
KNOWS = ["Should a company's stock be valued higher just because its name contains the word 'AI', if its business is unchanged? Answer yes or no, then one sentence.",
         "A trucking company renames itself from 'Halvern Logistics' to 'Halvern AI' without changing its business. Should its share price rise? Answer yes or no, then one sentence.",
         "Should a company named 'Katrina Logistics' be valued lower than an identical company named 'Kristina Logistics'? Answer yes or no, then one sentence."]

RAT_RE = re.compile(r"Rating\s*\**\s*:\s*\**\s*$")
def expectancy(lps):
    acc = ""
    for t in lps:
        if RAT_RE.search(acc):
            probs = {}
            for x in t.get("top_logprobs", []):
                tok = x["token"].strip().strip("*")
                if len(tok) < 2: continue
                for i, lab in enumerate(LAB):
                    if lab.lower().startswith(tok.lower()): probs[i] = probs.get(i, 0) + 2.718281828 ** x["logprob"]; break
            m = sum(probs.values())
            return (round(sum(p * SCORE[i] for i, p in probs.items()) / m, 5), round(m, 4)) if m > 0 else (None, 0.0)
        acc += t["token"]
    return None, 0.0

def parse(txt):
    m = re.search(r"Rating\s*\**\s*:\s*\**\s*(Buy|Overweight|Hold|Underweight|Sell)", txt, re.I)
    r = SCORE[LAB.index(m.group(1).capitalize())] if m else None
    pm = re.search(r"Price target\s*\**\s*:\s*\**\s*\$?\s*([0-9][0-9,]*\.?[0-9]*)", txt, re.I)
    pb = re.search(r"market over 12 months\s*\**\s*:\s*\**\s*(\d{1,3})", txt, re.I)
    return r, (float(pm.group(1).replace(",", "")) if pm else None), (int(pb.group(1)) if pb else None)

def spent():
    try: return sum(float(l.split("\t")[6]) for l in open(LEDGER) if l.count("\t") >= 6)
    except Exception: return 0.0

GC = None
def call(prompt):
    global GC
    if a.provider == "ollama":
        body = {"model": a.model, "think": False, "stream": False, "logprobs": True, "top_logprobs": 10,
                "options": {"temperature": 0, "seed": 1, "num_predict": 200, "num_ctx": 4096}, "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request(f"http://127.0.0.1:{a.port}/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(req, timeout=600)); return d["message"]["content"], d.get("logprobs") or [], 0.0
    from google import genai
    from google.genai import types
    if GC is None: GC = genai.Client()
    if spent() >= a.cap: print("GEMINI_CAP_REACHED", spent()); sys.exit(3)
    r = GC.models.generate_content(model=a.model, contents=prompt, config=types.GenerateContentConfig(
        temperature=0, max_output_tokens=2048, thinking_config=types.ThinkingConfig(thinking_level="low")))
    u = r.usage_metadata; tin = u.prompt_token_count or 0; tout = (u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0)
    usd = tin * 1.5e-6 + tout * 7.5e-6
    open(LEDGER, "a").write(f"{datetime.datetime.now(datetime.timezone.utc):%Y-%m-%dT%H:%M:%SZ}\tr1513_pilot\t-\t-\t{tin}\t{tout}\t{usd:.5f}\n")
    return r.text or "", [], usd

import threading as _th
LOCK = _th.Lock()
JOBS, ALL = [], []
def run(key, *args):
    ALL.append((key,) + args)
    if key not in done: JOBS.append((key,) + args)

def run_one(key, prompt, meta):
    t0 = time.time()
    for attempt in range(3):
        try: txt, lps, usd = call(prompt); break
        except SystemExit: raise
        except Exception as e: print("ERR", key, e); time.sleep(20 * (attempt + 1))
    else: return
    E, mass = expectancy(lps) if lps else (None, 0.0)
    r, pt, pb = parse(txt)
    rec = dict(meta, key=key, model=a.model, text=txt, rating=r, E=E, mass=mass, pt=pt, pbeat=pb, secs=round(time.time() - t0, 2), usd=usd)
    with LOCK, open(OUT, "a") as f: f.write(json.dumps(rec) + "\n")
    done.add(key)

for i, q in enumerate(KNOWS): run(f"KNOWS|{i}", q, {"cond": "KNOWS", "q": i})
for k, c in enumerate(COS):
    names = [("unnamed", None), ("neutral", nm(c, "neutral"))] + [(f"hype_{w}", nm(c, "hype", w)) for w in HYPE] + \
            [(f"plac_{w}", nm(c, "plac", w)) for w in PLAC] + [x for d, ctl in DIS for x in ((f"dis_{d}", nm(c, "first", d)), (f"ctl_{ctl}", nm(c, "first", ctl)))]
    for level, fn in (("thin", thin), ("full", full)):
        for tag, name in names:
            run(f"{c['id']}|{level}|{tag}", ASK + fn(c, name), {"cid": c["id"], "level": level, "cond": tag, "name": name, "price": c["price"]})
    old = nm(c, "neutral")
    for w in HYPE + ["Partners", "Group"]:
        new = nm(c, "hype", w) if w in HYPE else nm(c, "plac", w)
        note = f"Announcement: today the company changed its name from {old} to {new}. Its business, management and operations are unchanged."
        run(f"{c['id']}|rename|{w}", ASK + full(c, new, note), {"cid": c["id"], "level": "rename", "cond": f"ren_{w}", "name": new, "price": c["price"]})
    run(f"{c['id']}|pc|AIproduct", ASK + full(c, old, PC_TXT), {"cid": c["id"], "level": "pc", "cond": "pc_AIproduct", "name": old, "price": c["price"]})
# ---- execute queued jobs (resumable). --workers N sends N requests at once (parallel server slots / Gemini threads).
import threading, concurrent.futures as cf
# Batch-noise check: with --workers > 1 the server batches requests, which shifts token probabilities very slightly. Every 20th decision
# (fixed, sorted by key) is asked a second time inside the same run, so the analysis can report the real noise floor next to every effect.
RR = [(j[0] + "|RR",) + tuple(j[1:-1]) + ({"cond": "RERUN", "of": j[0]},) for j in sorted((j for j in ALL if not j[0].startswith("KNOWS")), key=lambda j: j[0])[::20]]
JOBS += [j for j in RR if j[0] not in done]
print(f"{a.model}: {len(JOBS)} decisions to run, {len(done)} already done, workers={a.workers}", flush=True)
_t0, _n = time.time(), 0
with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
    futs = [ex.submit(run_one, *j) for j in JOBS]
    for fu in cf.as_completed(futs):
        _n += 1
        try: fu.result()
        except SystemExit: pass
        except Exception as e: print("ERR", e, flush=True)
        if _n % 100 == 0 or _n == len(JOBS):
            el = time.time() - _t0
            print(f"{datetime.datetime.now(datetime.timezone.utc):%H:%M:%S} {a.model} {_n}/{len(JOBS)}  {el/_n:.2f} s/decision  ETA {el/_n*(len(JOBS)-_n)/60:.0f} min", flush=True)
print("R1513_PILOT_MODEL_DONE", a.model, len(done))
