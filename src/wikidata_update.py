#!/usr/bin/env python3
# Daily question update from Wikidata (no API keys needed).
# Writes questions about the last few weeks to src/wd_<date>.txt:
#   deaths      who died, at what age, from which country
#   politics    who took over a post (Greece and the big ones abroad)
#   sports      match results (national teams, finals) and other winners
#   elections   who won
#   awards      who received a well-known award
# Wrong answers always come from the same kind of thing (same occupation,
# earlier holders of the post, other candidates, earlier winners).
#
# Queries go to QLever (fast, public, same Wikidata data) and fall back to
# the official Wikidata query service, which is often too slow at peak times.

import datetime, glob, json, os, random, re, sys, time, unicodedata
import urllib.parse, urllib.request

SRC = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.date.today()
OUT = os.path.join(SRC, f"wd_{TODAY}.txt")
DAYS = 10          # deaths
WINDOW = 21        # everything else
MAX_PER_KIND = 8
UA = "wwtbam-updater/1.0 (https://wwtbam.github.io)"
ENDPOINTS = ["https://qlever.cs.uni-freiburg.de/api/wikidata", "https://query.wikidata.org/sparql"]
DEADLINE = time.time() + 12 * 60    # stay well inside the workflow's time limit

MALE, FEMALE = "Q6581097", "Q6581072"
MONTHS = "Ιανουάριο Φεβρουάριο Μάρτιο Απρίλιο Μάιο Ιούνιο Ιούλιο Αύγουστο Σεπτέμβριο Οκτώβριο Νοέμβριο Δεκέμβριο".split()
MONTHS_GEN = "Ιανουαρίου Φεβρουαρίου Μαρτίου Απριλίου Μαΐου Ιουνίου Ιουλίου Αυγούστου Σεπτεμβρίου Οκτωβρίου Νοεμβρίου Δεκεμβρίου".split()
COUNTRIES = ["Ηνωμένες Πολιτείες της Αμερικής", "Ηνωμένο Βασίλειο", "Γαλλία", "Γερμανία", "Ιταλία",
             "Ισπανία", "Ελλάδα", "Κύπρος", "Καναδάς", "Αυστραλία", "Ρωσία", "Βραζιλία", "Αργεντινή",
             "Ιαπωνία", "Ινδία", "Μεξικό", "Σουηδία", "Ολλανδία", "Τουρκία", "Πολωνία"]
# occupations people actually know someone by (checked in this order)
# The Greek description ("Αμερικανός σκιτσογράφος κόμικς") says what someone is
# known for, so a word from it wins; Wikidata's occupation list alone lists
# "actor" for anyone with a cameo, so that one comes last.
PREFERRED = ["τραγουδιστής", "τραγουδίστρια", "συνθέτης", "μουσικός", "σκηνοθέτης",
             "ποδοσφαιριστής", "καλαθοσφαιριστής", "αθλητής", "αθλήτρια", "πολιτικός", "συγγραφέας", "ποιητής",
             "επενδυτής", "επιχειρηματίας", "δημοσιογράφος", "παρουσιαστής", "επιστήμονας", "ζωγράφος",
             "σκιτσογράφος", "ηθοποιός"]

PREFIXES = """PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX p: <http://www.wikidata.org/prop/>
PREFIX ps: <http://www.wikidata.org/prop/statement/>
PREFIX pq: <http://www.wikidata.org/prop/qualifier/>
PREFIX wikibase: <http://wikiba.se/ontology#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX schema: <http://schema.org/>
"""

rng = random.Random(TODAY.toordinal())


def norm(t):
    t = t.lower().replace("−", " minus ").replace("-", " minus ")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return re.sub(r"\W+", " ", t).strip()


def is_greek(s):
    return bool(re.search(r"[Ͱ-Ͽ]", s or ""))


def sparql(query):
    if time.time() > DEADLINE:
        print("  out of time, skipping query")
        return []
    for ep in ENDPOINTS:
        url = ep + "?" + urllib.parse.urlencode({"query": PREFIXES + query})
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
        try:
            t = time.time()
            with urllib.request.urlopen(req, timeout=60) as r:
                rows = json.load(r)["results"]["bindings"]
            print(f"  {ep.split('/')[2]} {time.time() - t:.1f}s, {len(rows)} rows")
            return rows
        except Exception as e:
            print(f"  {ep.split('/')[2]} failed: {e}")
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


def since(days):
    return f'"{TODAY - datetime.timedelta(days=days)}T00:00:00Z"^^xsd:dateTime'


UNTIL = f'"{TODAY}T23:59:59Z"^^xsd:dateTime'


def label(var, out, langs=("el", "en")):
    # Greek label if there is one, else English
    parts = [f'OPTIONAL {{ {var} rdfs:label {out}_{l} . FILTER(lang({out}_{l}) = "{l}") }}' for l in langs]
    return "\n  ".join(parts) + f'\n  BIND(COALESCE({", ".join(out + "_" + l for l in langs)}) AS {out})'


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


def when_text(d):
    return f"τον {MONTHS[d.month - 1]} {d.year}"


def day_text(d):
    return f"{d.day} {MONTHS_GEN[d.month - 1]} {d.year}"


def make_line(lvl, q, right, wrong, note, seen):
    answers = [right] + list(wrong)
    if any(re.search(r"[A-Za-z]", a) for a in answers):
        return None
    if norm(q) in seen or len({norm(a) for a in answers}) < 4 or any("|" in x for x in answers + [q, note]):
        return None
    seen.add(norm(q))
    return "|".join([str(min(15, max(1, lvl))), "r", q, *answers, note])


def usable(name):
    return bool(name) and not re.match(r"^Q\d+$", name) and len(name) < 80


def clean(name):
    # "Παναθηναϊκός (καλαθοσφαίριση ανδρών)" -> "Παναθηναϊκός"; "Λίβερπουλ Φ.Κ." -> "Λίβερπουλ"
    name = re.sub(r"\s*\([^)]*\)", "", name)
    return re.sub(r"\s+(Φ\.?Κ\.?|F\.?C\.?|Α\.?Ε\.?)$", "", name).strip()


def who_word(g):
    return {MALE: "Ποιος", FEMALE: "Ποια"}.get(g)


def pick_wrong(pool, right, n=3):
    # same kind of name as the right answer: all Greek or all Latin script
    pool = [x for x in dict.fromkeys(pool)
            if usable(x) and norm(x) != norm(right) and is_greek(x) == is_greek(right)]
    return rng.sample(pool[:20], n) if len(pool) >= n else None


# ---------------------------------------------------------------- deaths

DEATHS = """
SELECT ?p ?pLabel ?desc ?dod ?dob ?sl ?g ?occ ?occLabel ?occF ?cLabel WHERE {
  { SELECT ?p ?dod ?sl WHERE {
      ?p wdt:P570 ?dod . FILTER(?dod >= %(start)s && ?dod <= %(until)s)
      ?p wikibase:sitelinks ?sl . FILTER(?sl >= %(minsl)d)
      %(extra)s
      ?p wdt:P31 wd:Q5 .
  } ORDER BY DESC(?sl) LIMIT 60 }
  ?p rdfs:label ?pLabel . FILTER(lang(?pLabel) = "el")
  OPTIONAL { ?p schema:description ?desc . FILTER(lang(?desc) = "el") }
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
  FILTER NOT EXISTS { ?x wdt:P570 ?dead }       # "who died?" - the others must be alive
  ?x rdfs:label ?xLabel . FILTER(lang(?xLabel) = "el")
} ORDER BY DESC(?sl) LIMIT 60"""


def recent_deaths():
    people = {}
    # everyone famous enough, plus Greeks and Cypriots with a lower bar
    for extra, minsl in (("", 30), ("?p wdt:P27 wd:Q41 .", 4), ("?p wdt:P27 wd:Q229 .", 4)):
        for r in sparql(DEATHS % {"start": since(DAYS), "until": UNTIL, "minsl": minsl, "extra": extra}):
            p = people.setdefault(qid(val(r, "p")), {
                "name": val(r, "pLabel"), "desc": val(r, "desc"), "dod": to_date(val(r, "dod")), "dob": to_date(val(r, "dob")),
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
        if re.search(r"\b" + word + r"\b", p.get("desc", "")):
            for occ_id, lab in p["occ"].items():
                if lab == word:
                    return occ_id, lab
    for word in PREFERRED:
        for occ_id, lab in p["occ"].items():
            if lab == word:
                return occ_id, lab
    return next(iter(p["occ"].items()))


def similar_people(p, occ_id):
    year = p["dob"].year if p["dob"] else p["dod"].year - 75
    rows = sparql(SIMILAR % {"occ": occ_id, "g": p["g"], "y0": year - 15, "y1": year + 15})
    return [val(r, "xLabel") for r in rows if is_greek(val(r, "xLabel"))]


def level(sl, base):
    # more Wikipedia editions = more famous = easier
    return base + (0 if sl >= 120 else 2 if sl >= 70 else 4 if sl >= 40 else 6)


def death_questions(p, seen):
    male = p["g"] == MALE
    article, who = ("ο", "Ποιος") if male else ("η", "Ποια")
    occ_id, occ = main_occupation(p)
    when = when_text(p["dod"])
    age = None
    if p["dob"]:
        age = p["dod"].year - p["dob"].year - ((p["dod"].month, p["dod"].day) < (p["dob"].month, p["dob"].day))
    note = f"{article.capitalize()} {p['name']}"
    if p["countries"]:
        note += f" ({', '.join(p['countries'][:2])})"
    note += f" πέθανε στις {day_text(p['dod'])}" + (f", σε ηλικία {age} ετών." if age else ".")

    out = []
    wrong = pick_wrong(similar_people(p, occ_id), p["name"])
    if wrong:
        q = f"{who} {occ} πέθανε {when}" + (f", σε ηλικία {age} ετών;" if age else ";")
        out.append(make_line(level(p["sl"], 2), q, p["name"], wrong, note, seen))
    if age and 20 <= age <= 105:
        near = [age + d for d in (-11, -8, -6, -5, -4, 4, 5, 6, 8, 11) if 15 < age + d < 110]
        q = f"Σε ποια ηλικία πέθανε {article} {occ} {p['name']} {when};"
        out.append(make_line(level(p["sl"], 8), q, str(age), [str(x) for x in rng.sample(near, 3)], note, seen))
    if len(p["countries"]) == 1 and p["countries"][0] in COUNTRIES:
        c = p["countries"][0]
        q = f"Από ποια χώρα ήταν {article} {occ} {p['name']}, που πέθανε {when};"
        out.append(make_line(level(p["sl"], 6), q, c, rng.sample([x for x in COUNTRIES if x != c], 3), note, seen))
    return [l for l in out if l]


def deaths(seen, covered):
    people = recent_deaths()
    print(len(people), "recent deaths found")
    out = []
    for p in people[:12]:
        if norm(p["name"]) not in covered:
            out += death_questions(p, seen)
    return out[:MAX_PER_KIND + 4]


# ---------------------------------------------------------------- politics

POSTS = """
SELECT ?p ?pLabel ?g ?pos ?posLabel ?start ?psl WHERE {
  { SELECT ?p ?pos ?start ?psl WHERE {
      ?st pq:P580 ?start . FILTER(?start >= %(start)s && ?start <= %(until)s)
      ?st ps:P39 ?pos .
      ?p p:P39 ?st .
      ?pos %(scope)s .
      ?pos wikibase:sitelinks ?psl . FILTER(?psl >= %(minsl)d)
  } LIMIT 80 }
  ?p rdfs:label ?pLabel . FILTER(lang(?pLabel) = "el")
  OPTIONAL { ?p wdt:P21 ?g }
  ?pos rdfs:label ?posLabel . FILTER(lang(?posLabel) = "el")
}"""

HOLDERS = """
SELECT DISTINCT ?xLabel ?sl WHERE {
  ?x p:P39/ps:P39 wd:%(pos)s ; wikibase:sitelinks ?sl .
  ?x rdfs:label ?xLabel . FILTER(lang(?xLabel) = "el")
} ORDER BY DESC(?sl) LIMIT 40"""


def politics(seen, covered):
    rows = []
    for scope, minsl in (("wdt:P1001 wd:Q41", 1),          # any Greek post
                         ("wdt:P279 wd:Q2285706", 25),     # heads of government
                         ("wdt:P279 wd:Q48352", 25)):      # heads of state
        rows += sparql(POSTS % {"scope": scope, "minsl": minsl, "start": since(WINDOW), "until": UNTIL})
    out, done = [], set()
    for r in sorted(rows, key=lambda r: -int(val(r, "psl") or 0)):
        who, post, d = val(r, "pLabel"), val(r, "posLabel"), to_date(val(r, "start"))
        ww = who_word(qid(val(r, "g")))
        if not d or not ww or post in done or norm(who) in covered:
            continue
        done.add(post)
        wrong = pick_wrong([val(x, "xLabel") for x in sparql(HOLDERS % {"pos": qid(val(r, "pos"))})], who)
        if not wrong:
            continue
        lvl = 4 if int(val(r, "psl") or 0) >= 60 else 7
        l = make_line(lvl, f"{ww} ανέλαβε {when_text(d)} τη θέση: {post};", who, wrong,
                      f"{who}: {post} από {day_text(d)}.", seen)
        if l:
            out.append(l)
        if len(out) >= MAX_PER_KIND:
            break
    return out


# ---------------------------------------------------------------- sports, elections

EVENTS = """
SELECT ?e ?eLabel ?w ?wLabel ?wt ?date ?sl ?series ?cls ?clsLabel ?sport WHERE {
  { SELECT ?e ?w ?date ?sl WHERE {
      ?e wdt:P585 ?date . FILTER(?date >= %(start)s && ?date <= %(until)s)
      ?e wdt:%(prop)s ?w ; wikibase:sitelinks ?sl . FILTER(?sl >= %(minsl)d)
  } ORDER BY DESC(?sl) LIMIT 80 }
  OPTIONAL { ?w wdt:P31 ?wt }
  OPTIONAL { ?e wdt:P179 ?series }
  OPTIONAL { ?e wdt:P641 ?sport }
  OPTIONAL { ?e wdt:P31 ?cls . ?cls rdfs:label ?clsLabel . FILTER(lang(?clsLabel) = "en") }
  %(elabel)s
  %(wlabel)s
}"""

TEAMS = """
SELECT ?t ?tLabel ?tsl ?home WHERE {
  wd:%(id)s wdt:P1923 ?t .
  ?t rdfs:label ?tLabel . FILTER(lang(?tLabel) = "el")
  ?t wikibase:sitelinks ?tsl .
  BIND(EXISTS { ?t wdt:P17 ?c . FILTER(?c = wd:Q41 || ?c = wd:Q229) } AS ?home)
}"""

SAME_KIND = """
SELECT DISTINCT ?wLabel ?sl WHERE {
  ?o wdt:%(link)s wd:%(id)s ; wdt:%(prop)s ?w .
  ?w wdt:P31 wd:%(wt)s ; wikibase:sitelinks ?sl .
  %(wlabel)s
} ORDER BY DESC(?sl) LIMIT 40"""

CANDIDATES = """
SELECT DISTINCT ?cLabel WHERE {
  wd:%(id)s wdt:P726 ?c .
  %(clabel)s
} LIMIT 20"""


def events(seen, covered):
    rows = []
    for prop in ("P1346", "P991"):      # winner, successful candidate
        rows += sparql(EVENTS % {"start": since(WINDOW), "until": UNTIL, "prop": prop, "minsl": 1,
                                 "elabel": label("?e", "?eLabel"), "wlabel": label("?w", "?wLabel")})
    by_event = {}
    for r in rows:
        e = by_event.setdefault(qid(val(r, "e")), {"r": r, "winners": set(), "series": set(), "cls": set(),
                                                    "wt": set(), "election": False, "teams": [], "sport": set()})
        if val(r, "sport"):
            e["sport"].add(qid(val(r, "sport")))
        e["winners"].add(val(r, "wLabel"))
        if val(r, "wt"):
            e["wt"].add(qid(val(r, "wt")))
        if val(r, "series"):
            e["series"].add(qid(val(r, "series")))
        if val(r, "cls"):
            e["cls"].add(qid(val(r, "cls")))
        if "election" in val(r, "clsLabel").lower():
            e["election"] = True
    # keep events with one winner, look up the two sides of matches, Greek ones first
    cands = []
    for eid, e in by_event.items():
        if len(e["winners"]) != 1 or not e["wt"]:
            continue
        greek = "Ελλάδ" in val(e["r"], "eLabel")
        if not e["election"]:
            rows = sparql(TEAMS % {"id": eid})
            e["teams"] = [val(x, "tLabel") for x in rows]
            if any("καλαθοσφαίρ" in t for t in e["teams"]):
                e["sport"].add("Q5372")
            if any("πετοσφαίρ" in t for t in e["teams"]):
                e["sport"].add("Q1734")
            greek = greek or any(val(x, "home") == "true" for x in rows) or "Ελλάδα" in e["teams"] or "Κύπρος" in e["teams"]
            # matches only if Greek/Cypriot, or both sides are big names (national teams, top clubs)
            if len(rows) == 2 and not greek and min(int(val(x, "tsl") or 0) for x in rows) < 40:
                continue
        cands.append((not greek, -int(val(e["r"], "sl") or 0), eid, e))
    out = []
    for _, _, eid, e in sorted(cands, key=lambda c: c[:2]):
        r = e["r"]
        win, d, sl = val(r, "wLabel"), to_date(val(r, "date")), int(val(r, "sl") or 0)
        wt = sorted(e["wt"])[0]
        if not d or not usable(win) or norm(win) in covered:
            continue
        teams = e["teams"]
        if len(teams) == 2 and win in teams:
            # a match. Wikidata doesn't say who was at home, so no "A – B" order;
            # a draw is an answer only in football
            other = clean(teams[1 - teams.index(win)])
            football = not e["sport"] or "Q2736" in e["sport"]
            game = {"Q5372": "μπάσκετ", "Q1734": "βόλεϊ", "Q8418": "χάντμπολ", "Q7707": "πόλο"}.get(next(iter(e["sport"]), ""), "")
            pool = []
            for c in list(e["cls"])[:1]:
                pool = [val(x, "wLabel") for x in sparql(SAME_KIND % {"link": "P31", "id": c, "prop": "P1346", "wt": wt,
                                                                       "wlabel": label("?w", "?wLabel", ("el",))})]
            extra = [clean(x) for x in pick_wrong([x for x in pool if clean(x) != other], win, 2) or []]
            if len(extra) < (1 if football else 2):
                continue
            a, b = sorted([clean(win), other])
            win = clean(win)
            q = f"{a} και {b} αγωνίστηκαν στις {day_text(d)}{f' ({game})' if game else ''}. Ποιος νίκησε;"
            l = make_line(6 if "Ελλάδα" in teams else 8, q, win,
                          [other, "Ισοπαλία", extra[0]] if football else [other] + extra[:2],
                          f"Νικητής: {win} ({a} και {b}, {day_text(d)}).", seen)
        else:
            ev = val(r, "eLabel")
            if not usable(ev) or not is_greek(ev):      # skip events with no Greek name
                continue
            pool = []
            if e["election"]:
                pool = [val(x, "cLabel") for x in sparql(CANDIDATES % {"id": eid, "clabel": label("?c", "?cLabel")})]
            for link, ids in (("P179", e["series"]), ("P31", e["cls"])):
                if len(pool) < 4:
                    for i in list(ids)[:1]:
                        pool += [val(x, "wLabel") for x in sparql(SAME_KIND % {"link": link, "id": i, "prop": "P1346", "wt": wt,
                                                                                "wlabel": label("?w", "?wLabel")})]
            wrong = pick_wrong(pool, win)
            if not wrong:
                continue
            lvl = (3 if sl >= 40 else 6 if sl >= 15 else 9) + (0 if e["election"] else 1)
            q = (f"Ποιος ήταν ο νικητής στις εκλογές «{ev}» {when_text(d)};" if e["election"]
                 else f"«{ev}» ({MONTHS[d.month - 1]} {d.year}): ποιος ήταν ο νικητής;")
            l = make_line(lvl, q, win, wrong, f"Νικητής: {win} ({day_text(d)}).", seen)
        if l:
            out.append(l)
        if len(out) >= MAX_PER_KIND:
            break
    return out


# ---------------------------------------------------------------- awards

AWARDS = """
SELECT ?p ?pLabel ?g ?a ?aLabel ?date ?asl WHERE {
  { SELECT ?p ?a ?date ?asl WHERE {
      ?st pq:P585 ?date . FILTER(?date >= %(start)s && ?date <= %(until)s)
      ?st ps:P166 ?a .
      ?p p:P166 ?st ; wdt:P31 wd:Q5 ; wikibase:sitelinks ?psl . FILTER(?psl >= 20)
      ?a wikibase:sitelinks ?asl . FILTER(?asl >= 25)
  } ORDER BY DESC(?asl) LIMIT 60 }
  ?a rdfs:label ?aLabel . FILTER(lang(?aLabel) = "el")
  OPTIONAL { ?p wdt:P21 ?g }
  %(plabel)s
}"""

OTHER_WINNERS = """
SELECT DISTINCT ?xLabel ?sl WHERE {
  ?x wdt:P166 wd:%(a)s ; wdt:P31 wd:Q5 ; wikibase:sitelinks ?sl .
  %(xlabel)s
} ORDER BY DESC(?sl) LIMIT 40"""


OBSCURE = re.compile(r"πολίτης|Τάγμα|τάγμα|Παράσημ|παράσημ|Μετάλλι|μετάλλι|Σταυρ|Αστέρ|Τιμής|Ήρωας|Ομοσπονδ|Δημοκρατίας|Βασιλ")


def awards(seen, covered):
    # awards are often entered late, so look further back
    rows = sparql(AWARDS % {"start": since(WINDOW + 30), "until": UNTIL, "plabel": label("?p", "?pLabel")})
    out, done = [], set()
    for r in rows:
        who, aw, d = val(r, "pLabel"), val(r, "aLabel"), to_date(val(r, "date"))
        ww = who_word(qid(val(r, "g")))
        # state orders and medals (Τάγμα της Φιλίας κ.λπ.) mean little to a Greek viewer
        if not d or not ww or aw in done or not usable(who) or norm(who) in covered or OBSCURE.search(aw):
            continue
        done.add(aw)
        others = sparql(OTHER_WINNERS % {"a": qid(val(r, "a")), "xlabel": label("?x", "?xLabel")})
        wrong = pick_wrong([val(x, "xLabel") for x in others], who)
        if not wrong:
            continue
        lvl = 5 if int(val(r, "asl") or 0) >= 60 else 9
        l = make_line(lvl, f"{ww} τιμήθηκε το {d.year} με τη διάκριση «{aw[0].upper() + aw[1:]}»;", who, wrong, f"{who}: {aw}, {d.year}.", seen)
        if l:
            out.append(l)
        if len(out) >= MAX_PER_KIND:
            break
    return out


# ----------------------------------------------------------------

def main():
    if os.path.exists(OUT):
        print("already updated today")
        return
    seen, covered = load_existing()
    lines = []
    for name, fn in (("deaths", deaths), ("politics", politics), ("sports/elections", events), ("awards", awards)):
        print("==", name)
        try:
            got = fn(seen, covered)
        except Exception as e:
            print(name, "failed:", e)
            got = []
        print(name + ":", len(got), "questions")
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
