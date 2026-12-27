# ReTux in the browser

Runs the unmodified `retux.py` in the browser with
[Pyodide](https://pyodide.org) and its pygame-ce package. The browser port is
made by [JP Hakoluoto](https://github.com/jiidu).

## Build and run

    python3 web/build.py
    python3 -m http.server 8000 -d web/dist

The first build downloads about 390 MB into `web/.cache/`. By default only the
music of the first levels is included; `--all-music` includes everything.

## Publishing

Every push to `main` builds the browser version and publishes it at
<https://jiidu.github.io/retux-web/> (`.github/workflows/pages.yml`).

## How it works

- `build.py` packs the game, its libraries and Pyodide into `dist/`.
- `loader.js` downloads and starts them, and copies the saves to localStorage.
- `web_main.py` replaces the engine's frame limiter, `Game.regulate_speed()`,
  with one that waits for the browser's next animation frame. It also enlarges
  the sound buffer, because sound is produced on the same thread as the game.
- `fast_graphics.py` replaces the slowest drawing functions of the engine. The
  game is always drawn in 800x480, and the browser enlarges the canvas.

The version shown next to the FPS meter is `WEB_VERSION` in `build.py`.

Waiting inside synchronous Python code needs WebAssembly JSPI
(`WebAssembly.Suspending`). The page tells the player if the browser lacks it.

## Known limitations

- English only: the other locales and their fonts are not packed.
- No touch controls.
- The scale method in the game's video options has no effect, because the browser
  does the scaling.
