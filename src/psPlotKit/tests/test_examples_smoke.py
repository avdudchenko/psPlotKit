"""Run the example scripts end to end (Agg backend) so they cannot silently rot.

The example data files are excluded from the wheel, so these tests skip when the
data is not present (e.g. when testing an installed package).
"""

import os
import subprocess
import sys

import pytest

import psPlotKit

_EXAMPLES_DIR = os.path.join(os.path.dirname(psPlotKit.__file__), "examples")
_EXAMPLE_DATA = os.path.join(
    _EXAMPLES_DIR, "data", "bgw_analysis_analysisType_bgw_analysis.h5"
)


def _run_example(script, cwd):
    env = dict(os.environ)
    env["MPLBACKEND"] = "Agg"
    # make sure the example imports this checkout, not an installed copy
    src_dir = os.path.dirname(os.path.dirname(psPlotKit.__file__))
    env["PYTHONPATH"] = src_dir + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, os.path.join(_EXAMPLES_DIR, script)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stderr[-3000:]


def test_simple_bar_plots_example(tmp_path):
    _run_example("simple_bar_plots.py", cwd=tmp_path)


@pytest.mark.skipif(not os.path.exists(_EXAMPLE_DATA), reason="example data absent")
def test_cost_plotting_example():
    _run_example("cost_plotting.py", cwd=_EXAMPLES_DIR)
