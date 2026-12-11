"""
Single source of truth for experiment-wide constants.

Edit values here and they propagate to:
  - Intro.pages.Training   (response deadline + fixation jitter)
  - Game1..Game5.Constants (timing + payoff + bot fraction + num_rounds)

Anything truly app-specific (e.g. OPTION_A/OPTION_B for Game2, or the
training-only feedback/ITI durations) lives in the relevant app file, not here.

NOTE: After editing values here, restart the oTree process for changes to take
effect; oTree imports Constants at session-creation time, not per-request.
"""


class Timing:
    """Stimulus-onset / response / inter-trial timing (milliseconds).

    Used by Game1..Game5 and the Training block in Intro (so practice trials
    feel identical to the real task).
    """

    # Pre-experiment countdown shown only on round 1, before the
    # "Get ready" text. Gives participants time to focus and return
    # to their screens. Audio beeps play at start, 30 s, and 5–1 s.
    # This is Game 1's full countdown; Games 2–5 use the shorter one below.
    COUNTDOWN_DURATION_MS = 60000

    # Shortened round-1 countdown for Games 2–5: participants are already warmed
    # up after Game 1's full 60 s countdown, so later games only need a brief one.
    # Each later game's Constants.COUNTDOWN_DURATION_MS is set to this, and it
    # feeds both the on-screen countdown and trial_server_timeout_s so the server
    # safety timeout matches the real (short) round-1 duration.
    COUNTDOWN_LATER_GAMES_MS = 10000

    # Hard response deadline on the choice block. A click after this
    # is rejected and the trial is recorded as a timeout.
    RESPONSE_DEADLINE_MS = 5000

    # Fixed viewing duration for the previous-round results block
    # (rounds > 1).
    RESULTS_DURATION_MS = 3000

    # "Get ready" text duration on round 1.
    READY_DURATION_MS = 1000

    # Fixation cross duration on round 1 (fixed).
    FIXATION_ROUND1_MS = 1000

    # Jittered fixation for rounds > 1 (inclusive range, uniform).
    FIXATION_MIN_MS = 500
    FIXATION_MAX_MS = 1000

    # After the 5 s response window closes on a miss, the Trial page shows a
    # "Too late" message for this long before auto-submitting (mirrors the
    # setTimeout(submitForm, 3000) in Game*/templates/*/Trial.html). Included in
    # the server-timeout budget so the natural client duration is modelled exactly.
    FEEDBACK_SUBMIT_DELAY_MS = 3000


# --------------------------------------------------------------------------
# Experiment-wide parameters (not timing).
# --------------------------------------------------------------------------

# Number of rounds per game (all of Game1..Game5 use this).
NUM_ROUNDS = 24

# Global time budget (seconds) for the whole instruction phase: from the first
# page (Welcome) until the participant reaches the pre-game wait page, Training
# included. A live countdown is shown on every instruction page; when it runs
# out the participant is auto-advanced ("forced") onto the wait page. Surfaced
# on the Welcome page (see Intro.pages) rather than hardcoded in the template.
INSTRUCTION_TIME_LIMIT_S = 480  # 8 minutes

# Server-side auto-submit safety margin (seconds) added on top of a Trial's
# natural client-driven duration (see trial_server_timeout_s below). It lets a
# disconnected / idle browser be converted into the normal missed-deadline flow
# instead of hanging the group at the next wait page. This is also the *extra*
# time the rest of the group waits at the between-rounds WaitPage when a member
# closes their browser, so it is kept as small as is safe: it only needs to cover
# timeout-worker scheduling jitter plus the auto-submit network round-trip. Raise
# it if a merely-slow (but present) player is ever wrongly recorded as timed_out.
SERVER_TIMEOUT_BUFFER_S = 5

# Auto-advance timeout (seconds) for the between-game pages (each game's results
# page and the next game's intro). A countdown is shown below the Next button;
# if the participant doesn't click, oTree advances them automatically so a slow
# reader can't hold up the group between games.
BETWEEN_GAME_AUTOADVANCE_S = 30

# Server-side timeout (seconds) for the DroppedOut page. A dropped player must
# have their oTree pointer advanced past every later wait page or the group hangs
# there. Present browsers do this immediately (iframe submit in DroppedOut.html);
# this timeout is the safety net that advances a CLOSED browser on prodserver.
DROPPED_PAGE_TIMEOUT_S = 12

# Bots' share of the FINAL group (real + bots) once they are added, e.g. 0.35 =
# bots are ~35 % of real+bots (rounded to nearest int, minimum 1). The bot count
# is derived from this via bots_for_active(): computed at session creation in
# Game1.Subsession.creating_session as an initial estimate, then recomputed at the
# start of each game (round 1) from the players active then, so dropouts between
# games are reflected.
BOT_FRACTION = 0.35

# The four product pairs used in the four randomised games (Game2..Game5).
# Order is shuffled per session at session creation (Game2.creating_session).
# Greek-letter names chosen to avoid any rank/hierarchy connotation (Alpha/Beta,
# Sigma/Omega) that could bias choice in a conformity task.
PRODUCT_PAIRS = [
    ['Phi',   'Rho'],
    ['Gamma', 'Delta'],
    ['Chi',   'Mu'],
    ['Kappa', 'Lambda'],
]

# Payoff schedule (linear, see revenue_for_round below).
#   Consensus revenue at round R = STARTING_GC - PAYOFF_DECREMENT_PER_ROUND * (R - 1)
#   i.e. 240, 235, 230, …, 125 at round 24 — strictly decreasing, no repeats.
STARTING_GC = 240
PAYOFF_DECREMENT_PER_ROUND = 5


# --------------------------------------------------------------------------
# Real-money conversion (GBP).
# GC amounts are UNCHANGED; only the GBP conversion is group-size dependent.
# MAX_POUNDS_PER_GAME is the CALIBRATION ANCHOR, not a cap: the rate is set so a
# unanimous round-1 consensus with equal shares — each of N players (incl. bots)
# receiving STARTING_GC / N GC — pays exactly MAX_POUNDS_PER_GAME. Larger groups
# give each player a smaller GC share, so 1 GC is worth proportionally more GBP,
# making that round-1 figure £0.50/game for any group size.
#   rate (GBP per GC)   = MAX_POUNDS_PER_GAME * N / STARTING_GC   (= N / 480)
#   player GBP per game = player_gc * rate            (linear, UNCAPPED)
# The rate PAID is the rate as PRINTED to participants (pounds_per_gc_shown:
# rounded to 2 decimals, 3 for tiny groups), so GC × the printed rate always
# matches the £ shown. Because of that rounding, the round-1 figure is only
# approximately £0.50 (e.g. N=9 → £0.02/GC instead of £0.01875).
# The conversion is deliberately uncapped: a player who backs the winner while
# others stay split holds more than an equal share and can exceed £0.50 in a
# game. Capping it would map different GC totals onto the same £ figure.
# N is fixed at each game's round 1 (total non-withdrew real players + bots).
# --------------------------------------------------------------------------
MAX_POUNDS_PER_GAME = 0.5


def pounds_per_gc(n_total_players):
    """GBP value of 1 GC for a group of n_total_players (real + bots)."""
    if not n_total_players:
        return 0.0
    return MAX_POUNDS_PER_GAME * n_total_players / STARTING_GC


def pounds_per_gc_shown(n_total_players):
    """The GBP-per-GC rate exactly as printed to participants ("1 GC ≈ £x").

    pounds_per_gc rounded to 2 decimals (3 for very small groups, so it never
    rounds to £0.00). This is the rate actually PAID: pounds_for_game uses it, so
    GC × the printed rate always equals the £ amount participants are shown.
    Because of the rounding, round-1 equal-share pay is only approximately
    MAX_POUNDS_PER_GAME (e.g. N=2: 0.004 vs exact 0.00417; N=9: 0.02 vs 0.01875).
    """
    v = pounds_per_gc(n_total_players)
    return round(v, 2) if v >= 0.01 else round(v, 3)


def pounds_for_game(player_gc, n_total_players):
    """A player's per-game GC converted to GBP (linear, uncapped), at the
    printed rate (pounds_per_gc_shown)."""
    return round((player_gc or 0) * pounds_per_gc_shown(n_total_players), 2)


def pounds_per_gc_display(n_total_players):
    """1 GC in GBP as a display string — the same value pounds_for_game pays."""
    v = pounds_per_gc(n_total_players)
    shown = pounds_per_gc_shown(n_total_players)
    return '{:.2f}'.format(shown) if v >= 0.01 else '{:.3f}'.format(shown)


def revenue_for_round(r):
    """Generated revenue (GC) if the board reaches consensus in round r.

    Linear schedule: STARTING_GC at round 1, falling by PAYOFF_DECREMENT_PER_ROUND
    each round (240, 235, 230, …, 125 at round 24) — strictly decreasing with no
    repeated values. No consensus → 0.

    THE single source of truth: Group.payoff_decrease in every game and the
    instructions table + worked example all call this, so gameplay can never
    disagree with what participants are told.
    """
    return max(0, STARTING_GC - PAYOFF_DECREMENT_PER_ROUND * (r - 1))


import math


def bots_for_active(n_active_real):
    """Number of bots so bots are BOT_FRACTION of the FINAL group (real + bots).

    BOT_FRACTION is the bots' share of the final group *once they are added*, so
    n_bots solves  n_bots / (n_active_real + n_bots) = BOT_FRACTION, i.e.
    n_bots = n_active_real * BOT_FRACTION / (1 - BOT_FRACTION), rounded, min 1.
    (Assumes 0 <= BOT_FRACTION < 1.)

    Called at the START of each game (round 1) from the count of players actually
    active then (real, non-withdrew, non-dropped), so the bot bloc tracks the real
    group instead of the frozen recruited-based count set at session creation, and
    is recomputed between games as players drop out.
    At BOT_FRACTION=0.35: 6→3, 7→4, 9→5, 12→6 (each ≈35 % of real+bots).
    """
    return max(1, round(n_active_real * BOT_FRACTION / (1 - BOT_FRACTION)))


def trial_server_timeout_s(round_number, countdown_ms=None):
    """Server-side auto-submit timeout (seconds) for a Trial page.

    The base is the *true natural client duration* — how long the slowest present
    participant takes to submit, which for a miss is fixation + the 5 s response
    window + the "Too late" feedback delay before the page auto-submits. A present
    participant therefore always submits first via the in-page flow, while a
    disconnected/idle browser is auto-submitted by oTree SERVER_TIMEOUT_BUFFER_S
    later and enters the normal missed-deadline flow (instead of hanging the
    group). Because the base models the natural duration exactly, that buffer is
    also the only *extra* time the rest of the group waits at the between-rounds
    WaitPage when a member drops. Round 1 additionally includes the pre-experiment
    countdown + "Get ready" text, so it needs a much larger value.

    countdown_ms is the round-1 pre-game countdown for THIS game (Game 1 uses the
    full 60 s; Games 2–5 use the shorter COUNTDOWN_LATER_GAMES_MS). It must be
    passed by the caller so the server timeout matches the real page duration —
    otherwise a game with a short countdown gets a needlessly long timeout and a
    closed browser stalls the group. Defaults to the full countdown if omitted.
    """
    t = Timing
    if round_number == 1:
        cd = t.COUNTDOWN_DURATION_MS if countdown_ms is None else countdown_ms
        ms = (cd + t.READY_DURATION_MS
              + t.FIXATION_ROUND1_MS + t.RESPONSE_DEADLINE_MS
              + t.FEEDBACK_SUBMIT_DELAY_MS)
    else:
        ms = (t.FIXATION_MAX_MS + t.RESPONSE_DEADLINE_MS
              + t.FEEDBACK_SUBMIT_DELAY_MS)
    return math.ceil(ms / 1000) + SERVER_TIMEOUT_BUFFER_S
