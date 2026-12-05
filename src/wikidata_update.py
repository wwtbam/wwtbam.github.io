#!/usr/bin/env python3
# Daily question update from Wikidata (no API keys needed).
# Looks up well-known people who died in the last DAYS days and writes
# questions to src/wd_<date>.txt. Wrong answers are people with the same
# occupation, gender and roughly the same age.

import datetime, glob, json, os, random, re, sys, time, unicodedata
import urllib.parse, urllib.request

SRC = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.date.today()
OUT = os.path.join(SRC, f"wd_{TODAY}.txt")
DAYS = 10
UA = "wwtbam-updater/1.0 (https://wwtbam.github.io)"

MALE, FEMALE = "Q6581097", "Q6581072"
MONTHS = "Ιανουάριο Φεβρουάριο Μάρτιο Απρίλιο Μάιο Ιούνιο Ιούλιο Αύγουστο Σεπτέμβριο Οκτώβριο Νοέμβριο Δεκέμβριο".split()
MONTHS_GEN = "Ιανουαρίου Φεβρουαρίου Μαρτίου Απριλίου Μαΐου Ιουνίου Ιουλίου Αυγούστου Σεπτεμβρίου Οκτωβρίου Νοεμβρίου Δεκεμβρίου".split()
COUNTRIES = ["Ηνωμένες Πολιτείες της Αμερικής", "Ηνωμένο Βασίλειο", "Γαλλία", "Γερμανία", "Ιταλία",
             "Ισπανία", "Ελλάδα", "Κύπρος", "Καναδάς", "Αυστραλία", "Ρωσία", "Βραζιλία", "Αργεντινή",
             "Ιαπωνία", "Ινδία", "Μεξικό", "Σουηδία", "Ολλανδία", "Τουρκία", "Πολωνία"]
# occupations people actually know someone by (checked in this order)
PREFERRED = ["ηθοποιός", "τραγουδιστής", "τραγουδίστρια", "μουσικός", "συνθέτης", "σκηνοθέτης",
             "ποδοσφαιριστής", "καλαθοσφαιριστής", "αθλητής", "πολιτικός", "συγγραφέας", "ποιητής",
             "επιχειρηματίας", "επενδυτής", "δημοσιογράφος", "παρουσιαστής", "επιστήμονας", "ζωγράφος"]

rng = random.Random(TODAY.toordinal())


def norm(t):
    t = t.lower().replace("−", " minus ").replace("-", " minus ")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return re.sub(r"\W+", " ", t).strip()


def is_greek(s):
    return bool(re.search(r"[Ͱ-Ͽ]", s or ""))


def sparql(query):
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": query, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)["results"]["bindings"]
        except Exception as e:
            print("sparql:", e)
            time.sleep(10 * (attempt + 1))
    return []


def val(row, key):
    return row.get(key, {}).get("value", "")


def qid(uri):
    return uri.rsplit("/", 1)[-1]


def to_date(s):
    try:
        return datetime.date.fromisoformat(s[:10])
    except ValueError:
        return None


def load_existing():
    questions, recent = set(), []
    for path in glob.glob(os.path.join(SRC, "*.txt")):
        for line in open(path, encoding="utf-8"):
            f = [x.strip() for x in line.split("|")]
            if len(f) == 8:
                questions.add(norm(f[2]))
                if f[1] == "r":
                    recent.append(norm(" ".join(f[2:])))
    return questions, " ".join(recent)


DEATHS = """
SELECT ?p ?pLabel ?dod ?dob ?sl ?g ?occ ?occLabel ?occF ?cLabel WHERE {
  { SELECT ?p ?dod ?sl WHERE {
      ?p wdt:P570 ?dod . FILTER(?dod >= "%(start)sT00:00:00Z"^^xsd:dateTime && ?dod <= NOW())
      ?p wikibase:sitelinks ?sl . FILTER(?sl >= %(minsl)d)
      %(extra)s
      ?p wdt:P31 wd:Q5 .
  } ORDER BY DESC(?sl) LIMIT 60 }
  ?p rdfs:label ?pLabel . FILTER(lang(?pLabel) = "el")
  OPTIONAL { ?p wdt:P569 ?dob }
  OPTIONAL { ?p wdt:P21 ?g }
  OPTIONAL { ?p wdt:P106 ?occ . ?occ rdfs:label ?occLabel . FILTER(lang(?occLabel) = "el")
             OPTIONAL { ?occ wdt:P2521 ?occF . FILTER(lang(?occF) = "el") } }
  OPTIONAL { ?p wdt:P27 ?c . ?c rdfs:label ?cLabel . FILTER(lang(?cLabel) = "el") }
}"""

SIMILAR = """
SELECT ?x ?xLabel WHERE {
  ?x wdt:P106 wd:%(occ)s ; wdt:P21 wd:%(g)s ; wikibase:sitelinks ?sl . FILTER(?sl >= 15)
  ?x wdt:P569 ?b . FILTER(YEAR(?b) >= %(y0)d && YEAR(?b) <= %(y1)d)
  ?x rdfs:label ?xLabel . FILTER(lang(?xLabel) = "el")
} ORDER BY DESC(?sl) LIMIT 60"""


def recent_deaths():
    start = TODAY - datetime.timedelta(days=DAYS)
    people = {}
    # everyone famous enough, plus Greeks and Cypriots with a lower bar
    for extra, minsl in (("", 30), ("?p wdt:P27 wd:Q41 .", 4), ("?p wdt:P27 wd:Q229 .", 4)):
        for r in sparql(DEATHS % {"start": start, "minsl": minsl, "extra": extra}):
            p = people.setdefault(qid(val(r, "p")), {
                "name": val(r, "pLabel"), "dod": to_date(val(r, "dod")), "dob": to_date(val(r, "dob")),
                "sl": int(val(r, "sl") or 0), "g": qid(val(r, "g")), "occ": {}, "countries": []})
            if val(r, "occLabel"):
                female = p["g"] == FEMALE and val(r, "occF")
                p["occ"].setdefault(qid(val(r, "occ")), val(r, "occF") if female else val(r, "occLabel"))
            c = val(r, "cLabel")
            if c and c not in p["countries"]:
                p["countries"].append(c)
    found = [p for p in people.values()
             if p["dod"] and is_greek(p["name"]) and p["g"] in (MALE, FEMALE) and p["occ"]]
    return sorted(found, key=lambda p: -p["sl"])


def main_occupation(p):
    for word in PREFERRED:
        for occ_id, label in p["occ"].items():
            if label == word:
                return occ_id, label
    return next(iter(p["occ"].items()))


def similar_people(p, occ_id):
    year = p["dob"].year if p["dob"] else p["dod"].year - 75
    rows = sparql(SIMILAR % {"occ": occ_id, "g": p["g"], "y0": year - 15, "y1": year + 15})
    names = []
    for r in rows:
        n = val(r, "xLabel")
        if is_greek(n) and norm(n) != norm(p["name"]) and n not in names:
            names.append(n)
    return names


def level(p, base):
    # more Wikipedia editions = more famous = easier
    sl = p["sl"]
    bump = 0 if sl >= 120 else 2 if sl >= 70 else 4 if sl >= 40 else 6
    return min(15, base + bump)


def questions_for(p, seen):
    male = p["g"] == MALE
    article, who = ("ο", "Ποιος") if male else ("η", "Ποια")
    occ_id, occ = main_occupation(p)
    when = f"τον {MONTHS[p['dod'].month - 1]} {p['dod'].year}"
    age = None
    if p["dob"]:
        age = p["dod"].year - p["dob"].year - ((p["dod"].month, p["dod"].day) < (p["dob"].month, p["dob"].day))
    note = f"{article.capitalize()} {p['name']}"
    if p["countries"]:
        note += f" ({', '.join(p['countries'][:2])})"
    note += f" πέθανε στις {p['dod'].day} {MONTHS_GEN[p['dod'].month - 1]} {p['dod'].year}"
    note += f", σε ηλικία {age} ετών." if age else "."

    out = []
    others = similar_people(p, occ_id)
    if len(others) >= 3:
        q = f"{who} {occ} πέθανε {when}" + (f", σε ηλικία {age} ετών;" if age else ";")
        out.append((level(p, 2), q, p["name"], rng.sample(others[:15], 3)))
    if age and 20 <= age <= 105:
        near = [age + d for d in (-11, -8, -6, -5, -4, 4, 5, 6, 8, 11) if 15 < age + d < 110]
        q = f"Σε ποια ηλικία πέθανε {article} {occ} {p['name']} {when};"
        out.append((level(p, 8), q, str(age), [str(x) for x in rng.sample(near, 3)]))
    if len(p["countries"]) == 1 and p["countries"][0] in COUNTRIES:
        c = p["countries"][0]
        q = f"Από ποια χώρα ήταν {article} {occ} {p['name']}, που πέθανε {when};"
        out.append((level(p, 6), q, c, rng.sample([x for x in COUNTRIES if x != c], 3)))

    lines = []
    for lvl, q, right, wrong in out:
        answers = [right] + wrong
        if norm(q) in seen or len({norm(a) for a in answers}) < 4 or any("|" in x for x in answers + [q, note]):
            continue
        seen.add(norm(q))
        lines.append("|".join([str(lvl), "r", q, *answers, note]))
    return lines


def main():
    if os.path.exists(OUT):
        print("already updated today")
        return
    seen, covered = load_existing()
    people = recent_deaths()
    print(len(people), "recent deaths found")
    lines = []
    for p in people[:12]:
        if norm(p["name"]) in covered:
            continue
        lines += questions_for(p, seen)
        time.sleep(1)
    if not lines:
        print("nothing new")
        return
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(f"# wikidata {TODAY}\n" + "\n".join(lines) + "\n")
    print(len(lines), "questions ->", os.path.basename(OUT))
    for line in lines:
        print("  ", line)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # a failed update should never block the rest of the workflow
        print("update failed:", e)
        sys.exit(0)
