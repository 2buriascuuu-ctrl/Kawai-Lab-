import numpy as np
import trimesh

from kawaii_lab.importer import iter_scene_meshes


def test_scene_mesh_iterator_preserves_repeated_instances_and_transforms():
    scene = trimesh.Scene()
    mesh = trimesh.creation.box()
    scene.add_geometry(
        mesh,
        geom_name="body",
        node_name="body_left",
        transform=trimesh.transformations.translation_matrix([-2.0, 0.0, 0.0]),
    )
    scene.add_geometry(
        mesh,
        geom_name="body",
        node_name="body_right",
        transform=trimesh.transformations.translation_matrix([3.0, 0.0, 0.0]),
    )

    instances = list(iter_scene_meshes(scene))

    assert len(instances) == 2
    centers = sorted(float(item.vertices[:, 0].mean()) for item in instances)
    assert np.allclose(centers, [-2.0, 3.0])
    assert {item.metadata["kpl_scene_node"] for item in instances} == {
        "body_left",
        "body_right",
    }


def test_scene_mesh_iterator_includes_geometry_without_graph_instances():
    scene = trimesh.Scene()
    scene.geometry["loose"] = trimesh.creation.icosphere(subdivisions=1)

    instances = list(iter_scene_meshes(scene))

    assert len(instances) == 1
    assert len(instances[0].faces) > 0
    assert instances[0].metadata["kpl_geometry_name"] == "loose"
