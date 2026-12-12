# Fusion180RefreshForcer

import os
import threading
import time
import traceback

import adsk.core

# Milliseconds between cursor-position polls.
POLL_INTERVAL_MS = 20
# Fire the first refresh this long after the cursor stops.
DEBOUNCE_MS = 80
# Fire a second safety refresh this long after the cursor stops.
SECOND_SHOT_MS = 300
# Fallback periodic refresh interval when cursor polling fails.
FALLBACK_INTERVAL_MS = 100

EVENT_ID = 'Fusion180RefreshForcerTick'

_app = None
_handlers = []
_stop_event = None
_thread = None
_logged_error = False
_user32 = None
_user32_failed = False


def _get_user32():
    global _user32, _user32_failed
    if _user32 is None and not _user32_failed:
        try:
            import ctypes
            _user32 = ctypes.windll.user32
        except Exception:
            _user32_failed = True
    return _user32


def _cursor_pos():
    """Return (x, y) of the cursor, or None if unavailable."""
    user32 = _get_user32()
    if user32 is None:
        return None
    try:
        import ctypes

        class POINT(ctypes.Structure):
            _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]

        pt = POINT()
        if user32.GetCursorPos(ctypes.byref(pt)):
            return (pt.x, pt.y)
    except Exception:
        pass
    return None


def _is_foreground():
    """True if Fusion's process owns the foreground window.

    Returns True when the check is unavailable, so gating never
    blocks refreshes on a guess.
    """
    user32 = _get_user32()
    if user32 is None:
        return True
    try:
        import ctypes
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return True
        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value == os.getpid()
    except Exception:
        return True


class _TickHandler(adsk.core.CustomEventHandler):
    def notify(self, args):
        global _logged_error
        try:
            viewport = _app.activeViewport
            if viewport is not None:
                viewport.refresh()
        except Exception:
            # Never let a refresh failure spam dialogs or kill the
            # timer; log once to Fusion's text commands window.
            if not _logged_error:
                _logged_error = True
                try:
                    _app.log(
                        'Fusion180RefreshForcer: refresh failed\n'
                        + traceback.format_exc()
                    )
                except Exception:
                    pass


class _TimerThread(threading.Thread):
    def __init__(self, stop_event):
        threading.Thread.__init__(self)
        self.daemon = True
        self._stop_event = stop_event

    def _fire(self):
        if not _is_foreground():
            return True
        try:
            _app.fireCustomEvent(EVENT_ID)
            return True
        except Exception:
            # Fusion is shutting down or the event was
            # unregistered; stop quietly.
            return False

    def run(self):
        poll_s = POLL_INTERVAL_MS / 1000.0
        debounce_s = DEBOUNCE_MS / 1000.0
        second_s = SECOND_SHOT_MS / 1000.0
        fallback_s = FALLBACK_INTERVAL_MS / 1000.0
        last_pos = _cursor_pos()
        last_move = None      # monotonic time of last movement
        shots_fired = 0       # refreshes fired for the current stop
        next_fallback = 0.0
        while not self._stop_event.wait(poll_s):
            now = time.monotonic()
            pos = _cursor_pos()
            if pos is None:
                # Polling unavailable: periodic fallback refresh.
                if now >= next_fallback:
                    if not self._fire():
                        break
                    next_fallback = now + fallback_s
                continue
            if pos != last_pos:
                last_pos = pos
                last_move = now
                shots_fired = 0
                continue
            if last_move is None:
                continue
            stopped_for = now - last_move
            if shots_fired == 0 and stopped_for >= debounce_s:
                if not self._fire():
                    break
                shots_fired = 1
            elif shots_fired == 1 and stopped_for >= second_s:
                if not self._fire():
                    break
                shots_fired = 2


def run(context):
    global _app, _stop_event, _thread
    _app = adsk.core.Application.get()

    custom_event = _app.registerCustomEvent(EVENT_ID)
    handler = _TickHandler()
    custom_event.add(handler)
    _handlers.append(handler)

    _stop_event = threading.Event()
    _thread = _TimerThread(_stop_event)
    _thread.start()

    # Keep the add-in alive after run() returns.
    adsk.autoTerminate(False)


def stop(context):
    global _stop_event, _thread
    if _stop_event is not None:
        _stop_event.set()
    if _thread is not None:
        _thread.join(timeout=2.0)
        _thread = None
    if _app is not None:
        try:
            _app.unregisterCustomEvent(EVENT_ID)
        except Exception:
            pass
    _handlers.clear()
