import os

# Properties in SESSION_CONFIG_DEFAULTS are inherited by every config in
# SESSION_CONFIGS unless a config overrides them. Access them in app code via
# self.session.config, e.g. self.session.config['prolific_completion_url'].

# Earnings are NOT handled by oTree's native payment system (Player.payoff is never
# assigned). They are tracked as GC and converted to £ (see experiment_config.py:
# pounds_for_game) into the game_gc / game_pounds / game_rate fields, and paid out as
# a Prolific bonus. oTree REQUIRES real_world_currency_per_point and participation_fee
# in this dict, so they are kept but unused: the fee is 0 (base pay is via Prolific) and
# the per-point rate is left at 1 (native payoff stays 0, so it never converts anything).
SESSION_CONFIG_DEFAULTS = {
    'real_world_currency_per_point': 1,
    'participation_fee': 0,
    'doc': "",
    # Prolific redirect URLs — one completion code (cc=...) per exit type.
    #   prolific_completion_url: normal completers (redirected by Qualtrics at the
    #                            end of the questionnaire, not by an in-app page).
    #   prolific_dropped_url:    participants removed for missed deadlines (Exit.TimeoutExit).
    #   prolific_declined_url:   participants who declined to participate (Exit.PostWithdraw).
    'prolific_completion_url':    'https://app.prolific.com/submissions/complete?cc=C1IQ3UTM',
    'prolific_dropped_url':       'https://app.prolific.com/submissions/complete?cc=CZ6I7Z5A',
    'prolific_declined_url':      'https://app.prolific.com/submissions/complete?cc=C1GHBQVS',
}

# Game1 (Tao/Eta) is fixed and first. Game2–Game5 draw the four product pairs
# in a random order chosen per session in Game2.creating_session.
SESSION_CONFIGS = [
    {
        'name': 'full_experiment',
        'num_demo_participants': 3,
        'app_sequence': [
            'Intro',
            'Game1', 'Game2', 'Game3', 'Game4', 'Game5',
            'Exit',
        ],
    },
    {
        'name': 'games_only',
        'num_demo_participants': 3,
        'app_sequence': ['Game1', 'Game2', 'Game3', 'Game4', 'Game5'],
    },
    {
        'name': 'exit_only',
        'num_demo_participants': 1,
        'app_sequence': ['Exit'],
    },
]

# Participant-level columns in the data export (values live in participant.vars).
#   mouse_path_median / mouse_events_median: median per-page mouse travel (window diagonals)
#   and median per-page mouse-move event count, over submitted non-trial pages.
#   See mouse_tracking.py.
PARTICIPANT_FIELDS = ['mouse_path_median', 'mouse_events_median']

# ISO-639 language code (e.g. de, fr, ja, ko, zh-hans).
LANGUAGE_CODE = 'en'

# Currency (e.g. EUR, GBP, CNY, JPY).
REAL_WORLD_CURRENCY_CODE = 'GBP'
USE_POINTS = True

ROOMS = [
    {
        'name': 'live_room',
        'display_name': 'Study',  # shown to participants on the room page
    },
]

# 'STUDY' locks the whole site behind the admin login and hides the demo pages —
# appropriate for a live study. (For open local development, temporarily set this
# to 'DEMO' or comment it out.)
AUTH_LEVEL = 'STUDY'

# The admin USERNAME is fixed here. The admin PASSWORD is never written in this
# file: in production (OTREE_PRODUCTION=1) it MUST come from the environment
# variable OTREE_ADMIN_PASSWORD; there is deliberately no fallback, so a
# misconfigured server refuses to start instead of running with a password that
# is written in this file. The password fallback below applies to local
# development only. (SECRET_KEY is handled separately, further down.)
_PRODUCTION = os.environ.get('OTREE_PRODUCTION') not in (None, '', '0')


def _required_env(name, dev_default):
    value = os.environ.get(name)
    if value:
        return value
    if _PRODUCTION:
        raise RuntimeError(f'Environment variable {name} must be set in production.')
    return dev_default


ADMIN_USERNAME = 'social-tipping'
ADMIN_PASSWORD = _required_env('OTREE_ADMIN_PASSWORD', 'dev-only-password')

DEMO_PAGE_INTRO_HTML = """
Here are some oTree games.
"""

# SECRET_KEY signs admin login cookies and participant sessions; oTree will not
# start without one. It is fixed here (as in oTree's own project template) so the
# server needs no extra environment variable; OTREE_SECRET_KEY overrides it if set.
# oTree mixes the admin password into its signing secret, so this key alone does
# not let anyone forge a login. Don't share it anyway.
SECRET_KEY = os.environ.get('OTREE_SECRET_KEY') or 'n3PWDeW_f_kRTpwqhaHZRGo516imheT0VqUZN-MteEvYzfb2_VY'

# Apps listed in SESSION_CONFIGS do not need to be repeated here.
INSTALLED_APPS = ['otree']
