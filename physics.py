import math

from settings import AIR, PLATFORM, SOLID, TILE


def move_entity(rect, vel, dt, level):
    """Move a rect by velocity, resolving tile collisions.
    Returns (on_ground, blocked_horizontally)."""
    on_ground = False
    prev_bottom = rect.bottom

    rect.x += vel.x * dt
    blocked_x = _resolve_x(rect, vel, level)

    rect.y += vel.y * dt
    if _resolve_y(rect, vel, level, prev_bottom, allow_platforms=True):
        on_ground = True

    return on_ground, blocked_x


def _resolve_x(rect, vel, level):
    blocked = False
    tx0, tx1 = rect.left // TILE, (rect.right - 1) // TILE
    ty0, ty1 = rect.top // TILE, (rect.bottom - 1) // TILE
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            if level.tile(tx, ty) != SOLID:
                continue
            if vel.x > 0:
                rect.right = tx * TILE
            elif vel.x < 0:
                rect.left = (tx + 1) * TILE
            vel.x = 0
            blocked = True
    return blocked


def _resolve_y(rect, vel, level, prev_bottom, allow_platforms):
    landed = False
    tx0, tx1 = rect.left // TILE, (rect.right - 1) // TILE
    ty0, ty1 = rect.top // TILE, (rect.bottom - 1) // TILE
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            t = level.tile(tx, ty)
            if t == SOLID:
                if vel.y > 0:
                    rect.bottom = ty * TILE
                    vel.y = 0
                    landed = True
                elif vel.y < 0:
                    rect.top = (ty + 1) * TILE
                    vel.y = 0
            elif allow_platforms and t == PLATFORM and vel.y > 0:
                if prev_bottom <= ty * TILE + 4:
                    rect.bottom = ty * TILE
                    vel.y = 0
                    landed = True
    return landed


def solid_below(rect, level, ahead=0):
    fx = rect.centerx + ahead
    ty = rect.bottom // TILE
    tx = int(fx) // TILE
    if level.tile(tx, ty) == SOLID:
        return True
    return level.tile(tx, ty) == PLATFORM and rect.bottom % TILE == 0


def check_wall(rect, level, direction):
    """Check if there is a solid wall immediately to the left (-1) or right (1)."""
    tx = (rect.left - 1) // TILE if direction == -1 else rect.right // TILE
    ty0 = rect.top // TILE
    ty1 = (rect.bottom - 1) // TILE
    for ty in range(ty0, ty1 + 1):
        if level.tile(tx, ty) == SOLID:
            return True
    return False

