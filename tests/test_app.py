"""The command line, the control panel, and the editor run in a real window."""
import os
import subprocess
import sys
import textwrap

import numpy as np
import pytest
from PIL import Image

from openglcontext_trees.build import grow
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.editor.app import build_parser, starting_document
from openglcontext_trees.editor.model import EditorModel
from openglcontext_trees.editor.panel import REGION_BIOME, ControlPanel
from openglcontext_trees.environment import NUTRIENT_LEVELS
from openglcontext_trees.export import write_tree
from openglcontext_trees.parameters import controls
from openglcontext_trees.presets import preset

SMALL = preset('sugar maple').changed(seasons=5, height_limit=8.0, crown_limit=4.0)


def parse(*arguments):
    return starting_document(build_parser().parse_args(list(arguments)))


def test_with_no_arguments_the_editor_opens_on_an_oak():
    document, path = parse()
    assert document.species == 'oak' and document.parameters == preset('oak')
    assert path == 'oak.glb'


def test_options_choose_the_species_seed_seasons_trees_and_site():
    document, _ = parse('--species', 'pine', '--seed', '9', '--seasons', '7', '--trees', '3',
                        '--region', 'Japan', '--soil', 'poor')
    assert document.species == 'pine' and document.seed == 9 and document.trees == 3
    assert document.parameters.seasons == 7 and document.parameters.phyllotaxis == 'whorl'
    assert document.environment.region == 'Japan'
    assert document.environment.nutrients == NUTRIENT_LEVELS['poor']


def test_the_season_option_sets_the_time_of_year():
    document, _ = parse('--season', 'winter')
    assert document.time_of_year == 0.0
    assert parse()[0].time_of_year == parse('--season', 'summer')[0].time_of_year


def test_the_health_option_sets_how_well_the_tree_is():
    assert parse('--health', '0.3')[0].health == 0.3
    assert parse()[0].health == 1.0


def test_a_saved_tree_is_opened_whole_and_options_change_it(tmp_path):
    saved = TreeDocument(SMALL, seed=5, trees=2, species='sugar maple')
    path = tmp_path / 'tree.glb'
    write_tree(grow(saved), str(path))
    document, name = parse(str(path))
    assert document == saved and name == str(path)
    changed, _ = parse(str(path), '--seed', '8')
    assert changed.seed == 8 and changed.trees == 2 and changed.parameters == SMALL


def test_a_file_that_is_not_there_is_an_error():
    with pytest.raises(OSError):
        parse('no-such-tree.glb')


@pytest.fixture
def panel():
    model = EditorModel(TreeDocument(SMALL, species='sugar maple'))
    calls = {'save': [], 'open': [], 'lod': []}
    built = ControlPanel(model, 'tree.glb', calls['save'].append, calls['open'].append,
                         on_save_lod=calls['lod'].append)
    return built, model, calls


def test_every_numeric_parameter_has_a_slider_with_its_range(panel):
    built, _, _ = panel
    assert set(built._sliders) == set(controls())
    for name, control in controls().items():
        slider = built._sliders[name]
        assert (slider.minimum, slider.maximum) == (control.minimum, control.maximum)


def test_moving_a_slider_changes_the_document(panel):
    built, model, _ = panel
    built._sliders['branching_angle'].write(75.0)
    assert model.document.parameters.branching_angle == 75.0
    built._sliders['max_shoot'].write(3.0)
    assert model.document.parameters.max_shoot == 3
    built.seed.write(42.0)
    assert model.document.seed == 42
    built.trees.write(3.0)
    assert model.document.trees == 3


def test_choosing_a_species_replaces_the_values_the_sliders_show(panel):
    built, model, _ = panel
    built.species.write('pine')
    assert model.document.species == 'pine'
    assert built._sliders['apical_control'].value == pytest.approx(preset('pine').apical_control)
    assert built._choices['phyllotaxis'].value == 'whorl'
    assert built._choices['leaf_type'].value == 'needle_pine'


def test_refreshing_the_widgets_does_not_edit_the_document_back(panel):
    built, model, _ = panel
    heard = []
    model.listen(heard.append)
    model.load(TreeDocument(preset('oak'), species='oak'))
    assert heard == ['document']
    assert built.species.value == 'oak'


def test_the_season_widgets_set_the_time_of_year_and_follow_each_other(panel):
    built, model, _ = panel
    built.season.write('winter')
    assert model.document.time_of_year == 0.0 and built.year.value == 0.0
    built.year.write(0.78)
    assert model.document.time_of_year == pytest.approx(0.78)
    assert built.season.value == 'autumn'


def test_the_site_widgets_change_the_environment(panel):
    built, model, _ = panel
    built.region.write('Canadian Shield')
    built.biome.write('boreal forest')
    built.soil.write('barren rock')
    assert model.document.environment.region == 'Canadian Shield'
    assert model.document.environment.biome == 'boreal forest'
    assert model.document.environment.nutrients == NUTRIENT_LEVELS['barren rock']
    built.biome.write(REGION_BIOME)
    assert model.document.environment.biome == ''
    built.nutrients.write(0.33)
    assert model.document.environment.nutrients == pytest.approx(0.33)
    assert built.soil.value == 'custom'


def test_the_buttons_save_open_and_add_a_season(panel):
    built, model, calls = panel
    built.file.value = 'elsewhere.glb'
    built._click_save(None)
    built._click_open(None)
    assert calls == {'save': ['elsewhere.glb'], 'open': ['elsewhere.glb'], 'lod': []}
    seasons = model.document.parameters.seasons
    built._click_step(None)
    assert model.document.parameters.seasons == seasons + 1
    built.say('hello')
    assert built.status.text == 'hello'


def test_the_panel_docks_down_the_right_of_the_window(panel):
    from OpenGLContext.ui.metrics import REFERENCE_METRICS

    built, _, _ = panel
    built.panel.layout((1400, 900), REFERENCE_METRICS)
    rect = built.panel.rect
    assert rect.x + rect.width == 1400 and rect.y == 0 and rect.height == 900
    assert built.panel.dock_width == rect.width <= 1400 * 0.4


SCRIPT = textwrap.dedent('''
    import sys
    from types import SimpleNamespace
    from openglcontext_trees.editor.app import TreeEditorContext, starting_document, build_parser

    document, path = starting_document(build_parser().parse_args(['--species', 'sugar maple', '--seasons', '8']))

    class Offscreen(TreeEditorContext):
        windowSystemName = 'egl'

    Offscreen.config = SimpleNamespace(document=document, path=path, immediate=True)
    Offscreen.ContextMainLoop(size=(1000, 700))
''')


def test_the_editor_draws_four_views_and_a_panel_in_a_real_context(tmp_path):
    from OpenGLContext.testing.glcontext import gl_available

    if not gl_available():
        pytest.skip('no GL context here')
    environment = dict(os.environ, LIBGL_ALWAYS_SOFTWARE='1', OPENGLCONTEXT_AUTO_EXIT_FRAMES='25',
                       OPENGLCONTEXT_AUTO_EXIT_CAPTURE_DIR=str(tmp_path),
                       OPENGLCONTEXT_AUTO_EXIT_CAPTURE_NAME='editor',
                       OPENGLCONTEXT_DISABLE_FPS_DISPLAY='1', OPENGLCONTEXT_NO_VSYNC='1',
                       OPENGLCONTEXT_HIDDEN='1')
    done = subprocess.run([sys.executable, '-c', SCRIPT], env=environment, capture_output=True,
                          text=True, timeout=240, cwd=str(tmp_path))
    assert done.returncode == 0, done.stderr[-2000:]
    pictures = sorted(tmp_path.glob('editor*.png'))
    assert pictures, done.stdout[-500:]
    image = np.asarray(Image.open(pictures[0]).convert('RGB')).astype(int)
    height, width = image.shape[:2]
    panel = image[:, int(width * 0.65):]
    views = image[:, :int(width * 0.55)]
    # the panel is a dark column of text and controls; the views hold the tree's greens and the sky
    assert panel.mean() < views.mean()
    green = views[..., 1] > views[..., 0] + 15
    assert green.mean() > 0.01
    assert views[: height // 2, : int(width * 0.55)].std() > 10


def test_choosing_a_level_of_detail_shows_it_and_lists_the_levels(panel):
    built, model, _ = panel
    model.tick(100.0)
    built.detail.write('Level 2')
    assert model.lod_level == 2
    assert 'level 2' in built.status.text and 'triangles' in built.status.text


def test_save_lod_hands_the_file_name_to_the_window(panel):
    built, _, calls = panel
    built._click_save_lod(None)
    assert calls['lod'] == ['tree.glb']
