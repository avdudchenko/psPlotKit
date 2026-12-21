# Data Management

`PsDataManager` is the central data store. It extends Python's `dict`, using composite tuple keys to store `PsData` objects.

## Creating a Manager

```python
from psPlotKit.data_manager.ps_data_manager import PsDataManager

dm = PsDataManager("my_sweep_results.h5")
```

## Registering Data Keys

Before loading, tell the manager which keys to import:

```python
dm.register_data_key(
    file_key="fs.costing.LCOW",   # key in the .h5 file
    return_key="LCOW",            # your short name
    units="USD/m**3",             # optional: convert to these units
)

dm.register_data_key(
    "fs.water_recovery",
    "recovery",
    assign_units="%",             # assign units without conversion
)
```

### `register_data_key` Parameters

`register_data_key(file_key, return_key, units=None, assign_units=None,
conversion_factor=None, directory=None, search_directories=None)`

| Parameter | Description |
|-----------|-------------|
| `file_key` | Key path in the HDF5/JSON file |
| `return_key` | Short name for referencing |
| `units` | Convert imported data to these units |
| `assign_units` | Assign units without converting |
| `conversion_factor` | Scale raw data before `assign_units` |
| `directory` | Extra directory label added to the storage key |
| `search_directories` | Only import from matching directories (see [Data Import](data-import.md#specifying-data-keys)) |

Keys can also be passed directly as dicts: `dm.load_data([{"filekey": ..., "return_key": ...}])`.

## Loading Data

```python
dm.load_data()
```

`load_data` performs three steps:

1. **Import** — reads data from files for all registered keys and any keys passed in
2. **Check import status** — verifies all keys were found and raises `KeyError` if one is missing (controllable via `check_import_status` and `raise_error`)
3. **Evaluate expressions** — computes any registered expressions (controllable via `evaluate_expressions`)

```python
# Warn on missing keys instead of raising
dm.load_data(raise_error=False)

# Skip import checking
dm.load_data(check_import_status=False)

# Skip expression evaluation
dm.load_data(evaluate_expressions=False)
```

## Composite Tuple Keys

Data is stored under composite tuple keys built from directory labels and data keys:

- **Single-directory files:** the plain return key, e.g. `"LCOW"`
- **Multi-directory files:** `(("erd_type", "pressure_exchanger"), "membrane_cost", "LCOW")`

## Inspecting Data

```python
dm.display()              # all (directory, data_key) entries
dm.display_keys()         # unique data keys only
dm.display_directories()  # unique directory keys only
```

## Accessing Data

```python
dir_key = dm.directory_keys[0]
lcow = dm.get_data(dir_key, "LCOW")  # returns PsData object
```

## Adding Computed Data

```python
ratio = lcow / recovery
dm.add_data(dir_key, "my_ratio", ratio)
```

## Selecting Data for Plotting

```python
dm.select_data(["LCOW", "recovery"])
selected = dm.get_selected_data()        # a new PsDataManager holding the selection
dm.clear_selected_data()                 # reset selection
```

`get_selected_data()` returns a `PsDataManager`, which is what every plotter
expects as its input.

### Selection Parameters

| Parameter | Description |
|-----------|-------------|
| `selected_keys` | List of key names to select |
| `require_all_in_dir` | Only include directories with all keys |
| `exact_keys` | Require exact key match |
| `add_to_existing` | Append to current selection |
| `return_all_if_non_found` | Fall back to all data if no match |

## Reducing / Stacking Data

When a sweep is repeated over a discrete option (e.g. number of stages),
`reduce_data` picks, at each sweep point, the option with the lowest value of
`data_key`:

```python
dm.reduce_data(
    stack_keys="number_of_stages",              # directory label that varies
    data_key=("costing", "total", "LCOW"),      # key to minimize; tuples allowed
    reduction_type="min",                       # only "min" is implemented
)
dm.select_data(["stacked_data"], True)
reduced = dm.get_selected_data()
```

- The reduced data are stored under `("stacked_data", ...)` keys.
- `("stacked_data", "reduction_idxs")` records which option was chosen at
  each point (NaN where every option failed).
- `stack_keys` must match whole directory labels.

## Normalizing Data

`normalize_data` computes the relative change `(x - base) / base` for each key
in `base_value_dict`. `related_keys` are normalized against their value at the
point where the key equals its base value (interpolated if needed):

```python
dm.normalize_data(
    base_value_dict={"recovery": 50},
    norm_units="%",
    related_keys=["LCOW"],
)
```

Results are stored under `(..., "normalized_data", key)`. Only datasets whose
data key is `key` are normalized. A directory with the same name, such as a
`membrane_cost` sweep directory, does not pull in the other data in it.
Existing `normalized_data` entries are skipped, so calling it again is safe.

## Evaluating Custom Functions

`function_dict` maps function arguments to **full** data keys, as listed by
`dm.display()`. For a multi-directory file that is `(dir_key, "LCOW")`; for a
single-directory file it is just `"LCOW"` and `directory` is `None`. Use a
dict entry to convert units first (the stored data is not changed):

```python
dir_key = dm.directory_keys[0]   # multi-directory file
dm.eval_function(
    directory=dir_key,
    name="lcow_per_recovery",
    function=lambda x, y: x / y,
    function_dict={
        "x": (dir_key, "LCOW"),
        "y": {"keys": (dir_key, "recovery"), "units": "dimensionless"},
    },
    units="USD/m**3",
)
```

For most arithmetic, [expressions](expressions.md) are simpler.

## Exporting Data

See [Exporting Data](exporter.md) for writing data to CSV.
