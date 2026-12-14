# Costing

psPlotKit can recompute a flowsheet's costs from the unit-level costing data
stored in a parameter-sweep file. It then breaks them down into
user-defined groups of process units, for example "RO" and "Pumps". The
results feed stacked breakdown plots of CAPEX and OPEX by group.

Costing is built from three pieces in `psPlotKit.data_manager.ps_costing`:

| Class | Role |
|---|---|
| `PsCostingGroup` | A named group of process units, plus the cost keys to collect for each unit |
| `PsCostingPackage` | Global parameters (CRF, electricity price, …) and the formulae that turn group totals into metrics such as LCOW |
| `PsCostingManager` | Finds matching keys in the data, loads them, builds and evaluates the expressions, and validates the results |

For WaterTAP flowsheets, `WaterTapCostingPackage`
(`psPlotKit.data_manager.costing_packages.watertap_costing`) supplies a
ready-made package that reproduces WaterTAP's costing formulae.

## Quick start

```python
from psPlotKit.data_manager.ps_data_manager import PsDataManager
from psPlotKit.data_manager.ps_costing import PsCostingGroup

dm = PsDataManager("my_results.h5")

ro = PsCostingGroup("RO")
ro.add_unit("ROUnits", capex_keys="capital_cost", fixed_opex_keys="fixed_operating_cost")

pumps = PsCostingGroup("Pumps")
for unit in ["PrimaryPumps", "BoosterPumps", "EnergyRecoveryDevices"]:
    pumps.add_unit(
        unit,
        capex_keys="capital_cost",
        flow_keys={"electricity": "control_volume.work"},
    )

# Uses WaterTapCostingPackage with a volumetric product flow by default
dm.get_costing([ro, pumps])

lcow_ro = dm[(*dm.directory_keys[0], ("costing", "RO", "LCOW"))]
```

`dm.get_costing(groups, costing_package=None, product_flow_key=..., error_on_validation_failure=True)`
is a convenience wrapper. It creates a `PsCostingManager`, calls `build()`,
and returns the manager.

## Defining groups

`PsCostingGroup.add_unit(unit_name, ...)` registers one process unit in a
group:

| Argument | Meaning |
|---|---|
| `capex_keys` | Key suffixes on the unit's costing block that count as CAPEX, e.g. `"capital_cost"` |
| `fixed_opex_keys` | Key suffixes on the costing block for fixed operating costs, e.g. `"fixed_operating_cost"` |
| `flow_keys` | `{flow_type: suffix}` for physical flows on the unit itself, e.g. `{"electricity": "control_volume.work"}`. Each flow is multiplied by the package's cost rate for that flow type |
| `capex_from_data_manager`, `fixed_opex_from_data_manager`, `flow_from_data_manager` | Use keys already in the `PsDataManager` instead of searching the file |

**Key matching.** `unit_name` is matched against the segments of each h5
key.
- Indexed units are all picked up: `"ROUnits"` matches `fs.ROUnits[1]`,
  `fs.ROUnits[2]`, and so on.
- Put an index in the name to select one instance: `"stage[1].RO"`.
- CAPEX and OPEX suffixes are searched under the group's costing block
  (`costing_block_key`, which defaults to `"costing"`).
- Flow suffixes are searched directly under the unit, and their array
  indices are ignored.

If a requested pattern matches nothing, `build()` raises a `KeyError` and
logs the closest available keys.

## WaterTAP costing package

```python
from psPlotKit.data_manager.costing_packages.watertap_costing import (
    WaterTapCostingPackage,
)
from psPlotKit.data_manager.ps_costing import PsCostingManager

pkg = WaterTapCostingPackage()
pkg.register_product_flow()            # LCOW in USD/m**3, SEC in kWh/m**3
# pkg.register_product_mass_flow()     # LCOP in USD/kg instead

cm = PsCostingManager(dm, pkg, [ro, pumps])
cm.build()
```

- **`register_product_flow(file_key=...)`** adds `SEC`, `LCOW`, `LCOW_opex`
  and `LCOW_capex`. It also adds per-group fractions of LCOW, and checks
  the totals against the `LCOW` and `SEC` stored in the file.
- **`register_product_mass_flow(file_key=..., mass_basis="kg", validation_key=None)`**
  does the same for a mass-based product (`LCOP`). Validation runs only if
  you pass a `validation_key`.
- **WaterTAP versions.** Global parameters are looked up under both current
  and older WaterTAP names:

  | Current name | Older name |
  |---|---|
  | `total_investment_factor` | `factor_total_investment` |
  | `maintenance_labor_chemical_factor` | `factor_maintenance_labor_chemical` |
  | `capital_recovery_factor` | `factor_capital_annualization` (takes precedence when present) |
  | `SEC` | `specific_energy_consumption` |

- **Optional parameters.** `wacc` and `plant_lifetime` are imported when
  they exist and skipped when they don't.

## Results

| Key | Content |
|---|---|
| `("costing", <parameter>)` | Imported global parameters, e.g. `("costing", "utilization_factor")` |
| `("costing", <group>, "capex" / "fixed_opex" / "flow_cost")` | Group aggregates |
| `("costing", <group>, <formula>)` | Each package formula evaluated for one group, e.g. `("costing", "RO", "LCOW_capex")` |
| `("costing", "total", <formula>)` | Sum of the per-group results |
| `("costing", <group>, "<formula>_fraction")` | Group share of the total (percent) for registered fractions |
| `("costing", "validation", <formula>)` | Reference values read from the file |

All keys are stored under every directory key of the data manager.

**Validation.** After evaluation, each validated formula's
`("costing", "total", ...)` is compared with the reference data, using only
finite values. A mismatch raises `ValueError("Validation failed")`, unless
you pass `error_on_validation_failure=False`. If a validation could not be
performed (no reference key in the file, or no overlapping finite values),
a warning is logged.

## Custom costing packages

A package is a set of parameters, flow-cost rates and formulae. A formula
is a function of the expression keys:

```python
from psPlotKit.data_manager.ps_costing import PsCostingPackage

pkg = PsCostingPackage(costing_block="fs.costing")
pkg.add_parameter("capital_recovery_factor")
pkg.add_parameter("utilization_factor")
pkg.add_parameter(
    "product_flow",
    file_key="fs.product.properties[0.0].flow_vol_phase[Liq]",
)
pkg.add_flow_cost("electricity", "electricity_cost", parameter_units="USD/kWh")
pkg.add_formula(
    "LCOW",
    lambda ek: (ek.aggregate_capital_cost * ek.capital_recovery_factor
                + ek.aggregate_fixed_operating_cost
                + ek.aggregate_flow_cost * ek.utilization_factor)
    / (ek.product_flow * ek.utilization_factor),
    units="USD/m**3",
)
pkg.add_validation("LCOW", file_key="fs.costing.LCOW")
pkg.register_fraction("LCOW")
```

**Parameter options.**
- `add_parameter` accepts a list of candidate `file_key`s and/or
  `alternate_names`. The first one present in the data is used, which lets
  one package support several file versions.
- `optional=True` skips a parameter that is not in the data. Formulae must
  not depend on an optional parameter.

**Names available inside a formula:**
- every parameter
- `aggregate_capital_cost`, `aggregate_fixed_operating_cost` and
  `aggregate_flow_cost`
- `aggregate_<flow>_flow` and `<flow>_flow_cost` for each flow type
- the results of formulae registered earlier

## Plotting cost breakdowns

The per-group `LCOW_capex` / `LCOW_opex` results stack into a breakdown.
When a hatch-group name exactly equals a key element (such as `"LCOW_capex"`),
`BreakDownPlotter` matches hatch groups by exact element. That way
`LCOW_capex` does not also pick up `LCOW_capex_fraction`.

```python
from psPlotKit.data_plotter.ps_break_down_plotter import BreakDownPlotter

dm.reduce_data(
    stack_keys="number_of_stages",
    data_key=("costing", "total", "LCOW"),
    reduction_type="min",
)
dm.select_data(["stacked_data"], True)

plotter = BreakDownPlotter(dm.get_selected_data())
plotter.define_area_groups({"RO": {}, "Pumps": {}})
plotter.define_hatch_groups(
    {"LCOW_capex": {"label": "CAPEX"}, "LCOW_opex": {"label": "OPEX", "hatch": "//"}}
)
plotter.plotbreakdown(
    xdata="Water recovery",
    ydata=["costing", "LCOW_"],
    axis_options={"ylabel": r"LCOW (\$/m$^3$)"},
)
```

See [Cost Breakdown Plotting](../examples/cost-plotting.md) for the full example.

## Migrating from the removed `ps_costing_tool`

The dict-based `PsCosting` tool (`ps_costing_tool.py`) has been removed.

| Removed tool | Replacement |
|---|---|
| `{"RO": {"units": "ROUnits"}, ...}` | `PsCostingGroup("RO").add_unit("ROUnits", capex_keys=..., ...)` |
| `dm.get_costing(dict_groups, costing_block=..., default_flow=..., work_keys=...)` | `dm.get_costing([groups], product_flow_key=...)`. Energy flows are declared per unit with `flow_keys` |
| `("cost_breakdown", group, "levelized", "CAPEX")` | `("costing", group, "LCOW_capex")` |
| `("cost_breakdown", group, "levelized", "OPEX")` | `("costing", group, "LCOW_opex")` |
| `("cost_breakdown", "CALCULATED", "levelized", "TOTAL_LCOW")` | `("costing", "total", "LCOW")` |

The removed tool left the utilization factor out of the levelized costs and
reported only the last group's indirect cost as `INDIRECT_TOTAL`.
Results from the new tool are therefore expected to differ from it.
