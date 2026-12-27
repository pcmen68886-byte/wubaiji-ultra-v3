"""GDTF mode layout: fine bytes, repeated emitters, defaults, value ranges and pan travel."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from wubaiji.infrastructure.codecs.gdtf_channels import layout_gdtf_mode, map_gdtf_attribute

pytestmark = pytest.mark.unit


def _dmx(value: int, byte_count: int = 1) -> SimpleNamespace:
    return SimpleNamespace(value=value, byte_count=byte_count)


def _channel(
    attr: str, offset: list[int], default: SimpleNamespace | None = None, functions: list[SimpleNamespace] | None = None
) -> SimpleNamespace:
    logical = SimpleNamespace(attribute=SimpleNamespace(name=attr), channel_functions=functions or [])
    return SimpleNamespace(offset=offset, default=default, logical_channels=[logical], name=attr)


def _function(
    name: str, start: int, sets: list[tuple[str, int]] | None = None, low: float = 0, high: float = 1
) -> SimpleNamespace:
    return SimpleNamespace(
        name=name,
        dmx_from=_dmx(start),
        physical_from=SimpleNamespace(value=low),
        physical_to=SimpleNamespace(value=high),
        channel_sets=[SimpleNamespace(name=n, dmx_from=_dmx(v)) for n, v in sets or []],
    )


def test_fine_bytes_defaults_and_pan_travel() -> None:
    pan = _channel("Pan", [1, 2], _dmx(32768, 2), [_function("Pan 1", 0, low=270, high=-270)])
    layout = layout_gdtf_mode(SimpleNamespace(dmx_channels=[pan, _channel("Dimmer", [3, 4], _dmx(0, 2))]))

    assert layout.channels == ["motor_x", "motor_x_fine", "dimmer", "dimmer_fine"]
    assert layout.defaults == {"motor_x": 128}
    assert layout.motor_ranges == {"motor_x": (-270.0, 270.0)}


def test_repeated_emitters_are_numbered_in_dmx_order() -> None:
    channels = [_channel("ColorAdd_R", [offset]) for offset in (4, 1)]
    channels += [_channel("ColorAdd_W", [2]), _channel("Gobo1", [6])]

    layout = layout_gdtf_mode(SimpleNamespace(dmx_channels=channels))

    assert layout.channels == ["R", "W", "ch_3", "R#2", "ch_5", "function_Gobo1"]
    assert layout.names == {"R#2": "ColorAdd_R", "function_Gobo1": "Gobo1"}


def test_named_channel_sets_become_value_ranges() -> None:
    shutter = _channel(
        "Shutter1", [1], _dmx(32), [_function("Shutter", 0, [("Closed", 0), ("Open", 32)]), _function("Strobe", 64)]
    )

    layout = layout_gdtf_mode(SimpleNamespace(dmx_channels=[shutter]))

    modes = layout.modes["function_Shutter1"]
    assert [(m.name, m.dmx_min, m.dmx_max) for m in modes] == [("Closed", 0, 31), ("Open", 32, 63), ("Strobe", 64, 255)]
    assert layout.defaults == {"function_Shutter1": 32}


@pytest.mark.parametrize(
    ("attr", "code"), [("ColorAdd_RY", "function_ColorAdd_RY"), ("PanRotate", "function_PanRotate")]
)
def test_similar_attribute_names_are_not_conflated(attr: str, code: str) -> None:
    assert map_gdtf_attribute(attr) == code
