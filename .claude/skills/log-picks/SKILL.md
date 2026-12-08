---
name: log-picks
description: Log the JV tips (Calvin's WhatsApp tip screenshots, Country / League / Event / Market / Odds) into the "Picks 2.0" tab of the SportsBetting sheet, the same way every time. Use when Paolo sends tip screenshots and asks to log, add or update the picks, when check-inbox finds files in Tips/, or when he types /log-picks.
---

# log-picks

Turns tip screenshots into **Picks 2.0** rows through `game-tracker/picks2.py log`, which does the checking,
de-duplication, IDs (P-0001…) and writing. You transcribe; the script decides. Never write picks any other way.
Sheet1 is **retired** (7 Dec 2026): `log_picks.py` refuses to run without `--sheet1`; don't use it for new tips.
`Open picks 2.0` is a view of Picks 2.0 and updates itself: never write to it.

## 1. Transcribe
For each screenshot, one line per pick into a TSV in the session scratchpad (not the project folder), tab-separated:

```
Country<TAB>League<TAB>Event<TAB>Market<TAB>Odds[<TAB>Kickoff<TAB>Received]
```

- Copy text **exactly as shown**: accents (Rzeszów, Gdańsk, București), capitals, "/" in doubles names. Don't fix or translate names.
- Market exactly as sent (`UNDER 2.75`, `HOME -0.5`, `CARDS OVER 4.5`, `ML AWAY`, `BTTS YES`). A ladder `UNDER (2.5, 3*)` with odds `2.45 / 1.95` stays on one line; the script splits it.
- Skip summary rows (only an odds number) and repeated headers. Screenshots overlap: transcribe everything, the script drops repeats.
- A cell cut off or unreadable: don't guess, list it and ask Paolo.
- **Kickoff** (optional, `YYYY-MM-DD HH:MM` PHT): only if the screenshot shows it or Paolo gives it. Otherwise leave it out — the row shows "No kickoff" until it is filled in.
- **Received** (optional per line): when that screenshot was taken. Usually one time for the whole batch: pass `--received` instead (below).
- Re-read the TSV against the screenshot once, line by line (odds especially).

## 2. Dry run
```
cd game-tracker   # from the repo root (laptop or cloud)
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python picks2.py log <tsv> --received "YYYY-MM-DD HH:MM" --batch "<short name>"
```
- `--received`: the inbox pull's "taken" time for that screenshot (convert `8 Dec 2026 10:15` → `2026-12-08 10:15`); screenshots sent in chat: when Paolo says he got them, else leave it out.
- `--batch`: e.g. `Tips 08 Dec 10:15` (default is the run time).
Show Paolo: new / already logged / problems / checks, the new rows as a short table (event, market, odds), and every PROBLEM and CHECK line.

## 3. Resolve problems (never guess)
- **Unknown league:** a new spelling of a known league → propose a `league alias`; really new → ask Paolo the sport, then `league sport`. Tennis: a Country that is a tour not in the list → ask before adding a `tennis tour`.
  Word list = **Vocab tab** in the private book: `../.venv/Scripts/python vocab.py add "league sport" "<league>" "<Sport>"` (dry run, then `--apply` after his yes).
- **CHECK "new event looks like existing":** ask Paolo if it is the same match. Same → fix the TSV spelling to the existing one; different → he says so and it is applied as is.
- Re-run the dry run until clean.

## 4. Apply (Write rule in CLAUDE.md)
Clean dry run (no PROBLEM / CHECK, no vocab edit) → apply straight away; otherwise after Paolo answers step 3.
```
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python picks2.py log <tsv> --received "..." --batch "..." --apply
```
Report the IDs and sheet rows written.

## 5. Kickoffs and results (in a session with Paolo: "fill picks", "results?", "kickoffs?")
The cloud clerk can't reach Flashscore, so this runs in a desktop session with the built-in browser.
```
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python picks2.py todo --json data/_fs_picks2.json
```
Lists each event needing a kickoff or a result and adds it to the lookup file `{event: [kickoff, status, score]}`.
- Flashscore (built-in browser, read-only; show the Browser pane first or its timers crawl): day lists by URL
  `/football/day-1/` … `/football/day+6/` (same for `/basketball/`, `/tennis/`); a list day = PHT day. Collapsed leagues: click
  each `[data-testid="wcl-accordionButton"]` that says "display matches". Rows `[id^="g_1_"]` (football) / `g_3_` (basketball):
  take names from the row's `a.eventRowLink` aria-label ("Home - Away"), not the participant divs (lazy, often blank).
  Keep the collected rows in localStorage across page loads; match on team tokens, skip U19/W twins.
- Exact kickoff/score: match page `/match/<id>/#/match-summary` (load in a hidden same-origin iframe, 4 at a time, wait for
  `.detailScore__wrapper` + status before reading): `.duelParticipant__startTime` ("dd.mm.yyyy hh:mm" PHT), score, status.
  Not in the lists: search `https://s.livesport.services/api/v2/search/?q=<team>&lang-id=1&type-ids=1,2,3,4&project-id=2&project-type-id=1`
  → `/team/<url>/<id>/fixtures/` or `/results/` (shows moved matches).
- Corners: `/match/football/<…>/summary/stats/?mid=<id>` "Corner kicks". Cards: summary timeline
  `li.smv__participantRow` (home/away class) `svg[data-icon*="card"]` (yellow / red / yellow-red). Settle cards from these
  only when the result is the same whether a red counts 1 or 2; otherwise ask Paolo.
- Fill the lookup: kickoff `"dd.mm.yyyy hh:mm"`, status as Flashscore shows it upper-case (`FINISHED`, `POSTPONED`,
  `AFTER EXTRA TIME`, ...; `""` = not started), score `"h-a"`. Names differ (Atl. Madrid B = Atlético Madrileño): match
  by teams + league + date; two candidates or a doubtful name → ask Paolo, never pick one.
```
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python picks2.py fill data/_fs_picks2.json            # dry run
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python picks2.py fill data/_fs_picks2.json --apply    # clean -> straight away
```
- Only blank cells are written. SET = written. CHECK (sheet differs from lookup) = ask, then `--overwrite`.
  ASK (extra time, postponed, cancelled: settle on the 90-minute score / postponed = ask) and BY HAND (cards, corners,
  1st-half, tennis games/sets markets) = Paolo's answer, then:
```
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python picks2.py result P-0002=Won P-0003="Half lost"           # dry run, then --apply
```

## Notes
- Dedup = Event + Market, accents / case / spaces ignored (not kickoff). The same market at a different line is a new pick.
- Kickoffs, scores and results on Picks 2.0 are filled in sessions with Paolo (step 5) — not by the cloud clerk. Status (column D) is a formula: never write it.
- Never invent a kickoff, score or result.
