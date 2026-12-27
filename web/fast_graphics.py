"""Faster drawing for SGE in the browser.

WebAssembly has none of the processor specific code SDL uses for transparent
images on a computer, so they are by far the slowest thing to draw.
"""
import math

import pygame
import sge
from sge import r

GRIDS_WITH_SPECIAL_LAYOUT = ("isometric", "hexagonal", "isohex")

original_get_image = r.s_get_image
original_blit_tile_grid = r.tg_blit


def get_image(sprite, *args, **kwargs):
    """Return the image of a sprite in a form that is fast to draw.

    RLE makes SDL skip the fully transparent parts of an image. It is only used
    for images with an alpha channel, because it slows down opaque ones.
    """
    image = original_get_image(sprite, *args, **kwargs)
    if isinstance(image, pygame.Surface):
        flags = image.get_flags()
        if flags & pygame.SRCALPHA and not flags & pygame.RLEACCEL:
            image.set_alpha(image.get_alpha(), pygame.RLEACCEL)
    return image


def visible_tiles(offset, tile_size, view_size, tile_count):
    """Return the range of the tiles that are visible along one axis."""
    first = -int(offset / tile_size)
    end = first + math.ceil(view_size / tile_size) + 1
    return range(max(0, first), min(tile_count, end))


def blit_tile_grid(grid, dest, x, y):
    """Draw a tile grid with cached images.

    The original method converts every visible tile again on every frame.
    """
    if grid.render_method in GRIDS_WITH_SPECIAL_LAYOUT:
        original_blit_tile_grid(grid, dest, x, y)
        return

    row_length = grid.section_length
    columns = visible_tiles(x, grid.tile_width, dest.get_width(), row_length)
    rows = visible_tiles(y, grid.tile_height, dest.get_height(),
                         len(grid.tiles) // row_length)

    # Column by column like the original, as tiles may be larger than the grid.
    for column in columns:
        for row in rows:
            tile = grid.tiles[column + row * row_length]
            if tile is not None:
                position = (int(x + column * grid.tile_width),
                            int(y + row * grid.tile_height))
                dest.blit(get_image(tile, 0), position)


def install():
    """Make SGE use the functions of this module."""
    # SGE's modules import these functions by name, so each has its own copy.
    for module in (r, sge.dsp, sge.gfx):
        module.s_get_image = get_image
        module.tg_blit = blit_tile_grid
