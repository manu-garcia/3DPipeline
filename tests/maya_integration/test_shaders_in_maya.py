"""Integration test; runs only under mayapy (skipped elsewhere)."""
import pytest

# Checks if the maya.standalone module can be imported before running anything else in the file. Skips otherwise.
pytest.importorskip("maya.standalone")

# scope="module" & autouse=True: Tells pytest to run this setup function automatically once before any
# tests in this file begin, rather than restarting Maya for every single test function.
@pytest.fixture(scope="module", autouse=True)
def maya_session():
    import maya.standalone

    # Boots Maya's core C++ engine in headless mode (without a UI).
    maya.standalone.initialize(name="python")
    # Pauses the fixture here and lets all the test_* functions in the file execute.
    yield
    # Runs after all tests finish to cleanly shut down the Maya session and release memory.
    maya.standalone.uninitialize()


def test_reset_shaders_assigns_default_group():
    # maya.standalone.initialize() should have ran before importing cmds
    from maya import cmds

    from loomeit.dcc.maya.modelling import shaders

    # Resets Maya to a completely blank scene so previous tests don't interfere.
    cmds.file(new=True, force=True)
    # Creates a polygon cube
    cube = cmds.polyCube()[0]
    # Creates a new lambert shader node.
    lambert = cmds.shadingNode("lambert", asShader=True)
    # Creates an empty renderable shading group
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True)
    # Plugs the Lambert's outColor into the shading group's surfaceShader input.
    cmds.connectAttr(f"{lambert}.outColor", f"{sg}.surfaceShader")
	# Assigns this custom shading group to the cube, replacing Maya's default material.
    cmds.sets(cube, forceElement=sg)

    # Now runs our code to reset the shader to the original one
    shaders.reset_shaders([cube])

    shape = cmds.listRelatives(cube, shapes=True)[0]

    # Checks if shader has been reset correctly
    assert cmds.listSets(object=shape) == ["initialShadingGroup"]
