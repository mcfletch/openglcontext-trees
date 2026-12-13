"""The glTF file: meshes any reader draws, and the document that grows them again."""
import json
import os
import struct

import numpy as np
import pytest

from openglcontext_trees.build import grow
from openglcontext_trees.document import DocumentError, TreeDocument
from openglcontext_trees.environment import Environment
from openglcontext_trees.export import EXTRAS_KEY, read_document, tree_bytes, write_tree
from openglcontext_trees.presets import preset
from openglcontext_trees.textures import bark_maps

SMALL = preset('oak').changed(seasons=6, height_limit=8.0, crown_limit=4.0)
DOCUMENT = TreeDocument(SMALL, Environment(region='Canadian Shield', nutrients=0.2), seed=5,
                        trees=2, species='oak')


@pytest.fixture(scope='module')
def glb():
    return tree_bytes(grow(DOCUMENT))


def gltf_json(data):
    length, kind = struct.unpack_from('<II', data, 12)
    return json.loads(data[20:20 + length])


def test_the_file_is_a_glb_of_one_node_with_bark_and_foliage_primitives(glb):
    assert glb[:4] == b'glTF'
    document = gltf_json(glb)
    assert [node['name'] for node in document['nodes']] == ['tree']
    primitives = document['meshes'][0]['primitives']
    assert len(primitives) == 2
    assert all('POSITION' in p['attributes'] and 'indices' in p for p in primitives)


def test_leaves_are_cut_out_by_alpha_and_bark_is_opaque(glb):
    materials = gltf_json(glb)['materials']
    modes = sorted(m.get('alphaMode', 'OPAQUE') for m in materials)
    assert modes == ['MASK', 'OPAQUE']


def test_the_document_travels_in_the_files_extras(glb):
    extras = gltf_json(glb)['extras'][EXTRAS_KEY]
    assert extras['seed'] == 5 and extras['trees'] == 2 and extras['species'] == 'oak'
    assert extras['parameters']['seasons'] == 6


def test_reading_the_file_gives_back_the_document_and_it_grows_the_same_tree(glb):
    restored = read_document(glb)
    assert restored == DOCUMENT
    again = grow(restored)
    original = grow(DOCUMENT)
    assert np.array_equal(again.bark.positions, original.bark.positions)


def test_a_file_on_disk_is_written_and_read_by_path(tmp_path):
    path = tmp_path / 'oak.glb'
    data = write_tree(grow(DOCUMENT), str(path))
    assert path.read_bytes() == data
    assert read_document(str(path)) == DOCUMENT


def test_a_glb_without_a_tree_document_is_refused(tmp_path):
    from OpenGLContext.loaders.gltf.writer import SceneNode, write_glb
    from OpenGLContext.scenegraph.pbrmesh import PBRMesh

    mesh = PBRMesh(positions=np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], np.float32),
                   indices=np.array([0, 1, 2], np.uint32))
    with pytest.raises(DocumentError, match='carries no'):
        read_document(write_glb(SceneNode(mesh=mesh)))


def test_bytes_that_are_not_gltf_are_refused():
    with pytest.raises(DocumentError, match='not a glTF'):
        read_document(b'\x00\x01 not json')


def test_a_tree_without_leaves_is_bark_alone():
    bare = grow(TreeDocument(SMALL.changed(leaves_per_node=0), seed=5))
    assert len(gltf_json(tree_bytes(bare))['meshes'][0]['primitives']) == 1


def test_bark_maps_repeat_seamlessly_and_pale_bark_is_lighter():
    dark, pale = bark_maps(0.0, 64, seed=1), bark_maps(1.0, 64, seed=1)
    assert dark.base.shape == (64, 64, 3) and dark.height.shape == (64, 64)
    assert pale.base.mean() > dark.base.mean() + 0.1
    for maps in (dark, pale):
        wrap = np.abs(maps.height[:, 0] - maps.height[:, -1]).mean()
        inside = np.abs(maps.height[:, 10] - maps.height[:, 11]).mean()
        assert wrap < inside * 4 + 0.05


# -- the chain of levels of detail -----------------------------------------------------------------

def test_a_level_of_detail_file_chains_the_levels_and_ends_in_the_impostor(tmp_path):
    from openglcontext_trees.export import LOD_KEY, write_tree_lod
    from openglcontext_trees.lod import lod_levels

    tree = grow(TreeDocument(preset('linden').changed(seasons=8, height_limit=7.0, crown_limit=3.0), seed=2))
    path = str(tmp_path / 'linden.glb')
    written = write_tree_lod(tree, path, views=2, tile=16, supersample=8)
    assert written == [path]
    with open(path, 'rb') as handle:
        document = gltf_json(handle.read())
    head = document['nodes'][0]
    assert head['extensions']['MSFT_lod']['ids'] == [1, 2, 3]
    coverage = head['extras']['MSFT_screencoverage']
    assert coverage == sorted(coverage, reverse=True) and coverage[-1] == 0.0 and len(coverage) == 4
    levels = lod_levels(tree)
    assert [node['extras'][LOD_KEY]['triangles'] for node in document['nodes'][:3]] == [
        level.triangles for level in levels]
    impostor = [material for material in document['materials'] if 'octahedralViews' in (material.get('extras') or {})]
    assert impostor and impostor[0]['extras']['octahedralViews'] == 2


def test_a_level_of_detail_file_still_carries_the_document_it_was_grown_from(tmp_path):
    from openglcontext_trees.export import write_tree_lod

    tree = grow(TreeDocument(preset('linden').changed(seasons=6, height_limit=6.0, crown_limit=3.0), seed=5))
    path = str(tmp_path / 'linden.glb')
    write_tree_lod(tree, path, impostor=False)
    assert read_document(path).seed == 5


def test_the_finer_levels_can_go_in_files_beside_the_glb(tmp_path):
    from openglcontext_trees.export import write_tree_lod

    tree = grow(TreeDocument(preset('linden').changed(seasons=8, height_limit=7.0, crown_limit=3.0), seed=2))
    path = str(tmp_path / 'linden.glb')
    written = write_tree_lod(tree, path, impostor=False, sidecars=True)
    assert [os.path.basename(name) for name in written] == ['linden.glb', 'linden.lod0.bin']
    assert all(os.path.exists(name) for name in written)


def test_a_file_written_under_the_earlier_package_name_is_read_as_well(glb):
    document = gltf_json(glb)
    earlier = dict(document['extras']['openglcontext_trees'], format='opengl_trees')
    document['extras'] = {'opengl_trees': earlier}
    read = read_document(json.dumps(document).encode('utf-8'))
    assert read.parameters == DOCUMENT.parameters and read.seed == DOCUMENT.seed
    document['extras'] = {'something_else': earlier}
    with pytest.raises(DocumentError):
        read_document(json.dumps(document).encode('utf-8'))
