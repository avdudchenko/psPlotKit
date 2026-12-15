# psPlotKit

psPlotKit imports, analyzes and plots results from the WaterTAP/IDAES
**Parameter Sweep** and **Loop** tools (`.h5` and `.json` files). It reads
hierarchical sweep results with physical units, recomputes levelized cost
breakdowns, and produces publication-quality matplotlib figures.

**Documentation:** https://avdudchenko.github.io/psPlotKit/

## Features

- **Import.** `PsDataManager` reads one or more sweep files, finds their
  directories, and checks that every requested key was found (with
  suggestions for typos).
- **Units.** All data carry units via `quantities`, with offset-aware
  temperature conversion.
- **Expressions.** Compute derived quantities from imported data.
- **Costing.** CAPEX/OPEX/levelized cost breakdowns per unit group,
  validated against the file.
- **Plotting.** Line, tornado, cost-breakdown and map plotters built on a
  `FigureGenerator` matplotlib wrapper (hatching, multi-panel figures,
  shared legends).
- **Export.** CSV export.

## Installation

psPlotKit needs Python >= 3.10.

The installed package does not include the example data or the large test
files, so clone the repository if you want to run the examples or tests.

```bash
git clone https://github.com/avdudchenko/psPlotKit.git
cd psPlotKit

# Option 1: conda environment (includes pytest, editable install)
conda env create -f psplotkit.yml
conda activate psPlotKit

# Option 2: pip into an existing environment
pip install -e .
```

To install the library without cloning:

```bash
pip install git+https://github.com/avdudchenko/psPlotKit.git
```

## Minimal Example

```python
from psPlotKit.data_manager.ps_data_manager import PsDataManager
from psPlotKit.data_plotter import LinePlotter

dm = PsDataManager("my_sweep_results.h5")
dm.register_data_key("fs.costing.LCOW", "LCOW", units="USD/m**3")
dm.register_data_key("fs.water_recovery", "recovery", units="%")
dm.load_data()  # raises KeyError (with suggestions) if a key is missing

dm.select_data(["LCOW", "recovery"])
lp = LinePlotter(dm.get_selected_data(), save_name="lcow_vs_recovery")
lp.plot_line(xdata="recovery", ydata="LCOW")
```

See the [Quick Start](https://avdudchenko.github.io/psPlotKit/getting-started/quickstart/)
and the user guide for expressions, costing, the other plotters and export.
Runnable scripts are in [`src/psPlotKit/examples/`](src/psPlotKit/examples/).

## Development

```bash
MPLBACKEND=Agg pytest src                 # run the tests
PYTHONPATH=src mkdocs build --strict      # build the docs (needs requirements-docs.txt)
```

Notes for contributors and coding agents are in [AGENTS.md](AGENTS.md).
