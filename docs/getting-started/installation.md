# Installation

psPlotKit requires **Python 3.10 or newer** (tested on 3.10–3.13).

## Via pip (from GitHub)

```bash
pip install git+https://github.com/avdudchenko/psPlotKit.git
```

The installed package does not include the example data or the large `.h5`
test fixtures. Clone the repository (below) to run the examples or the test
suite.

## Development setup (conda)

Clone the repository and create the conda environment, which also installs
psPlotKit in editable mode:

```bash
git clone https://github.com/avdudchenko/psPlotKit.git
cd psPlotKit
conda env create -f psplotkit.yml
conda activate psPlotKit
```

Or install into an existing environment from the clone:

```bash
pip install -e .
```

### Update an existing dev environment

```bash
conda env update -n psPlotKit --file psplotkit.yml
```

### Run the tests

```bash
MPLBACKEND=Agg pytest src
```

## Dependencies

| Package | Purpose |
|---------|---------|
| `h5py` | Reading HDF5 parameter sweep files |
| `quantities` | Physical unit handling and conversion |
| `matplotlib` (>= 3.10) | Plot generation (`hatchcolor` support) |
| `numpy` | Array operations |
| `scipy` | Interpolation and scientific computing |
| `sigfig` | Significant figure formatting |
| `pyyaml` | YAML configuration support |
