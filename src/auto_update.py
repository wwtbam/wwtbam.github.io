#!/usr/bin/env python3
"""Αυτόματη ενημέρωση ερωτήσεων επικαιρότητας.
Τρέχει καθημερινά από το GitHub Actions (.github/workflows/update-questions.yml).
Ζητά από το Claude API (με αναζήτηση στο web) νέες ερωτήσεις για τα πρόσφατα γεγονότα,
κρατά μόνο όσες περνούν τον έλεγχο του build.py και τις γράφει στο src/auto_ΗΜΕΡΟΜΗΝΙΑ.txt.
Χρειάζεται το secret ANTHROPIC_API_KEY στο repo."""
import datetime, glob, json, os, re, sys, unicodedata, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("WWTBAM_MODEL", "claude-sonnet-5-5")
KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
TODAY = datetime.date.today().isoformat()
OUT = os.path.join(HERE, f"auto_{TODAY}.txt")


def norm(t):
    t = unicodedata.normalize("NFD", t.lower().replace("−", " minus ").replace("-", " minus "))
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^\w]+", " ", t).strip()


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


def ask(prompt):
    body = {
        "model": MODEL,
        "max_tokens": 8000,
        "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 12}],
        "messages": [{"role": "user", "content": prompt}],
    }
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode(),
        headers={"x-api-key": KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        data = json.load(r)
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


def main():
    if not KEY:
        print("Λείπει το ANTHROPIC_API_KEY — δεν έγινε ενημέρωση.")
        return
    if os.path.exists(OUT):
        print("Υπάρχει ήδη ενημέρωση για σήμερα.")
        return
    seen, recent = existing()
    prompt = f"""Σήμερα είναι {TODAY}. Φτιάχνεις ερωτήσεις για ένα ελληνικό παιχνίδι εξάσκησης στο «Ποιος θέλει να γίνει εκατομμυριούχος» του ΑΝΤ1.

1. Ψάξε στο web τα σημαντικά νέα των τελευταίων 3–4 ημερών: πρώτα Ελλάδα (πολιτική, κοινωνία, αθλητικά, πολιτισμός, θάνατοι γνωστών προσώπων), μετά κόσμος, επιστήμη, βραβεία, αθλητικά.
2. Γράψε 15 έως 25 ερωτήσεις πολλαπλής επιλογής στα ελληνικά, στο ύφος της εκπομπής του ΑΝΤ1, χωρίς να αντιγράφεις ερωτήσεις που έχουν πέσει στην εκπομπή.
3. Μόνο γεγονότα επιβεβαιωμένα από αξιόπιστες πηγές. Αν δεν είσαι σίγουρος για κάτι, μην το βάλεις.
4. Μοίρασε τη δυσκολία στα επίπεδα 1–15 (1 = πολύ εύκολη, 15 = πολύ δύσκολη).
5. Μην επαναλάβεις θέματα από αυτές τις υπάρχουσες ερωτήσεις:
{chr(10).join("- " + q for q in recent[-150:])}

Μορφή απάντησης: ΜΟΝΟ γραμμές μέσα σε <questions> και </questions>, μία ερώτηση ανά γραμμή, ακριβώς 8 πεδία χωρισμένα με |:
επίπεδο|r|ερώτηση|ΣΩΣΤΗ απάντηση|λάθος|λάθος|λάθος|σύντομη εξήγηση
Τέσσερις διαφορετικές, εύλογες απαντήσεις. Η σωστή πάντα στο 4ο πεδίο. Χωρίς | μέσα στα πεδία."""
    text = ask(prompt)
    m = re.search(r"<questions>(.*?)</questions>", text, re.S)
    lines = (m.group(1) if m else text).splitlines()
    good = []
    for line in lines:
        p = [x.strip() for x in line.strip().split("|")]
        if len(p) != 8 or not p[0].isdigit() or not 1 <= int(p[0]) <= 15:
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
        fh.write(f"# Αυτόματη ενημέρωση {TODAY} ({MODEL})\n" + "\n".join(good) + "\n")
    print(f"Προστέθηκαν {len(good)} ερωτήσεις στο {os.path.basename(OUT)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # δεν σπάμε ποτέ το site
        print("Σφάλμα ενημέρωσης:", e)
        sys.exit(0)
