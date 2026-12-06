# one-off timing check for the query endpoints (dry runs only)
import json, time, urllib.parse, urllib.request
UA = "wwtbam-updater/1.0 (https://wwtbam.github.io)"
EP = {"wdqs": "https://query.wikidata.org/sparql", "qlever": "https://qlever.cs.uni-freiburg.de/api/wikidata"}
PFX = """PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wikibase: <http://wikiba.se/ontology#> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX p: <http://www.wikidata.org/prop/>
PREFIX ps: <http://www.wikidata.org/prop/statement/> PREFIX pq: <http://www.wikidata.org/prop/qualifier/>
"""
Q = {
 "ask": "ASK { wd:Q41 wdt:P36 ?x }",
 "deaths": """SELECT ?p ?l ?dod ?sl WHERE { ?p wdt:P570 ?dod . FILTER(?dod >= "2026-11-26T00:00:00Z"^^xsd:dateTime)
   ?p wikibase:sitelinks ?sl . FILTER(?sl >= 30) ?p rdfs:label ?l . FILTER(lang(?l)="el") } LIMIT 50""",
 "events": """SELECT ?e ?l ?w ?d WHERE { ?e wdt:P585 ?d . FILTER(?d >= "2026-11-15T00:00:00Z"^^xsd:dateTime)
   ?e wdt:P1346 ?w . ?e rdfs:label ?l . FILTER(lang(?l)="en") } LIMIT 50""",
 "posts": """SELECT ?p ?pos ?s WHERE { ?st pq:P580 ?s . FILTER(?s >= "2026-11-15T00:00:00Z"^^xsd:dateTime)
   ?st ps:P39 ?pos . ?p p:P39 ?st . ?pos wdt:P1001 wd:Q41 } LIMIT 50""",
}
for name, ep in EP.items():
    for qn, q in Q.items():
        url = ep + "?" + urllib.parse.urlencode({"query": PFX + q})
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
        t = time.time()
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            rows = d.get("results", {}).get("bindings", d.get("boolean"))
            n = len(rows) if isinstance(rows, list) else rows
            print(f"{name:7} {qn:7} ok {time.time()-t:5.1f}s  {n}")
            if isinstance(rows, list):
                for r in rows[:6]:
                    print("        ", {k: v["value"][-60:] for k, v in r.items()})
        except Exception as e:
            print(f"{name:7} {qn:7} FAIL {time.time()-t:5.1f}s  {e}")
