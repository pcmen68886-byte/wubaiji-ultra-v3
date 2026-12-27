"""Turn one GDTF DMX mode into `FixtureProfile` channel fields.

Channel codes follow the convention already used by the `.dfix` importer: `<code>_fine` for the
second byte of a multi-byte channel and `<code>#2`, `<code>#3` for repeated emitters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from wubaiji.domain.fixtures import ChannelModeRange

_EXACT_CODES: dict[str, str] = {
    "dimmer": "dimmer",
    "coloradd_r": "R",
    "colorrgb_red": "R",
    "red": "R",
    "coloradd_g": "G",
    "colorrgb_green": "G",
    "green": "G",
    "coloradd_b": "B",
    "colorrgb_blue": "B",
    "blue": "B",
    "coloradd_w": "W",
    "white": "W",
    "pan": "motor_x",
    "tilt": "motor_y",
}
_BYTE_SUFFIXES = ("", "_fine", "_fine2", "_fine3")


@dataclass(slots=True)
class GdtfChannelLayout:
    """Profile fields derived from one DMX mode."""

    channels: list[str]
    names: dict[str, str] = field(default_factory=dict[str, str])
    defaults: dict[str, int] = field(default_factory=dict[str, int])
    modes: dict[str, tuple[ChannelModeRange, ...]] = field(default_factory=dict[str, tuple[ChannelModeRange, ...]])
    motor_ranges: dict[str, tuple[float, float]] = field(default_factory=dict[str, tuple[float, float]])


def map_gdtf_attribute(attr: str) -> str:
    """Map a GDTF attribute name to a channel code."""
    if not attr:
        return "dimmer"
    return _EXACT_CODES.get(attr.lower(), f"function_{attr}")


def _attribute_name(channel: Any) -> str:
    logical = getattr(channel, "logical_channels", None)
    attr = getattr(logical[0], "attribute", None) if logical else getattr(channel, "attribute", None)
    name = getattr(attr, "name", "") or getattr(attr, "str_link", "") or attr
    return str(name or getattr(channel, "name", "") or "")


def _byte_of(dmx: Any, index: int, width: int) -> int:
    """Byte `index` (0 = coarse) of a GDTF DMX value rescaled to `width` bytes."""
    shift = 8 * (width - int(dmx.byte_count))
    total = int(dmx.value) << shift if shift >= 0 else int(dmx.value) >> -shift
    return (total >> (8 * (width - 1 - index))) & 0xFF


def _functions(channel: Any) -> list[Any]:
    return [fn for lc in (getattr(channel, "logical_channels", None) or ()) for fn in lc.channel_functions]


def _mode_ranges(functions: list[Any]) -> tuple[ChannelModeRange, ...]:
    starts: dict[int, str] = {}
    for fn in functions:
        sets = [s for s in (fn.channel_sets or ()) if str(s.name or "").strip()]
        starts[_byte_of(fn.dmx_from, 0, fn.dmx_from.byte_count)] = str(fn.name or "")
        for item in sets:
            starts[_byte_of(item.dmx_from, 0, item.dmx_from.byte_count)] = str(item.name).strip()
    ordered = sorted(starts.items())
    if len(ordered) < 2:
        return ()
    return tuple(
        ChannelModeRange(name=name, dmx_min=low, dmx_max=ordered[i + 1][0] - 1 if i + 1 < len(ordered) else 255)
        for i, (low, name) in enumerate(ordered)
    )


def _physical_range(functions: list[Any]) -> tuple[float, float] | None:
    if not functions:
        return None
    ends = (float(functions[0].physical_from.value), float(functions[0].physical_to.value))
    return (min(ends), max(ends)) if ends[0] != ends[1] else None


def _add_channel(layout: GdtfChannelLayout, channel: Any, attr: str, code: str) -> None:
    offsets = [int(o) for o in channel.offset]
    default = getattr(channel, "default", None)
    for index, offset in enumerate(offsets[: len(_BYTE_SUFFIXES)]):
        if not 1 <= offset <= len(layout.channels):
            continue
        slot = f"{code}{_BYTE_SUFFIXES[index]}"
        layout.channels[offset - 1] = slot
        if slot.startswith("function_") or "#" in slot:
            layout.names[slot] = attr if index == 0 else f"{attr} Fine"
        if default is not None:
            value = _byte_of(default, index, len(offsets))
            if value:
                layout.defaults[slot] = value
    functions = _functions(channel)
    if code.startswith("function_"):
        ranges = _mode_ranges(functions)
        if ranges:
            layout.modes[code] = ranges
    if code.startswith(("motor_x", "motor_y")):
        physical = _physical_range(functions)
        if physical:
            layout.motor_ranges[code] = physical


def layout_gdtf_mode(mode: Any) -> GdtfChannelLayout:
    """Build slot-ordered channel codes, defaults, value ranges and pan/tilt travel for one mode."""
    addressed = sorted((ch for ch in mode.dmx_channels if ch.offset), key=lambda ch: min(int(o) for o in ch.offset))
    if not mode.dmx_channels:
        return GdtfChannelLayout(["dimmer"])
    footprint = max((max(int(o) for o in ch.offset) for ch in addressed), default=1)
    layout = GdtfChannelLayout([f"ch_{i}" for i in range(1, footprint + 1)])
    seen: dict[str, int] = {}
    for channel in addressed:
        attr = _attribute_name(channel)
        base = map_gdtf_attribute(attr)
        seen[base] = seen.get(base, 0) + 1
        _add_channel(layout, channel, attr, base if seen[base] == 1 else f"{base}#{seen[base]}")
    return layout


__all__ = ["GdtfChannelLayout", "layout_gdtf_mode", "map_gdtf_attribute"]
