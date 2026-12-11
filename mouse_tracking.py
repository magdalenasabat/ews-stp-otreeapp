"""Per-participant mouse-movement medians.

What is measured (client side, _templates/global/Page.html):
  on every page the browser sums the distance the mouse pointer travelled, in
  units of the window diagonal (so values are comparable across screen sizes),
  and counts pointermove events of pointerType 'mouse' (touch / pen ignored).
  It keeps a hidden form input `m` = "<path>,<count>" up to date, so the value is
  submitted with the page (including oTree's own timeout auto-submits while the
  browser is open).

What is stored (server side, this module):
  two exported numbers per participant, the median over pages of each measure:
      participant.vars['mouse_path_median']    median path length (window diagonals)
      participant.vars['mouse_events_median']  median number of mouse move events
  Both are exported as participant columns via settings.PARTICIPANT_FIELDS.
  The medians are recomputed after every page, so participants who drop out
  still have a value. The per-page value (player.m) is cleared after use; the
  per-page values needed for the median are kept only in the internal, non-exported
  participant.vars['_mouse_pages'] ([[path, ...], [count, ...]]).

Which pages count:
  every Page that uses MouseTracked and has track_mouse = True and is actually
  submitted. The keyboard-driven trial pages (Step) set track_mouse = False.
  Wait pages are not Pages and never count. Pages that are left through a link
  or JS redirect without submitting (Exit Info -> Qualtrics, Leave, Done) cannot
  contribute. A submitted page with no mouse movement counts as 0 / 0.
"""
import math
import statistics

MOUSE_FIELD = 'm'

# Sanity caps: values above these are treated as malformed / forged and ignored.
MAX_PATH = 10000.0      # window diagonals on a single page
MAX_EVENTS = 1000000    # move events on a single page

_PAGES = '_mouse_pages'  # participant.vars key: [[path per page], [count per page]] (not exported)


def parse_mouse_value(raw):
    """'<path>,<count>' -> (path, count), or None if missing / malformed."""
    if not raw:
        return None
    parts = str(raw).split(',')
    if len(parts) != 2:
        return None
    try:
        path, count = float(parts[0]), float(parts[1])
    except ValueError:
        return None
    if not (math.isfinite(path) and math.isfinite(count)):
        return None
    if path < 0 or count < 0 or path > MAX_PATH or count > MAX_EVENTS:
        return None
    return path, count


def record_page(participant, raw):
    """Add one page's value and recompute the participant's medians."""
    value = parse_mouse_value(raw)
    if value is None:
        return False
    path, count = value
    stored = participant.vars.get(_PAGES) or [[], []]
    paths, counts = list(stored[0]) + [path], list(stored[1]) + [count]
    participant.vars[_PAGES] = [paths, counts]
    participant.vars['mouse_path_median'] = round(statistics.median(paths), 4)
    participant.vars['mouse_events_median'] = round(statistics.median(counts), 2)
    return True


class MouseTracked:
    """Page mixin: adds the hidden `m` field and records it before the page's
    own before_next_page runs.

    Usage in an app's pages.py, right after importing Page:
        Page = with_mouse_tracking(Page)
    and set `track_mouse = False` on pages that must not count (Step).

    __init_subclass__ wraps any before_next_page a page defines, so existing
    pages need no super() call. Recording is guarded to run once per request.
    """

    track_mouse = True
    form_model = 'player'

    def get_form_fields(self):
        fields = list(self.form_fields or [])
        if self.track_mouse and MOUSE_FIELD not in fields:
            fields.append(MOUSE_FIELD)
        return fields

    def _record_mouse(self):
        if getattr(self, '_mouse_recorded', False):
            return
        self._mouse_recorded = True
        if not self.track_mouse:
            return
        raw = self.player.field_maybe_none(MOUSE_FIELD)
        record_page(self.participant, raw)
        setattr(self.player, MOUSE_FIELD, '')

    def before_next_page(self):
        self._record_mouse()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        own = cls.__dict__.get('before_next_page')
        if own is None or getattr(own, '_mouse_wrapped', False):
            return

        def before_next_page(self, *args, **kw):
            self._record_mouse()
            return own(self, *args, **kw)

        before_next_page._mouse_wrapped = True
        before_next_page.__doc__ = own.__doc__
        cls.before_next_page = before_next_page


def with_mouse_tracking(page_base):
    """Return a Page base class that includes MouseTracked."""
    return type(page_base.__name__, (MouseTracked, page_base), {'__module__': page_base.__module__})
