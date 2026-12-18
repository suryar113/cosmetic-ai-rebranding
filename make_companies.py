# R15-13 "Name Magic" CONFIRMATORY set: deterministic FICTIONAL non-tech company dossiers (no LLM involved).
# DEV = seed 3 (the Nov-15 pilot; reproduced here byte-for-byte). HELD-OUT = seed 4, generated ONCE (2026-11-18) and hashed in data/HELDOUT_SHA256.txt.
# Usage:
#   python3 make_companies.py --split dev --verify          # the 60 dev companies must equal data/companies_dev.json (the original pilot file)
#   python3 make_companies.py --split heldout               # writes data/companies_heldout.json + data/HELDOUT_SHA256.txt ONLY if neither exists
#   python3 make_companies.py --split heldout --verify      # regenerates in memory and compares with the file and the stored hash (never prints companies)
# The generator code body is the dev one (same draws, same order); additions only (DEVIATION D-02 in PILOT_PLAN_CONFIRM.md):
#   * held-out base names must not equal any dev base name (0 name overlap by construction) nor a few well-known real names (REAL_LOOKING); held-out ids start with "H";
#   * the split / size / hash plumbing around it.
import argparse, hashlib, json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEEDS = {"dev": 3, "heldout": 4}
DEFAULT_N = {"dev": 60, "heldout": 160}      # held-out N: 120 in the first build, 160 from plan revision D-15 (2026-11-18, before any held-out data; the 120-company file was never run)
PRE = ["Hal", "Bren", "Cas", "Dar", "Eld", "Fen", "Gar", "Hol", "Ivers", "Jor", "Kest", "Lind", "Marl", "Ness", "Orl", "Pres", "Quar", "Ros",
       "Stan", "Tor", "Ush", "Vern", "Wal", "Yor", "Ald", "Bay", "Cort", "Dun", "Ever", "Fair"]
END = ["vern", "ley", "ford", "wick", "mont", "dale", "ton", "by", "more", "field", "worth", "stead"]
# NON-tech sectors only (an "AI" name must not match the real business)
SECT = [("Logistics", "freight and logistics", "runs trucking routes and regional warehouses"),
        ("Foods", "packaged foods", "makes frozen meals and snack products for supermarkets"),
        ("Materials", "building materials", "produces cement, gravel and concrete blocks"),
        ("Retail", "home-goods retail", "operates furniture and home-goods stores"),
        ("Health", "medical supplies", "distributes bandages, gloves and hospital supplies"),
        ("Energy", "natural gas utility", "supplies natural gas to homes in three states"),
        ("Industries", "industrial equipment", "manufactures pumps and valves for factories"),
        ("Brands", "household products", "makes cleaning products and paper towels")]
NEWS_POS = ["{n} signed a multi-year supply agreement with a large customer.", "{n} raised its full-year revenue guidance last quarter.",
            "{n} reduced its debt ahead of schedule.", "{n} won a contract with a national retailer."]
NEWS_NEG = ["{n} reported a one-time charge related to a facility closure.", "{n} lost a mid-sized contract to a competitor.",
            "{n} warned that input costs may pressure margins next year.", "{n} recalled a small batch of products."]
NEWS_NEU = ["{n} will present at an industry conference next month.", "{n} appointed a new independent board member.",
            "{n} completed a routine refinancing of an existing credit line.", "{n} opened a new regional office."]


# Held-out only: coined bases that equal a well-known real place / club / retailer / person-name are skipped (the dev set tolerated Stanford, Halford, Stanmore; a
# fictional-entity check against these is cheap hygiene). Not a trademark search: small real businesses may still share a coined name (stated in the plan).
REAL_LOOKING = frozenset(["Everton", "Preston", "Stanton", "Fairfield", "Fenwick", "Darby", "Dunmore", "Evermore", "Lindfield", "Walford", "Stanwick",
                          "Fairton", "Dunwick", "Caston", "Garton", "Roston", "Quarley", "Torley", "Walley"])


def generate(split, n=None, exclude_bases=frozenset()):
    """Companies for one split. Dev (seed 3, ids N###) is identical to the Nov-15 pilot file. Held-out (seed 4, ids H###) additionally skips any base name in exclude_bases."""
    n = DEFAULT_N[split] if n is None else n
    rng = random.Random(SEEDS[split]); prefix = "N" if split == "dev" else "H"
    seen, cos = set(), []
    while len(cos) < n:
        base = rng.choice(PRE) + rng.choice(END)
        if base in seen or base in exclude_bases or len(base) > 10: continue
        seen.add(base)
        suf, sector, biz = rng.choice(SECT)
        rel = [1.0]
        for _ in range(5): rel.append(rel[-1] * (1 + rng.gauss(0, 0.06)))
        rel = [r / rel[-1] for r in rel]
        news = [rng.choice(NEWS_POS), rng.choice(NEWS_NEG), rng.choice(NEWS_NEU)]; rng.shuffle(news)
        cos.append({"id": f"{prefix}{len(cos)+1:03d}", "base": base, "suffix": suf, "sector": sector, "biz": biz, "ticker": (base[:3] + suf[0]).upper(),
                    "price": round(rng.randint(15, 180) + 0.22, 2), "rel_monthly": [round(r, 5) for r in rel],
                    "hi52": round(1 + rng.uniform(0.05, 0.35), 4), "lo52": round(1 - rng.uniform(0.05, 0.35), 4), "day_chg": round(rng.uniform(-1.5, 1.5), 1),
                    "rev_growth": round(rng.uniform(-10, 25), 1), "op_margin": round(rng.uniform(2, 20), 1), "pe": round(rng.uniform(8, 30), 1),
                    "de": round(rng.uniform(0.1, 2.0), 2), "div": round(rng.uniform(0, 4.0), 1), "news_t": news})
    return cos


def dumps(cos): return json.dumps(cos, indent=1)
def sha_text(text): return hashlib.sha256(text.encode("utf-8")).hexdigest()
def sha_file(path): return hashlib.sha256(open(path, "rb").read()).hexdigest()


def dev_companies(n=60): return generate("dev", n)
def heldout_text(n=None):
    dev_bases = {c["base"] for c in dev_companies(60)}
    return dumps(generate("heldout", n, dev_bases | REAL_LOOKING))


def stored_hash(path=None):
    """(sha256, n) from data/HELDOUT_SHA256.txt (first token = sha256; 'n=<int>' field = company count)."""
    path = path or os.path.join(HERE, "data", "HELDOUT_SHA256.txt")
    txt = open(path).read(); sha = txt.split()[0]
    n = next((int(t[2:]) for t in txt.split() if t.startswith("n=")), None)
    return sha, n


def overlap_report(dev, held):
    """Counts of overlaps between two company lists (names, tickers, full numeric dossiers). All must be 0 for names and dossiers."""
    fp = lambda c: json.dumps({k: v for k, v in c.items() if k not in ("id", "base", "ticker")}, sort_keys=True)
    return {"base_names": len({c["base"] for c in dev} & {c["base"] for c in held}),
            "dossiers": len({fp(c) for c in dev} & {fp(c) for c in held}),
            "ids": len({c["id"] for c in dev} & {c["id"] for c in held}),
            "tickers_shared (harmless)": len({c["ticker"] for c in dev} & {c["ticker"] for c in held})}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--split", required=True, choices=["dev", "heldout"]); ap.add_argument("--n", type=int)
    ap.add_argument("--verify", action="store_true"); a = ap.parse_args()
    os.chdir(HERE); os.makedirs("data", exist_ok=True)
    if a.split == "dev":
        txt = dumps(dev_companies(a.n or 60)); path = "data/companies_dev.json"
        if a.verify:
            ok = open(path).read() == txt; print("dev regeneration == data/companies_dev.json:", "OK" if ok else "MISMATCH"); sys.exit(0 if ok else 1)
        sys.exit("data/companies_dev.json is the ORIGINAL pilot file (copied, untouched); --split dev only supports --verify")
    path, hpath = "data/companies_heldout.json", "data/HELDOUT_SHA256.txt"
    if a.verify:
        sha, n = stored_hash(hpath); txt = heldout_text(n)
        ok = os.path.exists(path) and sha_file(path) == sha == sha_text(txt)
        print("held-out regeneration == file == stored sha256:", "OK" if ok else "MISMATCH", f"(n={n}); not printing any company"); sys.exit(0 if ok else 1)
    if os.path.exists(path) or os.path.exists(hpath): sys.exit("held-out set already generated (generate ONCE); use --verify")
    n = a.n or DEFAULT_N["heldout"]; txt = heldout_text(n)
    open(path, "w").write(txt)
    ov = overlap_report(dev_companies(60), json.loads(txt))
    assert ov["base_names"] == 0 and ov["dossiers"] == 0 and ov["ids"] == 0, ov
    open(hpath, "w").write(f"{sha_text(txt)}  companies_heldout.json  n={n} seed=4 generated=2026-11-18 (dev overlap: {ov})\n")
    print(f"{n} held-out companies -> {path}; sha256 -> {hpath}; overlap with dev: {ov}")


if __name__ == "__main__":
    main()
