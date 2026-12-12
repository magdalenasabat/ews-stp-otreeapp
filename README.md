# Social Tipping-Point Consensus Experiment

An online, real-time group decision-making experiment built in **oTree 6** (`otree==6.0.15`).
Internally titled *"Early Warning Signals in Social Tipping Points"*; participants experience
it as a **product-launch board game**. Participants repeatedly vote, in a group, for one of two
products to "launch"; a hidden set of algorithmically controlled agents ("bots") manipulates the
apparent majority to study whether and when people abandon an emerging consensus and follow a
manufactured counter-majority.

This document describes what the software does, every parameter you can change, and how to run
it. **Every exported data field is documented separately in [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md).**

---

## 1. Repository layout

The experiment is one oTree session made of seven apps run in sequence:

| App | Rounds | Role |
|---|---|---|
| `Intro` | 1 | Landing/decline, cover story, sound check, timed practice, instructions, comprehension check, waiting room. |
| `Game1` | 24 | First "board meeting". Fixed product pair **Tao vs Eta**. |
| `Game2`–`Game5` | 24 each | Four further meetings; product pairs drawn from a per-session shuffle of `PRODUCT_PAIRS`. |
| `Exit` | 1 | Total-earnings summary, hand-off to an external Qualtrics questionnaire, and the Prolific redirect sinks. |

Shared, experiment-wide constants live in **`experiment_config.py`** (project root); oTree
platform settings live in **`settings.py`**. `Game2`–`Game5` are near-identical copies of `Game1`
adapted for a generic two-option pair (`chose_a`/`chose_b` instead of `chose_tao`/`chose_eta`).

---

## 2. Progression (what a participant sees)

**Intro** (`page_sequence`: Welcome → BasicIntro → SoundCheck → Training → GameInstructions →
TestingUnderstanding → UnderstandGame → [ReadAgain] → GameStart → WaitingPage):

1. **Welcome** — study is a real-time group task; bonus up to **£2.50**; the onboarding phase is
   capped at **8 min** (a live countdown banner appears on every instruction page; if it expires
   the participant is forced straight onto the wait page). A red **"I don't want to participate"**
   button sets `withdrew=1` and routes the participant out with no data collected. No name/identity
   is collected anywhere.
2. **BasicIntro** — cover story ("hired as a secretary…").
3. **SoundCheck** — plays two test tones; participant confirms audio (audio cues mark round onsets).
4. **Training** — timed practice: each trial shows a two-option vote distribution; participant
   presses **1** (left) / **0** (right) within **5 s** to report the current majority, preceded by a
   fixation cross. Uses filler product names. Passes after seeing all items **and** producing
   **4 consecutive** correct, in-time responses.
5. **GameInstructions** — the payoff table, the share rule, the GC→£ conversion, and a worked example.
6. **TestingUnderstanding** — 5 true/false comprehension items, shown one at a time with feedback.
7. **UnderstandGame** — "ready to start" vs "read again" (the latter re-shows the instructions once).
8. **GameStart** — final primer (response mapping, consensus rule).
9. **WaitingPage** — waiting room; live count of players present (**bots are silently folded into
   the count**), auto-reloading every 5 s until the group is assembled.

**Games 1–5** — each is up to 24 rounds. Games 2–5 open with a short **GameNIntro** ("new board
meeting…") and a **StartWaitPage**. Every round runs as a client-driven sequence: (round 1 only)
a pre-round countdown + "get ready"; (rounds > 1) the previous round's vote-distribution donut; a
fixation cross; then the choice screen with the two products as **1/0** buttons and a **5-second**
deadline. Each meeting ends with a **GameOver** results screen (outcome, winning product, revenue,
the participant's shares/earnings, final-round vote donut).

**Exit** (`page_sequence`: TimeoutExit → FinalResults → InfoQuestions → PostWithdraw): completers
see **FinalResults** (cumulative GC ≈ £ across all five meetings) then **InfoQuestions**, which
hands off to a **Qualtrics** questionnaire. Dropped and declined participants are routed to
terminal Prolific-redirect pages (see §3.5).

---

## 3. Core mechanics

### 3.1 A round

Client-side timing is captured with `performance.now()` and RAF-confirmed stimulus onset. The
in-page 5-s deadline is authoritative; a response after it (or a backgrounded tab) is recorded as a
**timeout**. On timeout the page shows "Too late…" for `FEEDBACK_SUBMIT_DELAY_MS` (3 s), then
submits. The response-side ↔ product mapping is randomised **once per game** and held fixed for that
game (`participant.vars['tao_side']` / `['a_side_g3']`…).

### 3.2 Consensus and game end

After every round, on the group `ResultsWaitPage`, the server runs (in order): `resolve_timeouts`,
`total_players`, `payoff_decrease`, `chosen_option`, `apply_bots`, `record_shown_pct`,
`same_choice`. A meeting ends the moment **every counted vote goes to a single product** — i.e.
`same_choice` finds the summed tally (real `tally_*` + `bot_votes_*`) equals 0 or `n_active` — by
setting `session.vars['<game>_max_rounds']` to the current round. `n_active` = counted real players
+ bots.

Two distinct vote records per player (this matters for analysis):
* **`chose_*`** — a *genuine on-time vote*; drives the **share/payment** split. `0` for anyone who
  didn't actually click in time.
* **`tally_*`** — the vote *as counted in the chart and the consensus test*. Equals `chose_*` for a
  genuine vote; for a missed deadline or a departed player it is the **assigned majority** (earns
  nothing). Both `0` only for a consent-withdrawal.

### 3.3 The bot majority manipulation (`apply_bots`)

A fixed fraction (`BOT_FRACTION`, default 25 %, min 1) of the group are bots, fixed at session
creation (`n_bots_initial`) and presented indistinguishably from humans. Each round their aggregate
votes (`bot_votes_tao`/`bot_votes_eta`, or `_a`/`_b`) are computed to steer apparent consensus:

```
n = n_bots
real_x, real_y = genuine on-time votes for each option this round
strategy, minority = carried forward from player-1's previous rounds

if strategy == 0:                      # STAGE 1 — amplify the human majority
    if real tied:      split bots ~evenly
    else:              n-1 bots vote with the majority, 1 bot dissents
    if combined (real+bot) minority <= 1:   # BREAK ROUND
        strategy = 1
        minority = the option that is the near-singleton
        all n bots swing to `minority`
else:                                  # STAGE 2 — cascade
    strategy = 2
    all n bots vote unanimously for `minority`   (every remaining round)
```

Interpretation: bots first make one product look near-unanimous (majority + a single dissenter);
once near-consensus is reached they flip **en masse** to the previously-minority product and push it
unanimously thereafter, testing whether participants follow the manufactured counter-majority. The
stage/target are stored on **player 1's row only** (`bot_strategy`, `minority_option`) and re-derived
each round from `player-1.in_previous_rounds()`.

### 3.4 Payoff and money

Consensus at round *r* generates **revenue** in Game Currency (GC): a linear schedule
`STARTING_GC − PAYOFF_DECREMENT_PER_ROUND × (r − 1)` = **240, 235, … , 125** (round 24); **0** if no
consensus in 24 rounds. Defined once in `revenue_for_round()` and used by both gameplay
(`Group.payoff_decrease`, stored one round ahead in `payoff_left`) and the instructions.

A player earns one **share** each round they vote for the eventually-launched product. Revenue is
split by cumulative shares: `player_gc = (your winning-product shares / total winning-product shares)
× revenue`. GC converts to a £ bonus at a **group-size-dependent rate**
`pounds_per_gc(N) = MAX_POUNDS_PER_GAME × N / STARTING_GC` (= N/480, N = non-withdrew reals + bots),
calibrated so a round-1 unanimous consensus with equal shares pays exactly **£0.50 per meeting**
(≈ £2.50 across five). The conversion is **linear and uncapped** — a player who backs the winner more
than others can exceed £0.50. Per-game and running totals are stored on the game rows (`game_gc`,
`game_pounds`, `game_rate`, `cumulative_gc`, `cumulative_pounds`) and paid as a **Prolific bonus**;
oTree's own payoff system is not used.

> Note (design property, not a bug): because the GC schedule is linear while the £ rate scales with
> N, the round that individually maximises earnings moves later as the group grows. This was a
> deliberate choice; keep it in mind when interpreting behaviour across group sizes.

### 3.5 Timeouts, misses and dropout

* A **missed deadline** (late click, or a closed/idle browser caught by the server-side
  `trial_server_timeout_s`) is recorded (`timed_out=True`, `timeout_resolution='majority_vote'`),
  earns **no shares** (`chose_*=0`), but is counted as the **majority** in the chart and consensus
  (`tally_*`). A running per-game counter (`game_timeouts`) increments.
* **4 misses in a game** → the participant is removed from that game (`left_game`,
  `timeout_resolution='left_game'`) but keeps being counted as a majority vote so the group never
  shrinks. They see a timed **TimeoutWarning** page: respond → forwarded to the next game; let it
  expire → `dropped_out=True`, removed from the study (with the base fee retained → `TimeoutExit` →
  Prolific completion).
* **Declined** at Welcome (`withdrew`) → every later page is skipped → terminal `PostWithdraw` →
  Prolific no-submission.
* Group size is held constant within a game so no dropout can stall the group or shift the displayed
  distribution. Reliable closed-browser handling requires the **prodserver** timeout worker (§5).

The three exit types use distinct Prolific completion codes (`prolific_completion_url`,
`prolific_dropped_url`, `prolific_declined_url` in `settings.py`).

---

## 4. Configurable parameters

### 4.1 `experiment_config.py` — experiment logic (single source of truth)

Editing these propagates to all five games and the training block. **Restart the oTree process**
after changing them (Constants are read at session creation).

**`Timing` class (milliseconds)**

| Constant | Default | Controls |
|---|---|---|
| `COUNTDOWN_DURATION_MS` | 60000 | Pre-round countdown on **round 1 of Game 1**. |
| `COUNTDOWN_LATER_GAMES_MS` | 10000 | Pre-round countdown on **round 1 of Games 2–5** (shorter; participants are warmed up). Also feeds the server timeout so it matches the real page length. |
| `RESPONSE_DEADLINE_MS` | 5000 | The choice-window deadline (also used in training). |
| `READY_DURATION_MS` | 1000 | "Get ready…" flash (round 1). |
| `FIXATION_ROUND1_MS` | 1000 | Fixation-cross duration on round 1. |
| `FIXATION_MIN_MS` / `FIXATION_MAX_MS` | 500 / 1000 | Jittered fixation (and training ITI) for rounds > 1. |
| `FEEDBACK_SUBMIT_DELAY_MS` | 3000 | "Too late" feedback shown before a timed-out page auto-submits. |
| `RESULTS_DURATION_MS` | 3000 | Legacy — results and choice now render together; passed to the client but largely unused. |

**Experiment-wide**

| Constant | Default | Controls |
|---|---|---|
| `NUM_ROUNDS` | 24 | Max rounds per meeting (all five games). |
| `INSTRUCTION_TIME_LIMIT_S` | 480 | Global budget for the whole instruction phase; on expiry the participant is forced onto the wait page. |
| `SERVER_TIMEOUT_BUFFER_S` | 5 | Safety margin added to each Trial's server-side auto-submit timeout. Also the *extra* time the group waits at a wait page when a member's browser is closed — keep small, but large enough to avoid marking a slow-but-present player as a miss. |
| `BETWEEN_GAME_AUTOADVANCE_S` | 30 | Auto-advance timeout for the between-game results / next-game-intro pages. |
| `BOT_FRACTION` | 0.25 | Fraction of the group made into bots (rounded, min 1); fixes `n_bots_initial` at session creation. |
| `PRODUCT_PAIRS` | Phi/Rho, Gamma/Delta, Chi/Mu, Kappa/Lambda | The four pairs for Games 2–5, shuffled per session. (Game 1 is hard-coded Tao/Eta.) |
| `STARTING_GC` | 240 | Round-1 consensus revenue (top of the linear schedule) and the £-rate denominator. |
| `PAYOFF_DECREMENT_PER_ROUND` | 5 | GC lost per later round of consensus (240 → 125). |
| `MAX_POUNDS_PER_GAME` | 0.5 | £ calibration anchor: round-1 equal-share consensus pays this per meeting. |
| `DROPPED_PAGE_TIMEOUT_S` | 12 | **Currently unused** (legacy; the dropped-player page has no server timeout). |

Derived helpers (change behaviour only via the constants above): `revenue_for_round`,
`pounds_per_gc`, `pounds_for_game`, `pounds_per_gc_display`, `trial_server_timeout_s`.

### 4.2 `settings.py` — oTree platform

| Setting | Default | Notes |
|---|---|---|
| `SESSION_CONFIGS` | `full_experiment`, `games_only`, `exit_only` | See §5. `num_demo_participants` = 3 / 3 / 1. |
| `ROOMS` | `live_room` | One open room (no participant-label file) for live recruitment. |
| `prolific_completion_url` | `…/complete?cc=C1IQ3UTM` | Normal completion (used by the external flow). |
| `prolific_dropped_url` | `…/complete?cc=CZ6I7Z5A` | Removed for missed deadlines (`Exit.TimeoutExit`). |
| `prolific_declined_url` | `…/complete?cc=C1GHBQVS` | Declined at Welcome (`Exit.PostWithdraw`). |
| `real_world_currency_per_point` | 1 | **Required by oTree but unused** — payment is via Prolific, not oTree payoff. |
| `participation_fee` | 0 | **Required by oTree but unused** — base pay is via Prolific. |
| `REAL_WORLD_CURRENCY_CODE` | `GBP` | Display currency. |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `social-tipping` / env | Admin login. Username fixed in `settings.py`; password only from `OTREE_ADMIN_PASSWORD`. |

**Other editable strings not in settings:** the post-game **Qualtrics URL** is hard-coded in
`Exit/pages.py` (`InfoQuestions`); `Game2/models.py` still carries vestigial `OPTION_A='Alpha'` /
`OPTION_B='Beta'` constants that the live path ignores (it reads `PRODUCT_PAIRS`).

---

## 5. Running and deploying

**Install & database**

```bash
pip install -r requirements.txt      # otree==6.0.15
otree resetdb                        # required after ANY model field change
```

**Local development**

```bash
otree devserver                      # http://localhost:8000  (admin user: social-tipping; password: OTREE_ADMIN_PASSWORD, dev fallback dev-only-password)
```
Then open the admin, create a session from a config, and use the participant links.

**Session configs**
* `full_experiment` — Intro → Game1–5 → Exit (the real study).
* `games_only` — Game1–5 (task without onboarding/exit; for piloting).
* `exit_only` — Exit alone (for testing the questionnaire hand-off).

**Live recruitment (Prolific + Qualtrics)**
* Create the session in the **`live_room`** room; participants join via the room URL. Set the
  session's participant count to your recruited N when you create it.
* Prolific `PROLIFIC_PID` is appended to the completion redirect for dropped participants; the three
  completion codes above route the three exit types.
* The post-game survey is external (Qualtrics,
  `https://leidenuniv.eu.qualtrics.com/jfe/form/SV_eYfzQmcAUKjjhzg`); `InfoQuestions` forwards the
  participant's anonymised `participant.label` to it as `?participant_label=…`. The survey must
  capture `participant_label` as an embedded-data field.

**Production — use `prodserver`, not `devserver`, for real sessions:**

```bash
otree prodserver
```
Only `prodserver` runs oTree's **timeout worker**, which is what auto-advances a **closed/idle
browser** through its Trial (converting it into the missed-deadline flow). On `devserver` a closed
browser can stall the group indefinitely.

**Required environment variables in production** (the server refuses to start without the first
one when `OTREE_PRODUCTION` is set — there is no fallback in `settings.py`):

| Variable | Why |
|---|---|
| `OTREE_ADMIN_PASSWORD` | Admin password for user `social-tipping` (the admin sees bots, session vars and all data). |
| `OTREE_SECRET_KEY` | *Optional.* Session signing; overrides the fixed key in `settings.py`. |
| `OTREE_PRODUCTION=1` | **`prodserver` does not set this by itself.** Without it oTree runs in debug mode and prints a *Debug info* panel (template variables, round/game counters) at the bottom of every participant page. |

### 5.1 What participants' browsers can see (bot-proofing)

Automated participants (scripts, LLM browser agents) can read everything sent to the browser. The
code is set up so that this material does not reveal the study's structure:

* **Neutral URLs.** App URL tokens are `a4` (Intro), `k7` `m3` `q9` `r2` `x5` (Game1–5), `h6` (Exit)
  (`name_in_url` in each `models.py`). Page classes that appear in URLs have neutral names:
  `Step` (was Trial), `Sync` (ResultsWaitPage), `Sync0` (StartWaitPage), `Notice` (TimeoutWarning),
  `Summary` (GameOver / Game*Over / FinalResults), `Info` (Game*Intro / InfoQuestions), `Leave`
  (TimeoutExit), `Done` (PostWithdraw). Templates keep their original file names (`template_name`).
  Note: the *page-times* export and `participant._current_page_name` use the new names; the
  per-app data columns are unchanged (they use the app module name).
* **No comments reach the browser.** Comments inside templates are written as `{# … #}` (stripped by
  oTree before sending), including inside `<script>`/`<style>`. Do not add `//`, `/* */` or
  `<!-- -->` comments to templates. `_static/` files are served publicly without login, so
  `_static/global/wrapper.html` carries no comments at all (its documentation is here: it hosts the
  study in a same-origin iframe and owns the AudioContext so countdown beeps play on every browser).
* **Opaque form payload.** Trial, Training and SoundCheck submit one hidden field `p` (base64 JSON
  with one-letter keys) instead of one named input per measure. `client_payload.py` holds the key →
  field mapping and copies values into the original model fields in `before_next_page`, then clears
  `p`. To add a measure: add the model field, a key in `client_payload.py`, and `setVal('<key>', …)`
  in the template.
* **Comprehension check answers are server-side.** `TestingUnderstanding` sends the clicked label via
  `liveSend`; `Intro/pages.py` (`ANSWER_KEY`, `live_method`) stores `und1..5` and returns the
  verdict + explanation. The page source contains no correct answers.
* **Trial responses are validated server-side** (`sanitize_trial_response`): a choice that is not one
  of the two products shown, or an RT outside `[0, RESPONSE_DEADLINE_MS]`, is treated as a missed
  deadline.

Still visible by necessity: the task text itself, timing values inside the page JS, oTree's page
index in the URL (`/p/<code>/<app>/<Page>/<index>`), and the Prolific *declined* / *dropped* codes on
the pages that redirect to them (the *completion* code is only ever given by Qualtrics).

### 5.2 Mouse-movement medians

Every regular page (not the keyboard-driven Trial `Step` pages, not wait pages) measures mouse
movement in the browser and the server keeps **two numbers per participant**, exported as
`participant.mouse_path_median` (median pointer travel per page, in window diagonals) and
`participant.mouse_events_median` (median mouse-move events per page). Per-page values are not
exported (they are kept only in the internal `participant.vars['_mouse_pages']` to compute the median).
Implementation: script at the end of `_templates/global/Page.html` (hidden field `m`), page mixin
in `mouse_tracking.py` (applied in each app's `pages.py` with `Page = with_mouse_tracking(Page)`;
a page opts out with `track_mouse = False`). Medians update after every page, so dropouts have a
value too. Pages left without submitting (Exit `Info` → Qualtrics, `Leave`, `Done`) cannot
contribute; touch/pen input is ignored.

Decide (and ideally preregister) how these medians will be used before looking at the data, and
mention mouse tracking in the consent/information text.

### 5.3 Cognitive traps (Qualtrics)

The AI-agent cognitive traps (Affonso 2026, *JCR* 53(3)) are run in the **Qualtrics** survey, not
in oTree. Take the exact stimuli, wording and answer key from the paper's materials
(https://osf.io/f2jhx/, web appendix B, Cognitive Trap Repository) and preregister the trap set and
failure threshold. Qualtrics also offers reCAPTCHA and (via Prolific) authenticity checks.

---

## 6. Data

See **[`DATA_DICTIONARY.md`](DATA_DICTIONARY.md)** for every exported column, organised per app,
with how the CSVs are structured (one row per participant per round; group fields; the note that
bots are not rows).
