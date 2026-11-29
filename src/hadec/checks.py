"""Conferência de valores lidos de arquivos: o que não serve vira ValueError."""

import math

from .cuts import MAX_SECONDS
from .models import Region

# o que um arquivo estragado ou editado à mão pode causar
BAD = (ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError, RecursionError)


def number(low: float, high: float):
    def read(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError
        if not low <= v <= high:
            raise ValueError
        return float(v)
    return read


def whole(low: int):
    def read(v):
        if isinstance(v, bool) or not isinstance(v, int) or v < low:
            raise ValueError
        return v
    return read


def seconds(v):
    return round(number(0, MAX_SECONDS)(v) * 2) / 2


def choice(*options):
    def read(v):
        if v not in options:
            raise ValueError
        return v
    return read


def boolean(v):
    if not isinstance(v, bool):
        raise ValueError
    return v


def text(v):
    if not isinstance(v, str):
        raise ValueError
    return v


def texts(v):
    if not isinstance(v, list):
        raise ValueError
    return [text(x) for x in v]


def optional(read):
    return lambda v: None if v is None else read(v)


def region(v) -> Region:
    unit = number(0, 1)
    r = Region(unit(v["x"]), unit(v["y"]), unit(v["w"]), unit(v["h"]))
    if r.w <= 0 or r.h <= 0:
        raise ValueError
    return r
