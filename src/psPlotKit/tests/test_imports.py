"""Import every psPlotKit module so broken imports are caught by the test suite."""

import importlib
import pkgutil

import pytest

import psPlotKit


def _all_modules():
    names = []
    for info in pkgutil.walk_packages(psPlotKit.__path__, prefix="psPlotKit."):
        # skip test modules and example scripts; they are exercised elsewhere
        parts = info.name.split(".")
        if "tests" in parts or "examples" in parts:
            continue
        names.append(info.name)
    return sorted(names)


@pytest.mark.parametrize("module_name", _all_modules())
def test_module_imports(module_name):
    importlib.import_module(module_name)


def test_module_discovery_finds_plotters():
    """Guard against the walker silently finding nothing."""
    modules = _all_modules()
    for expected in [
        "psPlotKit.data_plotter.fig_generator",
        "psPlotKit.data_plotter.ps_line_plotter",
        "psPlotKit.data_plotter.ps_box_plotter",
        "psPlotKit.data_plotter.ps_map_plotter",
        "psPlotKit.data_plotter.ps_break_down_plotter",
        "psPlotKit.data_manager.ps_data_manager",
    ]:
        assert expected in modules
