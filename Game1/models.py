import json
import math
import random

from otree.api import (
    models, widgets, BaseConstants, BaseSubsession, BaseGroup, BasePlayer,
    Currency as c, currency_range
)

# Shared, experiment-wide constants. Edit values in /experiment_config.py
# (project root) — they propagate to both games and the training block.
from experiment_config import (
    Timing,
    NUM_ROUNDS,
    BOT_FRACTION as _BOT_FRACTION,
    STARTING_GC as _STARTING_GC,
    PAYOFF_DECREMENT_PER_ROUND as _PAYOFF_DECREMENT_PER_ROUND,
    revenue_for_round,
    bots_for_active,
)


author = 'Žan Mlakar (original); Magdalena redesigned for state-of-the-art RT timing. ' \
'Generative AI has been used to help write and debug code, but the human author attests to understanding and verifying all code in this file.'

doc = """
Game1 (Tao vs Eta) — the core voting game.

Redesigned for online reaction-time measurement:
 - Single Trial page per round (get-ready / previous-round results -> fixation
   -> choice -> submit).
 - performance.now()-based RT, RAF-confirmed stimulus onset, hard response
   deadline, fixed results viewing duration.
 - Counterbalanced button sides and mouse/touch/pen input logging.
 - Rich metadata captured for post-hoc data cleaning.
"""


class Constants(BaseConstants):
    name_in_url = 'k7'  # neutral token: shown in participant URLs
    players_per_group = None
    num_rounds = NUM_ROUNDS

    # --- Timing (milliseconds) --------------------------------------------
    # Mirrored from experiment_config.Timing so Game1..Game5 and the Training
    # block in Intro stay in lockstep. Edit /experiment_config.py to change
    # them; do NOT override here.
    COUNTDOWN_DURATION_MS = Timing.COUNTDOWN_DURATION_MS
    RESPONSE_DEADLINE_MS  = Timing.RESPONSE_DEADLINE_MS
    RESULTS_DURATION_MS   = Timing.RESULTS_DURATION_MS
    READY_DURATION_MS     = Timing.READY_DURATION_MS
    FIXATION_ROUND1_MS    = Timing.FIXATION_ROUND1_MS
    FIXATION_MIN_MS       = Timing.FIXATION_MIN_MS
    FIXATION_MAX_MS       = Timing.FIXATION_MAX_MS

    # Bots' share of the final group (real + bots); the bot count is derived from
    # it via experiment_config.bots_for_active. Kept here as a display/reference
    # alias; not used directly for the count. See experiment_config.BOT_FRACTION.
    BOT_FRACTION = _BOT_FRACTION

    # Payoff schedule (shared with Game2..Game5 via experiment_config).
    STARTING_GC                = _STARTING_GC
    PAYOFF_DECREMENT_PER_ROUND = _PAYOFF_DECREMENT_PER_ROUND


class Subsession(BaseSubsession):
    def creating_session(self):
        print('Creating session', self.round_number)
        self.session.vars['max_rounds'] = Constants.num_rounds
        self.session.vars['break_round'] = Constants.num_rounds

        if self.round_number == 1:
            player_ids = [p.id_in_group for p in self.get_players()]
            n_bots = bots_for_active(len(player_ids))
            self.session.vars['n_bots'] = n_bots
            self.session.vars['n_bots_initial'] = n_bots
            print('n_bots:', n_bots,
                  'out of', len(player_ids), 'real players')


# ---------------------------------------------------------------------------
# Helpers shared by Group methods
# ---------------------------------------------------------------------------

def _withdrew(player):
    """True iff the participant withdrew at the consent page in Intro."""
    return bool(player.participant.vars.get('withdrew', False))


def _is_active(player):
    """Cast a genuine on-time vote this round → earns shares.

    Used for the SHARE split and for the bots' majority detection. Excludes
    anyone who withdrew, missed the deadline, left this game, or dropped out.
    """
    return not _withdrew(player) and not player.timed_out


def _counts_in_tally(player):
    """Counted in the displayed distribution and the consensus check.

    Everyone except consent withdrawals AND participants who have dropped out of
    the study. A player who merely missed rounds, or who left THIS game after 4
    misses, is still counted (assigned the majority vote — see resolve_timeouts)
    so the board size never changes mid-game; they earn no shares. But a fully
    dropped-out participant is gone from the study — dropped_out is only set at a
    game's final round — so from the NEXT game onward they are excluded and that
    game's group is correspondingly smaller.
    """
    return (not _withdrew(player)
            and not player.participant.vars.get('dropped_out', False))


class Group(BaseGroup):
    bot_votes_tao = models.IntegerField(initial=0)
    bot_votes_eta = models.IntegerField(initial=0)
    # The exact vote distribution displayed in the NEXT round's feedback chart,
    # recorded so the dataset holds precisely what participants saw.
    shown_pct_tao = models.FloatField(blank=True)
    shown_pct_eta = models.FloatField(blank=True)

    # ---------------- Active-player helpers ----------------
    def active_players(self):
        """Real players whose genuine on-time vote counts for shares."""
        return [p for p in self.get_players() if _is_active(p)]

    def tally_players(self):
        """Real players counted in the distribution and consensus denominator."""
        return [p for p in self.get_players() if _counts_in_tally(p)]

    # ---------------- Timeout resolution ----------------
    def _set_tally(self, p, name):
        """Record the vote as counted in the distribution + consensus check.

        Separate from chose_tao/chose_eta, which stay 0 for anyone without a
        genuine on-time vote so that a majority-assigned vote earns no shares.
        """
        if name == 'Tao':
            p.tally_tao = 1
        elif name == 'Eta':
            p.tally_eta = 1

    def resolve_timeouts(self):
        """Resolve every row's tally vote, share eligibility and audit label.

        The majority is computed from GENUINE on-time votes only, so assigned
        votes never feed back into it. Players who missed the deadline, left this
        game after 4 misses, or dropped out of the study are all assigned that
        majority for the TALLY (displayed distribution + consensus) but earn no
        shares, because chosen_option() skips timed_out rows. Consent
        withdrawals are excluded from everything.
        """
        print('Resolving timeouts ...')

        # First pass: mark rows without a genuine on-time vote
        for p in self.get_players():
            if p.chosen_name not in ('Tao', 'Eta'):
                p.timed_out = True

        # Compute majority from valid active votes only
        valid_choices = [
            p.chosen_name for p in self.get_players()
            if not p.timed_out
            and not p.participant.vars.get('withdrew', False)
            and not p.participant.vars.get('dropped_out', False)
        ]
        tao_count = valid_choices.count('Tao')
        eta_count = valid_choices.count('Eta')
        if tao_count > eta_count:
            majority = 'Tao'
        elif eta_count > tao_count:
            majority = 'Eta'
        else:
            majority = random.choice(['Tao', 'Eta'])

        # Second pass: assign appropriately
        for p in self.get_players():
            dropped  = p.participant.vars.get('dropped_out', False)
            withdrew = p.participant.vars.get('withdrew', False)

            left = p.participant.vars.get('left_game_' + Constants.name_in_url, False)

            if withdrew:
                # Never played: out of the tally, the consensus denominator and
                # the share split.
                p.withdrew = True
                p.timed_out = False
                p.was_assigned_on_timeout = False
                p.timeout_resolution = 'withdrew'
                continue

            if left or dropped:
                # Removed from this game (4 misses) or from the study: keeps
                # voting with the majority every remaining round so the group
                # size never changes mid-game, but earns no shares.
                if left:
                    p.left_game = True
                if dropped:
                    p.dropped_out = True
                p.timeout_resolution = 'left_game' if left else 'dropped_out'
                p.timed_out = True          # → chosen_option() skips it: no shares
                p.chosen_name = majority
                p.was_assigned_on_timeout = True
                self._set_tally(p, majority)
                continue

            if p.timed_out:
                # Missed the deadline: counted as majority in the tally, no shares.
                p.chosen_name = majority
                p.was_assigned_on_timeout = True
                p.timeout_resolution = 'majority_vote'
                self._set_tally(p, majority)
            else:
                self._set_tally(p, p.chosen_name)

    # ---------------- Existing game logic (kept) ----------------
    def total_players(self):
        """Store group size and the tally count (real + bot) on every row.

        At the START of each game (round 1) the bot bloc is recomputed from the
        players actually active now (bots_for_active makes bots BOT_FRACTION of the
        final real+bot group), so it tracks the real group instead of the frozen
        recruited-based count. It stays fixed for the rest of the game. Runs before
        apply_bots / record_shown_pct / same_choice, which then read this value.
        """
        all_players = self.get_players()
        n_counted = len(self.tally_players())
        if self.subsession.round_number == 1:
            self.session.vars['n_bots'] = bots_for_active(n_counted)
        n_bots = self.session.vars.get('n_bots', 0)
        for p in all_players:
            p.total_players = len(all_players)
            p.n_active = n_counted + n_bots

    def payoff_decrease(self):
        # Linear pot from the shared schedule (experiment_config.revenue_for_round):
        # 240, 235, …, 125 at round 24. payoff_left[r] stores the value for the NEXT
        # round (r+1), matching how Trial/GameOver read in_round(R-1).payoff_left
        # (round 1 uses the initial payoff_left = STARTING_GC = revenue_for_round(1)).
        print('Calculating payoff ...')
        nxt = revenue_for_round(self.subsession.round_number + 1)
        for p in self.get_players():
            p.payoff_left = nxt

    def chosen_option(self):
        """Share-earning votes only — the tally lives in tally_tao/tally_eta."""
        print('Calculating chosen options ...')
        for p in self.get_players():
            if p.timed_out:
                continue  # no genuine on-time vote; chose_tao/eta stays 0 (no shares)
            if p.chosen_name == 'Tao':
                p.chose_tao = 1
            elif p.chosen_name == 'Eta':
                p.chose_eta = 1

    def apply_bots(self):
        """Compute bot votes for this round (single pass).

        Stage 1 (no previous bot_strategy >= 1):
          - Amplify the majority: most bot → majority, one dissenter → minority.
          - Tied real votes: split bot evenly.
          - After Stage 1 assignment, check combined minority ≤ 1 → trigger Stage 2.
        Stage 2 (any previous round had bot_strategy >= 1):
          - All bot votes go to minority_option side to cascade the minority.
        """
        # Bot count is set per game in total_players (round 1) from the players
        # active then; here we just read it. Within a game it is fixed: departed
        # players keep voting with the majority (see resolve_timeouts) so the group
        # size never shrinks mid-game.
        n_bots = self.session.vars.get('n_bots', 1)

        if n_bots == 0:
            return

        active = self.active_players()
        real_tao = sum(p.chose_tao for p in active)
        real_eta = sum(p.chose_eta for p in active)

        p1 = self.get_player_by_id(1)
        prev_rounds = p1.in_previous_rounds()

        bot_strategy = 0
        minority_option_val = 0
        for prev in prev_rounds:
            if prev.bot_strategy >= 1:
                bot_strategy = max(bot_strategy, prev.bot_strategy)
            if prev.minority_option != 0:
                minority_option_val = prev.minority_option

        if bot_strategy == 0:
            # Stage 1: amplify majority, one bot dissenter
            if real_tao == real_eta:
                v_tao = n_bots // 2
                v_eta = n_bots - v_tao
                print('     Stage 1A: tied → split bot', v_tao, 'Tao', v_eta, 'Eta')
            elif real_tao > real_eta:
                v_tao = n_bots - 1 if n_bots >= 2 else n_bots
                v_eta = n_bots - v_tao
                print('     Stage 1B: Tao majority → bot', v_tao, 'Tao', v_eta, 'Eta')
            else:
                v_eta = n_bots - 1 if n_bots >= 2 else n_bots
                v_tao = n_bots - v_eta
                print('     Stage 1C: Eta majority → bot', v_tao, 'Tao', v_eta, 'Eta')

            combined_tao = real_tao + v_tao
            combined_eta = real_eta + v_eta
            if min(combined_tao, combined_eta) <= 1:
                bot_strategy = 1
                if combined_tao <= combined_eta:
                    minority_option_val = 1  # Tao is minority → cascade to Tao
                else:
                    minority_option_val = 2  # Eta is minority → cascade to Eta
                print('     !!!Break round!!! minority_option =', minority_option_val)
                if minority_option_val == 1:
                    v_tao, v_eta = n_bots, 0
                else:
                    v_tao, v_eta = 0, n_bots
        else:
            bot_strategy = 2
            if minority_option_val == 1:
                v_tao, v_eta = n_bots, 0
            else:
                v_tao, v_eta = 0, n_bots
            print('     Stage 2: all bot →', 'Tao' if minority_option_val == 1 else 'Eta')

        self.bot_votes_tao = v_tao
        self.bot_votes_eta = v_eta
        p1.bot_strategy = bot_strategy
        p1.minority_option = minority_option_val

    def record_shown_pct(self):
        """Store the exact vote percentages the next round's chart will display.

        Uses the same tally basis and formula as Trial.vars_for_template's chart,
        so the recorded numbers are identical to what participants see. Must run
        after resolve_timeouts (tally_*) and apply_bots (bot_votes_*).
        """
        counted = self.tally_players()
        n_bots = self.session.vars.get('n_bots', 0)
        total = len(counted) + n_bots or 1
        tao = sum(p.tally_tao for p in counted) + self.bot_votes_tao
        eta = sum(p.tally_eta for p in counted) + self.bot_votes_eta
        self.shown_pct_tao = round(tao / total * 100, 2)
        self.shown_pct_eta = round(eta / total * 100, 2)

    def same_choice(self):
        print('Comparing choices ...')
        counted = self.tally_players()
        n_bots = self.session.vars.get('n_bots', 0)
        n_active = len(counted) + n_bots
        if n_active == 0:
            print('     !!!No active players left; ending game!!!')
            self.session.vars['max_rounds'] = self.subsession.round_number
            return
        total_tao = sum(p.tally_tao for p in counted) + self.bot_votes_tao
        if total_tao == 0 or total_tao == n_active:
            print('     !!!Choices are the same!!!')
            self.session.vars['max_rounds'] = self.subsession.round_number
        else:
            print('     Choices are different')

    def assign_names(self):
        print('Calculating chosen names ...')
        for p in self.get_players():
            if 'player_name' in p.participant.vars:
                if p.chose_tao == 1:
                    p.tao_names = p.participant.vars['player_name']
                else:
                    p.eta_names = p.participant.vars['player_name']


class Player(BasePlayer):
    # Opaque client payload (see client_payload.py); unpacked into the named
    # fields below in before_next_page and then cleared.
    p = models.LongStringField(blank=True)

    # Per-page mouse value (see mouse_tracking.py); folded into participant-level
    # averages in before_next_page and then cleared.
    m = models.StringField(blank=True)

    # -----------------------------------------------------------------
    # Existing game fields (kept; NOTE choices= removed so the client
    # can submit blank on timeout and we resolve server-side).
    # -----------------------------------------------------------------
    chosen_name = models.StringField(initial='X', blank=True)

    total_players = models.IntegerField()
    # Number of "active" players this round (bots + non-withdrew
    # non-bots). Used for vote-proportion and consensus checks.
    # Stored per-row so analysts can recompute proportions without reading
    # participant.vars.
    n_active = models.IntegerField(blank=True)
    # Mirror of participant.vars['withdrew'] on the Player row, so the CSV
    # explicitly labels withdrew rows without needing participant.vars.
    withdrew = models.BooleanField(initial=False)
    # Mirror of participant.vars['dropped_out']: True once the participant is
    # fully removed from the study — either the TimeoutWarning timer expired
    # (no response) or the browser window was closed. Set on the drop round and
    # on every subsequent round row (resolve_timeouts) so the CSV records it.
    dropped_out = models.BooleanField(initial=False)
    # True once the participant left THIS game after 4 missed deadlines but chose
    # (on the TimeoutWarning) to continue to the next game. They skip this game's
    # remaining rounds; the group is not held up. On prodserver a fully closed
    # browser is auto-submitted via the Trial timeout, so it accrues misses and
    # follows the same path.
    left_game = models.BooleanField(initial=False)
    # chose_* = genuine on-time vote; drives the SHARE split (payment). Stays 0
    # for any row without a real vote (missed / left_game / dropped_out / withdrew).
    chose_eta = models.IntegerField(initial=0)
    chose_tao = models.IntegerField(initial=0)
    # tally_* = the vote as counted in the displayed distribution and the
    # consensus check. Equals chose_* for a genuine vote; for a missed deadline
    # or a departed player it is the assigned majority (which earns nothing).
    tally_tao = models.IntegerField(initial=0)
    tally_eta = models.IntegerField(initial=0)
    game_gc     = models.FloatField(blank=True)      # player's total GC for the game (set at GameOver)
    game_pounds = models.FloatField(blank=True)      # player's GBP reward for the game (set at GameOver)
    game_rate = models.FloatField(blank=True)   # £ per 1 GC this session (group-size dependent)
    cumulative_gc = models.FloatField(blank=True)   # running GC total across games so far
    cumulative_pounds = models.FloatField(blank=True)   # running £ total across games so far
    payoff_left = models.IntegerField(initial=_STARTING_GC)
    tao_names = models.StringField(initial='')
    eta_names = models.StringField(initial='')
    bot_strategy = models.IntegerField(initial=0)
    minority_option = models.IntegerField(initial=0)

    # -----------------------------------------------------------------
    # Reaction-time & onset timing.
    # All *_perf fields are performance.now() values in ms, monotonic
    # per page load (origin = performance.timeOrigin). ISO strings are
    # wall-clock timestamps (client). Server receives them as strings.
    # -----------------------------------------------------------------
    rt_ms = models.FloatField(blank=True)                 # primary RT
    timed_out = models.BooleanField(initial=False)
    was_assigned_on_timeout = models.BooleanField(initial=False)
    # How this row's vote was resolved:
    #   'withdrew'      - declined at consent; excluded from tally and shares
    #   'majority_vote' - missed the deadline; assigned the majority for the
    #                     tally/consensus only, earns no shares
    #   'left_game'     - removed from this game after 4 misses; assigned the
    #                     majority every later round, earns no shares
    #   'dropped_out'   - removed from the study; same treatment as left_game
    #   (blank)         - genuine on-time vote
    timeout_resolution = models.StringField(blank=True)

    page_load_iso = models.StringField(blank=True)
    page_time_origin_ms = models.FloatField(blank=True)   # performance.timeOrigin

    # Round-1-only pre-experiment countdown (10 s). Onset is when the
    # countdown starts; duration is measured (actual elapsed ms).
    countdown_onset_iso = models.StringField(blank=True)
    countdown_onset_perf = models.FloatField(blank=True)
    countdown_duration_ms = models.FloatField(blank=True)

    ready_onset_iso = models.StringField(blank=True)
    ready_onset_perf = models.FloatField(blank=True)

    results_onset_iso = models.StringField(blank=True)
    results_onset_perf = models.FloatField(blank=True)
    results_viewed_ms = models.FloatField(blank=True)

    fixation_onset_iso = models.StringField(blank=True)
    fixation_onset_perf = models.FloatField(blank=True)
    fixation_duration_ms = models.FloatField(blank=True)  # actual, not nominal

    choice_onset_iso = models.StringField(blank=True)
    choice_onset_perf = models.FloatField(blank=True)     # RAF-confirmed paint time

    click_iso = models.StringField(blank=True)
    click_perf = models.FloatField(blank=True)

    submit_iso = models.StringField(blank=True)
    submit_perf = models.FloatField(blank=True)

    # -----------------------------------------------------------------
    # Counterbalancing / response modality
    # -----------------------------------------------------------------
    button_side_tao = models.StringField(blank=True)      # 'left' | 'right'
    chosen_side = models.StringField(blank=True)          # 'left' | 'right'
    input_modality = models.StringField(blank=True)       # 'mouse' | 'touch' | 'pen'

    # JSON-encoded list of {type, t_perf, t_iso} for visibility / focus events
    visibility_log = models.LongStringField(blank=True)

    # Optional free-form client diagnostic blob (JSON). Useful for debugging
    # without having to add a field every time.
    client_diagnostics = models.LongStringField(blank=True)
