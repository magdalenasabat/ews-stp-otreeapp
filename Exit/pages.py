from otree.api import Currency as c, currency_range
from ._builtin import Page, WaitPage
from mouse_tracking import with_mouse_tracking

# Every Page here records mouse-movement medians (Step opts out); see mouse_tracking.py.
Page = with_mouse_tracking(Page)
from .models import Constants
from random import shuffle


def _withdrew(player):
    """True iff the participant withdrew at the consent page in Intro."""
    return bool(player.participant.vars.get('withdrew', False))


# ---------------------------------------------------------------------------
# NOTE on withdrew handling
# ---------------------------------------------------------------------------
# Every page in this app must skip for withdrew participants so a participant
# who refreshes the browser after withdrawing at consent never lands on a
# questionnaire. The terminal PostWithdraw page (added below, last in the
# page_sequence) is the only page they can reach — it redirects to Prolific.
# ---------------------------------------------------------------------------


class Leave(Page):
    """Shown to participants dropped out for 4 consecutive timeouts.
    Redirects them to Prolific before the questionnaire begins.
    """
    template_name = 'Game1/DroppedOut.html'

    def is_displayed(self):
        return self.participant.vars.get('dropped_out', False)

    def vars_for_template(self):
        base_url = self.session.config.get(
            'prolific_dropped_url',
            'https://app.prolific.com/submissions/complete'
        )
        pid = self.participant.vars.get('prolific_pid', '')
        if pid:
            sep = '&' if '?' in base_url else '?'
            url = base_url + sep + 'PROLIFIC_PID=' + pid
        else:
            url = base_url
        return {'prolific_completion_url': url}


class Summary(Page):
    """Standalone earnings summary shown to completers at the very end, after all
    five games. The per-game results pages no longer show a running total; this
    page sums the per-game amounts stored in participant.vars during each game.
    """
    template_name = 'Exit/FinalResults.html'

    def is_displayed(self):
        return (not _withdrew(self.player)
                and not self.participant.vars.get('dropped_out', False))

    def vars_for_template(self):
        gc = self.participant.vars.get('gc_by_game', {})
        gbp = self.participant.vars.get('gbp_by_game', {})
        return {
            'cumulative_gc': round(sum(gc.values()), 1),
            'cumulative_pounds_str': '{:.2f}'.format(round(sum(gbp.values()), 2)),
        }


class Info(Page):
    template_name = 'Exit/InfoQuestions.html'
    def is_displayed(self):
        # Withdrew participants (declined) and dropped-out participants (removed
        # for missed deadlines) skip the questionnaire; TimeoutExit already
        # redirects dropped players to Prolific completion before this page.
        return (not _withdrew(self.player)
                and not self.participant.vars.get('dropped_out', False))

    def vars_for_template(self):
        label = (self.participant.label or '').strip()
        base = 'https://leidenuniv.eu.qualtrics.com/jfe/form/SV_eYfzQmcAUKjjhzg'
        qualtrics_url = (base + '?participant_label=' + label) if label else base
        return {'qualtrics_url': qualtrics_url}


class FinalPage(Page):
    def is_displayed(self):
        return not _withdrew(self.player)

    def js_vars(player):
        url = player.session.config.get(
            'prolific_completion_url',
            'https://app.prolific.co/submissions/complete'
        )
        return dict(link=url)


# ---------------------------------------------------------------------------
# PostWithdraw — terminal sink page for participants who declined to participate.
#
# It is is_displayed=True only for withdrew participants, and it sits at the end
# of the entire experiment's page_sequence. Once a participant declines on the
# Welcome page (withdrew=1), oTree skips them through every subsequent page (all
# guarded by _withdrew()) until they land here. On refresh, navigation, or any
# other re-entry into the experiment, oTree brings them back to this page, which
# immediately redirects them to Prolific's no-submission URL. This makes the
# redirect robust against browser refresh, back/forward, and tab-close-and-reopen.
# ---------------------------------------------------------------------------
class Done(Page):
    template_name = 'Exit/PostWithdraw.html'
    def is_displayed(self):
        return _withdrew(self.player)

    def vars_for_template(self):
        url = self.session.config.get(
            'prolific_declined_url',
            'https://app.prolific.com/submissions/complete'
        )
        return {'prolific_nosubmission_url': url}


page_sequence = [
    Leave,
    Summary,
    Info,
    Done,
]
