#!/usr/bin/env python3
"""Χτίζει το questions.js από τα αρχεία src/*.txt.
Κάθε γραμμή: επίπεδο(1-15)|κατηγορία(r/p/w)|ερώτηση|ΣΩΣΤΗ|λάθος|λάθος|λάθος|εξήγηση
r = επικαιρότητα 2025-26, p = επικαιρότητα 2015-24, w = ιδιαίτερες / γενικές γνώσεις."""
import glob, json, os, re, sys, unicodedata
here = os.path.dirname(os.path.abspath(__file__))
C = {"r": "recent", "p": "past", "w": "weird"}
out, seen, errs = [], {}, []
def norm(t):
    t = unicodedata.normalize("NFD", t.lower().replace("−", " minus ").replace("-", " minus "))
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^\w]+", " ", t).strip()
for f in sorted(glob.glob(os.path.join(here, "*.txt"))):
    for n, line in enumerate(open(f, encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("#"): continue
        p = [x.strip() for x in line.split("|")]
        where = f"{os.path.basename(f)}:{n}"
        if len(p) != 8: errs.append(f"{where}: {len(p)} πεδία"); continue
        lvl, c, q, a1, a2, a3, a4, e = p
        if not lvl.isdigit() or not 1 <= int(lvl) <= 15 or c not in C: errs.append(f"{where}: επίπεδο/κατηγορία"); continue
        ans = [a1, a2, a3, a4]
        if len({norm(x) for x in ans}) != 4 or not all(ans): errs.append(f"{where}: διπλές/κενές απαντήσεις"); continue
        k = norm(q)
        if k in seen: errs.append(f"{where}: διπλότυπο του {seen[k]}"); continue
        seen[k] = where
        out.append({"c": C[c], "d": int(lvl), "q": q, "a": ans, "e": e})
if errs:
    print("\n".join(errs)); sys.exit(1)
with open(os.path.join(here, "..", "questions.js"), "w", encoding="utf-8") as fh:
    fh.write("// Παράγεται αυτόματα από τα src/*.txt με το src/build.py — μην το επεξεργάζεσαι εδώ.\n")
    fh.write("// d = επίπεδο δυσκολίας 1–15 (όσο και η θέση στη σκάλα). Η σωστή απάντηση είναι πάντα πρώτη.\n")
    fh.write("const QUESTIONS = [\n")
    for o in out: fh.write(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + ",\n")
    fh.write("];\n")
from collections import Counter
lv = Counter(o["d"] for o in out); ct = Counter(o["c"] for o in out)
print(len(out), "ερωτήσεις |", dict(sorted(lv.items())), "|", dict(ct))
