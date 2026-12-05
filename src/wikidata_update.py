#!/usr/bin/env python3
"""Αυτόματες ερωτήσεις επικαιρότητας ΧΩΡΙΣ AI και χωρίς κλειδί: από τα ανοιχτά δεδομένα του Wikidata.
Βρίσκει γνωστά πρόσωπα (Έλληνες και ξένους) που πέθαναν τις τελευταίες ημέρες και φτιάχνει
ερωτήσεις με σίγουρα σωστές απαντήσεις και εύλογες λάθος (ίδιο επάγγελμα, φύλο, γενιά).
Γράφει στο src/wd_ΗΜΕΡΟΜΗΝΙΑ.txt. Τρέχει από το GitHub Actions."""
import datetime, glob, json, os, random, re, sys, time, unicodedata, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.date.today()
OUT = os.path.join(HERE, f"wd_{TODAY.isoformat()}.txt")
DAYS = 10
UA = "WWTBAM-quiz-updater/1.0 (https://wwtbam.github.io)"
MONTHS = ["Ιανουάριο", "Φεβρουάριο", "Μάρτιο", "Απρίλιο", "Μάιο", "Ιούνιο", "Ιούλιο",
          "Αύγουστο", "Σεπτέμβριο", "Οκτώβριο", "Νοέμβριο", "Δεκέμβριο"]
MONTHS_GEN = ["Ιανουαρίου", "Φεβρουαρίου", "Μαρτίου", "Απριλίου", "Μαΐου", "Ιουνίου", "Ιουλίου",
              "Αυγούστου", "Σεπτεμβρίου", "Οκτωβρίου", "Νοεμβρίου", "Δεκεμβρίου"]
COUNTRY_POOL = ["Ηνωμένες Πολιτείες της Αμερικής", "Ηνωμένο Βασίλειο", "Γαλλία", "Γερμανία", "Ιταλία",
                "Ισπανία", "Ελλάδα", "Κύπρος", "Καναδάς", "Αυστραλία", "Ρωσία", "Βραζιλία", "Αργεντινή",
                "Ιαπωνία", "Ινδία", "Μεξικό", "Σουηδία", "Ολλανδία", "Τουρκία", "Πολωνία"]
MALE, FEMALE = "Q6581097", "Q6581072"
rng = random.Random(TODAY.toordinal())


def norm(t):
    t = unicodedata.normalize("NFD", t.lower().replace("−", " minus ").replace("-", " minus "))
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^\w]+", " ", t).strip()


def greek(s):
    return bool(re.search(r"[Ͱ-Ͽ]", s or ""))


def sparql(q):
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"})
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)["results"]["bindings"]
        except Exception as e:
            print("SPARQL απέτυχε:", e)
            time.sleep(5 * (attempt + 1))
    return []


def v(row, k):
    return row.get(k, {}).get("value", "")


def qid(u):
    return u.rsplit("/", 1)[-1]


def date(s):
    try:
        return datetime.date.fromisoformat(s[:10])
    except Exception:
        return None


def existing():
    qs, text = set(), []
    for f in sorted(glob.glob(os.path.join(HERE, "*.txt"))):
        for line in open(f, encoding="utf-8"):
            p = [x.strip() for x in line.strip().split("|")]
            if len(p) == 8:
                qs.add(norm(p[2]))
                if p[1] == "r":
                    text.append(norm(" ".join(p[2:8])))
    return qs, " ".join(text)


def recent_deaths():
    start = (TODAY - datetime.timedelta(days=DAYS)).isoformat()
    people = {}
    for extra, minsl in (("", 30), ("?p wdt:P27 wd:Q41 .", 4), ("?p wdt:P27 wd:Q229 .", 4)):
        rows = sparql(f"""
SELECT ?p ?pLabel ?dod ?dob ?sl ?g ?occ ?occLabel ?occF ?cLabel WHERE {{
  ?p wdt:P570 ?dod . FILTER(?dod >= "{start}T00:00:00Z"^^xsd:dateTime && ?dod <= NOW())
  ?p wdt:P31 wd:Q5 ; wikibase:sitelinks ?sl . FILTER(?sl >= {minsl})
  {extra}
  ?p rdfs:label ?pLabel . FILTER(lang(?pLabel) = "el")
  OPTIONAL {{ ?p wdt:P569 ?dob }}
  OPTIONAL {{ ?p wdt:P21 ?g }}
  OPTIONAL {{ ?p wdt:P106 ?occ . ?occ rdfs:label ?occLabel . FILTER(lang(?occLabel) = "el")
             OPTIONAL {{ ?occ wdt:P2521 ?occF . FILTER(lang(?occF) = "el") }} }}
  OPTIONAL {{ ?p wdt:P27 ?c . ?c rdfs:label ?cLabel . FILTER(lang(?cLabel) = "el") }}
}} ORDER BY DESC(?sl) LIMIT 400""")
        for r in rows:
            k = qid(v(r, "p"))
            d = people.setdefault(k, {"id": k, "name": v(r, "pLabel"), "dod": date(v(r, "dod")), "dob": date(v(r, "dob")),
                                      "sl": int(v(r, "sl") or 0), "g": qid(v(r, "g")), "occ": {}, "c": []})
            if v(r, "occ") and v(r, "occLabel"):
                lab = v(r, "occF") if (qid(v(r, "g")) == FEMALE and v(r, "occF")) else v(r, "occLabel")
                d["occ"].setdefault(qid(v(r, "occ")), lab)
            if v(r, "cLabel") and v(r, "cLabel") not in d["c"]:
                d["c"].append(v(r, "cLabel"))
    out = [p for p in people.values() if p["dod"] and greek(p["name"]) and p["g"] in (MALE, FEMALE) and p["occ"]]
    out.sort(key=lambda p: -p["sl"])
    return out


def lookalikes(p, occ):
    y = p["dob"].year if p["dob"] else p["dod"].year - 75
    rows = sparql(f"""
SELECT ?x ?xLabel ?sl WHERE {{
  ?x wdt:P106 wd:{occ} ; wdt:P21 wd:{p['g']} ; wikibase:sitelinks ?sl . FILTER(?sl >= 15)
  ?x wdt:P569 ?b . FILTER(YEAR(?b) >= {y - 15} && YEAR(?b) <= {y + 15})
  ?x rdfs:label ?xLabel . FILTER(lang(?xLabel) = "el")
}} ORDER BY DESC(?sl) LIMIT 60""")
    names = []
    for r in rows:
        n = v(r, "xLabel")
        if greek(n) and norm(n) != norm(p["name"]) and n not in names:
            names.append(n)
    return names[:30]


def level(p, base):
    sl = p["sl"]
    lv = base + (0 if sl >= 120 else 2 if sl >= 70 else 4 if sl >= 40 else 6)
    return max(1, min(15, lv))


def main():
    if os.path.exists(OUT):
        print("Υπάρχει ήδη ενημέρωση για σήμερα.")
        return
    seen, covered = existing()
    people = recent_deaths()
    print(f"{len(people)} πρόσφατοι θάνατοι γνωστών προσώπων στο Wikidata")
    lines = []
    for p in people[:12]:
        if norm(p["name"]) in covered:
            continue
        male = p["g"] == MALE
        art, who = ("ο", "Ποιος") if male else ("η", "Ποια")
        occ_id, occ = next(iter(p["occ"].items()))
        when = f"τον {MONTHS[p['dod'].month - 1]} {p['dod'].year}"
        age = None
        if p["dob"]:
            age = p["dod"].year - p["dob"].year - ((p["dod"].month, p["dod"].day) < (p["dob"].month, p["dob"].day))
        exp = f"{'Ο' if male else 'Η'} {p['name']}" + (f" ({', '.join(p['c'][:2])})" if p["c"] else "") + \
              f" πέθανε στις {p['dod'].day} {MONTHS_GEN[p['dod'].month - 1]} {p['dod'].year}" + (f", σε ηλικία {age} ετών." if age else ".")
        # 1) Ποιος/ποια πέθανε;
        others = lookalikes(p, occ_id)
        if len(others) >= 3:
            wrong = rng.sample(others[:15], 3)
            q = f"{who} {occ} πέθανε {when}" + (f", σε ηλικία {age} ετών;" if age else ";")
            if norm(q) not in seen:
                lines.append([str(level(p, 2)), "r", q, p["name"], *wrong, exp]); seen.add(norm(q))
        # 2) Σε ποια ηλικία;
        if age and 20 <= age <= 105:
            opts = sorted({age + d for d in rng.sample([-11, -8, -6, -5, -4, 4, 5, 6, 8, 11], 6) if 15 < age + d < 110} - {age})
            if len(opts) >= 3:
                q = f"Σε ποια ηλικία πέθανε {art} {occ} {p['name']} {when};"
                if norm(q) not in seen:
                    lines.append([str(level(p, 8)), "r", q, str(age), *[str(x) for x in rng.sample(opts, 3)], exp]); seen.add(norm(q))
        # 3) Από ποια χώρα;
        if len(p["c"]) == 1 and p["c"][0] in COUNTRY_POOL:
            wrong = rng.sample([c for c in COUNTRY_POOL if c != p["c"][0]][:12], 3)
            q = f"Από ποια χώρα ήταν {art} {occ} {p['name']}, που πέθανε {when};"
            if norm(q) not in seen:
                lines.append([str(level(p, 6)), "r", q, p["c"][0], *wrong, exp]); seen.add(norm(q))
        time.sleep(1)
    good = [l for l in lines if len({norm(a) for a in l[3:7]}) == 4 and all(l[3:7]) and not any("|" in x for x in l)]
    if not good:
        print("Δεν βρέθηκαν νέες ερωτήσεις από το Wikidata.")
        return
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(f"# Αυτόματη ενημέρωση {TODAY.isoformat()} από το Wikidata (πρόσφατοι θάνατοι γνωστών προσώπων)\n")
        fh.write("\n".join("|".join(l) for l in good) + "\n")
    print(f"Προστέθηκαν {len(good)} ερωτήσεις στο {os.path.basename(OUT)}")
    for l in good:
        print("  ", " | ".join(l[:4]))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # δεν σπάμε ποτέ το site
        print("Σφάλμα ενημέρωσης Wikidata:", e)
        sys.exit(0)
