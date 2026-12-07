---
name: check-inbox
description: Pick up the tip, bet-slip and balance screenshots Paolo (or Pat/Tish) shared from their phone into the Google Drive "Betting Inbox" (Tips / Slips / Balances folders) and log them through log-picks / log-bets. Use when Paolo says "check inbox", "check the drive", "anything in the inbox?", or types /check-inbox.
---

# check-inbox

Drive `Betting Inbox/Tips` and `/Slips` → `game-tracker/inbox.py` → the usual log-picks / log-bets flow → files moved to `Done`.
This skill only fetches and routes. The logging rules live in the other two skills: follow them exactly.

## 0. Lock (laptop, phone and clerk runs share one inbox)
```
cd game-tracker   # from the repo root (laptop or cloud)
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python clerk.py lock "<laptop | phone | clerk>"
```
Exit 2 / `BUSY` = another check started under 30 minutes ago: say so in one line and stop (clerk: stop silently).
**Always** `clerk.py unlock` when you finish, also after an error or an empty inbox.

## 1. Pull
```
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python inbox.py pull
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python clerk.py waiting
```
Downloads every file still in Tips/Slips to `game-tracker/out/inbox/` (git-ignored) and prints its Drive id.
Read-only on Drive. Tips and Balances lines end with `taken <time> (<how known>)`. Empty inbox → say so in one line, unlock and stop.
`clerk.py waiting` lists files already asked about in an earlier run (Clerk tab). **Clerk mode: skip them.**
With Paolo present (laptop/phone): include them, he can answer now; `clerk.py clear <ids>` once logged.

## 2. Read and route
Open each downloaded image with Read.
- **Tips/** → tip screenshots (Calvin's WhatsApp tips) → follow the `log-picks` skill: TSV in the scratchpad, `picks2.py log` dry run into **Picks 2.0**, with `--received` = that file's "taken" time from the pull (one TSV per screenshot, or per group taken within a few minutes) and `--batch "Tips <dd Mon HH:MM>"`. No kickoff column unless the screenshot shows it. Sheet1 is retired.
- **Slips/** → bet slip → follow the `log-bets` skill (JSON in the scratchpad, dry run).
- **Balances/** (or a balance screenshot in a holder's `Slips/<Holder>/`) → the app's **one balance figure** for one account → `balances.py check` dry run (below). Account = the app shown (+ the holder if it came from their folder), exactly as in Accounts. Checked at = time visible on the screenshot, else the pull's "taken ..." time (`inbox.capture_time`: phone file name, then photo metadata, then upload time; say which when it's upload time, it can be hours late). A split balance (cash / bonus / pending) or an unclear account: leave it and ask.
- **Order (two rounds when a batch has both):** round 1 = tips + slips dry run → apply (straight away if clean, else on his yes). Round 2 = balance checks dry run (now the expected balance includes this batch's slips) → apply the same way. A balance dry run made before the slips are applied shows a wrong gap: never apply one.
- A file in the wrong folder: route it by what it shows, and mention it.
- Not a tip table or slip, unreadable, or cut off (no slip header): leave it in the inbox and ask Paolo. Never invent a slip number, time or result.
- Several screenshots of one tips table or one slip: treat them together.

### Balance check commands
```
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python balances.py check "<account>" <amount> --at "19 Oct 2026 14:05" --source <drive id>   # dry run
... same + [--after-ledger <rows>|none] [--note "possible cause"] --apply
```
Prints app vs expected-at-check and a trace. A gap ≥ 1.00: say it plainly with the trace's most likely cause (a ticket the book settled that the sheet hasn't, an unlogged deposit/withdrawal) and put that in `--note` as a *possible* cause. Never "fix" a gap: Ledger/Bets change only through their own confirmed flows. ASK lines (same-day Ledger lines) need Paolo's answer → `--after-ledger`. First time only: `balances.py setup` (dry run, then `--apply` on his yes) adds the Balance checks tab.

## 3. Dry run, then apply if clean (see "Write rule" in CLAUDE.md)
Always run the dry runs. **Clean** parts of the batch (no PROBLEM / CHECK / ASK line, every leg linked, odds and returns tie out, no vocab edit, a balance check that matches) are applied straight away. Anything **not sure** waits: show Paolo one compact summary (he reads on a phone) of what was applied, what needs his answer, and files skipped and why. A balance gap ≥ 1.00 always waits for him.

## 4. Apply, then clear the inbox
Clean parts right away, the rest on his yes: `--apply` in log_picks / log_bets as their skills say; for balances, re-run the same `balances.py check` line with `--apply` (and the `--note` / `--after-ledger` he agreed). Then move **only the files whose contents were logged or found already logged**:
```
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python inbox.py done <id> <id> ...           # dry run
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python inbox.py done <id> <id> ... --apply
```
Files with open questions stay in the inbox for the next check. Finish with the log-bets report (positions) if slips were logged.

## 5. Log the run, unlock
```
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python clerk.py log --by "<laptop | phone | clerk>" --seen <n files> --logged "<IDs written>"     --waiting "<file: question; ...>" --ids <ids of files left waiting, comma-separated> --link <run link or blank>
PYTHONIOENCODING=utf-8 ../.venv/Scripts/python clerk.py unlock
```
No row for an empty inbox. Run link in a cloud session: `echo "https://claude.ai/code/${CLAUDE_CODE_REMOTE_SESSION_ID/cse_/session_}"`.

## Clerk mode (the hourly scheduled run, SPEC-inbox-clerk.md)
Paolo is not watching. Everything above applies, plus:
- The run's prompt is **not** his yes. Only Write-rule clean items go in; everything else waits.
- **Transcribe and dry-run every slip, even one you expect to ask about**: the dry run tells you what's really unclear (and the likely book for a slip with no book name). Ask only what the dry run leaves open.
- Accounts come from the Accounts tab via the dry run, never from grepping code or docs.
- Before a NEW WORDING question, re-check the leg's market text is copied exactly (log-bets "market" examples per book); most false stops were paraphrased markets.
- A "likely T-…" in the dry run: ask "is it T-…?" (one tap for him), not "own pick?".
- **Push** (PushNotification, status proactive, one line < 200 chars, plain text: no markdown, no tags) **only when something waits**,
  leading with what he must answer: `2 need you: msw 'Corner Handicap - Match' = corners handicap?; Tish slip cut off at the top`.
  All clean or empty inbox → no push.
- **08:07 run:** also `clerk.py remind`; for any `REMIND` ids push one line: `Still waiting since yesterday: <short list>`.
- **If he answers in the run:** `clerk.py lock "clerk"` again, finish those items (dry run → apply), move the files to Done (`inbox.py done ... --apply` also clears them from the waiting list), add what you wrote to **the same** row with `clerk.py logged <row> "<IDs>"` (no new log row), unlock. A new question in the same run: answer it in the session; no new push, he is already there.
- Never: invent a slip number/time/result, add a Vocab entry, account or Ledger line without his answer, edit code or commit, settle results.

## Notes
- Folder ids are in `inbox.py`. The bot (`sheet-bot@betting-511008`) has Editor on Betting Inbox only.
- **Holder slips** sit in `Slips/<Holder>/` (Pat, Tish, Grace; each folder shared only with that person). The pull shows "(placed by Pat)": set `"placed_by"` to that name and use that holder's account (e.g. `msw.ph Pat`). If the book on the slip doesn't match the holder's account, ask.
- A new holder: Paolo creates `Slips/<Name>` (name exactly as in the Accounts tab Holder column) and shares it with them as Editor. No code change needed.
- Local copies in `out/inbox/` can be deleted any time; Drive `Done` keeps the originals.
