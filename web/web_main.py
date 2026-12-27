"""Browser shim for ReTux: the game itself (retux.py) runs unmodified.

Every loop in the engine calls Game.regulate_speed(), so that is where control
goes back to the browser until the next animation frame.
"""
import os
import runpy
import sys
import time

import fast_graphics
import js
import pygame
import sge
from pyodide.ffi import run_sync
from sge import r

GAME_DIR = "/game"

# The browser asks for sound on the same thread that runs the game, so the
# buffer has to last longer than a slow frame. SGE's 512 samples (12 ms) are
# shorter than any frame, which makes Chromium browsers repeat old sound.
# 2048 samples are about 45 ms; more would make the sound effects lag.
AUDIO_BUFFER_SAMPLES = 2048

original_mixer_pre_init = pygame.mixer.pre_init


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


def mixer_pre_init(frequency, size, channels, _buffer):
    """Set up the mixer as SGE asks, but with a buffer that suits browsers."""
    original_mixer_pre_init(frequency, size, channels, AUDIO_BUFFER_SAMPLES)


def fixed_property(value):
    """Return a property that always has this value and ignores changes."""
    return property(lambda self: value, lambda self, new_value: None)


def main():
    # Only the English texts are packed into the browser version.
    os.environ["LANGUAGE"] = "en"

    pygame.mixer.pre_init = mixer_pre_init
    sge.dsp.Game.regulate_speed = regulate_speed
    # The page has its own fullscreen button; SDL must not resize the canvas.
    sge.dsp.Game.fullscreen = fixed_property(False)
    # Draw in the game's own size and let the browser enlarge the canvas, which
    # costs nothing. Otherwise SGE enlarges every frame to the size of the page.
    sge.dsp.Game.scale = fixed_property(1)
    fast_graphics.install()

    sys.argv = ["retux.py", "-p"]
    os.chdir(GAME_DIR)
    runpy.run_path(f"{GAME_DIR}/retux.py", run_name="__main__")
