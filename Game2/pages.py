import random

from otree.api import Currency as c, currency_range
from ._builtin import Page, WaitPage
from mouse_tracking import with_mouse_tracking

# Every Page here records mouse-movement medians (Step opts out); see mouse_tracking.py.
Page = with_mouse_tracking(Page)
from experiment_config import pounds_for_game, pounds_per_gc_shown, trial_server_timeout_s, BETWEEN_GAME_AUTOADVANCE_S
from client_payload import PAYLOAD_FIELD, unpack_into, trial_keys, sanitize_trial_response
from .models import Constants, _is_active, _counts_in_tally, _get_options


def _withdrew(player):
    """True iff the participant withdrew at the consent page in Intro."""
    return bool(player.participant.vars.get('withdrew', False))


def _left_game(player):
    """True iff the player left THIS game after 4 misses but is continuing to
    the next game (per-game key, never carries over between games)."""
    return bool(player.participant.vars.get('left_game_' + Constants.name_in_url, False))


def _left_before(player, round_number):
    """True iff the player left THIS game on a round strictly before round_number. They still pass through the wait page of the round they leave on (skipping it mid-wait would hang the group); only later rounds are skipped."""
    lr = player.participant.vars.get('left_round_' + Constants.name_in_url)
    return lr is not None and round_number > lr


class AutoAdvancePage(Page):
    """Between-game page (results / next-game intro): auto-advances after
    BETWEEN_GAME_AUTOADVANCE_S so a slow reader can't hold up the group. A
    countdown is shown below the Next button (see global/Page.html); oTree's
    timeout submits without validation and these pages have no required fields."""
    timeout_seconds = BETWEEN_GAME_AUTOADVANCE_S

    def js_vars(self):
        return {'auto_advance_s': BETWEEN_GAME_AUTOADVANCE_S}


class Sync0(WaitPage):
    """Holds all participants at the boundary between Game 1 and Game 2
    until everyone has finished Game 1. Only shown on round 1.
    Withdrew and dropped-out participants skip so they don't block others.
    """

    template_name = 'global/WaitCount.html'
    title_text = "Waiting"
    body_text  = "Waiting for other players…"

    def is_displayed(self):
        if _withdrew(self.player):
            return False
        if self.participant.vars.get('dropped_out', False):
            return False
        return self.subsession.round_number == 1

    def vars_for_template(self):
        from experiment_config import pounds_per_gc_display
        opt_a, opt_b = _get_options(self.session)
        self.participant.vars['arrived_g2'] = True
        real = [p for p in self.group.get_players()
                if not p.participant.vars.get('withdrew', False)
                and not p.participant.vars.get('dropped_out', False)]
        num_present = sum(1 for p in real if p.participant.vars.get('arrived_g2'))
        n_bots = self.session.vars.get('n_bots',
                                       self.session.vars.get('n_bots_initial', 1))
        return {
            'num_waiting': max(0, len(real) - num_present),
            'num_here':    num_present + n_bots,
            'num_total':   len(real) + n_bots,
            'gc_pounds':   pounds_per_gc_display(len(real) + n_bots),
            'show_max_wait': False,   # max-wait notice is Intro-only
            'max_wait_min':  0,
            # The pair this game will present, so players know what's coming.
            'option_a':    opt_a,
            'option_b':    opt_b,
        }


class Info(AutoAdvancePage):
    """Brief intro shown only at the start of Game 2 (round 1)."""
    template_name = 'Game2/Game2Intro.html'

    def is_displayed(self):
        if _withdrew(self.player):
            return False
        if self.participant.vars.get('dropped_out', False):
            return False
        return self.subsession.round_number == 1

    def vars_for_template(self):
        opt_a, opt_b = _get_options(self.session)
        return {'option_a': opt_a, 'option_b': opt_b}

    def before_next_page(self):
        if not self.participant.vars.get('dropped_out', False):
            self.participant.vars['game_timeouts'] = 0
            self.participant.vars['timeout_warning_shown'] = False


class Step(Page):
    """Identical flow to Game1.Trial but for this game's product pair."""
    track_mouse = False   # keyboard-driven trials: excluded from the mouse medians
    template_name = 'Game2/Trial.html'

    @property
    def timeout_seconds(self):
        # See Game1.Trial: server-side safety timeout so a disconnected /
        # idle browser is auto-submitted as a miss instead of hanging the
        # group. oTree's own timeout widget is hidden in global/Page.html.
        return trial_server_timeout_s(self.round_number, Constants.COUNTDOWN_DURATION_MS)

    form_model = 'player'
    form_fields = [PAYLOAD_FIELD]   # all measures arrive packed; see client_payload.py

    def is_displayed(self):
        if self.participant.vars.get('withdrew', False):
            return False
        if self.participant.vars.get('dropped_out', False):
            return False
        if _left_before(self.player, self.round_number):
            return False
        return self.subsession.round_number <= self.session.vars['g2_max_rounds']

    def vars_for_template(self):
        round_number = self.round_number

        if round_number == 1:
            group_payoff = self.player.payoff_left
        else:
            group_payoff = self.player.in_round(round_number - 1).payoff_left

        prev_results = None
        if round_number > 1:
            prev_round  = round_number - 1
            prev_group  = self.group.in_round(prev_round)
            # Read the percentages recorded at the end of the previous round
            # (Group.record_shown_pct), so the chart and the dataset are identical.
            prev_results = {
                'round_number': prev_round,
                'chose_a': prev_group.shown_pct_a,
                'chose_b': prev_group.shown_pct_b,
            }

        # a_side: randomised once for this game, then fixed. Set-once (NOT gated on
        # round 1) so a re-render/refresh of round 1 can't re-randomise and flip the
        # side between rounds.
        a_side = self.participant.vars.get('a_side')
        if a_side is None:
            a_side = random.choice(['left', 'right'])
            self.participant.vars['a_side'] = a_side

        opt_a, opt_b = _get_options(self.session)
        return {
            'round_number':          round_number,
            'group_payoff':          group_payoff,
            'prev_results':          prev_results,
            'option_a':              opt_a,
            'option_b':              opt_b,
            'COUNTDOWN_DURATION_MS': Constants.COUNTDOWN_DURATION_MS,
            'RESPONSE_DEADLINE_MS':  Constants.RESPONSE_DEADLINE_MS,
            'RESULTS_DURATION_MS':   Constants.RESULTS_DURATION_MS,
            'READY_DURATION_MS':     Constants.READY_DURATION_MS,
            'FIXATION_ROUND1_MS':    Constants.FIXATION_ROUND1_MS,
            'FIXATION_MIN_MS':       Constants.FIXATION_MIN_MS,
            'FIXATION_MAX_MS':       Constants.FIXATION_MAX_MS,
            'a_side':                a_side,
        }

    def before_next_page(self):
        unpack_into(self.player, trial_keys('button_side_a'))
        sanitize_trial_response(self.player, _get_options(self.session), Constants.RESPONSE_DEADLINE_MS)
        pv = self.participant.vars
        if pv.get('dropped_out') or pv.get('withdrew') or _left_game(self.player):
            return
        if self.player.timed_out or self.timeout_happened:
            gt = pv.get('game_timeouts', 0) + 1
            pv['game_timeouts'] = gt
            if gt >= 4:
                # Leave this game so the group is never held up; the TimeoutWarning
                # then lets them continue to the next game or be dropped.
                pv['left_game_' + Constants.name_in_url] = True
                pv['left_round_' + Constants.name_in_url] = self.round_number
                self.player.left_game = True


class Sync(WaitPage):
    title_text = "Waiting"
    body_text  = "Waiting for other players…"

    def is_displayed(self):
        if _withdrew(self.player):
            return False
        if self.participant.vars.get('dropped_out', False):
            return False
        if _left_before(self.player, self.round_number):
            return False
        return self.subsession.round_number <= self.session.vars['g2_max_rounds']

    def after_all_players_arrive(self):
        self.group.resolve_timeouts()
        self.group.total_players()
        self.group.payoff_decrease()
        self.group.chosen_option()
        self.group.apply_bots()
        self.group.record_shown_pct()
        self.group.same_choice()


class Notice(Page):
    timeout_seconds = 30
    template_name = 'Game1/TimeoutWarning.html'

    def is_displayed(self):
        return (
            not _withdrew(self.player)
            and not self.participant.vars.get('dropped_out', False)
            and self.participant.vars.get('game_timeouts', 0) >= 4
            and not self.participant.vars.get('timeout_warning_shown', False)
            # Shown only at the final round: the leaving player first fast-forwards
            # (server-side) past every per-round wait page, so they never block the
            # group while sitting on this 30 s decision page.
            and self.round_number == Constants.num_rounds
        )

    def js_vars(self):
        return {'warn_seconds': self.timeout_seconds}

    def before_next_page(self):
        self.participant.vars['timeout_warning_shown'] = True
        # No response within the timer → out of the study. Clicking Continue keeps
        # them going (left_game already set) → forwarded to the next game.
        if self.timeout_happened:
            self.participant.vars['dropped_out'] = True
            self.player.dropped_out = True



class Summary(AutoAdvancePage):
    """Shown once at the end of Game2. Same logic as Game1.GameOver, using this
    game's product names, and points forward to the next game.
    """
    template_name = 'Game2/Game2Over.html'

    def is_displayed(self):
        if self.participant.vars.get('withdrew', False):
            return False
        if self.participant.vars.get('dropped_out', False):
            return False
        if _left_before(self.player, self.round_number):
            return False
        return self.round_number == self.session.vars.get('g2_max_rounds', Constants.num_rounds)

    def vars_for_template(self):
        consensus_round = self.session.vars.get('g2_max_rounds', Constants.num_rounds)
        n_bots = self.session.vars.get('n_bots', 0)
        OPTION_A, OPTION_B = _get_options(self.session)

        final_group = self.group.in_round(consensus_round)
        real_active = [p for p in final_group.get_players() if _is_active(p)]
        n_active    = len(real_active) + n_bots or 1
        a_votes     = sum(p.chose_a for p in real_active) + final_group.bot_votes_a
        b_votes     = sum(p.chose_b for p in real_active) + final_group.bot_votes_b
        consensus_reached = (a_votes == n_active or b_votes == n_active)
        chart_a_pct = round(a_votes / n_active * 100, 1)
        chart_b_pct = round(b_votes / n_active * 100, 1)
        winning_product = None
        if consensus_reached:
            winning_product = OPTION_A if a_votes == n_active else OPTION_B

        revenue = (Constants.STARTING_GC if consensus_round == 1 else
                   self.player.in_round(consensus_round - 1).payoff_left) if consensus_reached else 0

        player_shares    = 0
        total_shares     = 0
        player_gc        = 0
        player_share_pct = 0

        if consensus_reached and winning_product:
            for r in range(1, consensus_round + 1):
                p_this  = self.player.in_round(r)
                grp_r   = self.group.in_round(r)
                active_r = [p for p in grp_r.get_players() if _is_active(p)]
                if winning_product == OPTION_A:
                    player_shares += p_this.chose_a
                    total_shares  += sum(p.chose_a for p in active_r) + grp_r.bot_votes_a
                else:
                    player_shares += p_this.chose_b
                    total_shares  += sum(p.chose_b for p in active_r) + grp_r.bot_votes_b

            if total_shares > 0:
                player_share_pct = round(player_shares / total_shares * 100, 1)
                player_gc        = round(player_shares / total_shares * revenue, 1)

        # --- GBP conversion (group-size dependent; GC amounts unchanged) ---
        n_total = (len([p for p in self.group.get_players()
                        if not p.participant.vars.get('withdrew', False)])
                   + self.session.vars.get('n_bots_initial', 1))
        player_pounds = pounds_for_game(player_gc, n_total)
        self.player.game_gc     = player_gc       # persist to the data (CSV export)
        self.player.game_pounds = player_pounds
        gc_by_game  = self.participant.vars.setdefault('gc_by_game', {})
        gbp_by_game = self.participant.vars.setdefault('gbp_by_game', {})
        gc_by_game[Constants.name_in_url]  = player_gc
        gbp_by_game[Constants.name_in_url] = player_pounds
        cumulative_gc     = round(sum(gc_by_game.values()), 1)
        cumulative_pounds = round(sum(gbp_by_game.values()), 2)
        # Persist the rate and running totals so the whole money picture is in the flat export.
        self.player.game_rate         = pounds_per_gc_shown(n_total)
        self.player.cumulative_gc     = cumulative_gc
        self.player.cumulative_pounds = cumulative_pounds
        player_pounds_str     = '{:.2f}'.format(player_pounds)
        cumulative_pounds_str = '{:.2f}'.format(cumulative_pounds)

        return {
            'consensus_reached':  consensus_reached,
            'winning_product':    winning_product,
            'losing_product':     (OPTION_B if winning_product == OPTION_A else OPTION_A) if winning_product else None,
            'consensus_round':    consensus_round,
            'revenue':            revenue,
            'chart_a_pct':        chart_a_pct,
            'chart_b_pct':        chart_b_pct,
            'a_side':             self.participant.vars.get('a_side', 'left'),
            'option_a':           OPTION_A,
            'option_b':           OPTION_B,
            'player_shares':      player_shares,
            'total_shares':       total_shares,
            'player_share_pct':   player_share_pct,
            'player_gc':          player_gc,
            'player_pounds':      player_pounds,
            'cumulative_gc':      cumulative_gc,
            'cumulative_pounds':  cumulative_pounds,
            'player_pounds_str':      player_pounds_str,
            'cumulative_pounds_str':  cumulative_pounds_str,
            'max_rounds':         Constants.num_rounds,
        }


page_sequence = [
    Info,
    Sync0,
    Step,
    Sync,
    Notice,
    Summary,
]
