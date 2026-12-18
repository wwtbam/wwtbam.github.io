# Εκατομμυριούχος

Practice game for «Ποιος θέλει να γίνει εκατομμυριούχος», in Greek.

Play: https://wwtbam.github.io

- 15 questions up to 100.000 €, safe havens at 500 € and 5.000 €
- Lifelines: 50:50, ask the audience, phone a friend, switch the question
- About 5.000 questions, levels 1–15: news (2015–2026) and general knowledge
- A question is never repeated on the same device
- A game survives a reload or a locked phone. An answer that was already locked stays locked, so reloading is no way out of a wrong answer
- Study mode with every question, search and filters (category, level, topic)
- «Η πρόοδός μου»: right answers per topic, with the weakest and strongest topic marked
  once there are at least five answers in each, and the ten best games (amount, right
  answers, time). Everything stays in the browser (`localStorage`) and can be reset there
- Every wrong answer goes to «Τα λάθη μου» in study mode, newest first. A right answer
  in a later game, or «Το έμαθα», takes it off the list
- Optional timer, like the show: 30 seconds per question up to 500 €, 60 up to 5.000 €,
  no limit after that. It stops while the audience votes, during the phone call and while the phone is locked.
  The game time is kept either way and shown at the end
- Installable on the phone (Add to Home Screen), works offline, keeps the screen on while playing
- Chromecast: with a Cast receiver App ID set in `CAST_APP_ID` (app.js), a cast button appears on the home screen. The TV loads `?cast=1` as a custom Cast receiver and runs the game; the phone becomes the remote. Register the receiver (URL `https://wwtbam.github.io/?cast=1`) in the Google Cast SDK Developer Console.
- TV mode for parties: open https://wwtbam.github.io/?host=1 on the TV browser (e.g. Samsung Tizen), scan the QR code with a phone and use the phone as the remote. The two devices talk directly over WebRTC (PeerJS); no server of our own

## Questions

Questions live in `src/*.txt`, one per line:

```
level|cat|question|RIGHT|wrong|wrong|wrong|explanation
```

`level` is 1–15, `cat` is `r` (2025–26 news), `p` (2015–24 news) or `w` (general).
The right answer always goes first; the game shuffles them.

```
python3 src/build.py
```

checks the files (field count, duplicate answers, duplicate questions) and writes `questions.js`.
Each question also gets a topic (history, geography, sport, language and so on) for the
stats and the study filter. News questions are always «Επικαιρότητα». A file can set
the topic for the lines below it with `#@topic Γεωγραφία`; everything else is sorted by
keywords in `src/topics.py`, and what matches nothing is «Γενικές γνώσεις».
It also warns when the right answer stands out (brackets only on it, or much longer
than the others).

Most general-knowledge questions (`src/30_bank.txt`) come from fact tables in
`src/data/`: countries, elements, islands, books and films, people, winners by year,
and lists of questions whose wrong answers are drawn from a pool of the same kind.
After changing a table run `python3 src/gen_bank.py`, then `build.py`. The generator
marks each section with its topic and
drops any question where the right answer is much longer than the others or where
the question already contains the answer. Wrong answers are written the same way as
the right one (no lone Latin-script name among Greek ones) and come from the same
place: a Greek monument gets Greek cities, a Spanish region gets Spanish cities.
Winners by year keep three years per winner at most, so a team with 25 titles
doesn't turn into 25 look-alike questions.

## Daily update

`.github/workflows/update-questions.yml` runs every morning at 06:47 (Athens). It runs
`src/wikidata_update.py`, which asks Wikidata about the last few weeks (well-known people
who died, new holders of big posts, match results, elections, major awards) and writes
the questions to `src/wd_<date>.txt`. Wrong answers are of the same kind: living people
of the same occupation and generation, earlier holders of the post, other teams. Matches
don't claim a home side (Wikidata doesn't say), a draw is only offered in football, and
state orders and medals are left out. No API keys are needed. Wikidata can be wrong or
late, so it is worth reading the day's file once in a while.
If anything new was added, the workflow rebuilds `questions.js`, commits and tags a release.

It can also be started by hand from the Actions tab.

## Credits

Εκατομμυριούχος (WWTBAM), architected and authored by Dionysios Theofilopoulos.

Unofficial, non-commercial practice game, not affiliated with the show.
«Who Wants to Be a Millionaire?» and all related rights belong to their owners (Sony Pictures Television).
