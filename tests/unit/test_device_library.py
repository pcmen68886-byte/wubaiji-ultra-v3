"""The built-in stage luminaires and Barco projectors."""

import msgspec

from wubaiji.domain.project import ProjectDocument
from wubaiji.infrastructure.device_library import projector_models, stage_profiles
from wubaiji.infrastructure.scene_rig import build_scene_fixtures
from wubaiji.infrastructure.scene_snapshot import _project_assets
from wubaiji.ui.panels.scene3d.catalog import AUXILIARY_BY_KEY, load_builtin_device_cards
from wubaiji.ui.panels.scene3d.world_builder import _profile


def test_stage_profiles_are_complete_and_listed() -> None:
    profiles = stage_profiles()
    cards = {card.card_id for card in load_builtin_device_cards()}
    assert len(profiles) > 60
    assert set(profiles) <= cards
    for profile in profiles.values():
        assert profile.channel_count == len(profile.channels) <= 512
        assert profile.family in {"moving_head", "par", "bar", "strobe"}


def test_placing_a_stage_card_keeps_names_and_ranges() -> None:
    key = next(k for k in stage_profiles() if "600bsw" in k and k.endswith("35ch"))
    profile = _profile(ProjectDocument(), None, key)
    assert profile.motor_ranges["motor_x"] == (-270.0, 270.0)
    assert profile.function_channel_names


def test_stage_pan_turns_about_the_upright_axis() -> None:
    profile = stage_profiles()["stage:generic:moving-head"]
    from wubaiji.domain.fixtures import FixtureInstance

    fixture = FixtureInstance(id="m1", def_id=profile.id, name="M1", universe=1, start_channel=1)
    doc = msgspec.structs.replace(ProjectDocument(), fixture_profiles=(profile,), fixtures=(fixture,))
    spec = msgspec.json.decode(build_scene_fixtures(doc)[0]["spec_json"])
    axes = {joint["kind"]: joint["axis"] for joint in spec["joints"]}
    assert axes == {"motor_x": [0, 1, 0], "motor_y": [1, 0, 0]}


def test_barco_projector_reaches_the_engine() -> None:
    model = projector_models()["barco-udx-4k32"]
    assert f"projector:{model.id}" in AUXILIARY_BY_KEY
    row = {"id": "p1", "component": "projector", "device": model.id, "position": [0, 2, 8]}
    _, objects, issues = _project_assets((row,), None)
    assert not issues
    params = msgspec.json.decode(objects[0]["params_json"])
    assert params["body_m"] == [0.66, 0.35, 0.83]
    assert params["lumens"] == model.lumens
    assert {"barco-udm-4k15", "barco-udm-w22", "barco-udx-4k40"} <= set(projector_models())
