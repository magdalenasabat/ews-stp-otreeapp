import json
import math
import random

from otree.api import (
    models, widgets, BaseConstants, BaseSubsession, BaseGroup, BasePlayer,
    Currency as c, currency_range
)

# Shared experiment-wide constants. Edit values in /experiment_config.py
# (project root) — they propagate to both games and the training block.
from experiment_config import (
    Timing,
    NUM_ROUNDS,
    STARTING_GC as _STARTING_GC,
    PAYOFF_DECREMENT_PER_ROUND as _PAYOFF_DECREMENT_PER_ROUND,
    PRODUCT_PAIRS as _PRODUCT_PAIRS,
    revenue_for_round,
    bots_for_active,
)


author = 'Žan Mlakar (original); Magdalena redesigned. Game2 (randomised product pair, slot 0).'

doc = """
Game2 — first of the four randomised-order board meetings (Game2..Game5).

Structurally identical to Game1 (Tao vs Eta): same bot logic,
payoff structure and RT timing machinery. The product pair is read from
session.vars['game_pairs'][GAME_SLOT], shuffled once per session here in
creating_session. n_bots is set by Game1 round 1's
creating_session and reused via session.vars.
"""


class Constants(BaseConstants):
    name_in_url = 'm3'  # neutral token: shown in participant URLs
    players_per_group = None
    num_rounds = NUM_ROUNDS

    # Product names for this game (genuinely app-specific — stay here)
    OPTION_A = 'Alpha'
    OPTION_B = 'Beta'

    # Timing (ms) — mirrored from experiment_config.Timing so game 1, game 2
    # and Training stay in lockstep. Edit /experiment_config.py to change.
    COUNTDOWN_DURATION_MS = Timing.COUNTDOWN_LATER_GAMES_MS
    RESPONSE_DEADLINE_MS  = Timing.RESPONSE_DEADLINE_MS
    RESULTS_DURATION_MS   = Timing.RESULTS_DURATION_MS
    READY_DURATION_MS     = Timing.READY_DURATION_MS
    FIXATION_ROUND1_MS    = Timing.FIXATION_ROUND1_MS
    FIXATION_MIN_MS       = Timing.FIXATION_MIN_MS
    FIXATION_MAX_MS       = Timing.FIXATION_MAX_MS

    STARTING_GC                = _STARTING_GC
    PAYOFF_DECREMENT_PER_ROUND = _PAYOFF_DECREMENT_PER_ROUND


class Subsession(BaseSubsession):
    def creating_session(self):
        print('Game2 creating session round', self.round_number)
        self.session.vars['g2_max_rounds'] = Constants.num_rounds
        self.session.vars['g2_break_round'] = Constants.num_rounds
        if self.round_number == 1 and 'game_pairs' not in self.session.vars:
            pairs = [list(p) for p in _PRODUCT_PAIRS]
            random.shuffle(pairs)
            self.session.vars['game_pairs'] = pairs
            print('game_pairs order:', [p[0] + '/' + p[1] for p in pairs])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

GAME_SLOT = 0  # index into session.vars['game_pairs'] for this app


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


def _get_options(session):
    """Return (option_a, option_b) for this game slot from session.vars."""
    pairs = session.vars.get('game_pairs', _PRODUCT_PAIRS)
    pair = pairs[GAME_SLOT] if GAME_SLOT < len(pairs) else _PRODUCT_PAIRS[GAME_SLOT]
    return pair[0], pair[1]


class Group(BaseGroup):
    bot_votes_a = models.IntegerField(initial=0)
    bot_votes_b = models.IntegerField(initial=0)
    # The exact vote distribution displayed in the NEXT round's feedback chart,
    # recorded so the dataset holds precisely what participants saw.
    shown_pct_a = models.FloatField(blank=True)
    shown_pct_b = models.FloatField(blank=True)

    def active_players(self):
        """Real players whose genuine on-time vote counts for shares."""
        return [p for p in self.get_players() if _is_active(p)]

    def tally_players(self):
        """Real players counted in the distribution and consensus denominator."""
        return [p for p in self.get_players() if _counts_in_tally(p)]

    def _set_tally(self, p, name):
        """Record the vote as counted in the distribution + consensus check.

        Separate from chose_a/chose_b, which stay 0 for anyone without a genuine
        on-time vote so that a majority-assigned vote earns no shares.
        """
        opt_a, opt_b = _get_options(self.session)
        if name == opt_a:
            p.tally_a = 1
        elif name == opt_b:
            p.tally_b = 1

    def resolve_timeouts(self):
        """Assign chosen_name to timed-out players via majority vote."""
        print('G2 Resolving timeouts ...')
        opt_a, opt_b = _get_options(self.session)

        # First pass: mark timed-out rows
        for p in self.get_players():
            if p.chosen_name not in (opt_a, opt_b):
                p.timed_out = True

        # Compute majority from valid active votes only
        valid_choices = [
            p.chosen_name for p in self.get_players()
            if not p.timed_out
            and not p.participant.vars.get('withdrew', False)
            and not p.participant.vars.get('dropped_out', False)
        ]
        a_count = valid_choices.count(opt_a)
        b_count = valid_choices.count(opt_b)
        if a_count > b_count:
            majority = opt_a
        elif b_count > a_count:
            majority = opt_b
        else:
            majority = random.choice([opt_a, opt_b])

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
                p.timed_out = True          # -> chosen_option() skips it: no shares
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

    def total_players(self):
        """Store group size and the tally count (real + bot) on every row.

        At the START of each game (round 1) the bot bloc is recomputed from the
        players active now (bots_for_active makes bots BOT_FRACTION of the final
        real+bot group), so it tracks the real group instead of the frozen recruited-based
        count, and stays fixed for the rest of the game. Runs before apply_bots /
        record_shown_pct / same_choice, which then read this value.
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
        print('G2 Calculating payoff ...')
        for p in self.get_players():
            # Linear pot from the shared schedule (revenue_for_round): 240, 235,
            # ..., 125. payoff_left[r] holds the value for the next round (r+1).
            p.payoff_left = revenue_for_round(self.subsession.round_number + 1)

    def chosen_option(self):
        print('G2 Calculating chosen options ...')
        opt_a, opt_b = _get_options(self.session)
        for p in self.get_players():
            if p.timed_out:
                continue  # timed-out vote not counted; chose_a/b stays 0
            if p.chosen_name == opt_a:
                p.chose_a = 1
            elif p.chosen_name == opt_b:
                p.chose_b = 1

    def apply_bots(self):
        """Identical logic to Game1.apply_bots but for A/B options."""
        # Bot count is set per game in total_players (round 1) from the players
        # active then; here we just read it. Within a game it is fixed: departed
        # players keep voting with the majority (see resolve_timeouts) so the group
        # size never shrinks mid-game.
        n_bots = self.session.vars.get('n_bots', 1)

        if n_bots == 0:
            return

        opt_a, opt_b = _get_options(self.session)
        active = self.active_players()
        real_a = sum(p.chose_a for p in active)
        real_b = sum(p.chose_b for p in active)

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
            if real_a == real_b:
                v_a = n_bots // 2
                v_b = n_bots - v_a
                print('     G2 Stage 1A: tied → split bot', v_a, opt_a, v_b, opt_b)
            elif real_a > real_b:
                v_a = n_bots - 1 if n_bots >= 2 else n_bots
                v_b = n_bots - v_a
                print('     G2 Stage 1B:', opt_a, 'majority → bot', v_a, v_b)
            else:
                v_b = n_bots - 1 if n_bots >= 2 else n_bots
                v_a = n_bots - v_b
                print('     G2 Stage 1C:', opt_b, 'majority → bot', v_a, v_b)

            combined_a = real_a + v_a
            combined_b = real_b + v_b
            if min(combined_a, combined_b) <= 1:
                bot_strategy = 1
                if combined_a <= combined_b:
                    minority_option_val = 1  # opt_a is minority → cascade to opt_a
                else:
                    minority_option_val = 2  # opt_b is minority → cascade to opt_b
                print('     G2 !!!Break round!!! minority_option =', minority_option_val)
                if minority_option_val == 1:
                    v_a, v_b = n_bots, 0
                else:
                    v_a, v_b = 0, n_bots
        else:
            bot_strategy = 2
            if minority_option_val == 1:
                v_a, v_b = n_bots, 0
            else:
                v_a, v_b = 0, n_bots
            print('     G2 Stage 2: all bot →', opt_a if minority_option_val == 1 else opt_b)

        self.bot_votes_a = v_a
        self.bot_votes_b = v_b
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
        a = sum(p.tally_a for p in counted) + self.bot_votes_a
        b = sum(p.tally_b for p in counted) + self.bot_votes_b
        self.shown_pct_a = round(a / total * 100, 2)
        self.shown_pct_b = round(b / total * 100, 2)

    def same_choice(self):
        print('G2 Comparing choices ...')
        counted = self.tally_players()
        n_bots = self.session.vars.get('n_bots', 0)
        n_active = len(counted) + n_bots
        if n_active == 0:
            print('     !!!No active players left; ending game!!!')
            self.session.vars['g2_max_rounds'] = self.subsession.round_number
            return
        total_a = sum(p.tally_a for p in counted) + self.bot_votes_a
        if total_a == 0 or total_a == n_active:
            print('     !!!Choices are the same!!!')
            self.session.vars['g2_max_rounds'] = self.subsession.round_number
        else:
            print('     G2 Choices are different')


class Player(BasePlayer):
    # Opaque client payload (see client_payload.py); unpacked into the named
    # fields below in before_next_page and then cleared.
    p = models.LongStringField(blank=True)

    # Per-page mouse value (see mouse_tracking.py); folded into participant-level
    # averages in before_next_page and then cleared.
    m = models.StringField(blank=True)

    chosen_name = models.StringField(initial='X', blank=True)

    total_players  = models.IntegerField()
    # Number of "active" players this round (bots + non-withdrew
    # non-bots). Used for vote-proportion / consensus checks.
    n_active       = models.IntegerField(blank=True)
    # Mirror of participant.vars['withdrew'] on the Player row.
    withdrew       = models.BooleanField(initial=False)
    # Mirror of participant.vars['dropped_out']: True once removed for missing
    # 4 response deadlines and then the 30 s TimeoutWarning (set on the drop
    # round and every subsequent round row so the CSV records the drop).
    dropped_out    = models.BooleanField(initial=False)
    # Left THIS game after 4 misses but continuing to the next game (per-game
    # key). Skips this game's remaining rounds; excluded from its tally.
    left_game      = models.BooleanField(initial=False)
    chose_a        = models.IntegerField(initial=0)   # Alpha
    chose_b        = models.IntegerField(initial=0)   # Beta
    # tally_* = the vote as counted in the displayed distribution and the
    # consensus check. Equals chose_* for a genuine vote; for a missed deadline
    # or a departed player it is the assigned majority (which earns nothing).
    tally_a        = models.IntegerField(initial=0)
    tally_b        = models.IntegerField(initial=0)
    game_gc        = models.FloatField(blank=True)    # player's total GC for the game (set at GameOver)
    game_pounds    = models.FloatField(blank=True)    # player's GBP reward for the game (set at GameOver)
    game_rate    = models.FloatField(blank=True)   # £ per 1 GC this session (group-size dependent)
    cumulative_gc    = models.FloatField(blank=True)   # running GC total across games so far
    cumulative_pounds    = models.FloatField(blank=True)   # running £ total across games so far
    payoff_left    = models.IntegerField(initial=_STARTING_GC)
    bot_strategy   = models.IntegerField(initial=0)
    minority_option     = models.IntegerField(initial=0)

    # RT & timing fields (same as game 1)
    rt_ms                  = models.FloatField(blank=True)
    timed_out              = models.BooleanField(initial=False)
    was_assigned_on_timeout = models.BooleanField(initial=False)
    # How this row's vote was resolved:
    #   'withdrew'      - declined at consent; excluded from tally and shares
    #   'majority_vote' - missed the deadline; assigned the majority for the
    #                     tally/consensus only, earns no shares
    #   'left_game'     - removed from this game after 4 misses; assigned the
    #                     majority every later round, earns no shares
    #   'dropped_out'   - removed from the study; same treatment as left_game
    #   (blank)         - genuine on-time vote
    timeout_resolution     = models.StringField(blank=True)

    page_load_iso          = models.StringField(blank=True)
    page_time_origin_ms    = models.FloatField(blank=True)
    countdown_onset_iso    = models.StringField(blank=True)
    countdown_onset_perf   = models.FloatField(blank=True)
    countdown_duration_ms  = models.FloatField(blank=True)
    ready_onset_iso        = models.StringField(blank=True)
    ready_onset_perf       = models.FloatField(blank=True)
    results_onset_iso      = models.StringField(blank=True)
    results_onset_perf     = models.FloatField(blank=True)
    results_viewed_ms      = models.FloatField(blank=True)
    fixation_onset_iso     = models.StringField(blank=True)
    fixation_onset_perf    = models.FloatField(blank=True)
    fixation_duration_ms   = models.FloatField(blank=True)
    choice_onset_iso       = models.StringField(blank=True)
    choice_onset_perf      = models.FloatField(blank=True)
    click_iso              = models.StringField(blank=True)
    click_perf             = models.FloatField(blank=True)
    submit_iso             = models.StringField(blank=True)
    submit_perf            = models.FloatField(blank=True)

    button_side_a   = models.StringField(blank=True)   # 'left' | 'right' for Alpha
    chosen_side     = models.StringField(blank=True)
    input_modality  = models.StringField(blank=True)

    visibility_log      = models.LongStringField(blank=True)
    client_diagnostics  = models.LongStringField(blank=True)
