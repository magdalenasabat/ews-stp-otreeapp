from otree.api import (
    models, widgets, BaseConstants, BaseSubsession, BaseGroup, BasePlayer,
    Currency as c, currency_range
)


author = 'Magdalena Sabat, based on original by Žan Mlakar'

doc = """
Introduction to the Early Warning Signals in Social Tipping Points study.
"""


class Constants(BaseConstants):
    name_in_url = 'a4'  # neutral token: shown in participant URLs
    players_per_group = None
    num_rounds = 1


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    def set_player_names(self):
        # nick_name is no longer collected; set an empty string so downstream
        # code reading participant.vars['player_name'] (assign_names in Game1)
        # doesn't crash. Empty strings are harmless: nickname display was removed.
        for player in self.get_players():
            player.participant.vars['player_name'] = ''


class Player(BasePlayer):
    # Opaque client payload (see client_payload.py); unpacked into the named
    # fields below in before_next_page and then cleared.
    p = models.LongStringField(blank=True)

    # Per-page mouse value (see mouse_tracking.py); folded into participant-level
    # averages in before_next_page and then cleared.
    m = models.StringField(blank=True)


    # ------------------------------------------------------------------
    # Withdrawal flag — set to 1 when a participant declines to participate
    # (the "I don't want to participate" button on the Welcome page). All
    # subsequent pages skip via is_displayed(); other participants are not
    # held up at wait pages. blank=True so the decline submission validates.
    # ------------------------------------------------------------------
    withdrew = models.IntegerField(initial=0, blank=True)

    und1 = models.BooleanField()
    und2 = models.BooleanField()
    und3 = models.BooleanField()
    und4 = models.BooleanField()
    und5 = models.BooleanField()

    # True = "I want to read the instructions again" (shows ReadAgain); False = ready to start.
    undRedo = models.BooleanField()

    # ------------------------------------------------------------------
    # Training / practice block outcomes.
    # Participants practice clicking a button before the 3000 ms deadline
    # before the main task starts. Logged once per participant.
    # ------------------------------------------------------------------
    training_completed = models.BooleanField(initial=False)
    training_passed_criterion = models.BooleanField(initial=False)
    training_total_trials = models.IntegerField(initial=0)
    training_timeouts = models.IntegerField(initial=0)
    training_wrong_clicks = models.IntegerField(initial=0)  # clicked non-matching side in-time
    training_correct_clicks = models.IntegerField(initial=0)
    training_best_streak = models.IntegerField(initial=0)
    training_blocks_run = models.IntegerField(initial=0)
    training_mean_rt_ms = models.FloatField(blank=True)

    # Full per-trial log as JSON. Array of objects with:
    # {block, trial_in_block, cue, chosen_side, correct, rt_ms, timed_out,
    #  choice_onset_perf, click_perf, t_iso}
    training_trials_json = models.LongStringField(blank=True)

    # Sound check — captured on the SoundCheck page before GameInstructions.
    sound_check_passed   = models.BooleanField(blank=True)
    sound_check_attempts = models.IntegerField(initial=0)
