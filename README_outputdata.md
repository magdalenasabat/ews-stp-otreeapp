# Output Data Dictionary — `otree-neutral` Experiment

This document describes every field that appears in the CSV files exported from this oTree experiment. The experiment consists of three sequential apps run in one session: **`thesis_intro`** (onboarding, consent, training), **`thesis_game`** (the main repeated-choice game, up to 24 rounds), and **`thesis_scales`** (post-game questionnaires and demographics).

When you export data from the oTree admin panel you get one CSV file per app (plus an all-apps "wide" file). The sections below follow the same structure.

---

## Table of Contents

1. [Session & participant identifiers (all files)](#1-session--participant-identifiers-all-files)
2. [`thesis_intro` — onboarding, consent, and training](#2-thesis_intro--onboarding-consent-and-training)
3. [`thesis_game` — the main repeated-choice game](#3-thesis_game--the-main-repeated-choice-game)
4. [`thesis_scales` — questionnaires and demographics](#4-thesis_scales--questionnaires-and-demographics)
5. [Key design quirks and non-obvious field patterns](#5-key-design-quirks-and-non-obvious-field-patterns)
6. [Timing architecture reference](#6-timing-architecture-reference)
7. [Exclusion and data-quality checklist](#7-exclusion-and-data-quality-checklist)

---

## 1. Session & Participant Identifiers (all files)

oTree automatically prepends a set of administrative columns to every exported CSV. These appear in every file.

| Field | Type | Description |
|---|---|---|
| `participant.code` | string | Globally unique random token (e.g. `fy3xb8a0`). This is the primary join key across all three app CSVs. |
| `participant.label` | string | Room-based label if a participant-label file was used (e.g. from `_rooms/econ101.txt`). Blank in demo mode. Forwarded to the post-game Qualtrics survey as the `participant_label` URL parameter (`Exit` `InfoQuestions` page), so it is the join key between oTree and the Qualtrics OUT export. |
| `participant.mouse_path_median` | float | Median, over submitted non-trial pages, of the distance the mouse pointer travelled on the page, in units of the browser window diagonal (comparable across screen sizes). Trial (`Step`) pages, wait pages and pages left via link/redirect (Qualtrics hand-off, dropout/decline redirects) are not included. A submitted page without movement counts as 0. Blank if no page was submitted with a value. Touch/pen input is ignored (touch-only participants: 0). See `mouse_tracking.py`. |
| `participant.mouse_events_median` | float | Median number of mouse-move events per page, over the same pages as `mouse_path_median`. Depends on the browser/hardware sampling rate, so compare within device type with care. |
| `participant._is_bot` | bool | True only during automated oTree tests. Filter these rows out before analysis. |
| `participant._index_in_pages` | int | Which page the participant is currently on (or was on when the session closed). Can be used to detect drop-outs — participants who never reached the final page will have a value below the total page count. |
| `participant._max_page_index` | int | Total number of pages in the session sequence (constant within a session configuration). |
| `participant._current_app_name` | string | The app the participant was in when the session closed. |
| `participant._current_page_name` | string | The page name at close time. |
| `participant.time_started` | datetime | Wall-clock time when the participant first loaded a page. UTC. |
| `participant.visited` | bool | True if the participant actually opened the experiment URL. |
| `participant.mturk_worker_id` | string | Unused in lab sessions; left blank. |
| `participant.mturk_assignment_id` | string | Unused. |
| `session.code` | string | Random token identifying the session (all participants who played together share this). |
| `session.is_demo` | bool | True if this was a demo run from the oTree admin interface. |
| `player.id_in_group` | int | Seat number 1–N within the group. This is the primary way to identify confederates (see §5). |
| `player.role` | string | Always blank — no role names were defined in this experiment. |
| `group.id_in_subsession` | int | Which group within the subsession (always 1 here since `players_per_group = None`, meaning everyone is in one group). |
| `subsession.round_number` | int | Round number (1–24 for `thesis_game`; always 1 for the other two apps). |

---

## 2. `thesis_intro` — Onboarding, Consent, and Training

This app runs once per participant. It has `num_rounds = 1`, so there is exactly one row per participant in this CSV. It collects consent, the nickname, comprehension checks, device metadata, and training outcomes.

### 2.1 Consent fields

| Field | Type | Values | Description |
|---|---|---|---|
| `player.consent1` | int | `1` = Yes | "I have read and understood the information." Participants can only proceed if they answer 1. |
| `player.consent2` | int | `1` = Yes | "I know I can stop at any time." |
| `player.consent3` | int | `1` = Yes | Confirmation that data will be anonymised. |
| `player.consent4` | int | `1` = Yes | Confirmation that anonymised data may be shared. |
| `player.optional` | int | `1` = Yes, `0` = No | Optional consent to be contacted for future studies. Not required for participation. |
| `player.full_name` | string | free text | Participant's typed signature. Note: in `BasicIntro.before_next_page()` the code also overwrites `full_name` with the value of `nick_name`, so if a participant typed different values for their legal name and nickname, only the nickname is retained in this column by the time data is exported. |
| `player.date` | string | free text | Date typed by participant at consent. Not validated as a real date. |

### 2.2 Nickname

| Field | Type | Description |
|---|---|---|
| `player.nick_name` | string | The display name the participant chose for themselves. This is stored in `participant.vars['player_name']` after `WaitingPage.after_all_players_arrive()` and then used in `thesis_game` to populate `tao_names` / `eta_names` columns on the round that participant makes their choice. |

### 2.3 Comprehension checks

These are Boolean fields recording whether the participant answered each understanding question correctly. Regular (non-confederate) participants see `und1`–`und5`; confederates see `cund1`–`cund5` (a different, confederate-specific set of questions). Each field is `True` (correct) or `False` (incorrect). There is no record of *how many attempts* it took.

| Fields | Who sees them |
|---|---|
| `player.und1` – `player.und5` | Non-confederates only. Blank for confederates. |
| `player.cund1` – `player.cund5` | Confederates (id_in_group ∈ {3, 5, 9, 13}) only. Blank for regular participants. |
| `player.undRedo` | `True` if the participant chose "I want to read the instructions again" on `UnderstandGame` (they are then shown the `ReadAgain` page, a re-render of the instructions); `False` if they clicked "I am ready to start the game". |

### 2.4 Device and environment metadata

Captured once on the `information` page (the very first page the participant sees). This metadata is stable for the duration of the session — it does not need to be re-captured each round — so it lives here on the intro player record rather than being duplicated 24 times in `thesis_game`.

| Field | Type | Description |
|---|---|---|
| `player.env_captured_iso` | string (ISO 8601) | Wall-clock timestamp (client) at the moment the environment probe ran. |
| `player.env_time_origin_ms` | float | `performance.timeOrigin` at the time of capture (ms since Unix epoch). Together with per-round `page_time_origin_ms`, this can be used to convert per-round `performance.now()` values to absolute wall-clock times. |
| `player.screen_width` | int | `screen.width` in CSS pixels. |
| `player.screen_height` | int | `screen.height` in CSS pixels. |
| `player.window_width` | int | `window.innerWidth` in CSS pixels (viewport, not screen). |
| `player.window_height` | int | `window.innerHeight` in CSS pixels. |
| `player.device_pixel_ratio` | float | `window.devicePixelRatio`. Values > 1 indicate HiDPI/Retina displays. |
| `player.estimated_refresh_hz` | float | Monitor refresh rate estimated from a short `requestAnimationFrame` loop before the first page renders. Typically 60, 90, 120, or 144. Used to contextualise timing jitter — a 60 Hz display has ~16.7 ms frame period, meaning stimulus onsets measured with `rAF` can be up to one frame late. |
| `player.user_agent` | string | Full browser user-agent string. Useful for detecting browser version, mobile vs. desktop. |
| `player.platform` | string | `navigator.platform` (e.g. `"Win32"`, `"MacIntel"`, `"Linux x86_64"`). Deprecated in recent browser versions but still populated by most browsers. |
| `player.os_info` | string | Parsed OS string (e.g. `"Windows 10"`, `"macOS 14"`). Derived from the user-agent. |
| `player.browser_language` | string | `navigator.language` (e.g. `"en-GB"`, `"nl-NL"`). |
| `player.time_zone` | string | IANA time zone name from `Intl.DateTimeFormat().resolvedOptions().timeZone` (e.g. `"Europe/Amsterdam"`). |
| `player.time_zone_offset_min` | int | `new Date().getTimezoneOffset()` in minutes. Note: this is the *negative* of the UTC offset by JS convention (e.g. UTC+2 → −120). |

### 2.5 Training fields

Participants complete a short practice block (up to 2 × 8 trials) before the main game to familiarise themselves with the 3,000 ms response deadline. All summary statistics from training are stored here.

| Field | Type | Description |
|---|---|---|
| `player.training_completed` | bool | `True` if the participant successfully submitted the training page (even if they did not pass the criterion). |
| `player.training_passed_criterion` | bool | `True` if the participant achieved the required streak of 4 consecutive in-time responses (the pass criterion). A participant may proceed to the main game regardless of this value; the criterion is informational and motivational. |
| `player.training_total_trials` | int | Total number of trials shown (including timeouts). Max = 16 (2 blocks × 8 trials). Participants who pass the streak criterion early will have fewer trials. |
| `player.training_timeouts` | int | Number of trials where the participant did not respond within 3,000 ms. |
| `player.training_wrong_clicks` | int | Number of trials where the participant clicked the non-cued button within the deadline (wrong-side responses in-time). |
| `player.training_correct_clicks` | int | Number of trials where the participant clicked the cued button within the deadline. |
| `player.training_best_streak` | int | Longest run of consecutive correct in-time responses achieved. The pass criterion is 4. |
| `player.training_blocks_run` | int | How many 8-trial blocks were run (1 or 2). |
| `player.training_mean_rt_ms` | float | Mean reaction time (ms) across all correct, in-time training trials. Blank if the participant had zero correct responses. |
| `player.training_trials_json` | JSON string | Full per-trial log as a JSON array. Each element is an object: `{block, trial_in_block, cue, chosen_side, correct, rt_ms, timed_out, choice_onset_perf, click_perf, t_iso}`. This is the raw data underlying the summary fields above. Parse with `json.loads()` in Python or `JSON.parse()` in JavaScript. |

---

## 3. `thesis_game` — The Main Repeated-Choice Game

This is the most data-rich CSV. It has up to **24 rows per participant** (one per round), but the actual number of rows can be fewer if the game terminates early (see `max_rounds` below under §5).

### 3.1 Choice fields

| Field | Type | Values | Description |
|---|---|---|---|
| `player.chosen_name` | string | `"Tao"`, `"Eta"`, `"X"` | The product the participant endorsed. For regular participants, this is either what they clicked or what the server assigned on timeout (see §5 for timeout resolution logic). Initial value is `"X"`; any row where this is still `"X"` after the wait page indicates a data-pipeline bug. |
| `player.conf_choice` | string | `"Tao"`, `"Eta"`, blank | For confederate participants only. Records what label the confederate clicked on-screen (their "what would you endorse to maximise profit?" prompt). Regular participants have this blank. This field exists to preserve a log of what the confederate's screen showed without overwriting the group-level `chose_tao`/`chose_eta` tallies, which are overwritten by `confederate_activity()`. |
| `player.chose_tao` | int | `0`, `1` | Binary flag set by `Group.chosen_option()` based on `chosen_name` for regular players. For confederates it is **overwritten** by `Group.confederate_activity()` according to the manipulation strategy (see §5). Do not use `conf_choice` to reconstruct this — use `chose_tao`/`chose_eta` as the authoritative record of what counted in the round. |
| `player.chose_eta` | int | `0`, `1` | Complement of `chose_tao`. Always exactly one of these is 1. |
| `player.timed_out` | bool | `True`, `False` | Set by the client if the 3,000 ms deadline elapsed with no response. When `True`, `chosen_name` was filled in server-side (not by the participant). |
| `player.was_assigned_on_timeout` | bool | `True`, `False` | Redundant with `timed_out` for most purposes but explicitly flags rows where `chosen_name` was assigned server-side. Always `True` when `timed_out` is `True`. |
| `player.timeout_resolution` | string | `"random_round1"`, `"previous_round"`, `"random_fallback"`, blank | Describes *how* the timeout was resolved. `random_round1`: it was round 1 so there was no prior choice — selected randomly. `previous_round`: copied from the previous round's `chosen_name`. `random_fallback`: the previous round's `chosen_name` was also blank/invalid (e.g. two consecutive timeouts), so selected randomly. Blank for non-timeout rows. |

> **⚠ Current build — corrections to §3.1 above.** The confederate system (`conf_choice`,
> `confederate_activity`, ids 3/5/9/13) no longer exists; bots are aggregate virtual votes.
> The response deadline is **5000 ms**, not 3000. `chose_tao`/`chose_eta` are **not** always
> complementary — both are `0` on any row that did not cast a genuine on-time vote (missed,
> `left_game`, `dropped_out`, `withdrew`). `timeout_resolution` values are now
> `"withdrew"`, `"majority_vote"`, `"left_game"`, `"dropped_out"`, or blank (genuine vote).
> Game2–5 use `chose_a`/`chose_b` (for the shuffled product pair) instead of `chose_tao`/`chose_eta`.

**Vote tally vs. shares (current build).** `chose_*` and `tally_*` are deliberately separate:

| Field | Type | Description |
|---|---|---|
| `player.chose_tao` / `chose_eta` (`chose_a`/`chose_b` in Game2–5) | int `0/1` | **Genuine on-time vote — drives the SHARE split (payment).** `1` only if the participant actually clicked in time. Stays `0` for a missed deadline or a departed player. |
| `player.tally_tao` / `tally_eta` (`tally_a`/`tally_b`) | int `0/1` | **The vote as counted in the displayed chart and the consensus check.** Equals `chose_*` for a genuine vote; for a missed deadline or a `left_game`/`dropped_out` player it is the **assigned majority** (which earns no shares). Both `0` only for `withdrew`. |
| `group.shown_pct_tao` / `shown_pct_eta` (`shown_pct_a`/`shown_pct_b`) | float | The exact vote percentage **displayed to participants** in the following round's feedback chart (real `tally_*` + bot votes, over the counted group). Recorded so the dataset matches what was shown. |

### 3.2 Game-state and payoff fields

| Field | Type | Description |
|---|---|---|
| `player.total_players` | int | Total number of players in the group for this round (confederates included). Set by `Group.total_players()` after the wait page. Used internally by `confederate_activity()` to decide how many confederates to assign (since groups with fewer than 5, 9, or 13 participants have fewer active confederates). |
| `player.payoff_left` | int | The group's *potential* consensus revenue (Game Currency), not an individual payout. Linear schedule `STARTING_GC − PAYOFF_DECREMENT_PER_ROUND × (round − 1)` = **240, 235, …, 125** at round 24 (see `experiment_config.revenue_for_round`). Stored one round ahead (the value on round *r* is the pot for round *r+1*). |
| `player.game_gc` | float | The participant's Game-Currency earnings for this game (set on the `GameOver` row): their share of the consensus revenue. Blank on non-final rows. |
| `player.game_pounds` | float | `game_gc` converted to £ at this session's rate (see `game_rate`). This, summed across games, is the Prolific bonus. |
| `player.game_rate` | float | £ per 1 GC for this session (`= N / 480`, where N = non-withdrew real players + bots). Group-size dependent, so it varies per session; recorded here because it is not a fixed setting. |
| `player.cumulative_gc` / `cumulative_pounds` | float | Running totals across all games played so far, as of this `GameOver` row. |
| `player.tao_names` | string | The participant's `nick_name` if and only if they chose Tao this round (set by `assign_names()`). Used to display on the results screen of the *next* round ("Chose Tao: Alice, Bob…"). Blank if the participant chose Eta. |
| `player.eta_names` | string | As above but for Eta choosers. Exactly one of `tao_names`/`eta_names` will be populated per row for regular participants; both are blank for confederates (they have no nick_name that gets assigned). |

### 3.3 Confederate strategy fields

These two fields are only ever non-zero on the **Player 1** record (the first confederate, always id_in_group = 1 in this design). All other players always have `0` for both fields. This is because the confederate-strategy logic runs through `get_player_by_id(1)` as a convenient single store for the group-level strategy state. Do not interpret zero values for non-confederate players as meaningful data.

| Field | Type | Values | Description |
|---|---|---|---|
| `player.bot_strategy` | int | `0`, `1`, `2` | Tracks which stage of the bot manipulation the group is in. `0` = **Stage 1** (pre-break): bots are assigned to amplify the majority tendency (or split evenly if tied). `1` = **Break round**: the round in which the minority fell to ≤ 1 player — i.e., near-consensus was reached for the first time. `2` = **Stage 2** (post-break): all rounds after the break round; bots unanimously endorse the product that was the minority at the break, with the goal of pulling the group back toward the other option. |
| `player.minority_option` | int | `0`, `1`, `2` | Stores which product became the "break name" — the product that will be pushed in Stage 2. `0` = not yet determined. `1` = Tao was the near-singleton at the break round (so confederates push Tao in Stage 2). `2` = Eta was the near-singleton at the break round. Once set to 1 or 2 on the break round, `minority_option()` propagates the same value to all subsequent rounds for Player 1. |

**Why these fields are only on Player 1:** oTree does not have a natural "group-level scalar" for computed values in the old-style API. The original code stores strategy state on the first player in the group as a workaround. In analysis, join on round_number and retrieve Player 1's `bot_strategy` / `minority_option` to reconstruct the group-level manipulation phase for any given round.

### 3.4 Reaction-time and timing fields

All timing is measured on the client using the browser's `performance.now()` API, which provides sub-millisecond monotonic precision relative to the page's *time origin* (the moment the navigation to the page began). In parallel, ISO 8601 wall-clock strings are captured via `new Date().toISOString()`. The two representations serve different purposes:

- **`*_perf` fields** (performance.now values) are best for computing durations *within* a single page load because they are monotonic and unaffected by clock corrections.
- **`*_iso` fields** (ISO wall-clock strings) are best for relating events to real time or to events on other pages/participants, but can jump if the system clock is adjusted.

To convert a `_perf` value to an absolute timestamp: add it to `page_time_origin_ms` (which is itself in the same epoch as the ISO timestamps). The intro app captures `env_time_origin_ms` on page 1; this is a different page load and therefore a different time origin.

#### Page-load timestamps

| Field | Type | Description |
|---|---|---|
| `player.page_load_iso` | string (ISO 8601) | Wall-clock time at the very start of the Trial page's JavaScript execution (before any block is shown). Captured as the first action in `captureTrialTimestamps()`. |
| `player.page_time_origin_ms` | float | `performance.timeOrigin` for this page load. All `*_perf` values on this row are expressed relative to this origin. To convert to Unix ms: `page_time_origin_ms + *_perf`. |

#### Ready block (round 1 only)

| Field | Type | Description |
|---|---|---|
| `player.ready_onset_iso` | string (ISO 8601) | Wall-clock timestamp when the "Get ready..." screen was shown. **Only populated in round 1.** In rounds 2–24, the trial starts with the results block instead of the ready block; these fields will be blank. |
| `player.ready_onset_perf` | float | `performance.now()` at ready onset. **Only populated in round 1.** |

#### Results block (rounds 2–24 only)

| Field | Type | Description |
|---|---|---|
| `player.results_onset_iso` | string (ISO 8601) | Wall-clock timestamp when the previous-round results pie chart was displayed. **Only populated in rounds > 1.** In round 1, the game starts with the ready block and there are no prior results to show; these fields will be blank. |
| `player.results_onset_perf` | float | `performance.now()` at results onset. **Only populated in rounds > 1.** |
| `player.results_viewed_ms` | float | Actual elapsed time (ms) that the results block was visible, measured as `performance.now()` at the moment the fixation block took over minus `results_onset_perf`. This should be very close to the nominal `RESULTS_DURATION_MS` (3,000 ms) but may differ slightly due to `setTimeout` imprecision or tab-switching. **Only populated in rounds > 1.** |

#### Fixation cross

| Field | Type | Description |
|---|---|---|
| `player.fixation_onset_iso` | string (ISO 8601) | Wall-clock timestamp when the fixation cross (`+`) appeared on screen. |
| `player.fixation_onset_perf` | float | `performance.now()` at fixation onset. |
| `player.fixation_duration_ms` | float | Actual fixation duration measured client-side (from `fixation_onset_perf` to the moment `setTimeout` fired and `enterChoice()` was called). In round 1 this should be close to `FIXATION_ROUND1_MS` (1,000 ms). In rounds > 1 it is drawn uniformly from [`FIXATION_MIN_MS`, `FIXATION_MAX_MS`] = [500, 1,000] ms and will vary. The jitter is applied to reduce temporal predictability of the stimulus. |

#### Choice stimulus

| Field | Type | Description |
|---|---|---|
| `player.choice_onset_iso` | string (ISO 8601) | Wall-clock timestamp of the choice stimulus onset. This is recorded inside a double `requestAnimationFrame` callback, meaning it is logged *after* the browser has committed the frame that renders the buttons — the most accurate available proxy for actual photon emission. This is the denominator for RT: `rt_ms = click_perf − choice_onset_perf`. |
| `player.choice_onset_perf` | float | `performance.now()` at the rAF-confirmed stimulus onset. **This is the reference time for RT calculation.** |

#### Response

| Field | Type | Description |
|---|---|---|
| `player.rt_ms` | float | Primary reaction time in milliseconds: `click_perf − choice_onset_perf`. Computed client-side and submitted as a float rounded to 3 decimal places. Blank (null in the DB) on timeout trials. Valid responses fall in the range (0, 3,000]. Values very close to 0 may indicate accidental presses; values close to 3,000 may be near-misses on the deadline. |
| `player.click_iso` | string (ISO 8601) | Wall-clock timestamp of the `pointerdown` event on the chosen button. Blank on timeout. |
| `player.click_perf` | float | `performance.now()` at `pointerdown`. This is captured as the *very first* action in the response handler, before any DOM manipulation, to minimise measurement latency. Blank on timeout. |

#### Form submission

| Field | Type | Description |
|---|---|---|
| `player.submit_iso` | string (ISO 8601) | Wall-clock timestamp immediately before `form.requestSubmit()` is called. |
| `player.submit_perf` | float | `performance.now()` at form submission. The interval `submit_perf − click_perf` reflects the overhead of the response handler and DOM updates; this should be < 5 ms on modern hardware. On timeout trials, `submit_perf − click_perf` is approximately 300 ms (the brief "Too slow" flash delay). |

### 3.5 Counterbalancing and input modality fields

| Field | Type | Values | Description |
|---|---|---|---|
| `player.button_side_tao` | string | `"left"`, `"right"` | Which physical side of the screen the Tao button was displayed on in this round. Randomised server-side each round (in `vars_for_template()`) and echoed back by the client via hidden field. Counterbalancing is per-trial (not per-participant), so across 24 rounds each participant sees Tao on the left roughly half the time. Essential for ruling out spatial compatibility (Simon) effects in RT analysis. |
| `player.chosen_side` | string | `"left"`, `"right"` | Which button the participant actually pressed. Combined with `button_side_tao`, this allows you to compute whether the participant's motor response was ipsilateral or contralateral to the chosen product. Blank on timeout. |
| `player.input_modality` | string | `"mouse"`, `"touch"`, `"pen"` | Derived from `event.pointerType` on the `pointerdown` event. Lab sessions will almost always be `"mouse"` but remote/mobile participants may show `"touch"`. Blank on timeout. |

### 3.6 Diagnostics and quality-monitoring fields

| Field | Type | Description |
|---|---|---|
| `player.visibility_log` | JSON string | Array of focus/visibility events during the trial. Each event is `{type, state, t_perf, t_iso}` where `type` is one of `"visibilitychange"`, `"window_blur"`, `"window_focus"`, `"pageshow"`, `"pagehide"`. A non-empty array indicates the participant may have switched tabs or alt-tabbed during the trial. The number and timing of blur/focus events relative to stimulus onset can be used to flag contaminated trials. Blank if no such events occurred. |
| `player.client_diagnostics` | JSON string | Free-form diagnostic blob written by the client in case of an exception during environment capture or state-machine execution. Normally blank. If non-blank, inspect for JavaScript errors that may indicate the trial did not run correctly. |

---

## 4. `thesis_scales` — Questionnaires and Demographics

This app runs once, after all game rounds. One row per participant.

### 4.1 Game manipulation checks

All items use a 5-point Likert scale: 1 = Strongly disagree, 5 = Strongly agree.

| Field | Item text (abbreviated) |
|---|---|
| `player.game1` | "My endorsements were impulsive." |
| `player.game2` | "I felt judged by other participants." |
| `player.game3` | "I felt limited by what others endorsed." |
| `player.game4` | "I felt pressure to conform to the majority." |
| `player.game5` | "I thought a lot about the optimal endorsement." |

### 4.2 Collectivism scale (COL) and consistency item

9-item collectivism scale + 1 standalone consistency item. 5-point scale: 1 = Totally disagree, 5 = Totally agree.

| Field | Item text (abbreviated) |
|---|---|
| `player.col1` | "All individuals in society are closely related." |
| `player.col2` | "Individuals cannot survive without a group." |
| `player.col3` | "Self-interests must be sacrificed for group interests." |
| `player.col4` | "Talents can only be realised through teamwork." |
| `player.col5` | "Individuals must be unconditionally submissive to the group." |
| `player.col6` | "A person's value is determined by others' assessments." |
| `player.col7` | "We must consult others about how best to act." |
| `player.col8` | "Helping others is more important than minding your own business." |
| `player.col9` | "One must conform to the majority opinion." |
| `player.con` | "I make an effort to appear consistent to others." (standalone consistency item, same 5-point scale) |

### 4.3 Impulsivity scale (BIS-8, IMPULSE)

8 items. 4-point scale: 1 = Never, 2 = Occasionally, 3 = Often, 4 = Always.

| Field | Item text (abbreviated) |
|---|---|
| `player.IMP1` | "I plan tasks carefully." (reverse-scored) |
| `player.IMP2` | "I do things without thinking." |
| `player.IMP3` | "I don't pay attention." |
| `player.IMP4` | "I am self-controlled." (reverse-scored) |
| `player.IMP5` | "I concentrate easily." (reverse-scored) |
| `player.IMP6` | "I am a careful thinker." (reverse-scored) |
| `player.IMP7` | "I say things without thinking." |
| `player.IMP8` | "I act on the spur of the moment." |

Note: IMP1, IMP4, IMP5, IMP6 are reverse-keyed items. Higher scores = greater impulsivity after reversing.

### 4.4 Climate Policy Support (CPS)

6 items. 10-point scale encoded as categories: 1 = 0–10%, 2 = 10–20%, …, 10 = 90–100% support.

| Field | Policy (abbreviated) |
|---|---|
| `player.CPS1` | Carbon taxes on fossil fuels. |
| `player.CPS2` | Increased use of sustainable energy. |
| `player.CPS3` | Airline carbon taxes. |
| `player.CPS4` | Protecting forested areas. |
| `player.CPS5` | Green jobs investment. |
| `player.CPS6` | Taxes on carbon-intense foods. |

### 4.5 Climate Change Worry Scale (CCW)

10 items. 5-point scale: 1 = Never, 2 = Rarely, 3 = Sometimes, 4 = Often, 5 = Always.

| Field | Item text (abbreviated) |
|---|---|
| `player.CCW1` | "I worry more than others about climate change." |
| `player.CCW2` | "Thoughts about climate change cause me to worry about the future." |
| `player.CCW3` | "I seek out information about climate change in the media." |
| `player.CCW4` | "I worry when I hear about climate change, even if effects are distant." |
| `player.CCW5` | "I worry that severe weather is caused by climate change." |
| `player.CCW6` | "I worry so much I feel paralysed." |
| `player.CCW7` | "I worry I won't cope with climate change." |
| `player.CCW8` | "I notice I've been worrying about climate change." |
| `player.CCW9` | "Once I start worrying about climate change, I can't stop." |
| `player.CCW10` | "I worry about how climate change may affect those I care about." |

### 4.6 Second-order Beliefs (SOB)

4 items capturing the participant's estimate of *other people's* attitudes. The question stem is "What percentage of people in your country do you think…". 10-point scale: 1 = 0–10%, …, 10 = 90–100%.

| Field | Belief elicited |
|---|---|
| `player.SOB1` | "Feel at least 'somewhat' worried about climate change." |
| `player.SOB2` | "Would support raising carbon taxes on fossil fuel companies." |
| `player.SOB3` | "Would support a 100% renewable energy mandate by 2035." |
| `player.SOB4` | "Would support generating renewable energy (solar and wind)." |

### 4.7 Demographics and open-ended questions

| Field | Type | Description |
|---|---|---|
| `player.Tao` | string | Open text: "What can you tell us about the characteristics of the product Tao?" Used as an attention/suspicion check to see whether participants formed impressions of the fictional product. |
| `player.Eta` | string | As above for Eta. |
| `player.feed1` | string | Open text: "Was the presentation of information before and during the game clear?" Debrief feedback. |
| `player.feed2` | string | Open text: "Did you find any part of the game instructions to be complex?" |
| `player.comments` | string | Open text: any final thoughts or concerns. Check for suspicion of confederates here. |
| `player.know` | int | `1` = Yes, `0` = No. "Do you personally know any of the participants who entered the lab at the same time as you?" Responses of `1` may violate independence assumptions. |
| `player.age` | int | Age in years. |
| `player.gender` | string | `"Male"`, `"Female"`, `"Other"`, `"Prefer not to declare"`. |

---

## 5. Key Design Quirks and Non-Obvious Field Patterns

### 5.1 Confederates

Confederate ids are drawn **randomly** at session creation: 25% of the group (rounded to the nearest int, minimum 1) is flagged as confederates and the ids are stored in `session.vars['confederate_ids']`. The Player field `is_confederate` (True / False) is written per round for every player so the CSV is self-documenting.

The fraction is configurable via `Constants.CONFEDERATE_FRACTION` (default `0.25`).

Key implications for analysis:

- **Filter on `is_confederate`** to separate regular participants from confederates (`df[~df.is_confederate]`). Do not rely on fixed ids — confederate ids differ between sessions.
- **Exclude confederates from behavioural analyses** of participant choice or RT. Their `chosen_name`, `chose_tao`, `chose_eta`, `rt_ms`, and all timing fields reflect either their own (scripted) responses or the server's post-hoc assignment via `confederate_activity()` — not genuine decisions.
- **Three confederate name fields, in order of what they record:**
  - `conf_choice` — what the confederate *actually clicked* on the choice screen (their free click). Blank for regular players and for confederates who timed out.
  - `confederate_assigned_name` — the `'Tao'` / `'Eta'` name the strategy *scripted* them to take this round. Blank for regular players.
  - `chosen_name` — the canonical choice-of-record used downstream. For regular players = their own click (or timeout-resolved fallback). For confederates = the assigned name (synced from `chose_tao`/`chose_eta` by `sync_confederate_names()`).
- **`bot_strategy` and `minority_option`** only have non-zero values for `id_in_group == 1` (player 1 acts as a session-wide bookkeeping anchor for these flags, regardless of whether player 1 is a confederate). For all other players, these are always `0`.
- **Group size and the number of confederates** scale together: with *n* players you get `round(n × 0.25)` confederates (min 1). A group of 4 has 1 confederate; 8 → 2; 12 → 3; 16 → 4. The `total_players` field records the group size per round.

### 5.2 Confederate strategy: the three stages

The confederate manipulation follows a two-stage design:

**Stage 1 (bot_strategy = 0):** confederates amplify the majority. If more real participants chose Tao than Eta, confederates also mostly choose Tao, making the aggregate Tao percentage look even more dominant. This reinforces social proof toward whatever product is already winning. The specific assignment:
- If tied: confederate 3 → Eta, 5 → Tao, 9 → Eta, 13 → Tao (alternating).
- If Tao leads: confederates 3, 9, 13 → Tao, 5 → Eta (mostly Tao).
- If Eta leads: confederates 3, 9 → Eta, 5, 13 → Tao (mostly Eta).

**Break round (bot_strategy = 1):** the round in which the real-participant minority fell to ≤ 1 (i.e., near-unanimity was reached). This is detected *after* real-participant choices are tallied, before confederate choices are assigned. `minority_option` is set to record which product was the singleton (the one that "broke" first). The break round is the pivot point of the manipulation.

**Stage 2 (bot_strategy = 2):** all confederates unanimously push the `minority_option` product — the one that was nearly absent at the break. The goal is to reverse the consensus and test whether participants follow the new majority. This stage persists for all remaining rounds.

These stages and `minority_option` are propagated forward by scanning `in_previous_rounds()` of Player 1 at the start of each `after_all_players_arrive()` call, so the values are re-derived from scratch each round rather than being stored in session variables.

### 5.3 Why `ready_onset_*` is only populated in round 1

The Trial page implements a JavaScript state machine. In **round 1**, there are no previous-round results to show, so the sequence is:

> Ready ("Get ready…") → Fixation (+) → Choice (buttons)

The `enterReady()` function fires, recording `ready_onset_iso` and `ready_onset_perf`.

In **rounds 2–24**, the sequence is:

> Results (pie chart) → Fixation (+) → Choice (buttons)

The `enterResults()` function fires instead, and `enterReady()` is never called. Therefore `ready_onset_iso` and `ready_onset_perf` are left at their default blank value for all rows where `round_number > 1`. This is expected behaviour, not missing data.

Conversely, `results_onset_iso`, `results_onset_perf`, and `results_viewed_ms` are only populated in rounds > 1 for the same reason.

### 5.4 Why `results_viewed_ms` may deviate from 3,000 ms

The results block is designed to auto-advance after exactly `RESULTS_DURATION_MS` = 3,000 ms via `setTimeout`. In practice:

- Browsers have `setTimeout` clamping (typically 1 ms minimum, 4 ms minimum in background tabs per spec).
- If the tab is backgrounded during the results display (detectable via `visibility_log`), some browsers aggressively throttle timers to 1 Hz (1,000 ms minimum) or suspend them entirely.
- System load can delay callback execution.

For clean data, verify that `results_viewed_ms` is within a reasonable range (e.g. 2,900–3,200 ms). Trials where the tab was backgrounded (non-empty `visibility_log` with `"visibilitychange"` entries) should be examined carefully.

### 5.5 `payoff_left` and early game termination

`payoff_left` = 240 − (round_number × 5). This is the *potential* group payoff for the current round if all players agree. It decreases linearly and is shown to participants as an incentive to coordinate quickly.

The game can end before round 24 if all real participants (including confederate-assigned choices) choose the same product in any given round. This is detected by `same_choice()`, which sets `session.vars['max_rounds']` to the current round number if the total `chose_tao` count equals either 0 or `total_players`. In subsequent rounds, both the Trial page's `is_displayed()` and the ResultsWaitPage's `is_displayed()` return False, so no more rows are created. **A participant who completed only 15 rounds (for example) simply has 15 rows in the CSV, not 24.** The `max_rounds` session variable is not itself exported to CSV but is inferable from the maximum `round_number` in a given participant's rows.

### 5.6 `tao_names` and `eta_names` only populate for one option per round

`assign_names()` populates `tao_names` with a participant's nick_name if and only if they chose Tao, and `eta_names` if they chose Eta. These are shown as lists on the results screen of the *next* round ("Chose Tao: Alice, Bob…"). For confederates, these fields are blank because the confederate's nick_name is assigned during `WaitingPage.after_all_players_arrive()` in `thesis_intro` and stored in `participant.vars['player_name']`, but the `assign_names()` method checks `if 'player_name' in p.participant.vars` — confederates do have this var set, so in principle their names would appear, but in practice their names are typically confederate aliases not relevant to expose.

### 5.7 Clock skew and the two timestamp representations

Each `*_iso` field is a wall-clock string from `new Date().toISOString()`. Each `*_perf` field is from `performance.now()`. These are not numerically comparable without knowing `page_time_origin_ms` (which anchors the perf timeline to the wall clock for that page load). The conversion is:

```
absolute_time_ms = page_time_origin_ms + *_perf_value
```

The `env_time_origin_ms` from `thesis_intro` is a different page load's time origin and cannot be used for game-round timing.

Because `Date.now()` and `performance.now()` can drift relative to each other (different clock sources on some platforms), do not compute `click_iso − choice_onset_iso` and expect it to equal `rt_ms`. Use `rt_ms` (perf-based) as the authoritative RT.

---

## 6. Timing Architecture Reference

```
Page load
│
├─ captureTrialTimestamps()
│     page_load_iso, page_time_origin_ms, button_side_tao
│
├─ Round 1                           │   Rounds 2–24
│  enterReady()                      │   enterResults()
│  ready_onset_iso / _perf           │   results_onset_iso / _perf
│  [READY_DURATION_MS = 1000 ms]     │   [RESULTS_DURATION_MS = 3000 ms]
│                                    │   results_viewed_ms
│
└─ enterFixation()
      fixation_onset_iso / _perf
      [Round 1: FIXATION_ROUND1_MS = 1000 ms]
      [Rounds >1: uniform[FIXATION_MIN_MS, FIXATION_MAX_MS] = [500, 1000] ms]
      fixation_duration_ms (actual elapsed, not nominal)
      │
      └─ enterChoice()  [double rAF for paint-confirmed onset]
            choice_onset_iso / _perf
            │
            ├─ [Participant responds within deadline]
            │    pointerdown → handleResponse()
            │    click_iso / _perf
            │    rt_ms = click_perf − choice_onset_perf
            │    chosen_name / conf_choice / chosen_side / input_modality
            │    timed_out = False
            │    submitForm()
            │    submit_iso / _perf
            │
            └─ [Deadline elapses: RESPONSE_DEADLINE_MS = 3000 ms]
                 handleDeadline()
                 timed_out = True
                 rt_ms = blank, click_* = blank
                 [300 ms "Too slow" flash]
                 submitForm()
                 submit_iso / _perf
```

---

## 7. Exclusion and Data-Quality Checklist

The following filters are recommended before analysis. None are applied automatically — the raw CSV contains all rows.

**Participant-level exclusions (apply across all rounds for a given participant):**

- `participant._is_bot == True` — automated test runs.
- `player.id_in_group ∈ {3, 5, 9, 13}` — confederates (for analyses of genuine participant behaviour).
- Participants who did not reach the final page of `thesis_scales` (detectable from `participant._index_in_pages < participant._max_page_index`).
- `player.training_passed_criterion == False` in `thesis_intro` — participants who did not demonstrate competency with the response deadline. Analyse this group separately or exclude depending on research question.
- `player.know == 1` in `thesis_scales` — participants who personally know another participant, which may violate the independence assumption.

**Round-level exclusions (apply to individual rows in `thesis_game`):**

- `player.timed_out == True` — the participant did not respond in time; `rt_ms` is blank and `chosen_name` was server-assigned. These trials can be included for choice-frequency analyses but must be excluded from RT analyses.
- Non-empty `player.visibility_log` containing `"visibilitychange"` events with `state == "hidden"` occurring after `choice_onset_perf` and before `click_perf` — the participant was not looking at the screen during the response window.
- `player.rt_ms < 100` — implausibly fast responses suggesting an accidental or pre-planned button press rather than a genuine stimulus-driven decision. Adjust threshold based on your theoretical prior.
- `player.client_diagnostics` non-blank — indicates a JavaScript error occurred; inspect case-by-case.
- Rounds beyond `session.vars['max_rounds']` — but these simply will not appear as rows since `is_displayed()` returns False.

**Session-level notes:**

- Sessions run with `session.is_demo == True` are pilot/test data; exclude from publication analyses.
- Check that all participants in a session share the same `session.code` and have consistent `total_players` values (should be the same integer for all players in all rounds of a given session).
