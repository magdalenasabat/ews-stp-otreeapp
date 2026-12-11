import random

from otree.api import Currency as c, currency_range
from ._builtin import Page, WaitPage
from mouse_tracking import with_mouse_tracking

# Every Page here records mouse-movement medians (Step opts out); see mouse_tracking.py.
Page = with_mouse_tracking(Page)
from experiment_config import pounds_for_game, pounds_per_gc_shown, trial_server_timeout_s, BETWEEN_GAME_AUTOADVANCE_S
from client_payload import PAYLOAD_FIELD, unpack_into, trial_keys, sanitize_trial_response
from .models import Constants, _is_active, _counts_in_tally


def _withdrew(player):
    """True iff the participant declined to participate on the Welcome page."""
    return bool(player.participant.vars.get('withdrew', False))


def _left_game(player):
    """True iff the player left THIS game after 4 misses but is continuing to the
    next game. Per-game key, so it never carries over between games."""
    return bool(player.participant.vars.get('left_game_' + Constants.name_in_url, False))


def _left_before(player, round_number):
    """True iff the player left THIS game on a round STRICTLY BEFORE round_number.

    Used to skip a left player's pages only from the round AFTER they left. They
    still pass through the wait page of the round they leave on, so that round
    resolves normally — skipping it mid-wait would hang the group (oTree does not
    reliably drop a member from a wait set once others are already waiting)."""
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


class Step(Page):
    """Single unified page per round, shown to all players (regular + bots).

    Flow inside the page (driven by JS state machine):
      Round 1:   [get-ready 1s] -> [fixation 1s] -> [choice, 5s deadline] -> submit
      Round >1:  [results 3s]   -> [fixation 500-1000ms jitter] -> [choice, 5s deadline] -> submit

    All timing is captured with performance.now() and submitted as hidden fields.

    Server-side safety timeout: a disconnected / idle browser is auto-submitted by
    oTree (as a missed deadline) instead of hanging the group at the next wait
    page. It is longer than the page's natural client-driven duration, so a present
    participant always submits first via the in-page deadline. oTree's own timeout
    widget is hidden in global/Page.html.
    """
    track_mouse = False   # keyboard-driven trials: excluded from the mouse medians
    template_name = 'Game1/Trial.html'

    @property
    def timeout_seconds(self):
        return trial_server_timeout_s(self.round_number, Constants.COUNTDOWN_DURATION_MS)

    form_model = 'player'
    form_fields = [PAYLOAD_FIELD]   # all measures arrive packed; see client_payload.py

    def is_displayed(self):
        # Withdrew / dropped-out / left-this-game players skip all remaining Trial
        # pages (resolve_timeouts still processes their rows via get_players()).
        if self.participant.vars.get('withdrew', False):
            return False
        if self.participant.vars.get('dropped_out', False):
            return False
        if _left_before(self.player, self.round_number):
            return False
        return self.subsession.round_number <= self.session.vars['max_rounds']

    def vars_for_template(self):
        round_number = self.round_number

        # Payoff shown on the choice block.
        if round_number == 1:
            group_payoff = self.player.payoff_left
        else:
            group_payoff = self.player.in_round(round_number - 1).payoff_left

        # Previous-round results including bot votes.
        prev_results = None
        if round_number > 1:
            prev_round = round_number - 1
            prev_group = self.group.in_round(prev_round)
            # Read the percentages recorded at the end of the previous round
            # (Group.record_shown_pct), so the chart and the dataset are identical.
            prev_results = {
                'round_number': prev_round,
                'chose_tao': prev_group.shown_pct_tao,
                'chose_eta': prev_group.shown_pct_eta,
            }

        # Tao side: randomised once for this game, then fixed. Set-once (NOT gated
        # on round 1) so a re-render/refresh of round 1 can't re-randomise and flip
        # the side between rounds.
        tao_side = self.participant.vars.get('tao_side')
        if tao_side is None:
            tao_side = random.choice(['left', 'right'])
            self.participant.vars['tao_side'] = tao_side

        return {
            'round_number': round_number,
            'group_payoff': group_payoff,
            'prev_results': prev_results,
            'COUNTDOWN_DURATION_MS': Constants.COUNTDOWN_DURATION_MS,
            'RESPONSE_DEADLINE_MS': Constants.RESPONSE_DEADLINE_MS,
            'RESULTS_DURATION_MS': Constants.RESULTS_DURATION_MS,
            'READY_DURATION_MS': Constants.READY_DURATION_MS,
            'FIXATION_ROUND1_MS': Constants.FIXATION_ROUND1_MS,
            'FIXATION_MIN_MS': Constants.FIXATION_MIN_MS,
            'FIXATION_MAX_MS': Constants.FIXATION_MAX_MS,
            'tao_side': tao_side,
        }

    def before_next_page(self):
        unpack_into(self.player, trial_keys('button_side_tao'))
        sanitize_trial_response(self.player, ('Tao', 'Eta'), Constants.RESPONSE_DEADLINE_MS)
        pv = self.participant.vars
        # Nothing to do for players already out of this game's round loop.
        if pv.get('dropped_out') or pv.get('withdrew') or _left_game(self.player):
            return

        # Count a miss on a client-side timeout (timed_out) OR an oTree server-side
        # timeout (timeout_happened) — the latter is how a closed/idle browser is
        # caught on prodserver. resolve_timeouts still marks the row timed_out later.
        if self.player.timed_out or self.timeout_happened:
            gt = pv.get('game_timeouts', 0) + 1
            pv['game_timeouts'] = gt
            print(f'Player {self.player.id_in_group}: game timeouts = {gt}')
            if gt >= 4:
                # Leave this game so the group is not held up from the NEXT round
                # onward. They still finish this round's wait normally (see
                # _left_before). The TimeoutWarning (shown next) lets them continue
                # to the next game; no response in time → dropped from the study.
                pv['left_game_' + Constants.name_in_url] = True
                pv['left_round_' + Constants.name_in_url] = self.round_number
                self.player.left_game = True
                print(f'Player {self.player.id_in_group}: left {Constants.name_in_url} (4 misses)')


class Sync(WaitPage):
    title_text = "Waiting"
    body_text  = "Waiting for other players…"

    def is_displayed(self):
        # Withdrew / dropped-out / left-this-game players skip the wait so an
        # absent browser can never hang the group. resolve_timeouts still
        # processes their rows via get_players().
        if _withdrew(self.player):
            return False
        if self.participant.vars.get('dropped_out', False):
            return False
        if _left_before(self.player, self.round_number):
            return False
        return self.subsession.round_number <= self.session.vars['max_rounds']

    def after_all_players_arrive(self):
        self.group.resolve_timeouts()
        self.group.total_players()
        self.group.payoff_decrease()
        self.group.chosen_option()
        self.group.apply_bots()
        self.group.record_shown_pct()
        self.group.same_choice()
        self.group.assign_names()


class Notice(Page):
    """Shown once, after 4 missed deadlines, to a player who has just left this
    game. A visible countdown gives them a last chance: click Continue to proceed
    to the next game, or — if the timer runs out — they are dropped from the study.
    """
    template_name = 'Game1/TimeoutWarning.html'

    timeout_seconds = 30

    def js_vars(self):
        return {'warn_seconds': self.timeout_seconds}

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

    def before_next_page(self):
        self.participant.vars['timeout_warning_shown'] = True
        # No response within the timer → out of the study. Clicking Continue keeps
        # them going (left_game is already set) → forwarded to the next game.
        if self.timeout_happened:
            self.participant.vars['dropped_out'] = True
            self.player.dropped_out = True



class Summary(AutoAdvancePage):
    """Shown once at the end of the game (the consensus round, or round 24
    if no consensus was reached). Displays the outcome, winning product,
    revenue, and each player's individual GC earnings.
    """
    template_name = 'Game1/GameOver.html'

    def is_displayed(self):
        if self.participant.vars.get('withdrew', False):
            return False
        if self.participant.vars.get('dropped_out', False):
            return False
        if _left_before(self.player, self.round_number):
            return False
        return self.round_number == self.session.vars.get('max_rounds', Constants.num_rounds)

    def vars_for_template(self):
        consensus_round = self.session.vars.get('max_rounds', Constants.num_rounds)
        n_bots = self.session.vars.get('n_bots', 0)

        final_group = self.group.in_round(consensus_round)
        real_active = [p for p in final_group.get_players() if _is_active(p)]
        n_active = len(real_active) + n_bots or 1
        tao_votes = sum(p.chose_tao for p in real_active) + final_group.bot_votes_tao
        eta_votes = sum(p.chose_eta for p in real_active) + final_group.bot_votes_eta
        consensus_reached = (tao_votes == n_active or eta_votes == n_active)
        winning_product = None
        if consensus_reached:
            winning_product = 'Tao' if tao_votes == n_active else 'Eta'

        if consensus_reached:
            revenue = Constants.STARTING_GC if consensus_round == 1 else \
                      self.player.in_round(consensus_round - 1).payoff_left
        else:
            revenue = 0

        player_shares = 0
        total_shares  = 0
        player_gc     = 0
        player_share_pct = 0

        if consensus_reached and winning_product:
            for r in range(1, consensus_round + 1):
                p_this   = self.player.in_round(r)
                grp_r    = self.group.in_round(r)
                active_r = [p for p in grp_r.get_players() if _is_active(p)]
                if winning_product == 'Tao':
                    player_shares += p_this.chose_tao
                    total_shares  += sum(p.chose_tao for p in active_r) + grp_r.bot_votes_tao
                else:
                    player_shares += p_this.chose_eta
                    total_shares  += sum(p.chose_eta for p in active_r) + grp_r.bot_votes_eta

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

        # Final-round vote split for the results chart (same donut as the game).
        chart_tao_pct = round(tao_votes / n_active * 100, 1)
        chart_eta_pct = round(eta_votes / n_active * 100, 1)

        return {
            'consensus_reached':  consensus_reached,
            'winning_product':    winning_product,
            'losing_product':     ('Eta' if winning_product == 'Tao' else 'Tao') if winning_product else None,
            'consensus_round':    consensus_round,
            'revenue':            revenue,
            'chart_tao_pct':      chart_tao_pct,
            'chart_eta_pct':      chart_eta_pct,
            'tao_side':           self.participant.vars.get('tao_side', 'left'),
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
    Step,
    Sync,
    Notice,
    Summary,
]
