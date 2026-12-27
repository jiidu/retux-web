"""Browser shim for ReTux: the game itself (retux.py) runs unmodified.

Every loop in the engine calls Game.regulate_speed(), so that is where control
goes back to the browser until the next animation frame.
"""
import os
import runpy
import sys
import time

import js
import sge
from pyodide.ffi import run_sync
from sge import r

GAME_DIR = "/game"


class WebClock:
    """Replaces pygame's clock, whose tick() would block the browser."""

    def __init__(self):
        self.last_tick = time.perf_counter()

    def tick(self):
        """Return the milliseconds passed since the previous call."""
        now = time.perf_counter()
        elapsed_ms = (now - self.last_tick) * 1000
        self.last_tick = now
        return elapsed_ms


def regulate_speed(self, fps=None):
    """Wait for the browser's next frame and return the time passed in ms.

    Apart from the waiting, this does the same as the original method. The
    browser sets the pace, so fps is not used.
    """
    if not isinstance(r.game_clock, WebClock):
        r.game_clock = WebClock()
        js.window.hideCover()

    run_sync(js.window.nextFrame())
    elapsed_ms = r.game_clock.tick()

    r.cache.prune_time += elapsed_ms
    if r.cache.prune_time >= r.CACHE_PRUNE_TIME:
        r.cache.prune_time = 0
        r.cache.prune()

    return elapsed_ms


def main():
    # Only the English texts are packed into the browser version.
    os.environ["LANGUAGE"] = "en"

    sge.dsp.Game.regulate_speed = regulate_speed
    # The page has its own fullscreen button; SDL must not resize the canvas.
    sge.dsp.Game.fullscreen = property(lambda self: False,
                                       lambda self, value: None)

    sys.argv = ["retux.py", "-p"]
    os.chdir(GAME_DIR)
    runpy.run_path(f"{GAME_DIR}/retux.py", run_name="__main__")
