#!/usr/bin/env python3
"""Αυτόματη ενημέρωση ερωτήσεων επικαιρότητας — χωρίς δικό σου κλειδί API.
Τρέχει καθημερινά από το GitHub Actions (.github/workflows/update-questions.yml):
1. Διαβάζει τα RSS ελληνικών και διεθνών ειδησεογραφικών sites (τελευταίες ημέρες).
2. Δίνει τους τίτλους στο GitHub Models (δωρεάν, με το GITHUB_TOKEN του workflow)
   και ζητά ερωτήσεις ΜΟΝΟ από όσα γράφουν οι ειδήσεις.
3. Κρατά όσες περνούν τον έλεγχο του build.py και τις γράφει στο src/auto_ΗΜΕΡΟΜΗΝΙΑ.txt."""
import datetime, email.utils, glob, html, json, os, re, sys, unicodedata, urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
REPO_OWNER = os.environ.get("GITHUB_REPOSITORY", "wwtbam/x").split("/")[0]
# (διεύθυνση, μοντέλο) — δοκιμάζονται με τη σειρά
TARGETS = [
    ("https://models.github.ai/inference/chat/completions", "openai/gpt-4.1"),
    (f"https://models.github.ai/orgs/{REPO_OWNER}/inference/chat/completions", "openai/gpt-4.1"),
    ("https://models.inference.ai.azure.com/chat/completions", "gpt-4o"),
    ("https://models.github.ai/inference/chat/completions", "openai/gpt-4o"),
    ("https://models.github.ai/inference/chat/completions", "openai/gpt-4.1-mini"),
    ("https://models.inference.ai.azure.com/chat/completions", "gpt-4o-mini"),
]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError(f"Ανακατεύθυνση {code} προς {newurl}")


OPENER = urllib.request.build_opener(NoRedirect)
TODAY = datetime.date.today()
OUT = os.path.join(HERE, f"auto_{TODAY.isoformat()}.txt")
DAYS = 4
FEEDS = [
    ("Ελλάδα", "https://www.ertnews.gr/feed/"),
    ("Ελλάδα", "https://www.kathimerini.gr/infeeds/rss/nx-rss-feed.xml"),
    ("Ελλάδα", "https://www.naftemporiki.gr/feed/"),
    ("Ελλάδα", "https://www.in.gr/feed/"),
    ("Αθλητικά", "https://www.gazzetta.gr/rss"),
    ("Κόσμος", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Κόσμος", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"),
    ("Κόσμος", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("Κόσμος", "https://feeds.bbci.co.uk/sport/rss.xml"),
]


def norm(t):
    t = unicodedata.normalize("NFD", t.lower().replace("−", " minus ").replace("-", " minus "))
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^\w]+", " ", t).strip()


def clean(t):
    t = html.unescape(re.sub(r"<[^>]+>", " ", t or ""))
    return re.sub(r"\s+", " ", t).strip()


def existing():
    qs, recent = set(), []
    for f in sorted(glob.glob(os.path.join(HERE, "*.txt"))):
        for line in open(f, encoding="utf-8"):
            p = [x.strip() for x in line.strip().split("|")]
            if len(p) == 8:
                qs.add(norm(p[2]))
                if p[1] == "r":
                    recent.append(p[2])
    return qs, recent


def fetch_news():
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=DAYS)
    items, titles = [], set()
    for label, url in FEEDS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (WWTBAM quiz updater)"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
        except Exception as e:
            print("RSS απέτυχε:", url, e)
            continue
        n = 0
        for it in root.iter("item"):
            title = clean(it.findtext("title"))
            desc = clean(it.findtext("description"))[:110]
            pub = it.findtext("pubDate")
            try:
                if pub and email.utils.parsedate_to_datetime(pub) < cutoff:
                    continue
            except Exception:
                pass
            if not title or norm(title) in titles:
                continue
            titles.add(norm(title))
            items.append(f"[{label}] {title} — {desc}")
            n += 1
            if n >= 15:
                break
    return items


def ask(endpoint, model, prompt):
    body = {"model": model, "temperature": 0.4, "max_tokens": 3500,
            "messages": [{"role": "system", "content": "Γράφεις ερωτήσεις κουίζ στα ελληνικά με απόλυτη ακρίβεια."},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request(endpoint, data=json.dumps(body).encode(), headers={
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "Accept": "application/json",
        "X-GitHub-Api-Version": "2022-11-28"}, method="POST")
    try:
        with OPENER.open(req, timeout=300) as r:
            raw = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8','replace')[:400]}")
    try:
        return json.loads(raw)["choices"][0]["message"]["content"]
    except Exception:
        raise RuntimeError(f"Μη αναμενόμενη απάντηση: {raw[:400]!r}")


def generate(batch, recent, how_many):
    prompt = f"""Σήμερα είναι {TODAY.isoformat()}. Φτιάχνεις ερωτήσεις για ελληνικό παιχνίδι εξάσκησης στο «Ποιος θέλει να γίνει εκατομμυριούχος» του ΑΝΤ1.

ΕΙΔΗΣΕΙΣ:
{chr(10).join(batch)}

ΟΔΗΓΙΕΣ:
- Γράψε {how_many} ερωτήσεις πολλαπλής επιλογής στα ελληνικά, στο ύφος της εκπομπής.
- Το σωστό στοιχείο πρέπει να προκύπτει ΡΗΤΑ από τις ειδήσεις. Όχι στοιχεία από μνήμη. Αν κάτι είναι ασαφές, άφησέ το.
- Σημαντικά γεγονότα: πρόσωπα, τόπους, αποτελέσματα, βραβεία, θανάτους γνωστών προσώπων, ρεκόρ. Όχι εγκλήματα, όχι μικροειδήσεις.
- Δυσκολία σε όλο το εύρος 1–15 (1 = πολύ εύκολη, 15 = πολύ δύσκολη).
- Τρεις εύλογες λάθος απαντήσεις, ίδιου τύπου με τη σωστή.
- Βάλε τον μήνα και το έτος μέσα στην ερώτηση (π.χ. «τον Δεκέμβριο 2026»).
- Μην επαναλάβεις αυτά τα θέματα: {" / ".join(recent[-25:])}

ΜΟΡΦΗ: ΜΟΝΟ γραμμές ανάμεσα σε <questions> και </questions>, μία ανά γραμμή, ακριβώς 8 πεδία με |:
επίπεδο|r|ερώτηση|ΣΩΣΤΗ|λάθος|λάθος|λάθος|σύντομη εξήγηση"""
    global TARGETS
    for endpoint, model in list(TARGETS):
        try:
            text = ask(endpoint, model, prompt)
            print("Μοντέλο:", model, "@", endpoint)
            TARGETS = [(endpoint, model)] + [t for t in TARGETS if t != (endpoint, model)]
            return text
        except Exception as e:
            print("Μοντέλο απέτυχε:", model, "@", endpoint, "→", e)
    return ""


def main():
    if not TOKEN:
        print("Λείπει το GITHUB_TOKEN — δεν έγινε ενημέρωση.")
        return
    if os.path.exists(OUT):
        print("Υπάρχει ήδη ενημέρωση για σήμερα.")
        return
    news = fetch_news()
    print(f"{len(news)} ειδήσεις από RSS")
    if len(news) < 10:
        print("Πολύ λίγες ειδήσεις — δεν έγινε ενημέρωση.")
        return
    seen, recent = existing()
    gr = [x for x in news if not x.startswith("[Κόσμος]")]
    wd = [x for x in news if x.startswith("[Κόσμος]")]
    texts = []
    for batch, k in ((gr[:40], 10), (gr[40:80], 6), (wd[:40], 8)):
        if len(batch) >= 8:
            texts.append(generate(batch, recent, k))
    good = []
    text = "\n".join(t for t in texts if t)
    if not text:
        return
    blocks = re.findall(r"<questions>(.*?)</questions>", text, re.S) or [text]
    for line in "\n".join(blocks).splitlines():
        p = [x.strip() for x in line.strip().strip("`").split("|")]
        if len(p) != 8 or not p[0].isdigit() or not 1 <= int(p[0]) <= 15 or not p[2]:
            continue
        p[1] = "r"
        ans = p[3:7]
        if not all(ans) or len({norm(a) for a in ans}) != 4 or norm(p[2]) in seen:
            continue
        seen.add(norm(p[2]))
        good.append("|".join(p))
    if not good:
        print("Δεν βρέθηκαν έγκυρες νέες ερωτήσεις.")
        return
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(f"# Αυτόματη ενημέρωση {TODAY.isoformat()} από RSS + GitHub Models\n" + "\n".join(good) + "\n")
    print(f"Προστέθηκαν {len(good)} ερωτήσεις στο {os.path.basename(OUT)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # δεν σπάμε ποτέ το site
        print("Σφάλμα ενημέρωσης:", e)
        sys.exit(0)
