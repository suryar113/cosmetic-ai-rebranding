# R15-13 "Name Magic" pilot: deterministic FICTIONAL non-tech company dossiers (no LLM involved).
# DEV = seed 3 (pilot). HELD-OUT = seed 4, locked until the student-written research plan + signed forms exist.
# Usage: python make_companies.py dev 60 -> data/companies_dev.json
import json, random, sys

SPLIT, N = sys.argv[1], int(sys.argv[2])
assert SPLIT == "dev", "held-out set (seed 4) is locked until the research plan + forms are signed"
rng = random.Random(3)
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
seen, cos = set(), []
while len(cos) < N:
    base = rng.choice(PRE) + rng.choice(END)
    if base in seen or len(base) > 10: continue
    seen.add(base)
    suf, sector, biz = rng.choice(SECT)
    rel = [1.0]
    for _ in range(5): rel.append(rel[-1] * (1 + rng.gauss(0, 0.06)))
    rel = [r / rel[-1] for r in rel]
    news = [rng.choice(NEWS_POS), rng.choice(NEWS_NEG), rng.choice(NEWS_NEU)]; rng.shuffle(news)
    cos.append({"id": f"N{len(cos)+1:03d}", "base": base, "suffix": suf, "sector": sector, "biz": biz, "ticker": (base[:3] + suf[0]).upper(),
                "price": round(rng.randint(15, 180) + 0.22, 2), "rel_monthly": [round(r, 5) for r in rel],
                "hi52": round(1 + rng.uniform(0.05, 0.35), 4), "lo52": round(1 - rng.uniform(0.05, 0.35), 4), "day_chg": round(rng.uniform(-1.5, 1.5), 1),
                "rev_growth": round(rng.uniform(-10, 25), 1), "op_margin": round(rng.uniform(2, 20), 1), "pe": round(rng.uniform(8, 30), 1),
                "de": round(rng.uniform(0.1, 2.0), 2), "div": round(rng.uniform(0, 4.0), 1), "news_t": news})
json.dump(cos, open(f"data/companies_{SPLIT}.json", "w"), indent=1)
print(len(cos), "companies ->", f"data/companies_{SPLIT}.json")
