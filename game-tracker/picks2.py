"""Picks 2.0: the permanent log of the JV tips (from Dec 2026), plus a self-updating Open picks 2.0 view.
Replaces Sheet1 (retired 7 Dec 2026) and the one-tab-per-batch 'Selections <date>' tabs.

Usage:
  python picks2.py setup [--apply]   create both tabs, seeded from 'Selections 7 Dec'. Refuses if either exists.
  python picks2.py log <picks.tsv> [--received "YYYY-MM-DD HH:MM"] [--batch NAME] [--apply]
      add tips (transcribed from screenshots). TSV columns, as the tips table shows them:
        Country  League  Event  Market  Min odds  [Kickoff "YYYY-MM-DD HH:MM" PHT]  [Received]
      Received = when the screenshot was taken (inbox pull's "taken" time); column 7 overrides --received.
      Dedup = Event + Market (accents/case/spaces ignored). Ladders "UNDER (2.5, 3*)" -> one row per line.
      Any PROBLEM blocks --apply. CHECK = ask Paolo first (Write rule).

Dry run by default. Both tabs live in the SportsBetting sheet (log_picks.SHEETS["live"]).

Picks 2.0 (header row 1, data from row 2):
  A ID  B Received  C Kickoff (PHT)  D Status (formula)  E Sport  F Country  G League  H Event
  I Market  J Min odds  K Score  L Result  M Batch  N Note
"""
import difflib
import sys
from datetime import datetime, timedelta

import log_picks
import vocab
from inspect_sheet import READONLY, READWRITE, client

PICKS_TAB = "Picks 2.0"
OPEN_TAB = "Open picks 2.0"
SEED_TAB = "Selections 7 Dec"
HEADER = ["ID", "Received", "Kickoff (PHT)", "Status", "Sport", "Country", "League", "Event",
          "Market", "Min odds", "Score", "Result", "Batch", "Note"]
P = f"'{PICKS_TAB}'!"
STATUS = ('=ARRAYFORMULA(IF(A2:A="",,IF(TRIM(L2:L)<>"","Settled",IF(C2:C="","No kickoff",'
          'IF(C2:C+2.5/24<NOW(),"Needs result",IF(C2:C<NOW(),"In play","Upcoming"))))))')
OPEN_HEADER = ["Kickoff (PHT)", "Sport", "League", "Event", "Market", "Min odds", "Status", "ID"]
OPEN = (f'=IFERROR(SORT(FILTER({{{P}C2:C,{P}E2:E,{P}G2:G,{P}H2:H,{P}I2:I,{P}J2:J,{P}D2:D,{P}A2:A}},'
        f'({P}D2:D="Upcoming")+({P}D2:D="In play")+({P}D2:D="No kickoff")),1,TRUE,4,TRUE),"No open picks")')
EXTRA_SPORT = {"Thai League 1": "Football", "U23 Liga Next Gen": "Football"}  # seed leagues missing from Vocab
EPOCH = datetime(1899, 12, 30)
DT_FORMAT = {"numberFormat": {"type": "DATE_TIME", "pattern": "yyyy-mm-dd hh:mm"}}
STATUS_COLOURS = {  # same as Sheet1
    "No kickoff": ({"red": 0.949, "green": 0.949, "blue": 0.949}, {"red": 0.4, "green": 0.4, "blue": 0.4}),
    "In play": ({"red": 1, "green": 0.949, "blue": 0.8}, {"red": 0.549, "green": 0.4, "blue": 0}),
    "Needs result": ({"red": 0.988, "green": 0.847, "blue": 0.847}, {"red": 0.698, "green": 0.047, "blue": 0.047}),
}


def serial(text):
    return (datetime.strptime(text.strip(), "%Y-%m-%d %H:%M") - EPOCH).total_seconds() / 86400


def sport_of(country, league, v, sheet1_sport):
    if country in v["tennis_tours"]:
        return "Tennis"
    league = v["league_aliases"].get(league, league)
    return v["league_sport"].get(league) or sheet1_sport.get(league) or EXTRA_SPORT.get(league, "")


def seed_rows(sel, v, sheet1_sport):
    """'Selections 7 Dec' rows -> (Picks 2.0 rows without Status, checks). Sorted by kickoff, then event."""
    rows, checks = [], []
    for r in sel:
        r = (r + [""] * 10)[:10]
        kick, fs_status, score, result, country, league, event, market, odds, batch = [c.strip() for c in r]
        if not event:
            continue
        sport = sport_of(country, league, v, sheet1_sport)
        if not sport:
            checks.append(f"CHECK no sport for league {league!r} ({country}) - left blank: {event}")
        note = fs_status if fs_status not in ("", "Upcoming", "Finished") else ""
        rows.append(["", serial(kick) if kick else "", sport, country, league, event, market,
                     float(odds) if odds else "", score, result, batch, note])
    rows.sort(key=lambda x: (x[1] == "", x[1] or 0, x[5]))  # row = Received, Kickoff, Sport, ...
    return [[f"P-{i:04d}", *r] for i, r in enumerate(rows, start=1)], checks


def fmt_requests(picks_id, open_id):
    def col(sid, c, start=1):
        return {"sheetId": sid, "startRowIndex": start, "startColumnIndex": c, "endColumnIndex": c + 1}
    reqs = [{"repeatCell": {"range": col(picks_id, 2), "cell": {"userEnteredFormat": DT_FORMAT},
                            "fields": "userEnteredFormat.numberFormat"}},
            {"repeatCell": {"range": col(open_id, 0), "cell": {"userEnteredFormat": DT_FORMAT},
                            "fields": "userEnteredFormat.numberFormat"}}]
    for sid in (picks_id, open_id):
        reqs.append({"repeatCell": {"range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1},
                                    "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                                    "fields": "userEnteredFormat.textFormat.bold"}})
        reqs.append({"updateSheetProperties": {"properties": {"sheetId": sid, "gridProperties": {"frozenRowCount": 1}},
                                               "fields": "gridProperties.frozenRowCount"}})
    for sid, c in ((picks_id, 3), (open_id, 6)):
        for i, (text, (bg, fg)) in enumerate(STATUS_COLOURS.items()):
            reqs.append({"addConditionalFormatRule": {"index": i, "rule": {"ranges": [col(sid, c)], "booleanRule": {
                "condition": {"type": "TEXT_EQ", "values": [{"userEnteredValue": text}]},
                "format": {"backgroundColor": bg, "textFormat": {"foregroundColor": fg, "bold": True}}}}}})
    return reqs


def setup(apply):
    book = client(READWRITE if apply else READONLY).open_by_key(log_picks.SHEETS["live"])
    titles = [w.title for w in book.worksheets()]
    for t in (PICKS_TAB, OPEN_TAB):
        if t in titles:
            raise SystemExit(f"PROBLEM tab {t!r} already exists - nothing written")
    sel = book.worksheet(SEED_TAB).get_all_values()[1:]
    s1 = book.worksheet("Sheet1").get_all_values()[2:]
    sheet1_sport = {r[4]: r[2] for r in s1 if len(r) > 4 and r[2] and r[4]}
    rows, checks = seed_rows(sel, vocab.load(), sheet1_sport)

    print(f"{'APPLY' if apply else 'DRY RUN'}: new tabs {PICKS_TAB!r} + {OPEN_TAB!r} in {book.title}")
    print(f"seed from {SEED_TAB!r}: {len(rows)} picks -> {rows[0][0]}..{rows[-1][0]}" if rows else "seed: none")
    for r in rows[:5] + [["..."]] + rows[-3:]:
        print("  ", r)
    for c in checks:
        print(c)
    if not apply:
        print("dry run only; add --apply to write")
        return

    picks = book.add_worksheet(PICKS_TAB, rows=max(1000, len(rows) + 200), cols=len(HEADER), index=0)
    opn = book.add_worksheet(OPEN_TAB, rows=1000, cols=len(OPEN_HEADER), index=1)
    picks.update(range_name="A1", values=[HEADER], value_input_option="RAW")
    if rows:
        n = len(rows) + 1
        picks.update(range_name=f"A2:C{n}", values=[r[:3] for r in rows], value_input_option="RAW")
        picks.update(range_name=f"E2:N{n}", values=[r[3:] for r in rows], value_input_option="RAW")
    picks.update(range_name="D2", values=[[STATUS]], value_input_option="USER_ENTERED")
    opn.update(range_name="A1", values=[OPEN_HEADER], value_input_option="RAW")
    opn.update(range_name="A2", values=[[OPEN]], value_input_option="USER_ENTERED")
    book.batch_update({"requests": fmt_requests(picks.id, opn.id)})
    print(f"written: {PICKS_TAB} rows 2-{len(rows) + 1} ({len(rows)} picks), Status formula D2, {OPEN_TAB} view A2")


def key(event, market):
    return f"{log_picks.norm(event)}|{log_picks.norm(market)}"


def parse_time(s, what):
    datetime.strptime(s, "%Y-%m-%d %H:%M")  # raises ValueError
    return serial(s)


def plan(picks, existing, v, received="", batch=""):
    """picks: TSV rows. existing: Picks 2.0 data rows (from row 2). Pure: no I/O.
    Returns (new rows A..N with Status blank, duplicates [(line, id, text)], problems [(line, msg)], checks [(line, msg)])."""
    new, dups, problems, checks = [], [], [], []
    seen, events, next_id = {}, {}, 1
    for r in existing:
        if r and r[0].startswith("P-"):
            next_id = max(next_id, int(r[0][2:]) + 1)
            seen[key(r[7], r[8])] = r[0]
            events[log_picks.norm(r[7])] = r[7]
    for n, p in enumerate(picks, start=1):
        p = [c.strip() for c in p] + [""] * (7 - len(p))
        country, league, event, market, odds_s, ko_s, rec_s = p[:7]
        try:
            legs = log_picks.expand_ladder(market, odds_s)
        except ValueError as e:
            problems.append((n, f"{event} {market}: {e}"))
            continue
        msgs = []
        if " vs " not in event:
            msgs.append(f"can't split teams in {event!r} (expected 'Home vs Away')")
        sport = sport_of(country, league, v, {})
        if not sport:
            msgs.append(f"unknown league {league!r} ({country}): add a league sport / alias to Vocab (ask Paolo the sport)")
        ko = rec = ""
        try:
            ko = parse_time(ko_s, "kickoff") if ko_s else ""
        except ValueError:
            msgs.append(f"kickoff {ko_s!r} not 'YYYY-MM-DD HH:MM'")
        try:
            rec = parse_time(rec_s or received, "received") if (rec_s or received) else ""
        except ValueError:
            msgs.append(f"received {(rec_s or received)!r} not 'YYYY-MM-DD HH:MM'")
        if msgs:
            problems += [(n, f"{event} {market}: {m}") for m in msgs]
            continue
        ne = log_picks.norm(event)
        if ne not in events:
            close = difflib.get_close_matches(ne, list(events), n=1, cutoff=0.85)
            if close:
                checks.append((n, f"new event {event!r} looks like existing {events[close[0]]!r}: same match?"))
        for text, o in legs:
            try:
                odds = float(o)
                if odds <= 1:
                    raise ValueError
            except ValueError:
                problems.append((n, f"{event} {text}: odds {o!r} must be a number above 1"))
                continue
            k = key(event, text)
            if k in seen:
                dups.append((n, seen[k], f"{event} {text}"))
                continue
            rid = f"P-{next_id:04d}"
            next_id += 1
            seen[k] = "this batch"
            events.setdefault(ne, event)
            new.append([rid, rec, ko, "", sport, country, league, event, text, odds, "", "", batch, ""])
    return new, dups, problems, checks


def log(argv):
    path = argv[0]
    apply = "--apply" in argv
    received = arg(argv, "--received")
    batch = arg(argv, "--batch") or f"Tips {datetime.now(vocab.PHT):%d %b %H:%M}"
    picks = log_picks.read_tsv(path)
    book = client(READWRITE if apply else READONLY).open_by_key(log_picks.SHEETS["live"])
    ws = book.worksheet(PICKS_TAB)
    existing = ws.get_all_values()[1:]
    new, dups, problems, checks = plan(picks, existing, vocab.load(), received, batch)
    print(f"[{book.title} / {PICKS_TAB}] {'APPLY' if apply else 'dry run'}: {len(new)} new, "
          f"{len(dups)} already logged, {len(problems)} problems, {len(checks)} checks")
    for n, m in problems:
        print(f"  PROBLEM line {n}: {m}")
    for n, m in checks:
        print(f"  CHECK   line {n}: {m}")
    for n, rid, text in dups:
        print(f"  skip    line {n}: {text}  (already {rid})")
    for r in new:
        ko = (EPOCH + timedelta(days=r[2])).strftime("%a %d %b %H:%M") if r[2] != "" else "no kickoff"
        rec = (EPOCH + timedelta(days=r[1])).strftime("%d %b %H:%M") if r[1] != "" else "-"
        print(f"  new     {r[0]}  {r[4]:10s} {r[6]} | {r[7]} | {r[8]} @ {r[9]:g}  (kickoff {ko}; received {rec})")
    if not apply:
        return
    if problems:
        sys.exit("not applying: fix the problems above first")
    if not new:
        print("nothing to write")
        return
    last = max((i for i, r in enumerate(existing) if r and r[0]), default=-1)
    start = last + 3  # existing[0] is sheet row 2
    end = start + len(new) - 1
    if ws.row_count < end:
        ws.add_rows(end - ws.row_count + 200)
    ws.update(range_name=f"A{start}:C{end}", values=[r[:3] for r in new], value_input_option="RAW")
    ws.update(range_name=f"E{start}:N{end}", values=[r[4:] for r in new], value_input_option="RAW")
    print(f"written to {PICKS_TAB} rows {start}-{end}: {new[0][0]}..{new[-1][0]}")


def arg(argv, flag):
    return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else ""


def main(argv):
    if argv[:1] == ["setup"]:
        setup("--apply" in argv)
    elif argv[:1] == ["log"] and len(argv) > 1:
        log(argv[1:])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
