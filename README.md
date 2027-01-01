# ReTux in the browser

**Play: <https://jiidu.github.io/retux-web/>**

ReTux is a platform game in which Tux the penguin runs and jumps through snowy
levels. This is an unofficial fork that makes the
[original game](https://github.com/retux-game/retux) playable in the browser,
with nothing to install.

![Tux jumping in an icy level with bonus blocks, a snowball enemy and the score](docs/screenshot.webp)

## Requirements

- Chrome or Edge on a computer. The game needs WebAssembly JSPI, and the page
  tells you if your browser lacks it.
- A keyboard. There are no touch controls.
- A download of about 50 MB on the first visit.

The game is saved in your browser, so clearing the site's data also deletes
your saves.

## Controls

| Key                       | Action                         |
| ------------------------- | ------------------------------ |
| <kbd>←</kbd> <kbd>→</kbd> | Move                           |
| <kbd>Space</kbd>          | Jump, enter a level on the map |
| <kbd>Ctrl</kbd>           | Action                         |
| <kbd>Shift</kbd>          | Sneak                          |
| <kbd>Enter</kbd>          | Menu, pause                    |

The keys can be changed in the game's options.

## Development

The game itself is unchanged; everything specific to the browser is in
[`web/`](web/). See [web/README.md](web/README.md) for how to build it and how
it works.

To run the original game on a computer, see [README.txt](README.txt).

## Credits and license

ReTux © The Diligent Circle and other contributors. The browser port is made by
[JP Hakoluoto](https://github.com/jiidu). The graphics are mostly
from the SuperTux project. The game is licensed under the
[GPL-3.0](COPYING); the licenses of the graphics, music and sounds are listed
in [data/LICENSES](data/LICENSES).
