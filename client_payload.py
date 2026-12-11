"""Opaque client → server payload.

Pages that collect many client-side measures (timestamps, RTs, visibility log,
training stats, sound check) no longer render one named hidden <input> per model
field: the names (rt_ms, visibility_log, button_side_tao …) told anyone reading
the page source exactly what is measured. Instead the page keeps the values in a
JS object under one-letter keys and submits it as a single hidden field `p`
(base64-encoded JSON, see window.__pack in _templates/global/Page.html).

The key → model-field mapping lives only here, on the server. In before_next_page
each page calls unpack_into(player, KEYMAP) to copy the values into the existing
model fields, so the data export (column names, types, codebook) is unchanged.

Values arrive as strings (exactly what the old hidden inputs sent) and are cast
with the same rules oTree's form parsing used; a value that fails to cast, or is
blank, leaves the field untouched (its initial / None value), like an empty
optional form field did before.
"""
import base64
import json

PAYLOAD_FIELD = 'p'


def _to_bool(v):
    s = str(v).strip().lower()
    if s in ('true', '1'):
        return True
    if s in ('false', '0'):
        return False
    raise ValueError(v)


CASTS = {'s': str, 'f': float, 'i': int, 'b': _to_bool}


# Trial page (Game1–Game5). Game1 stores the Tao side in button_side_tao, the
# other games store option A's side in button_side_a; both use key 'w'.
TRIAL_KEYS = {
    'a': ('chosen_name', 's'),
    'b': ('rt_ms', 'f'),
    'c': ('timed_out', 'b'),
    'd': ('page_load_iso', 's'),
    'e': ('page_time_origin_ms', 'f'),
    'g': ('countdown_onset_iso', 's'),
    'h': ('countdown_onset_perf', 'f'),
    'j': ('countdown_duration_ms', 'f'),
    'k': ('ready_onset_iso', 's'),
    'l': ('ready_onset_perf', 'f'),
    'm': ('results_onset_iso', 's'),
    'n': ('results_onset_perf', 'f'),
    'o': ('results_viewed_ms', 'f'),
    'q': ('fixation_onset_iso', 's'),
    'r': ('fixation_onset_perf', 'f'),
    't': ('fixation_duration_ms', 'f'),
    'u': ('choice_onset_iso', 's'),
    'v': ('choice_onset_perf', 'f'),
    'x': ('click_iso', 's'),
    'y': ('click_perf', 'f'),
    'z': ('submit_iso', 's'),
    'A': ('submit_perf', 'f'),
    # 'w' → side field: filled in per game, see trial_keys()
    'B': ('chosen_side', 's'),
    'C': ('input_modality', 's'),
    'D': ('visibility_log', 's'),
    'E': ('client_diagnostics', 's'),
}


def trial_keys(side_field):
    keys = dict(TRIAL_KEYS)
    keys['w'] = (side_field, 's')
    return keys


TRAINING_KEYS = {
    'a': ('training_completed', 'b'),
    'b': ('training_passed_criterion', 'b'),
    'c': ('training_total_trials', 'i'),
    'd': ('training_timeouts', 'i'),
    'e': ('training_wrong_clicks', 'i'),
    'g': ('training_correct_clicks', 'i'),
    'h': ('training_best_streak', 'i'),
    'j': ('training_blocks_run', 'i'),
    'k': ('training_mean_rt_ms', 'f'),
    'l': ('training_trials_json', 's'),
}

SOUND_CHECK_KEYS = {
    'a': ('sound_check_passed', 'b'),
    'b': ('sound_check_attempts', 'i'),
}


def _decode(raw):
    if not raw:
        return None
    try:
        data = json.loads(base64.b64decode(raw).decode('utf-8'))
    except (ValueError, TypeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def unpack_into(player, keymap):
    """Copy the submitted payload into player's model fields.

    Returns True if a payload was decoded. On success the raw payload field is
    cleared (the values now live in their proper columns); an undecodable payload
    is kept as-is so it can be inspected in the export.
    """
    raw = player.field_maybe_none(PAYLOAD_FIELD)
    data = _decode(raw)
    if data is None:
        return False
    for key, (field, kind) in keymap.items():
        if key not in data:
            continue
        value = data[key]
        if value is None or value == '':
            continue
        try:
            setattr(player, field, CASTS[kind](value))
        except (ValueError, TypeError):
            pass
    setattr(player, PAYLOAD_FIELD, '')
    return True


def sanitize_trial_response(player, valid_names, deadline_ms):
    """Server-side check of a Trial submission (never trust the client).

    A response only counts as in-time if it names one of the two products shown
    this game and carries an RT within [0, deadline]. Anything else (forged or
    malformed) is treated exactly like a missed deadline: timed_out=True, RT
    cleared; resolve_timeouts then assigns the majority choice as usual.
    """
    if player.timed_out:
        return
    rt = player.field_maybe_none('rt_ms')
    if (player.field_maybe_none('chosen_name') not in valid_names
            or rt is None or not (0 <= rt <= deadline_ms)):
        player.timed_out = True
        player.rt_ms = None
