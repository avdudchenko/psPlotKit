# Data Import

`PsDataImport` reads `.h5` and `.json` files produced by the Parameter Sweep
(PS) tool and the Loop tool. It discovers the directories in a file and
indexes their data keys. You normally use it through `PsDataManager`, which
creates one importer per file.

## File Structure

HDF5 files from the PS tool are hierarchical:

- **Single-directory sweeps** have three sub-groups: `outputs`,
  `solve_successful` and `sweep_params`.
- **Loop tool results** have several named directories, each with the same
  sub-groups.

Both layouts are handled automatically.

**Storage keys.**
- For a single-directory file, data is stored under its return key alone,
  e.g. `"LCOW"`.
- For a multi-directory file, the directory labels come first, e.g.
  `(("erd_type", "pressure_exchanger"), "membrane_cost", "LCOW")`.

## Specifying Data Keys

Keys are given as dicts with these fields:

| Field | Required | Description |
|-------|----------|-------------|
| `filekey` | Yes | Key path as it appears in the file, e.g. `"fs.costing.LCOW"` |
| `return_key` | Yes | Name to store the data under |
| `units` | No | Convert the imported data to these units |
| `assign_units` | No | Assign units, replacing the file's units (no conversion) |
| `conversion_factor` | No | Scale the raw data before `assign_units` (requires `assign_units`) |
| `directory` | No | Extra directory label appended to the storage directory, e.g. `(dir_1, "cdir", return_key)` |
| `search_directories` | No | Only import from directories matching one of these entries. An entry may be a directory label (e.g. `("erd_type", "pressure_exchanger")`), one element of a label (e.g. `"pressure_exchanger"`), or a substring of the directory path |

```python
data_keys = [
    {"filekey": "fs.costing.LCOW", "return_key": "LCOW", "units": "USD/m**3"},
    {"filekey": "fs.water_recovery", "return_key": "recovery", "units": "%"},
]
dm.load_data(data_keys)
```

The same fields are keyword arguments of
`PsDataManager.register_data_key(file_key, return_key, units=None,
assign_units=None, conversion_factor=None, directory=None,
search_directories=None)`.

### Key Matching

By default, keys are matched exactly. You can relax matching:

- `exact_keys=False` enables fuzzy matching (`difflib`).
- `match_accuracy` is the minimum similarity, in percent (0–100), for a
  fuzzy match. The default is 60.
- `num_keys` is the maximum number of similar keys returned per requested
  key. When more than one is returned, each is stored as
  `(return_key, index)`.

## Units

Units are read from the file and handled with the
[`quantities`](https://python-quantities.readthedocs.io/) package.
- Common WaterTAP spellings are normalized: `USD_2018` → `USD`, `a` → `year`,
  `gal` → `US_liquid_gallon`, `°C` → `degC`.
- `USD` and `PPM` are available as custom units.

!!! note "Temperatures"
    `to_units` converts between absolute temperature units (`K`, `degC`/`°C`,
    `degF`) including the offset. For example, 300 K becomes 26.85 °C.
    Give temperature *differences* in `K`, not `degC`, so no offset is applied.

## Inspecting File Contents

```python
from psPlotKit.data_manager.data_importer import PsDataImport

importer = PsDataImport("my_results.h5")
print(importer.directories)         # directories found in the file
print(importer.unique_data_keys)    # every data key across directories
importer.display_loaded_contents()  # log directories and keys
importer.close()                    # release the h5 file handle
```

`PsDataImport` also works as a context manager, which closes the file
automatically:

```python
with PsDataImport("my_results.h5") as importer:
    data = importer.get_data([{"filekey": "fs.costing.LCOW", "return_key": "LCOW"}])
# data maps (directory_tuple_or_None, return_key) -> PsData
```

## Handling Import Errors

Every key, whether registered with `register_data_key` or passed directly to
`load_data([...])`, is checked after import. A key that is not found raises a
`KeyError`, and the closest matching keys are logged:

```python
# This key has a typo
dm.register_data_key("fs.costing.reDer_osmosis.membrane_cost", "membrane cost")
dm.load_data()  # raises KeyError, logs suggestions
```

Output:
```
WARNING: 1 registered key(s) were NOT imported.
WARNING:   return_key='membrane cost' (filekey='fs.costing.reDer_osmosis.membrane_cost') was not imported.
WARNING:     Nearest available keys in file my_results.h5 (instance 0):
WARNING:       fs.costing.reverse_osmosis.membrane_cost
WARNING:       fs.costing.reverse_osmosis.factor_membrane_replacement
```

Use `raise_error=False` to log warnings instead of raising:

```python
dm.load_data(raise_error=False)
```

## Working with Multiple Files

`PsDataManager` accepts a list of files. A dict entry gives the file's data
its own top-level directory label:

```python
dm = PsDataManager([
    "sweep_run1.h5",
    {"file": "sweep_run2.h5", "return_directory": "run2"},
])
```

Files can also be registered and imported on the next `load_data()`:

```python
dm = PsDataManager()
dm.register_data_file("sweep_run1.h5", directory="run1")
dm.register_data_file("sweep_run2.h5", directory="run2")
dm.register_data_key("fs.costing.LCOW", "LCOW")
dm.load_data()
```

Each file's directories are discovered and merged into one manager.
