# Εκατομμυριούχος

Practice game for «Ποιος θέλει να γίνει εκατομμυριούχος», in Greek.

Play: https://wwtbam.github.io

- 15 questions up to 100.000 €, safe havens at 500 € and 5.000 €
- Lifelines: 50:50, ask the audience, phone a friend, switch the question
- ~1.700 questions, levels 1–15: news (2015–2026) and general knowledge
- A question is never repeated on the same device
- Study mode with every question, search and filters
- Installable on the phone (Add to Home Screen), works offline, keeps the screen on while playing
- Chromecast: with a Cast receiver App ID set in `CAST_APP_ID` (index.html), a cast button appears on the home screen. The TV loads `?cast=1` as a custom Cast receiver and runs the game; the phone becomes the remote. Register the receiver (URL `https://wwtbam.github.io/?cast=1`) in the Google Cast SDK Developer Console.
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
It also warns when the right answer stands out (brackets only on it, or much longer
than the others).

Most general-knowledge questions (`src/30_bank.txt`) come from fact tables in
`src/data/`: countries, elements, islands, books and films, people, winners by year,
and lists of questions whose wrong answers are drawn from a pool of the same kind.
After changing a table run `python3 src/gen_bank.py`, then `build.py`. The generator
drops any question where the right answer is much longer than the others or where
the question already contains the answer.

## Daily update

`.github/workflows/update-questions.yml` runs every morning at 06:47 (Athens). It runs
`src/wikidata_update.py`, which asks Wikidata for well-known people who died in the last
ten days and writes a few questions about them to `src/wd_<date>.txt`. Wrong answers are
people with the same occupation and of the same generation. No API keys are needed.
If anything new was added, the workflow rebuilds `questions.js`, commits and tags a release.

It can also be started by hand from the Actions tab.

## Credits

Εκατομμυριούχος (WWTBAM), architected and authored by Dionysios Theofilopoulos.

Unofficial, non-commercial practice game, not affiliated with the show.
«Who Wants to Be a Millionaire?» and all related rights belong to their owners (Sony Pictures Television).
