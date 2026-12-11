import time

from otree.api import Currency as c, currency_range
from ._builtin import Page, WaitPage
from mouse_tracking import with_mouse_tracking

# Every Page here records mouse-movement medians (Step opts out); see mouse_tracking.py.
Page = with_mouse_tracking(Page)
from .models import Constants
from client_payload import PAYLOAD_FIELD, unpack_into, TRAINING_KEYS, SOUND_CHECK_KEYS

# Shared timing (Training matches the real task) + the global instruction budget.
from experiment_config import Timing, INSTRUCTION_TIME_LIMIT_S


# participant.vars key holding the instruction-phase deadline (epoch seconds).
INSTR_DEADLINE_KEY = 'instr_deadline_ts'


def _withdrew(player):
    """True when this participant chose not to participate."""
    return bool(player.participant.vars.get('withdrew', False))


def _instr_remaining_s(participant):
    """Whole seconds left in the global instruction budget, or None if unset."""
    deadline = participant.vars.get(INSTR_DEADLINE_KEY)
    if deadline is None:
        return None
    return max(0, int(deadline - time.time()))


class InstructionPage(Page):
    """Base for every instruction-phase page (Welcome … GameStart).

    Enforces a single time budget for the whole instruction phase:
      - `js_vars` exposes the deadline so global/Page.html renders a live
        countdown banner on each instruction page;
      - `timeout_seconds` = the remaining budget, so an idle or disconnected
        browser is auto-submitted by oTree at the global deadline and cascades
        onto the pre-game wait page ("forced into the game"). oTree timeout
        submissions use field defaults and skip validation, so the forms on
        these pages submit cleanly.
    The clock is started on the Welcome page (below).
    """

    def is_displayed(self):
        if _withdrew(self.player):
            return False
        # Once the global budget is spent, skip every remaining instruction page
        # (no render/submit) so oTree jumps straight to the wait page instead of
        # visibly flashing through each page.
        rem = _instr_remaining_s(self.participant)
        if rem is not None and rem <= 0:
            return False
        return True

    @property
    def timeout_seconds(self):
        remaining = _instr_remaining_s(self.participant)
        if remaining is None:
            return None
        return max(1, remaining)

    def js_vars(self):
        deadline = self.participant.vars.get(INSTR_DEADLINE_KEY)
        return {'instr_deadline_ms': int(deadline * 1000) if deadline else None}


# ---------------------------------------------------------------------------
# Welcome — first page. Starts the instruction clock, states the time limit,
# and offers an "I don't want to participate" decline (→ no-submission).
# ---------------------------------------------------------------------------
class Welcome(InstructionPage):
    form_model = 'player'
    form_fields = ['withdrew']

    def is_displayed(self):
        # Start the global instruction clock on first arrival.
        if self.participant.vars.get(INSTR_DEADLINE_KEY) is None:
            self.participant.vars[INSTR_DEADLINE_KEY] = time.time() + INSTRUCTION_TIME_LIMIT_S
        return not _withdrew(self.player)

    def vars_for_template(self):
        from experiment_config import MAX_POUNDS_PER_GAME
        # Max bonus = per-game cap × the 5 games; time limit from config (not hardcoded).
        return {
            'max_reward':    '{:.2f}'.format(MAX_POUNDS_PER_GAME * 5),
            'limit_minutes': INSTRUCTION_TIME_LIMIT_S // 60,
        }

    def before_next_page(self):
        if self.player.withdrew:
            self.participant.vars['withdrew'] = True


# ---------------------------------------------------------------------------
# Main instruction / training pages — skipped for withdrew participants.
# ---------------------------------------------------------------------------
class BasicIntro(InstructionPage):
    pass


class SoundCheck(InstructionPage):
    """Participants verify audio is working before GameInstructions."""
    form_model = 'player'
    form_fields = [PAYLOAD_FIELD]   # sound_check_passed / _attempts, packed

    def before_next_page(self):
        unpack_into(self.player, SOUND_CHECK_KEYS)


class GameInstructions(InstructionPage):
    def vars_for_template(self):
        from experiment_config import (
            NUM_ROUNDS, revenue_for_round,
            pounds_for_game, pounds_per_gc_display,
        )

        # Payoff table (linear schedule) built from the shared mechanism.
        payoff_rows = [{'round': r, 'rev': revenue_for_round(r)} for r in range(1, 7)]

        # Group-size-dependent GC→money rate (same basis the payout uses).
        n_bots = self.session.vars.get('n_bots_initial', 1)
        n_real = len([p for p in self.subsession.get_players()
                      if not p.participant.vars.get('withdrew', False)])
        n_total = n_real + n_bots

        # Worked example (round-5 consensus), all numbers derived from the mechanism
        # so they track STARTING_GC. Votes are illustrative; GC/£ are computed.
        ex_round = 5
        ex_revenue = revenue_for_round(ex_round)
        ex_data = [
            ('Lotte', 5, ['Tao', 'Tao', 'Tao', 'Tao', 'Tao']),
            ('Jesse', 4, ['Eta', 'Tao', 'Tao', 'Tao', 'Tao']),
            ('Otto',  1, ['Eta', 'Eta', 'Eta', 'Eta', 'Tao']),
        ]
        ex_total_shares = sum(sh for _, sh, _ in ex_data)
        ex_per_share = round(ex_revenue / ex_total_shares, 2)
        example = []
        for name, sh, votes in ex_data:
            gc = round(ex_revenue * sh / ex_total_shares, 2)
            example.append({
                'name': name, 'shares': sh, 'votes': votes, 'gc': gc,
                'pounds': '{:.2f}'.format(pounds_for_game(gc, n_total)),
            })

        return {
            'payoff_rows':      payoff_rows,
            'last_round':       NUM_ROUNDS,
            'last_rev':         revenue_for_round(NUM_ROUNDS),
            'num_rounds':       NUM_ROUNDS,
            'n_total':          n_total,
            'gc_pounds':        pounds_per_gc_display(n_total),
            'ex_round':         ex_round,
            'ex_revenue':       ex_revenue,
            'ex_total_shares':  ex_total_shares,
            'ex_per_share':     ex_per_share,
            'example':          example,
        }


# ---------------------------------------------------------------------------
# Comprehension checks — all non-withdrew participants.
# ---------------------------------------------------------------------------
class TestingUnderstanding(InstructionPage):
    """All five comprehension questions on one page, revealed one after another
    with inline correct/explanation feedback.

    The answer key and explanations live only here, never in the page: the
    browser sends {q, a} (a = 'T'/'F', the label clicked) via liveSend, and
    live_method stores und<q> (True = correct) and replies with the verdict and
    explanation. First answer per question wins (re-sends are ignored), matching
    the one-answer-per-question UI. und1..5 are therefore not form fields."""

    # q -> (correct label, explanation shown after answering)
    ANSWER_KEY = {
        1: ('T', 'The correct answer is <b>True</b>: in each round you vote for one of the two products by pressing 1 (left) or 0 (right).'),
        2: ('T', 'The correct answer is <b>True</b>: after each round, a chart shows how the votes were split between the two products.'),
        3: ('T', 'The correct answer is <b>True</b>: the revenue generated from the released New Product depends on the number of rounds it took to reach a consensus.'),
        4: ('F', 'The correct answer is <b>False</b>: if Jan endorsed Tao 5 times and Hans endorsed Tao 7 times, Hans has more shares of Tao and earns more GC.'),
        5: ('T', 'The correct answer is <b>True</b>: a new product is released and revenue realised in the round when all employees endorse the same New Product.'),
    }

    @staticmethod
    def live_method(player, data):
        try:
            q = int(data.get('q'))
            a = str(data.get('a'))
        except (AttributeError, TypeError, ValueError):
            return
        if q not in TestingUnderstanding.ANSWER_KEY or a not in ('T', 'F'):
            return
        key, explain = TestingUnderstanding.ANSWER_KEY[q]
        field = 'und%d' % q
        if player.field_maybe_none(field) is None:
            setattr(player, field, a == key)
        ok = bool(getattr(player, field))
        return {player.id_in_group: {'q': q, 'ok': ok, 'x': explain}}


class UnderstandGame(InstructionPage):
    form_model = 'player'
    form_fields = ['undRedo']


class ReadAgain(GameInstructions):
    """Shown once, only to participants who chose 'I want to read the
    instructions again' on UnderstandGame. Re-renders the same GameInstructions
    page (inheriting its vars_for_template), then the flow continues forward to
    GameStart (no re-test)."""
    template_name = 'Intro/GameInstructions.html'

    def is_displayed(self):
        return super().is_displayed() and self.player.undRedo


class GameStart(InstructionPage):
    """Final primer shown right before the waiting room: introduces the two
    products (Tao/Eta) and the 1/0 response keys."""
    pass


# ---------------------------------------------------------------------------
# Training — timed-response practice block.
# ---------------------------------------------------------------------------
class Training(InstructionPage):
    """Timed-response practice block.

    Shown to every non-withdrew participant (regular + bot) so they can
    experience the 3000 ms response deadline before the real task begins.
    Participants must produce TRAINING_PASS_STREAK consecutive in-time,
    correct responses to pass.
    """

    # Response deadline + fixation jitter are inherited from experiment_config
    # so practice matches the real task. To change them, edit
    # /experiment_config.py — do NOT override here.
    TRAINING_DEADLINE_MS      = Timing.RESPONSE_DEADLINE_MS
    TRAINING_FIXATION_MIN_MS  = Timing.FIXATION_MIN_MS
    TRAINING_FIXATION_MAX_MS  = Timing.FIXATION_MAX_MS

    # Training-only feedback / pacing constants. These do NOT appear in the
    # real task, so they stay here.
    TRAINING_FEEDBACK_MS      = 1200   # "Too slow" / "Incorrect" flash duration
    TRAINING_RESULT_MS        = 600    # brief correct result display
    # Blank inter-trial interval after a correct response — jittered uniformly,
    # same range as the real task's pre-stimulus fixation (from experiment_config).
    TRAINING_ITI_MIN_MS       = Timing.FIXATION_MIN_MS
    TRAINING_ITI_MAX_MS       = Timing.FIXATION_MAX_MS
    # Must match the JS pool size in Training.html (3 splits x 4 pairs x 2 sides).
    TRAINING_TRIALS_PER_BLOCK = 24     # kept for data logging
    TRAINING_MAX_BLOCKS       = 2      # kept for data logging
    TRAINING_PASS_STREAK      = 4      # consecutive correct in-time to pass

    form_model = 'player'
    form_fields = [PAYLOAD_FIELD]   # training_* fields, packed; see client_payload.py

    def before_next_page(self):
        unpack_into(self.player, TRAINING_KEYS)

    def vars_for_template(self):
        return {
            'TRAINING_DEADLINE_MS':      self.TRAINING_DEADLINE_MS,
            'TRAINING_FIXATION_MIN_MS':  self.TRAINING_FIXATION_MIN_MS,
            'TRAINING_FIXATION_MAX_MS':  self.TRAINING_FIXATION_MAX_MS,
            'TRAINING_FEEDBACK_MS':      self.TRAINING_FEEDBACK_MS,
            'TRAINING_RESULT_MS':        self.TRAINING_RESULT_MS,
            'TRAINING_ITI_MIN_MS':       self.TRAINING_ITI_MIN_MS,
            'TRAINING_ITI_MAX_MS':       self.TRAINING_ITI_MAX_MS,
            'TRAINING_TRIALS_PER_BLOCK': self.TRAINING_TRIALS_PER_BLOCK,
            'TRAINING_MAX_BLOCKS':       self.TRAINING_MAX_BLOCKS,
            'TRAINING_PASS_STREAK':      self.TRAINING_PASS_STREAK,
        }


# ---------------------------------------------------------------------------
# WaitingPage — holds until all participants (including withdrew) arrive.
# Withdrew players pass through immediately (is_displayed=False) so they
# never block the remaining participants.
# ---------------------------------------------------------------------------
class WaitingPage(WaitPage):
    template_name = 'global/WaitCount.html'
    title_text = "Waiting"
    body_text  = "Waiting for other players…"

    def is_displayed(self):
        return not _withdrew(self.player)

    def vars_for_template(self):
        # Live count of who is present. Bots are folded into the totals (and
        # counted as always present) so participants never learn they exist.
        # Each player marks their own arrival here; waiting players reload every
        # 5 s (WaitCount.html) so the count refreshes.
        from experiment_config import pounds_per_gc_display
        self.participant.vars['arrived_intro'] = True
        real = [p for p in self.group.get_players()
                if not p.participant.vars.get('withdrew', False)
                and not p.participant.vars.get('dropped_out', False)]
        real_present = sum(1 for p in real if p.participant.vars.get('arrived_intro'))
        n_bots = self.session.vars.get('n_bots',
                                       self.session.vars.get('n_bots_initial', 1))

        # Maximal remaining wait — shown ONLY when every recruited spot is filled
        # (all participants have started, i.e. have an instruction deadline) AND
        # the slowest still-instructing participant has < 5 min left on their timer.
        # It is an upper bound (each is forced onto this page at their deadline);
        # the real wait is usually shorter.
        now = time.time()
        participants = self.session.get_participants()
        all_filled = bool(participants) and all(
            p.vars.get(INSTR_DEADLINE_KEY) for p in participants)
        waiting_remaining = [
            p.vars[INSTR_DEADLINE_KEY] - now for p in participants
            if p.vars.get(INSTR_DEADLINE_KEY)
            and not p.vars.get('withdrew')
            and not p.vars.get('arrived_intro')
        ]
        max_wait_s = max(waiting_remaining) if waiting_remaining else 0
        # Show only once all spots are filled 
        show_max_wait = all_filled 
        max_wait_min = max(1, int(-(-max_wait_s // 60)))  # ceil to whole minutes

        return {
            'num_waiting': max(0, len(real) - real_present),
            'num_here':    real_present + n_bots,
            'num_total':   len(real) + n_bots,
            'gc_pounds':   pounds_per_gc_display(len(real) + n_bots),
            'show_max_wait': show_max_wait,
            'max_wait_min':  max_wait_min,
            # The app after this wait page is Game1, whose product names are fixed.
            'option_a':    'Tao',
            'option_b':    'Eta',
        }

    def after_all_players_arrive(self):
        self.group.set_player_names()


page_sequence = [
    Welcome,
    BasicIntro,
    SoundCheck,
    Training,
    GameInstructions,
    TestingUnderstanding,
    UnderstandGame,
    ReadAgain,
    GameStart,
    WaitingPage,
]
