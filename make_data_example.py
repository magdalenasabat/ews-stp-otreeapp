#!/usr/bin/env python3
"""
Build a worked example of a tidy, shareable behavioural dataset in ./data_example/

It (1) synthesises small, realistic RAW exports — the oTree task data plus the two
Qualtrics surveys (IN = consent + Prolific ID, OUT = questionnaires) — including
some declines and drop-outs, then (2) runs the real processing pipeline on them:

    raw exports  ->  link on Prolific ID  ->  assign anonymous IDs (PII split out)
                 ->  sessions.csv / participants.csv / trials.csv (+ codebook, README)

To use YOUR data instead of the synthetic example: set USE_SYNTHETIC = False, drop
your three exports into data_example/data/raw/ under the RAW_* filenames, and adjust
the QUALTRICS COLUMN MAP near the top to match your survey column headers. The oTree
reader already matches this experiment's fields.

Standard library only — run:  python make_data_example.py
"""

import csv
import os
import random
from datetime import datetime, timedelta

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_example")
USE_SYNTHETIC = True          # False -> read real files from data/raw/ instead of generating
SEED = 42

# ---- RAW filenames (put your real exports here under these names) ---------------
RAW_OTREE = "otree_task_long.csv"     # one row per participant x app x round
RAW_IN    = "qualtrics_in.csv"        # consent survey: Prolific ID + consent
RAW_OUT   = "qualtrics_out.csv"       # post-game questionnaire

# ---- QUALTRICS COLUMN MAP (edit to match your exports) --------------------------
IN_PROLIFIC_COL   = "PROLIFIC_PID"
IN_CONSENT_COL    = "consent"         # 1 = consented
IN_TIME_COL       = "StartDate"
OUT_PROLIFIC_COL  = "participant_label"   # oTree forwards participant.label (= Prolific ID)
OUT_FINISHED_COL  = "Finished"        # keep only Finished == 1
OUT_ITEMS         = ["age", "gender", "conformity_score", "clarity_rating"]

GAMES = ["Game1", "Game2", "Game3", "Game4", "Game5"]
GREEK_PAIRS = [["Phi", "Rho"], ["Gamma", "Delta"], ["Chi", "Mu"], ["Kappa", "Lambda"]]


# =================================================================================
# 0. Folder structure
# =================================================================================
def make_dirs():
    for sub in ("data/raw", "data/processed", "code", "docs", "materials", "private"):
        os.makedirs(os.path.join(ROOT, sub), exist_ok=True)


def w(relpath, rows, fieldnames):
    """Write a list-of-dicts to a CSV under data_example/."""
    path = os.path.join(ROOT, relpath)
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=fieldnames)
        wr.writeheader()
        for r in rows:
            wr.writerow(r)
    return path


def read(relpath):
    path = os.path.join(ROOT, relpath)
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# =================================================================================
# 1. Synthesise RAW exports (illustrative — NOT a simulation of the manipulation)
# =================================================================================
def synthesise_raw():
    rng = random.Random(SEED)
    base = datetime(2026, 3, 2, 10, 0, 0)

    # participants: 2 sessions, mix of completed / dropped-out / declined
    people = []
    pid_n = 1000
    for s in range(1, 3):
        session_code = "sess_%s" % ("abc123" if s == 1 else "def456")
        n_bots = rng.choice([2, 3])
        pair_order = rng.sample(GREEK_PAIRS, len(GREEK_PAIRS))
        for seat in range(1, 7):                      # 6 real participants / session
            pid_n += 1
            status = "completed"
            if seat == 2:
                status = "declined"                   # withdrew on the Welcome page
            elif seat in (5,):
                status = "dropped_out"                # removed for 4 missed rounds
            people.append(dict(
                prolific_id="5f%04dPID" % pid_n,
                otree_code="p%04d" % pid_n,
                session_code=session_code,
                session_num=s, seat=seat, n_bots=n_bots,
                pair_order=pair_order, status=status,
                joined=base + timedelta(minutes=rng.randint(0, 40)),
            ))

    # ---- Qualtrics IN (everyone who registered on Prolific consents here) ----
    in_rows = [{
        IN_PROLIFIC_COL: p["prolific_id"],
        IN_CONSENT_COL: 1,
        IN_TIME_COL: (p["joined"] - timedelta(minutes=2)).isoformat(),
    } for p in people]

    # ---- oTree task data (long: one row per participant x app x round) ----
    otree_rows = []
    for p in people:
        # Intro app row (per-participant onboarding summary)
        otree_rows.append(dict(
            session_code=p["session_code"], participant_code=p["otree_code"],
            participant_label=p["prolific_id"], id_in_group=p["seat"],
            n_bots=p["n_bots"], app="Intro", round_number=1,
            withdrew=1 if p["status"] == "declined" else 0,
            training_passed=("" if p["status"] == "declined" else 1),
            training_mean_rt_ms=("" if p["status"] == "declined" else round(rng.gauss(620, 90), 1)),
            product_pair="", chosen_product="", rt_ms="", timed_out="",
            timeout_resolution="", earned_share="", shown_pct_a="", shown_pct_b="",
            game_gc="", game_pounds="", cumulative_gc="", cumulative_pounds="",
        ))
        if p["status"] == "declined":
            continue

        n_games = 5 if p["status"] == "completed" else rng.randint(1, 3)
        cum_gc = 0.0
        cum_gbp = 0.0
        rate = 0.5 * (6 - 1 + p["n_bots"]) / 240.0      # £/GC ~ N/480 (illustrative)
        for gi, game in enumerate(GAMES[:n_games]):
            pair = ["Tao", "Eta"] if game == "Game1" else p["pair_order"][gi - 1]
            winner = rng.choice(pair)
            consensus_round = rng.randint(3, 11)
            dropped_here = (p["status"] == "dropped_out" and game == GAMES[n_games - 1])
            last_round = min(consensus_round, 4) if dropped_here else consensus_round
            shares = 0
            for rnd in range(1, last_round + 1):
                missed = dropped_here and rnd >= last_round - 1
                if missed:
                    chosen, timed_out, res, rt = winner, 1, "majority_vote", ""
                else:
                    chosen = winner if rng.random() < 0.8 else (pair[0] if winner == pair[1] else pair[1])
                    timed_out, res = 0, ""
                    rt = round(max(180, rng.gauss(700, 140)), 1)
                earned = 1 if (not timed_out and chosen == winner and not dropped_here) else 0
                shares += earned
                pa = rng.randint(45, 92)
                otree_rows.append(dict(
                    session_code=p["session_code"], participant_code=p["otree_code"],
                    participant_label=p["prolific_id"], id_in_group=p["seat"],
                    n_bots=p["n_bots"], app=game, round_number=rnd,
                    withdrew=0, training_passed="", training_mean_rt_ms="",
                    product_pair="%s/%s" % (pair[0], pair[1]),
                    chosen_product=chosen, rt_ms=rt, timed_out=timed_out,
                    timeout_resolution=("dropped_out" if (dropped_here and rnd == last_round) else res),
                    earned_share=earned,
                    shown_pct_a=pa if pair[0] == winner else 100 - pa,
                    shown_pct_b=(100 - pa) if pair[0] == winner else pa,
                    game_gc="", game_pounds="", cumulative_gc="", cumulative_pounds="",
                ))
            # earnings written on the game's final (GameOver) row
            revenue = 240 - 5 * (last_round - 1)
            gc = round(shares / max(1, last_round) * revenue / (6 + p["n_bots"]) * 6, 1)
            gbp = round(gc * rate, 2)
            cum_gc = round(cum_gc + gc, 1)
            cum_gbp = round(cum_gbp + gbp, 2)
            otree_rows[-1].update(game_gc=gc, game_pounds=gbp,
                                  cumulative_gc=cum_gc, cumulative_pounds=cum_gbp)
        p["_completer"] = (p["status"] == "completed")

    # ---- Qualtrics OUT (only completers reach the questionnaire) ----
    out_rows = []
    for p in people:
        if p.get("_completer"):
            out_rows.append({
                OUT_PROLIFIC_COL: p["prolific_id"],
                OUT_FINISHED_COL: 1,
                "age": rng.randint(19, 55),
                "gender": rng.choice(["woman", "man", "non-binary", "prefer not to say"]),
                "conformity_score": round(rng.uniform(1, 5), 2),
                "clarity_rating": rng.randint(1, 7),
            })

    otree_fields = list(otree_rows[0].keys())
    w("data/raw/" + RAW_OTREE, otree_rows, otree_fields)
    w("data/raw/" + RAW_IN, in_rows, [IN_PROLIFIC_COL, IN_CONSENT_COL, IN_TIME_COL])
    w("data/raw/" + RAW_OUT, out_rows,
      [OUT_PROLIFIC_COL, OUT_FINISHED_COL] + OUT_ITEMS)
    print("  raw: %d oTree rows, %d IN, %d OUT" % (len(otree_rows), len(in_rows), len(out_rows)))


# =================================================================================
# 2. Pipeline: link -> de-identify -> tidy tables
# =================================================================================
def build():
    otree = read("data/raw/" + RAW_OTREE)
    survey_in = read("data/raw/" + RAW_IN)
    survey_out = {r[OUT_PROLIFIC_COL]: r for r in read("data/raw/" + RAW_OUT)
                  if str(r.get(OUT_FINISHED_COL, "1")) in ("1", "True", "TRUE")}
    consent = {r[IN_PROLIFIC_COL]: r for r in survey_in}

    # --- 2a. anonymous IDs + linking key (the ONLY file with Prolific IDs) -------
    prolific_ids = sorted({r["participant_label"] for r in otree if r["participant_label"]})
    pid_map = {pid: "P%03d" % (i + 1) for i, pid in enumerate(prolific_ids)}
    sess_codes = sorted({r["session_code"] for r in otree})
    sess_map = {c: "S%02d" % (i + 1) for i, c in enumerate(sess_codes)}
    sess_map_n = {c: i + 1 for i, c in enumerate(sess_codes)}   # numeric session id

    linking = [{
        "participant_id": pid_map[pid],
        "prolific_id": pid,
        "otree_participant_code": next(r["participant_code"] for r in otree
                                       if r["participant_label"] == pid),
        "consented": consent.get(pid, {}).get(IN_CONSENT_COL, ""),
        "consent_time": consent.get(pid, {}).get(IN_TIME_COL, ""),
    } for pid in prolific_ids]
    w("private/linking_key.csv", linking,
      ["participant_id", "prolific_id", "otree_participant_code", "consented", "consent_time"])

    # --- 2b. sessions.csv (one row per session) ----------------------------------
    sessions = []
    for code in sess_codes:
        rows = [r for r in otree if r["session_code"] == code]
        labels = {r["participant_label"] for r in rows}
        sessions.append({
            "session_id": sess_map[code],
            "session_id_n": sess_map_n[code],
            "date": "",  # fill from your session metadata if available
            "n_participants": len(labels),
            "n_bots": rows[0]["n_bots"],
        })
    w("data/processed/sessions.csv", sessions,
      ["session_id", "session_id_n", "date", "n_participants", "n_bots"])

    # --- 2c. participants.csv (one row per participant) --------------------------
    participants = []
    for pid in prolific_ids:
        rows = [r for r in otree if r["participant_label"] == pid]
        intro = next((r for r in rows if r["app"] == "Intro"), {})
        game_rows = [r for r in rows if r["app"].startswith("Game")]
        declined = str(intro.get("withdrew", "0")) == "1"
        dropped = any(r["timeout_resolution"] == "dropped_out" for r in game_rows)
        completed = pid in survey_out
        status = "declined" if declined else ("dropped_out" if dropped else
                                              ("completed" if completed else "incomplete"))
        # latest cumulative earnings across games played
        cum = [r for r in game_rows if r["cumulative_gc"] not in ("", None)]
        total_gc = cum[-1]["cumulative_gc"] if cum else ""
        total_gbp = cum[-1]["cumulative_pounds"] if cum else ""
        out = survey_out.get(pid, {})
        participants.append({
            "participant_id": pid_map[pid],
            "session_id": sess_map[rows[0]["session_code"]],
            "session_id_n": sess_map_n[rows[0]["session_code"]],
            "id_in_group": rows[0]["id_in_group"],
            "status": status,
            "consented": consent.get(pid, {}).get(IN_CONSENT_COL, ""),
            "training_passed": intro.get("training_passed", ""),
            "training_mean_rt_ms": intro.get("training_mean_rt_ms", ""),
            "n_games_played": len({r["app"] for r in game_rows}),
            "total_gc": total_gc,
            "total_pounds": total_gbp,
            "age": out.get("age", ""),
            "gender": out.get("gender", ""),
            "conformity_score": out.get("conformity_score", ""),
            "clarity_rating": out.get("clarity_rating", ""),
        })
    w("data/processed/participants.csv", participants,
      ["participant_id", "session_id", "session_id_n", "id_in_group", "status", "consented",
       "training_passed", "training_mean_rt_ms", "n_games_played",
       "total_gc", "total_pounds", "age", "gender", "conformity_score", "clarity_rating"])

    # --- 2d. trials.csv (LONG: one row per participant x game x round) -----------
    trials = []
    for r in otree:
        if not r["app"].startswith("Game"):
            continue
        trials.append({
            "participant_id": pid_map[r["participant_label"]],
            "session_id": sess_map[r["session_code"]],
            "session_id_n": sess_map_n[r["session_code"]],
            "game": int(r["app"].replace("Game", "")),
            "round": int(r["round_number"]),
            "product_pair": r["product_pair"],
            "chosen_product": r["chosen_product"],
            "rt_ms": r["rt_ms"],
            "timed_out": r["timed_out"],
            "timeout_resolution": r["timeout_resolution"],
            "earned_share": r["earned_share"],
            "shown_pct_a": r["shown_pct_a"],
            "shown_pct_b": r["shown_pct_b"],
        })
    w("data/processed/trials.csv", trials,
      ["participant_id", "session_id", "session_id_n", "game", "round", "product_pair",
       "chosen_product", "rt_ms", "timed_out", "timeout_resolution",
       "earned_share", "shown_pct_a", "shown_pct_b"])

    print("  processed: %d participants, %d trials, %d sessions"
          % (len(participants), len(trials), len(sessions)))
    return participants, trials


# =================================================================================
# 3. Codebook + README
# =================================================================================
def write_docs():
    codebook = [
        ("participants", "participant_id", "string", "Anonymous key; links all tables"),
        ("participants", "session_id", "string", "Session the participant belongs to"),
        ("participants", "session_id_n", "int", "Numeric session id (matches session_id)"),
        ("participants", "status", "string", "completed | dropped_out | declined | incomplete"),
        ("participants", "consented", "int", "1 = consented on the IN survey"),
        ("participants", "training_passed", "int", "1 = reached the practice criterion"),
        ("participants", "n_games_played", "int", "Number of games with >=1 round"),
        ("participants", "total_gc / total_pounds", "float", "Final cumulative earnings"),
        ("participants", "age / gender / conformity_score / clarity_rating", "mixed",
         "From the OUT questionnaire (completers only)"),
        ("trials", "participant_id / session_id", "string", "Foreign keys"),
        ("trials", "session_id_n", "int", "Numeric session id (matches session_id)"),
        ("trials", "game", "int", "1-5 (Game1 = Tao/Eta; 2-5 = shuffled Greek pairs)"),
        ("trials", "round", "int", "Within-game round (game stops at consensus)"),
        ("trials", "chosen_product", "string", "Product endorsed this round"),
        ("trials", "rt_ms", "float", "Reaction time (ms); blank on timeout"),
        ("trials", "timed_out", "int", "1 = no in-time response"),
        ("trials", "timeout_resolution", "string", "'' | majority_vote | left_game | dropped_out | withdrew"),
        ("trials", "earned_share", "int", "1 = vote counted toward the launched product's payout"),
        ("trials", "shown_pct_a / shown_pct_b", "float", "Vote distribution shown to the participant"),
        ("sessions", "session_id", "string", "Anonymous session key"),
        ("sessions", "session_id_n", "int", "Numeric session id (matches session_id)"),
        ("sessions", "n_participants / n_bots", "int", "Real players / hidden algorithmic agents"),
    ]
    w("docs/codebook.csv",
      [{"table": t, "variable": v, "type": ty, "description": d} for t, v, ty, d in codebook],
      ["table", "variable", "type", "description"])

    readme = """# Example dataset — tidy, de-identified, shareable

Generated by `make_data_example.py`. Structure (tidy + relational, keyed on an
anonymous `participant_id`):

    data/raw/         Immutable source exports (oTree + the two Qualtrics surveys).
    data/processed/   Analysis-ready tables, regenerated from raw by the pipeline:
                        sessions.csv      one row per session
                        participants.csv  one row per participant (surveys + summaries)
                        trials.csv        one row per participant x game x round (LONG)
    docs/codebook.csv Variable dictionary.
    private/          NOT FOR SHARING — linking_key.csv maps participant_id <-> Prolific
                      ID and holds consent records. Keep access-controlled; git-ignore it.
    materials/        Task/survey instruments, screenshots (add your own).

Sharing: deposit `data/processed/`, `docs/`, `materials/`, and this README on OSF/
Zenodo with a license (CC-BY / CC0) and DOI. Never upload `private/`. For small
samples consider coarsening demographics (e.g. age bands).

NOTE: the data here is SYNTHETIC and illustrative of the *structure* only.
"""
    with open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme)

    # Protect the PII file from accidental commits.
    with open(os.path.join(ROOT, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("private/\n")


def main():
    random.seed(SEED)
    make_dirs()
    if USE_SYNTHETIC:
        print("Synthesising raw exports ...")
        synthesise_raw()
    else:
        print("Using existing files in data_example/data/raw/ ...")
    print("Building tidy tables ...")
    build()
    write_docs()
    print("Done -> %s" % ROOT)


if __name__ == "__main__":
    main()
