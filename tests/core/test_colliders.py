import math
import pytest

from kawaii_physics_lab.core.colliders import Collider


@pytest.mark.parametrize("kind", ["spherical", "capsule", "planar"])
def test_each_supported_collider_kind_roundtrips(kind):
    collider = Collider(
        name="limit", kind=kind, driving_bone="pelvis",
        offset_location=(1.0, 2.0, 3.0), offset_rotation=(4.0, 5.0, 6.0),
        radius=8.0, length=9.0, limit_type="Inner",
    )
    restored = Collider.from_dict(collider.to_dict())
    assert restored == collider


def test_collider_defaults_match_v043():
    collider = Collider(name="default")
    assert collider.radius == 5.0
    assert collider.length == 10.0
    assert collider.enabled is True
    assert collider.limit_type == "Outer"


def test_unknown_collider_kind_is_rejected():
    with pytest.raises(ValueError, match="unknown|desconocido"):
        Collider(name="bad", kind="torus")


@pytest.mark.parametrize("field", ["offset_location", "offset_rotation"])
@pytest.mark.parametrize("value", [(1.0, 2.0), (1.0, 2.0, math.nan), (1.0, math.inf, 3.0)])
def test_collider_vectors_require_three_finite_components(field, value):
    with pytest.raises(ValueError):
        Collider(name="bad", **{field: value})


@pytest.mark.parametrize("field", ["radius", "length"])
def test_negative_collider_dimensions_are_rejected(field):
    with pytest.raises(ValueError):
        Collider(name="bad", **{field: -0.01})
    assert getattr(Collider(name="zero", **{field: 0.0}), field) == 0.0


def test_from_dict_rejects_invalid_vector_dimensions():
    with pytest.raises(ValueError):
        Collider.from_dict({"name": "bad", "offset_location": [0, 1]})
