"""Smoke tests for the high-level plotter classes."""

import os

import matplotlib

matplotlib.use("Agg")

import pytest

from psPlotKit.data_manager.ps_data_manager import PsDataManager
from psPlotKit.data_plotter.ps_line_plotter import LinePlotter

_DM_TESTS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data_manager",
    "tests",
)
_SINGLE_FILE = os.path.join(_DM_TESTS, "single_dir_test.h5")

pytestmark = pytest.mark.skipif(
    not os.path.exists(_SINGLE_FILE), reason="test fixture absent"
)


@pytest.fixture
def dm():
    dm = PsDataManager(_SINGLE_FILE)
    dm.load_data(
        [
            {"filekey": "output_c", "return_key": "out_c"},
            {"filekey": "output_d", "return_key": "out_d"},
        ],
        exact_keys=True,
    )
    return dm


def test_line_plotter_without_generate(dm):
    lp = LinePlotter(dm, show_fig=False)
    lp.plot_line(xdata="out_c", ydata="out_d", generate_plot=False)


def test_line_plotter_generate_and_save(dm, tmp_path):
    lp = LinePlotter(dm, save_location=str(tmp_path), save_name="line", show_fig=False)
    lp.plot_line(xdata="out_c", ydata="out_d")
