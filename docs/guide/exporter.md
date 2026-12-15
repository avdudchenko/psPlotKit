# Exporting Data

`PsDataExporter` writes data from a `PsDataManager` to **CSV** files. CSV is
the only export format.

## Quick Export

```python
dm.export_data_to_csv("results")
```

What gets written depends on how many directories the manager holds:

- **Single directory**: one CSV file. `.csv` is appended if missing
  (`"results"` → `results.csv`).
- **Multiple directories**: a folder with one CSV per directory. A trailing
  `.csv` is stripped to form the folder name (`"results.csv"` → `results/`).

## Choosing Columns

`export_data_to_csv` and `PsDataExporter` take the same options:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `first_key` | `None` | Data key to put in the first column |
| `export_keys` | `None` (all) | Keys to export. A tuple key matches if any of its elements is in the list |
| `exact_keys` | `None` | Keys that must match exactly. Takes precedence over `export_keys` |
| `skip_zero_data` | `False` | Drop columns whose values are all zero |

```python
dm.export_data_to_csv(
    "results",
    first_key="recovery",
    export_keys=["recovery", "LCOW"],
    skip_zero_data=True,
)
```

Using the class directly returns the list of files written:

```python
from psPlotKit.data_manager.ps_data_exporter import PsDataExporter

exporter = PsDataExporter(dm, "results.csv", first_key="recovery")
written_files = exporter.export()
```

## Column Headers

- Headers are built from each key's label and units, e.g. `LCOW ($/m^3)`.
  LaTeX markup is removed from the units.
- Tuple keys such as `("costing", "RO", "LCOW")` produce multi-row headers,
  one row per tuple element.

To export only part of the data, select it first and export the selection:

```python
dm.select_data(["stacked_data"], True)
dm.get_selected_data().export_data_to_csv("reduced_results")
```

`FigureGenerator(save_data=True)` can also save the data behind a figure; see
[Plotting](plotting.md#saving-figures).
