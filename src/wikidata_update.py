#!/usr/bin/env python3
# Daily question update from Wikidata (no API keys needed).
# Writes questions about the last few weeks to src/wd_<date>.txt:
#   deaths      who died, at what age, from which country
#   politics    who took over a post (Greece and the big ones abroad)
#   elections   who won
#   sports      winners of finals, races, tournaments
#   awards      who received a well-known award
# Wrong answers always come from the same kind of thing (same occupation,
# earlier holders of the post, other candidates, earlier winners).

import datetime, glob, json, os, random, re, sys, time, unicodedata
import urllib.parse, urllib.request

SRC = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.date.today()
OUT = os.path.join(SRC, f"wd_{TODAY}.txt")
DAYS = 10          # deaths
WINDOW = 21        # everything else
MAX_PER_KIND = 8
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


DEADLINE = time.time() + 12 * 60    # stay well inside the workflow's time limit


def sparql(query):
    if time.time() > DEADLINE:
        print("  sparql: out of time, skipping")
        return []
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": query, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    for attempt in range(2):
        try:
            t = time.time()
            with urllib.request.urlopen(req, timeout=60) as r:
                rows = json.load(r)["results"]["bindings"]
            print(f"  sparql ok {time.time() - t:.1f}s, {len(rows)} rows")
            return rows
        except Exception as e:
            print("  sparql:", e)
            time.sleep(5)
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
      ?p wdt:P570 ?dod . hint:Prior hint:rangeSafe true .
      FILTER(?dod >= "%(start)sT00:00:00Z"^^xsd:dateTime && ?dod <= NOW())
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


def label_ok(s):
    # Greek, or a short Latin name (teams/events often have no Greek label)
    return bool(s) and not re.match(r"^Q\d+$", s) and len(s) < 90


def when_text(d):
    return f"τον {MONTHS[d.month - 1]} {d.year}"


def line(lvl, q, right, wrong, note, seen):
    answers = [right] + list(wrong)
    if norm(q) in seen or len({norm(a) for a in answers}) < 4 or any("|" in x for x in answers + [q, note]):
        return None
    seen.add(norm(q))
    return "|".join([str(min(15, max(1, lvl))), "r", q, *answers, note])


def pick_wrong(pool, right, n=3):
    pool = [x for x in dict.fromkeys(pool) if label_ok(x) and norm(x) != norm(right)]
    return rng.sample(pool[:20], n) if len(pool) >= n else None


POSTS = """
SELECT ?p ?pLabel ?pos ?posLabel ?start ?psl WHERE {
  { SELECT ?p ?pos ?start ?psl WHERE {
      ?st pq:P580 ?start . hint:Prior hint:rangeSafe true .
      FILTER(?start >= "%(start)sT00:00:00Z"^^xsd:dateTime && ?start <= NOW())
      ?st ps:P39 ?pos .
      ?p p:P39 ?st .
      ?pos %(scope)s .
      ?pos wikibase:sitelinks ?psl . FILTER(?psl >= %(minsl)d)
  } LIMIT 80 }
  ?p rdfs:label ?pLabel . FILTER(lang(?pLabel) = "el")
  ?pos rdfs:label ?posLabel . FILTER(lang(?posLabel) = "el")
}"""

EARLIER_HOLDERS = """
SELECT DISTINCT ?xLabel WHERE {
  ?x p:P39/ps:P39 wd:%(pos)s ; wikibase:sitelinks ?sl .
  ?x rdfs:label ?xLabel . FILTER(lang(?xLabel) = "el")
} ORDER BY DESC(?sl) LIMIT 40"""


def politics(seen, covered):
    start = TODAY - datetime.timedelta(days=WINDOW)
    rows = sparql(POSTS % {"scope": "wdt:P1001 wd:Q41", "minsl": 1, "start": start}) + \
           sparql(POSTS % {"scope": "wdt:P279 wd:Q2285706", "minsl": 25, "start": start}) + \
           sparql(POSTS % {"scope": "wdt:P279 wd:Q48352", "minsl": 25, "start": start})
    out, done = [], set()
    for r in sorted(rows, key=lambda r: -int(val(r, "psl") or 0)):
        who, post, d = val(r, "pLabel"), val(r, "posLabel"), to_date(val(r, "start"))
        if not d or post in done or norm(who) in covered:
            continue
        done.add(post)
        wrong = pick_wrong([val(x, "xLabel") for x in sparql(EARLIER_HOLDERS % {"pos": qid(val(r, "pos"))})], who)
        if not wrong:
            continue
        lvl = 4 if int(val(r, "psl") or 0) >= 60 else 7
        l = line(lvl, f"Ποιος/ποια ανέλαβε {when_text(d)} τη θέση: {post};", who, wrong,
                 f"{who}: {post} από {d.day} {MONTHS_GEN[d.month - 1]} {d.year}.", seen)
        if l:
            out.append(l)
        if len(out) >= MAX_PER_KIND:
            break
    return out


EVENTS = """
SELECT ?e ?eLabel ?w ?wLabel ?date ?sl ?series ?cls ?kind WHERE {
  { SELECT ?e ?w ?date ?sl WHERE {
      ?e wdt:P585 ?date . hint:Prior hint:rangeSafe true .
      FILTER(?date >= "%(start)sT00:00:00Z"^^xsd:dateTime && ?date <= NOW())
      ?e wdt:%(prop)s ?w ; wikibase:sitelinks ?sl . FILTER(?sl >= %(minsl)d)
  } ORDER BY DESC(?sl) LIMIT 60 }
  OPTIONAL { ?e wdt:P179 ?series }
  OPTIONAL { ?e wdt:P31 ?cls }
  BIND(EXISTS { ?e wdt:P31/wdt:P279? wd:Q40231 } AS ?kind)
  SERVICE wikibase:label { bd:serviceParam wikibase:language "el,en". ?e rdfs:label ?eLabel . ?w rdfs:label ?wLabel . }
}"""

SAME_SERIES = """
SELECT DISTINCT ?wLabel WHERE {
  ?o wdt:%(link)s wd:%(id)s ; wdt:%(prop)s ?w .
  ?w wikibase:sitelinks ?sl .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "el,en". ?w rdfs:label ?wLabel . }
} ORDER BY DESC(?sl) LIMIT 40"""

CANDIDATES = """
SELECT DISTINCT ?cLabel WHERE {
  wd:%(id)s wdt:P726 ?c .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "el,en". ?c rdfs:label ?cLabel . }
} LIMIT 20"""


def events(seen, covered):
    # sports finals/races/tournaments and elections that have a winner on Wikidata
    start = TODAY - datetime.timedelta(days=WINDOW)
    rows = sparql(EVENTS % {"start": start, "prop": "P1346", "minsl": 3}) + \
           sparql(EVENTS % {"start": start, "prop": "P991", "minsl": 3})
    by_event = {}
    for r in rows:
        e = by_event.setdefault(val(r, "e"), {"r": r, "winners": set(), "series": set(), "cls": set()})
        e["winners"].add(val(r, "wLabel"))
        if val(r, "series"): e["series"].add(qid(val(r, "series")))
        if val(r, "cls"): e["cls"].add(qid(val(r, "cls")))
    out = []
    for uri, e in sorted(by_event.items(), key=lambda kv: -int(val(kv[1]["r"], "sl") or 0)):
        r = e["r"]
        if len(e["winners"]) != 1:
            continue
        win, ev, d = val(r, "wLabel"), val(r, "eLabel"), to_date(val(r, "date"))
        if not d or not label_ok(win) or not label_ok(ev) or norm(win) in covered:
            continue
        election = val(r, "kind") == "true"
        pool = []
        if election:
            pool = [val(x, "cLabel") for x in sparql(CANDIDATES % {"id": qid(uri)})]
        for sid in list(e["series"])[:1]:
            pool += [val(x, "wLabel") for x in sparql(SAME_SERIES % {"link": "P179", "id": sid, "prop": "P1346"})]
        if len(pool) < 4:
            for cid in list(e["cls"])[:1]:
                pool += [val(x, "wLabel") for x in sparql(SAME_SERIES % {"link": "P31", "id": cid, "prop": "P1346"})]
        wrong = pick_wrong(pool, win)
        if not wrong:
            continue
        sl = int(val(r, "sl") or 0)
        lvl = (3 if sl >= 40 else 6 if sl >= 15 else 9) + (0 if election else 1)
        q = (f"Ποιος/ποια κέρδισε τις εκλογές «{ev}» {when_text(d)};" if election
             else f"«{ev}» ({MONTHS[d.month - 1]} {d.year}): ποιος ήταν ο νικητής;")
        l = line(lvl, q, win, wrong, f"Νικητής: {win} ({d.day} {MONTHS_GEN[d.month - 1]} {d.year}).", seen)
        if l:
            out.append(l)
        if len(out) >= MAX_PER_KIND:
            break
        time.sleep(1)
    return out


AWARDS = """
SELECT ?p ?pLabel ?a ?aLabel ?date ?asl WHERE {
  { SELECT ?p ?a ?date ?asl WHERE {
      ?st pq:P585 ?date . hint:Prior hint:rangeSafe true .
      FILTER(?date >= "%(start)sT00:00:00Z"^^xsd:dateTime && ?date <= NOW())
      ?st ps:P166 ?a .
      ?p p:P166 ?st .
      ?a wikibase:sitelinks ?asl . FILTER(?asl >= 15)
  } ORDER BY DESC(?asl) LIMIT 60 }
  ?a rdfs:label ?aLabel . FILTER(lang(?aLabel) = "el")
  SERVICE wikibase:label { bd:serviceParam wikibase:language "el,en". ?p rdfs:label ?pLabel . }
}"""

OTHER_WINNERS = """
SELECT DISTINCT ?xLabel WHERE {
  ?x wdt:P166 wd:%(a)s ; wikibase:sitelinks ?sl .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "el,en". ?x rdfs:label ?xLabel . }
} ORDER BY DESC(?sl) LIMIT 40"""


def awards(seen, covered):
    start = TODAY - datetime.timedelta(days=WINDOW + 30)   # awards are often added late
    rows = sparql(AWARDS % {"start": start})
    out, done = [], set()
    for r in rows:
        who, aw, d = val(r, "pLabel"), val(r, "aLabel"), to_date(val(r, "date"))
        if not d or aw in done or not label_ok(who) or norm(who) in covered:
            continue
        done.add(aw)
        wrong = pick_wrong([val(x, "xLabel") for x in sparql(OTHER_WINNERS % {"a": qid(val(r, "a"))})], who)
        if not wrong:
            continue
        lvl = 5 if int(val(r, "asl") or 0) >= 60 else 9
        l = line(lvl, f"Ποιος/ποια τιμήθηκε με «{aw}» το {d.year};", who, wrong, f"{who}: {aw}, {d.year}.", seen)
        if l:
            out.append(l)
        if len(out) >= MAX_PER_KIND:
            break
        time.sleep(1)
    return out


def main():
    if os.path.exists(OUT):
        print("already updated today")
        return
    seen, covered = load_existing()
    lines = []

    people = recent_deaths()
    print(len(people), "recent deaths found")
    deaths = []
    for p in people[:12]:
        if norm(p["name"]) in covered:
            continue
        deaths += questions_for(p, seen)
        time.sleep(1)
    lines += deaths[:MAX_PER_KIND + 4]

    for name, fn in (("politics", politics), ("events", events), ("awards", awards)):
        try:
            got = fn(seen, covered)
        except Exception as e:
            print(name, "failed:", e)
            got = []
        print(name + ":", len(got))
        lines += got

    if not lines:
        print("nothing new")
        return
    if os.environ.get("DRY_RUN"):
        print("dry run, not writing")
    else:
        with open(OUT, "w", encoding="utf-8") as f:
            f.write(f"# wikidata {TODAY}\n" + "\n".join(lines) + "\n")
    print(len(lines), "questions ->", os.path.basename(OUT))
    for l in lines:
        print("  ", l)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # a failed update should never block the rest of the workflow
        print("update failed:", e)
        sys.exit(0)
