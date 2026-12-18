#!/usr/bin/env python3
"""Builds src/30_bank.txt from the fact tables in src/data/.

The tables hold facts only (one per line). This script turns them into
questions and picks the three wrong answers from the same table, so they
look like the right one: capitals with capitals of the same continent,
writers with writers of the same kind, years close to the right year, and
answers of about the same length. Run it, then build.py.

Data files:
  countries.txt  tier|country|of-the-country|capital|continent|currency
  elements.txt   tier|symbol|name|of-the-element|Z
  islands.txt    tier|island|group
  prefectures.txt tier|of-the-prefecture|capital
  works.txt      tier|kind|work|creator|m/f
  years.txt      kind|year|answer
  people.txt     tier|name|m/f|country|what they were
  pools.txt      @pool name: a; b; c   and   level|question|answer|@pool or w1;w2;w3|explanation
"""
import os, random, re, sys, unicodedata, zlib
from collections import defaultdict

SRC = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(SRC, "data")
OUT = os.path.join(SRC, "30_bank.txt")


def norm(t):
    t = t.lower().replace("−", " minus ").replace("-", " minus ")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return re.sub(r"\W+", " ", t).strip()


def stems(t):
    return {w[:5] for w in norm(t).split() if len(w) >= 5}


def rows(name, n):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        return []
    out = []
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        f = [x.strip() for x in line.split("|")]
        if len(f) != n:
            sys.exit(f"{name}:{i}: expected {n} fields, got {len(f)}")
        out.append(f)
    return out


def rng_for(q):
    return random.Random(zlib.crc32(q.encode()))


def pick(q, right, pool, k=3, prefer=None):
    """Three wrong answers from pool: never the right one, never a duplicate,
    preferably of similar length (so the right one doesn't stand out) and,
    when given, from the 'prefer' list first."""
    r = rng_for(q)
    seen = {norm(right)}
    cands = []
    latin = bool(re.search(r"[A-Za-z]", right))     # a lone Latin-script answer would stand out
    for p in (prefer or []) + list(pool):
        if bool(re.search(r"[A-Za-z]", p)) != latin:
            continue
        if norm(p) not in seen and p not in cands:
            cands.append(p)
    pref = [c for c in cands if prefer and c in prefer]
    rest = [c for c in cands if c not in pref]
    out = []
    for group in (pref, rest):
        group = group[:]
        r.shuffle(group)
        group.sort(key=lambda c: abs(len(c) - len(right)) + r.random() * 6)
        for c in group:
            if len(out) == k:
                break
            if norm(c) in seen:
                continue
            seen.add(norm(c))
            out.append(c)
    return out if len(out) == k else None


Q = []          # (level, cat, question, right, [wrong], explanation, topic)
TOPIC = None    # topic of the section being generated (see topics.py); None = by keywords


def add(lvl, q, right, wrong, expl="", cat="w", topic=None):
    if not wrong or len(wrong) != 3:
        return
    lvl = max(1, min(15, int(round(lvl))))
    Q.append((lvl, cat, q, right, wrong, expl, topic or TOPIC))


# ---------------------------------------------------------------- countries
TOPIC = 'Γεωγραφία'
C = rows("countries.txt", 6)
caps_by_cont, countries_by_cont = defaultdict(list), defaultdict(list)
for t, nom, gen, cap, cont, cur in C:
    caps_by_cont[cont].append(cap)
    countries_by_cont[cont].append(nom.split(" ", 1)[1])
currencies = sorted({c[5] for c in C if c[5] and c[5] != "-"})
for t, nom, gen, cap, cont, cur in C:
    t = int(t)
    name = nom.split(" ", 1)[1]
    if cap != "-" and not (stems(cap) & stems(name)):
        q = f"Ποια είναι η πρωτεύουσα {gen};"
        add([0, 2, 4, 7, 10, 13][t], q, cap, pick(q, cap, caps_by_cont[cont]), f"{cap}: η πρωτεύουσα {gen}.")
        q = f"Ποιας χώρας πρωτεύουσα είναι η πόλη {cap};"
        add([0, 3, 5, 8, 11, 14][t], q, name, pick(q, name, countries_by_cont[cont]), f"Η πρωτεύουσα {gen}.")
    if cur not in ("-", "ευρώ"):
        q = f"Ποιο είναι το εθνικό νόμισμα {gen};"
        add([0, 4, 6, 9, 12, 14][t], q, cur, pick(q, cur, currencies), f"Νόμισμα: {cur}.")

TRANS = {"Γεωργία", "Αρμενία", "Αζερμπαϊτζάν", "Καζακστάν", "Κύπρος", "Τουρκία", "Ρωσία", "Αίγυπτος"}  # two continents
for t, nom, gen, cap, cont, cur in C:
    if int(t) >= 2 and nom.split(" ", 1)[1] not in TRANS and not (stems(cont) & stems(nom)):
        q = f"Σε ποια ήπειρο βρίσκεται {nom};"
        add([0, 0, 2, 3, 5, 7][int(t)], q, cont, pick(q, cont, ["Ευρώπη", "Ασία", "Αφρική", "Αμερική", "Ωκεανία"]), f"{nom[0].upper() + nom[1:]}: {cont}.")

# ---------------------------------------------------------------- elements
TOPIC = 'Επιστήμη και φύση'
E = rows("elements.txt", 5)
names = [e[2] for e in E]
symbols = [e[1] for e in E]
for t, sym, name, gen, z in E:
    t = int(t)
    q = f"Ποιο χημικό στοιχείο έχει το σύμβολο {sym};"
    add([0, 3, 6, 9, 12, 14][t], q, name, pick(q, name, names), f"{sym}: {name}.")
    q = f"Ποιο είναι το χημικό σύμβολο {gen};"
    same = [s for s in symbols if s[0] == sym[0] and s != sym]
    add([0, 4, 7, 10, 12, 14][t], q, sym, pick(q, sym, symbols, prefer=same), f"{name}: {sym}.")
    if t <= 2 and int(z) <= 30:
        q = f"Ποιος είναι ο ατομικός αριθμός {gen};"
        zz = int(z)
        near = [str(x) for x in (zz - 2, zz - 1, zz + 1, zz + 2, zz + 4) if x > 0]
        add(9 + t, q, z, pick(q, z, near), f"Έχει {z} πρωτόνια.")
    if int(z) <= 30:
        q = f"Ποιο χημικό στοιχείο έχει ατομικό αριθμό {z};"
        nb = [e[2] for e in E if 0 < abs(int(e[4]) - int(z)) <= 4]
        add(12 + min(t, 3), q, name, pick(q, name, nb or names), f"{name}: {z} πρωτόνια.")

# ---------------------------------------------------------------- islands
TOPIC = 'Γεωγραφία'
I = rows("islands.txt", 3)
groups = sorted({g for _, _, g in I})
for t, isl, grp in I:
    q = f"Σε ποιο σύμπλεγμα νησιών ανήκει {isl};"
    add([0, 2, 4, 7, 10, 13][int(t)], q, grp, pick(q, grp, groups), f"{isl[0].upper()+isl[1:]}: {grp}.")

# ---------------------------------------------------------------- prefectures
TOPIC = 'Γεωγραφία'
P = rows("prefectures.txt", 3)
pcaps = [p[2] for p in P]
pnames = [p[1] for p in P]
for t, pgen, cap in P:
    t = int(t)
    q = f"Ποια πόλη είναι η πρωτεύουσα του νομού {pgen};"
    add([0, 3, 5, 8, 11, 13][t], q, cap, pick(q, cap, pcaps), f"{cap}, πρωτεύουσα του νομού {pgen}.")
    q = f"Η πόλη {cap} είναι πρωτεύουσα του νομού…"
    add([0, 4, 6, 9, 12, 14][t], q, pgen, pick(q, pgen, pnames), f"Νομός {pgen}.")

# ---------------------------------------------------------------- works
TOPIC = 'Γράμματα και τέχνες'
W = rows("works.txt", 5)
ASK = {
    "lit": "Ποιος έγραψε το «{w}»;",
    "gr": "Ποιος έγραψε το «{w}»;",
    "anc": "Ποιος έγραψε το «{w}»;",
    "art": "Ποιος δημιούργησε το έργο «{w}»;",
    "music": "Ποιος συνέθεσε το «{w}»;",
    "film": "Ποιος σκηνοθέτησε την ταινία «{w}»;",
    "song": "Ποιος καλλιτέχνης ή συγκρότημα έκανε γνωστό το τραγούδι «{w}»;",
}
BACK = {
    "lit": "Ποιο από τα παρακάτω έργα έγραψε {a} {c};",
    "gr": "Ποιο από τα παρακάτω έργα έγραψε {a} {c};",
    "anc": "Ποιο από τα παρακάτω έργα έγραψε {a} {c};",
    "art": "Ποιο από τα παρακάτω έργα δημιούργησε {a} {c};",
    "music": "Ποιο από τα παρακάτω έργα συνέθεσε {a} {c};",
    "film": "Ποια από τις παρακάτω ταινίες σκηνοθέτησε {a} {c};",
}
creators, works_of = defaultdict(set), defaultdict(set)
for t, kind, w, c, g in W:
    creators[kind].add(c)
    works_of[(kind, c)].add(w)
done_back = set()
for t, kind, w, c, g in W:
    t = int(t)
    q = ASK[kind].format(w=w)
    add([0, 3, 5, 8, 11, 14][t], q, c, pick(q, c, sorted(creators[kind] - {c})), f"«{w}»: {c}.")
    if kind in BACK and (kind, c, t) not in done_back and g in "mfp":
        done_back.add((kind, c, t))
        art = {"m": "ο", "f": "η", "p": "οι"}[g]
        q = BACK[kind].format(a=art, c=c)
        if g == "p":
            q = q.replace("έγραψε", "έγραψαν").replace("δημιούργησε", "δημιούργησαν").replace("συνέθεσε", "συνέθεσαν").replace("σκηνοθέτησε", "σκηνοθέτησαν")
        others = [x[2] for x in W if x[1] == kind and x[3] != c]
        add([0, 4, 6, 9, 12, 14][t], q, f"«{w}»", pick(q, f"«{w}»", [f"«{o}»" for o in others]), f"«{w}»: {c}.")

# ---------------------------------------------------------------- years
TOPIC = 'Αθλητισμός'
Y = rows("years.txt", 3)
YK = {  # kind: (question, reverse question or None, base level)
    "wc": ("Ποια χώρα κέρδισε το Μουντιάλ του {y};", None, 6),
    "wch": ("Ποια χώρα διοργάνωσε το Μουντιάλ του {y};", None, 7),
    "euro": ("Ποια χώρα κέρδισε το Euro του {y};", None, 6),
    "oly": ("Σε ποια πόλη έγιναν οι Θερινοί Ολυμπιακοί Αγώνες του {y};", "Ποια χρονιά έγιναν Θερινοί Ολυμπιακοί Αγώνες στην πόλη {a};", 6),
    "olw": ("Σε ποια πόλη έγιναν οι Χειμερινοί Ολυμπιακοί Αγώνες του {y};", "Ποια χρονιά έγιναν Χειμερινοί Ολυμπιακοί Αγώνες στην πόλη {a};", 10),
    "cl": ("Ποια ομάδα κέρδισε το Champions League το {y};", None, 8),
    "el": ("Ποια ομάδα κέρδισε την Ευρωλίγκα του μπάσκετ το {y};", None, 8),
    "esc": ("Ποια χώρα κέρδισε τη Eurovision το {y};", None, 8),
    "osc": ("Ποια ταινία κέρδισε το Όσκαρ Καλύτερης Ταινίας στην τελετή του {y};", "Σε ποια τελετή των Όσκαρ κέρδισε το «{a}» το βραβείο Καλύτερης Ταινίας;", 9),
    "bdor": ("Ποιος κέρδισε τη Χρυσή Μπάλα το {y};", None, 8),
    "nba": ("Ποια ομάδα κέρδισε το πρωτάθλημα του NBA το {y};", None, 9),
    "f1": ("Ποιος οδηγός κέρδισε τον τίτλο της Formula 1 το {y};", None, 8),
    "grf": ("Ποια ομάδα κατέκτησε το πρωτάθλημα ποδοσφαίρου της Ελλάδας τη σεζόν που έληξε το {y};", None, 7),
}
by_kind = defaultdict(list)
for k, y, a in Y:
    by_kind[k].append((int(y), a))
for k, lst in by_kind.items():
    qt, rt, base = YK[k]
    answers = sorted({a for _, a in lst})
    count = defaultdict(int)
    for _, a in lst:
        count[a] += 1
    # A team that won 25 times would make 25 look-alike questions with the same
    # answer, and "Ολυμπιακός" would become a safe guess. Keep three years per
    # answer: the first, one in the middle and the latest.
    keep = set()
    for ans in count:
        ys = sorted(yy for yy, aa in lst if aa == ans)
        keep |= {(ys[0], ans), (ys[len(ys) // 2], ans), (ys[-1], ans)}
    topic = "Γράμματα και τέχνες" if k in ("esc", "osc") else "Αθλητισμός"
    for y, a in lst:
        if (y, a) not in keep:
            continue
        cat = "p" if 2015 <= y <= 2024 else ("r" if y >= 2025 else "w")
        age = 2026 - y
        lvl = base + (0 if age < 12 else 2 if age < 30 else 4 if age < 60 else 6)
        q = qt.format(y=y)
        near = sorted(answers, key=lambda x: min(abs(yy - y) for yy, aa in lst if aa == x))
        add(lvl, q, a, pick(q, a, answers, prefer=[n for n in near[:8] if n != a]), f"{y}: {a}.", cat, topic)
        if rt and count[a] == 1:
            q = rt.format(a=a)
            ys = [str(yy) for yy, _ in lst if yy != y and abs(yy - y) <= 20]
            add(lvl + 1, q, str(y), pick(q, str(y), ys), f"{a}, {y}.", cat, topic)

# ---------------------------------------------------------------- people
TOPIC = None
PE = rows("people.txt", 5)
prof_pool = defaultdict(list)
country_pool = sorted({p[3] for p in PE if p[3] != "-"})
BROAD = {"συγγραφέας", "πολιτικός", "φιλόσοφος", "εφευρέτης"}   # too close to many other answers
for t, n, g, c, what in PE:
    prof_pool[g].append(what)
GROUPS = [  # answers in the same group can be true together, so they never mix
    ("συγγραφ", "ποιητ", "μυθιστοριογράφ", "διηγηματογράφ", "θεατρικ", "λόγιος"),
    ("τραγουδ", "συνθέτ", "μουσικ", "ρεμπέτ", "τρομπετ", "σοπράνο", "τενόρ", "μεσόφων", "ηθοποι", "σκηνοθ"),
    ("φυσικ", "χημικ", "μαθηματικ", "αστρονόμ", "βιολόγ", "εφευρέτ", "γιατρ", "ψυχίατρ", "φυσιοδίφ", "μικροβιολόγ", "νευρολόγ", "γεωγράφ", "μηχανικ", "νοσηλεύτρ"),
    ("ζωγράφ", "γλύπτ", "αρχιτέκτ", "σχεδιάστρ"),
    ("πρόεδρ", "πρωθυπουργ", "πολιτικ", "βασίλ", "αυτοκράτ", "ηγέτ", "ακτιβιστ", "στρατηγ", "δικτάτορ", "οπλαρχηγ", "ηρωίδ", "επαναστάτ", "ναύαρχ", "πυρπολητ", "διπλωμάτ"),
    ("θαλασσοπόρ", "εξερευνητ", "ταξιδευτ", "αστροναύτ", "κοσμοναύτ", "αεροπόρ"),
    ("εφοπλιστ", "βιομήχαν", "συνιδρυτ", "ευεργέτ", "τραπεζίτ", "συλλέκτ", "δημιουργός"),
]
def group(w):
    for i, g in enumerate(GROUPS):
        if any(k in w for k in g):
            return i
    return -1
PEOPLE_TOPIC = ["Γράμματα και τέχνες", "Γράμματα και τέχνες", "Επιστήμη και φύση", "Γράμματα και τέχνες",
                "Ιστορία", "Ιστορία", "Καθημερινή ζωή"]
for t, n, g, c, what in PE:
    t = int(t)
    art = "ο" if g == "m" else "η"
    TOPIC = PEOPLE_TOPIC[group(what)] if group(what) >= 0 else None
    q = f"Τι ήταν {art} {n};"
    others = sorted({w for w in prof_pool[g] if not (stems(w) & stems(what)) and w not in BROAD and " και " not in w
                     and (group(w) != group(what) or group(w) == -1) and w != "-"})
    if what == "-":
        others = []
    add([0, 2, 4, 7, 10, 13][t], q, what, pick(q, what, others), f"{n}: {what}.")
    if c not in ("-", "Ελλάδα"):        # a Greek name gives "Ελλάδα" away
        q = f"Από ποια χώρα καταγόταν {art} {n};"
        add([0, 4, 6, 9, 12, 14][t], q, c, pick(q, c, country_pool), f"{n}: {c}.")

# ---------------------------------------------------------------- monuments
TOPIC = 'Γεωγραφία'
M = rows("monuments.txt", 4)
mcities = sorted({m[2] for m in M})
# Wrong cities come from the same part of the world: a Greek monument gets
# Greek cities, so "Αθήνα" isn't the only Greek name among Lhasa and Bern.
GREEK = {"Αθήνα", "Θεσσαλονίκη", "Ρόδος", "Ναύπλιο", "Χανιά", "Κέρκυρα", "Ηράκλειο",
         "Πάτρα", "Ιωάννινα", "Βόλος", "Καβάλα", "Κόρινθος", "Λάρισα", "Καλαμάτα"}
gr_cities = sorted(GREEK)
abroad = [c for c in mcities if c not in GREEK]
for t, mon, city, incity in M:
    t = int(t)
    q = f"Σε ποια πόλη βρίσκεται {mon};"
    add([0, 2, 4, 7, 10, 13][t], q, city, pick(q, city, gr_cities if city in GREEK else abroad), f"{mon[0].upper() + mon[1:]}: {city}.")
    q = f"Ποιο από τα παρακάτω βρίσκεται {incity};"
    others = [m[1] for m in M if m[2] != city and (m[2] in GREEK) == (city in GREEK)]
    right = mon[0].upper() + mon[1:]
    add([0, 3, 5, 8, 11, 14][t], q, right, pick(q, right, [o[0].upper() + o[1:] for o in others]), f"{right}: {city}.")

# ---------------------------------------------------------------- regions and their capitals
TOPIC = 'Γεωγραφία'
# states.txt is in blocks by country; wrong answers are other cities of the
# same country, so "Βαρκελώνη" has to beat Μαδρίτη and Βαλένθια, not Βανκούβερ.
ST = rows("states.txt", 2)
COUNTRY_OF = {"Βαυαρίας": "de", "Σαξονίας": "de", "Έσσης": "de", "Βάδης-Βυρτεμβέργης": "de",
              "Βόρειας Ρηνανίας-Βεστφαλίας": "de", "Κάτω Σαξονίας": "de",
              "Καταλονίας": "es", "Ανδαλουσίας": "es",
              "Τοσκάνης": "it", "Λομβαρδίας": "it", "Σικελίας": "it", "Σαρδηνίας": "it",
              "Οντάριο": "ca", "Βρετανικής Κολομβίας": "ca", "Αλμπέρτα": "ca", "Κεμπέκ": "ca",
              "Σκωτίας": "uk", "Ουαλίας": "uk", "Βόρειας Ιρλανδίας": "uk"}
EXTRA = {
    "us": ["Λος Άντζελες", "Νέα Υόρκη", "Μαϊάμι", "Σικάγο", "Χιούστον", "Ντάλας", "Σιάτλ", "Λας Βέγκας", "Ντιτρόιτ",
           "Φιλαδέλφεια", "Πόρτλαντ", "Νέα Ορλεάνη", "Άνκορατζ", "Σαν Φρανσίσκο", "Μέμφις", "Μιλγουόκι", "Πίτσμπουργκ",
           "Σάρλοτ", "Λούισβιλ", "Ομάχα", "Μπάφαλο", "Σαν Ντιέγκο", "Τούσον", "Κλίβελαντ", "Μινεάπολη", "Μπαλτιμόρη"],
    "de": ["Νυρεμβέργη", "Λειψία", "Φρανκφούρτη", "Κολωνία", "Βρέμη", "Ντόρτμουντ", "Έσσεν", "Χαϊδελβέργη"],
    "es": ["Μαδρίτη", "Βαλένθια", "Μάλαγα", "Ταραγόνα", "Γρανάδα", "Σαραγόσα", "Κόρδοβα", "Τζιρόνα"],
    "it": ["Πίζα", "Κατάνια", "Σάσαρι", "Τορίνο", "Σιένα", "Μπέργκαμο", "Νάπολη", "Βερόνα", "Μεσίνα", "Λιβόρνο"],
    "ca": ["Βανκούβερ", "Κάλγκαρι", "Μόντρεαλ", "Οτάβα", "Ουίνιπεγκ", "Χάλιφαξ"],
    "uk": ["Γλασκώβη", "Σουόνσι", "Ντέρι", "Αμπερντίν", "Ντάντι", "Ίνβερνες", "Νιούπορτ"],
}
FAMOUS = {"Βαρκελώνη", "Μιλάνο", "Μόναχο", "Εδιμβούργο", "Φλωρεντία", "Σεβίλλη", "Βοστώνη", "Ατλάντα",
          "Χονολουλού", "Ντένβερ", "Νάσβιλ", "Φοίνιξ", "Τορόντο", "Παλέρμο", "Δρέσδη", "Στουτγκάρδη", "Κάρντιφ", "Μπέλφαστ"}
country = lambda reg: next((v for k, v in COUNTRY_OF.items() if reg.endswith(" " + k)), "us")
caps_in = defaultdict(list)
for reg, cap in ST:
    caps_in[country(reg)].append(cap)
for reg, cap in ST:
    c = country(reg)
    q = f"Ποια πόλη είναι η πρωτεύουσα {reg};"
    lvl = 15 if reg.startswith(("του Κεντάκι", "της Νεμπράσκα", "της Αϊόβα", "του Όρεγκον", "της Αλάσκας")) else 9 if cap in FAMOUS else 13
    add(lvl, q, cap, pick(q, cap, caps_in[c] + EXTRA[c]), f"{cap}.")

# ---------------------------------------------------------------- free lines with pools
TOPIC = None
pools = {}
POOL_TOPIC = {"myth": "Μυθολογία", "history": "Ιστορία", "geo": "Γεωγραφία", "science": "Επιστήμη και φύση",
              "language": "Γλώσσα", "culture": "Γράμματα και τέχνες", "sports": "Αθλητισμός"}
for fn in sorted(os.listdir(DATA)):
    if not fn.startswith("pools"):
        continue
    TOPIC = POOL_TOPIC.get(fn[:-4].split("_", 2)[-1])
    for i, line in enumerate(open(os.path.join(DATA, fn), encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            name, _, items = line[1:].partition(":")
            pools[name.strip()] = [x.strip() for x in items.split(";") if x.strip()]
            continue
        f = [x.strip() for x in line.split("|")]
        if len(f) != 5:
            sys.exit(f"{fn}:{i}: expected 5 fields")
        lvl, q, a, w, e = f
        cat = "w"
        if "/" in lvl:
            lvl, cat = lvl.split("/")
        if w in ("@year", "@num"):
            n = int(a.replace(".", ""))
            steps = [1, 2, 3, 5, 10] if w == "@year" and n > 1000 else [1, 2, 3, 4, 5, 6, 8, 10]
            if w == "@num" and n >= 20:
                steps = [max(1, round(n * f)) for f in (.1, .2, .25, .5)]
            r = rng_for(q)
            cands = [n + d * s for s in steps for d in (-1, 1) if n + d * s > 0 and (w != "@year" or n + d * s <= 2026)]
            r.shuffle(cands)
            fmt = (lambda x: f"{x:,}".replace(",", ".")) if "." in a else str
            wrong = [fmt(x) for x in cands[:3]]
        elif w.startswith("@"):
            if w[1:] not in pools:
                sys.exit(f"{fn}:{i}: no pool {w}")
            wrong = pick(q, a, pools[w[1:]])
        else:
            wrong = [x.strip() for x in w.split(";") if norm(x) != norm(a)][:3]
        if not wrong or len(wrong) != 3:
            sys.exit(f"{fn}:{i}: need three wrong answers")
        add(int(lvl), q, a, wrong, e, cat)

# ---------------------------------------------------------------- write
existing = set()
for fn in os.listdir(SRC):
    if fn.endswith(".txt") and fn not in ("stories.txt", os.path.basename(OUT)):
        for line in open(os.path.join(SRC, fn), encoding="utf-8"):
            f = line.split("|")
            if len(f) == 8:
                existing.add(norm(f[2]))
out, seen = [], set()
last = None
for lvl, cat, q, a, w, e, topic in Q:
    k = norm(q)
    if k in existing or k in seen:
        continue
    if len({norm(x) for x in [a] + w}) != 4 or any("|" in x for x in [q, a, e] + w):
        continue
    if len(a) > 1.6 * max(map(len, w)) and len(a) - max(map(len, w)) >= 10:
        continue        # the right answer would stand out
    qs = stems(q)
    if lvl >= 3 and stems(a) & qs and not any(stems(x) & qs for x in w):
        continue        # the question gives the answer away
    seen.add(k)
    if topic != last:       # read by build.py, see topics.py
        out.append(f"#@topic {topic or ''}")
        last = topic
    out.append(f"{lvl}|{cat}|{q}|{a}|{w[0]}|{w[1]}|{w[2]}|{e}")
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("# Generated by gen_bank.py from src/data/. Do not edit by hand.\n")
    fh.write("\n".join(out) + "\n")
lv = defaultdict(int)
for l in out:
    if not l.startswith("#"):
        lv[int(l.split("|")[0])] += 1
print(sum(lv.values()), "questions", dict(sorted(lv.items())))
