# psPlotKit Review & Refactor Plan

Status: **draft for review**. Nothing below has been implemented yet. The only
code change made so far is the `plot_area` hatch fix (`facecolor=` plus a new
`hatchcolor=` kwarg), which works around the matplotlib 3.11 `set_color` →
`hatchcolor` change.

Baseline: all 444 tests pass (`PYTHONPATH=src pytest src`). The test suite does
not exercise the broken paths listed below.

> Note: a stale copy of psPlotKit is installed in
> `D:\Software\miniconda\Lib\site-packages\psPlotKit`. Scripts run without
> `PYTHONPATH=src` import that copy, not this repo. Reinstall with `pip install -e .`.

Legend: ✅ = reproduced by hand, 🔎 = confirmed by the reviewing agent
(repro script or a clear trace of the code), ❓ = suspected.

---

## 1. What is broken today

| Workflow | Result | |
|---|---|---|
| `dm.get_costing(groups)` (documented costing path, bundled example) | `UnboundLocalError: save_directory` at `data_importer.py:386` | ✅ |
| …same path, with the crash patched | LCOW low by exactly `utilization_factor` (0.9×); `INDIRECT_TOTAL` holds only the last group's value | ✅ code / 🔎 numbers |
| `import psPlotKit.data_plotter.ps_box_plotter` / `ps_map_plotter` | `ImportError: figureGenerator` | ✅ |
| `LinePlotter.plot_line(generate_plot=True)` (quickstart) | `TypeError: Legend got unexpected kwarg 'xlabel'` (`ps_line_plotter.py:330`) | ✅ |
| `examples/cost_plotting.py`, `examples/simple_bar_plots.py` | ImportError (`linePlotter`, `figureGenerator`) | 🔎 |
| `plot_area` hatches on matplotlib ≥ 3.11 | invisible | ✅ fixed |
| `mkdocs build --strict` | aborts with 350 warnings (CI builds non-strict) | 🔎 |

---

## 2. Decisions (resolved 2026-12-14)

1. **Costing:** remove the old costing tool entirely; it is no longer
   supported. `PsCostingManager` is the only implementation. (This replaces an
   earlier "deprecate" decision.)
2. **Aliases:** remove the deprecated aliases outright, with no shims.
3. **Large `.h5` fixtures:** exclude them from the wheel. They stay in git for
   GitHub CI and local development testing only. No git-lfs.
4. **`wacc` / `plant_lifetime`:** keep them registered in
   `WaterTapCostingPackage` for backwards compatibility.
5. **Cadence:** not specified yet. Phases 0–1 come first, then a check-in.

### Original options (for reference)

1. **Costing implementation.** Recommended: make `ps_costing.PsCostingManager`
   the only implementation, keep `PsDataManager.get_costing()` as a thin adapter
   over it, and delete `ps_costing_tool.py`. Either way, the result keys change
   from `("costing", group, …)` to `("cost_breakdown", group, "levelized", …)`.
   Alternative: fix the old tool and keep both.
2. **Deprecated aliases.** Recommended: remove them outright, since most are
   already missing or broken. Alternative: keep logger-warning shims for one
   release.
3. **Large `.h5` fixtures (~91 MB).** Exclude them from the wheel only, or also
   move them to git-lfs?
4. **Scope and cadence.** Phases 0–6 now and phase 7 deferred? One commit per
   phase, with a check-in after each phase or straight through?

---

## Phase 0: Safety net (do first)

**Status: done (2026-12-14).** Added `tests/test_imports.py`,
`tests/test_examples_smoke.py` and `data_plotter/tests/test_plotters_smoke.py`,
plus an importer regression test. Known bugs are tracked as `xfail(strict=True)`
tests that will flip once fixed. Box, map and break-down smoke tests are deferred
to phases 2 and 4. CI now runs on `dev`, sets `MPLBACKEND=Agg`, has the duplicate
coverage step removed and the artifact name fixed. The Python matrix is unchanged
(phase 5).

- [ ] `tests/test_imports.py`: import every module under `psPlotKit`. It would
      have caught the box/map ImportError.
- [ ] Smoke tests on the example `.h5` data for `LinePlotter`,
      `BreakDownPlotter`, `BoxPlotter`, `MapPlotter` and `dm.get_costing()`.
      They need the Agg backend and should save into `tmp_path`.
- [ ] Smoke-run `examples/*.py` in a test, or in CI.
- [ ] `.github/workflows/checks.yml`:
  - run on `dev` as well as `main`;
  - set `MPLBACKEND=Agg`;
  - remove the duplicated coverage step;
  - fix the artifact name (it uses an undefined `matrix.pytest_folders`);
  - align the Python matrix with the supported versions (CI 3.10, env file 3.12,
    docs 3.11; pick one range).

## Phase 1: Legacy removal

**Status: done (2026-12-14),** apart from the copilot-instructions consolidation,
which moves to phase 6.

Removal order (later items depend on earlier ones):

1. [ ] Fix broken imports:
   - `ps_box_plotter.py:1,3,320,323` and `ps_map_plotter.py:1,3,100,103`:
     `figureGenerator` → `FigureGenerator`; delete the unused `linePlotter` import.
   - `examples/simple_bar_plots.py:1,7,14` and `examples/cost_plotting.py:1-2,58`:
     use `FigureGenerator`, `LinePlotter`, `BreakDownPlotter`.
2. [ ] Rename `boxPlotter` → `BoxPlotter` (`ps_box_plotter.py:9`). Update
   `docs/api/box_plotter.md`, `mkdocs.yml:85` and `docs/guide/plotting.md:10,44,46`.
3. [ ] Delete the `psDataExporter` alias (`ps_data_exporter.py:621-632`). Update
   `test_ps_data_exporter.py:7` and drop the alias test.
4. [ ] Delete the `breakDownPlotter` alias (`ps_break_down_plotter.py:325-326`).
   Its deprecation warning currently fires on every module import, not on use.
5. [ ] Remove the `PsData.udata` / `uraw_data` properties (`ps_data.py:53,55,208-224`)
   and their tests (`test_ps_data.py:49-67`).
6. [ ] Delete `data_plotter/legacy_data_collator.py` (~2000 lines).
   - Nothing imports it.
   - It is already dead: it calls `data_importer.waterTAP_dataImport` and
     `fig_generator.figureGenerator`, neither of which exists.
7. [ ] Delete `data_plotter/ps_fig_generator.py` (0 bytes).
8. [ ] Rewrite AGENTS.md "Naming & Deprecation Pattern" (lines 30-35) and
   "Important Notes".
   - Aliases such as `psData`, `psDataManager`, `figureGenerator`, `linePlotter`
     and `PsExpression` are documented but do not exist. State the policy as
     "canonical PascalCase names only".
   - Remove the `legacy_data_collator.py` references (AGENTS.md:77,99;
     copilot-instructions.md:70).

(The `datax`→`x` legacy key map at `fig_generator.py:2298` is internal; leave it.)

## Phase 2: Costing consolidation

**Status: done (2026-12-14).**
- `ps_costing_tool.py` is deleted.
- `PsDataManager.get_costing(groups, costing_package=None, product_flow_key=...)`
  is now a wrapper around `PsCostingManager`. It raises `TypeError` for the
  old dict groups.
- Fixed in `ps_costing.py`:
  - repeated `build()` calls double counting;
  - return-key collisions (keys are now `{group}_{full unit path}_{suffix}`,
    and duplicates get a numeric suffix with a warning);
  - package reuse silently skipping validation;
  - validation reporting PASSED when it ran on 0 directories;
  - the hard-coded `"costing"` in discovery diagnostics.
- New in `PsCostingPackage.add_parameter`:
  - `alternate_names`, plus a list `file_key` (candidates);
  - `optional=True`.
- New in `add_validation`: a list `file_key`.
- `WaterTapCostingPackage`:
  - supports older WaterTAP names (`factor_total_investment`,
    `factor_maintenance_labor_chemical`, `factor_capital_annualization`,
    `specific_energy_consumption`);
  - keeps `wacc` / `plant_lifetime` but as optional;
  - registers validations and fractions inside `register_product_*`;
  - drops the `0.88` factor in LCOP.
- On the old-format example file, the new tool reproduces WaterTAP's LCOW to
  within 1.5e-5, and SEC exactly. The removed tool was 10% low.
- The example, costing guide, API page, example page, mkdocs nav, AGENTS.md
  and the copilot file are all rewritten. `costing_packages/__init__.py` was
  added so mkdocstrings can find it.
- Also pulled forward from phase 4 because the example needed them:
  - `BreakDownPlotter` looks up x data in the same directory as y data;
  - exact-element hatch matching applies when hatch names equal key elements;
  - `plot_line(marker_overlay=…)` works without `marker_dict`;
  - expression results with tuple keys get readable labels (last element).
- New issue for phase 3: `load_data` silently skips a key that is not in the
  file. The example had `[Liq, NaCl]` while the file has `[Liq,NaCl]`, and no
  error was raised.

Two implementations exist today:

| Module | Used by | Tests | State |
|---|---|---|---|
| `ps_costing_tool.PsCosting` | `PsDataManager.get_costing` (`ps_data_manager.py:6,243`), docs, example | none | broken |
| `ps_costing.PsCostingManager` / `PsCostingPackage` / `PsCostingGroup` + `costing_packages/watertap_costing.py` | tests only | 64 tests, validated vs h5 LCOW | undocumented |

### 2a. Fix bugs in `ps_costing.py` / `watertap_costing.py` first
- [ ] Calling `build()` twice doubles all costs. `_flow_type_keys` and
      `_per_group_formula_keys` use `setdefault().extend/append` and are never
      reset (`ps_costing.py:663,1204`). Reset them in `_discover_keys`. 🔎
- [ ] Return-key collisions. Keys built as `{group}_{unit}_{suffix}`
      (`ps_costing.py:809-831`) mean that `fs.train_a.pump` and `fs.train_b.pump`
      collapse into one key: train_a is lost and train_b is counted twice.
      Indexed keys leave out the group name. Build keys from the full path plus
      the group name, and warn or raise on duplicates. 🔎
- [ ] Package reuse skips validation. `reference_key` is written back into the
      package's validation dict (`:1290`), so a second manager never registers
      it. `_validate` then hits `KeyError` → `continue` (`:1334`) and reports
      PASSED across 0 directories. Store the reference key on the manager, and
      treat `dirs_tested == 0` as a failure. 🔎
- [ ] `register_product_mass_flow` (`watertap_costing.py:85-113`):
  - [ ] it hard-codes `* 0.88` on `LCOP_opex` / `LCOP_capex`;
  - [ ] its LCOW fractions and validation are registered unconditionally;
  - [ ] SEC units are kWh/kg vs kWh/m³.
  - Result: `build()` always fails validation. Move the validation and fraction
    registration into the `register_product_*` methods. 🔎
- [ ] `wacc` and `plant_lifetime` are registered but unused
      (`watertap_costing.py:18-19`). They may fail strict import on older
      WaterTAP files; make them optional or remove them. ❓
- [ ] `_check_discovery_status` hard-codes `"costing"` (`ps_costing.py:696`).
      Use `group.costing_block_key`.
- [ ] Add tests for each of the cases above.

### 2b. Switch over
- [ ] Reimplement `PsDataManager.get_costing(groups)` as an adapter: dict groups
      → `PsCostingGroup`s, plus `WaterTapCostingPackage` → `PsCostingManager.build()`.
- [ ] Delete `ps_costing_tool.py`. Its known bugs, for the record (🔎/✅):
  - [ ] LCOW is missing the utilization factor (`:97-100`).
  - [ ] `INDIRECT_TOTAL` stores the last group's value instead of the sum (`:290-299`).
  - [ ] Unbound `factor_*` variables (`:129,144`).
  - [ ] Every non-USD unit is assumed to be power (`:394`).
  - [ ] `except KeyError: pass` (`:441`).
- [ ] Rewrite `docs/guide/costing.md`, `docs/api/ps_costing.md` (it points at
      `ps_costing_tool.PsCosting`), `docs/examples/cost-plotting.md` and
      `examples/cost_plotting.py`. Add API pages for `ps_costing` and
      `costing_packages`. Update the `BreakDownPlotter` `ydata` keys in the example.

## Phase 3: Data manager bugs

**Status: done (2026-12-14).**
- Importer:
  - per-key state is initialised for string keys and no longer leaks between
    keys;
  - return directories are always a tuple or `None` (one helper);
  - a `directory=` option works on multi-directory files;
  - `search_directories` matches labels, tuple-label elements or path
    substrings;
  - a bare-string key list raises `TypeError`;
  - `get_feasible_idxs` returns a boolean mask or `None`;
  - `close()` and context-manager support;
  - logs for scalar or uncreatable datasets;
  - the default fuzzy cutoff is back to 0.6 (`match_accuracy=None`);
  - mutable defaults removed;
  - duplicate-label and log-format fixes.
- `load_data([...])` now tracks directly passed dict keys, so missing keys
  raise like registered ones. **This changes behaviour:** a typo used to be
  silent.
- `PsData`:
  - offset-aware K / degC (°C) / degF conversion for data and raw data;
  - `conversion_factor` survives masking;
  - scalar input;
  - `$` replaces `USD` in all unit labels;
  - raw-string escapes;
  - `mask_data(feasible_only=True)` is safe without a mask;
  - dead code and unused imports removed.
- `PsDataManager`:
  - `normalize_data` works with `related_keys=None`;
  - `eval_function` converts a copy and no longer prints;
  - stack keys match whole labels only, and string labels give a clear error;
  - stacking failures are logged instead of `except: pass`;
  - `_reduce_data` uses `inf`, not `1e10`;
  - `reduce_data` restores `mask_data` in `finally`;
  - unused imports removed and the masking behaviour documented.
- Exporter: `first_key` keeps all matches, and 0-d data exports.
- `ExpressionKeys`: `LCOW` / `LCOW_total` are no longer treated as a
  collision, and the result no longer depends on order.
- Left as is, deliberately:
  - Mixed Quantity/plain `+` and `-` keeps the Quantity's units, so
    constants like `ek.x + 1` work.
  - All-zero/NaN operands with incompatible units adopt the other operand's
    units; costing zero-fill depends on this.
  - The `PsData.__new__` hack and the name-mangled `__key` attributes
    (cosmetic, phase 7).

### `data_importer.py`
- [ ] `save_directory` is unbound for plain-string keys (`:338/386`). Initialise
      `save_directory`, `return_key` and `import_options` at the top of the loop. ✅
- [ ] `if len(_return_key) == 1: return_dir = idx[0]` (`:380`): `idx` is undefined
      unless `default_return_directory` is set, so any 1-character return key
      crashes. Branch on `self.default_return_directory`. 🔎
- [ ] `return_dir.append(return_dir["directory"])` indexes a list with a string
      (`:388`). Use `save_directory`. 🔎
- [ ] `return_dir` is only converted to a tuple when `save_directory` is set
      (`:370/392/398`). Otherwise it is an unhashable list in standalone
      `get_data`, and `directory_keys` holds lists. Always convert it. 🔎
- [ ] The `directories` argument is overwritten per key by `search_directories`
      and leaks to later keys (`:337`). Use a local variable. The
      `test_if_in_directory` arguments are also swapped (`:345`). ❓
- [ ] The list-type check is an `elif` of `directories is None` (`:319`), so
      `get_data("LCOW")` iterates characters and returns `{}`. 🔎
- [ ] `get_feasible_idxs` (`:555-568`):
  - returns `False` when `solve_successful` is missing;
  - returns an `np.where` tuple while the `feasible` mask is dead code;
  - hits an `UnboundLocalError` when `val` is set and `data=None`.
  - Return a boolean mask or `None`. 🔎
- [ ] The h5py file is never closed (`:407`), which locks the file on Windows.
      Add `close()` or a context manager.
- [ ] Scalar h5 datasets and `RuntimeError` from `PsData` silently return `None`
      (`:460-484`). Log them.
- [ ] Default `match_accuracy=1` gives a fuzzy cutoff of 0.01, so almost anything
      matches (`ps_data_manager.py:81`, `data_importer.py:311`). Default to `None` (0.6). 🔎
- [ ] Minor:
  - `:182` checks `kf` but appends `ld`, which adds duplicates;
  - `:191` log message is missing `.format()`;
  - `:21-22` mutable default args.

### `ps_data.py`
- [ ] The K → °C offset only applies for the literal `"degC"`.
  - `to_units("°C")` returns 300 for 300 K.
  - `raw_data_with_units` never gets the offset.
  - Add one offset-aware temperature helper (K / degC / degF) (`:315-321`). 🔎
- [ ] `assign_units(conversion_factor=…)` scales only `data`, so `mask_data`
      rebuilds `data` from unscaled `raw_data` and the factor is lost
      (`:196-202,133,146`). 🔎
- [ ] Scalar input crashes: `PsData("x", None, 5.0, "m")` raises `AttributeError`
      (`:87`). Use `np.asarray`. 🔎
- [ ] Invalid escape `"$\$$"` gives a `SyntaxWarning` on 3.12+ (`:237-241`).
      Also, USD→$ is replaced only when the unit contains `**`. 🔎
- [ ] Dead `try/except LookupError` custom-unit branch (`:249-255`).
- [ ] The debug branch reads `filter_data_shape` instead of `data_shape`
      (`:150-153`), and bare excepts hide 2-D filter errors (`:134-143`).
- [ ] Unused imports: `time`, `_u`.

### `ps_data_manager.py`
- [ ] `normalize_data(related_keys=None)` raises `TypeError` (`:546`). 🔎
- [ ] Bare `except: pass` around the whole stacking body (`:900`) means
      `reduce_data` silently produces nothing. Log the exception.
- [ ] `reduce_data` disables `self.mask_data` without `try/finally` (`:969-984`).
- [ ] `eval_function` permanently converts the units of stored data (`:628-631`).
      Work on a copy.
- [ ] `generate_data_stack` (`:744-764`):
  - matches stack keys by substring (`"stages"` matches `"number_of_stages"`);
  - `list(ukey)` on a string splits it into characters;
  - log format args are swapped.
- [ ] `_reduce_data` (`:917-927`): `nan_max` is computed and then overwritten
      with `1e10`, so real values ≥ 1e10 are treated as NaN.
- [ ] Masking happens in `__getitem__` but not in `.get()`, `.values()` or
      `.items()` (`:363-373`). At minimum, document this; better, make it
      consistent.
- [ ] Cleanup:
  - leftover `print()` (`:638,771`);
  - unused `yaml`, `warnings`, `return_list`, `flatten`, and a local `PsData`
    that shadows the class (`:401-406`);
  - mutable default `work_keys` (`:240`);
  - name-mangled `__key` attributes;
  - the `PsData.__new__` hack (`:1242`). Make `_convert_string_unit` a staticmethod.

### `ps_data_exporter.py`
- [ ] `_reorder_with_first` keeps only the last match, so earlier
      `first_key` matches are dropped from the CSV (`:290-304`). 🔎
- [ ] 0-d arrays crash `_build_rows` (`:475`). 🔎

### `ps_expression.py`
- [ ] Key collision detection uses `startswith(base + "_")`. Registering
      `LCOW_total` and then `LCOW` exposes only `ek.LCOW_1`, and the outcome
      depends on set order (`:446-458`). Track collisions per base name. 🔎
- [ ] Mixing a Quantity with a plain value in `+` / `-` drops units silently, and
      an all-NaN operand hides unit mismatches (`:272-305`). Decide on strict
      behaviour.
- [ ] Unused `defaultdict` import.

## Phase 4: Plotter bugs

**Status: done (2026-12-14).** Every bug item is fixed, with
37 regression tests in `data_plotter/tests/test_fig_generator_regressions.py`
plus Box and Map smoke tests. The suite also passes with
`-W error::DeprecationWarning` (`boxplot(orientation=)`).

Behaviour changes:
- `LinePlotter`, `BoxPlotter` and `MapPlotter` save, show and close in
  `generate_figure()`.
- Plotters no longer close a figure passed in as `fig_object`.
- Automatic limits are per axis.
- `digitize_map` no longer replaces the figure's colormap.
- Bar CSV labels for array input are now `label_i`.
- `data_plotter/__init__.py` exports the plotter classes.

Deferred:
- ~~`twinx` / `twiny` naming is reversed relative to matplotlib.~~ Fixed
  2026-12-14: names now match matplotlib (breaking change). Both can be set
  together (twinx is `ax_idx=1`, twiny is `ax_idx=2`); multi-panel figures
  raise `ValueError`.
- `set_default_figure_settings` still mutates global rcParams.
- `_legend_proxies` is still figure-global.
- `plot_*` still drop extra `**kwargs`, because the plotter classes pass
  extra keys.
- `plot_area` still does not log CSV data.
- The unclear y-range branch in `BoxPlotter` is unchanged.
- Area legend patches in `BreakDownPlotter` show the last hatch group's
  hatch.

### `fig_generator.py`
- [ ] `plot_box` legend proxy calls `plot_bar([0],[0])`. It logs to storage
      first, so `BarDataStorage` wins and box percentiles are never saved, and it
      ignores `ax_idx` (`:1407-1410`). Use an `mpatches.Patch` proxy. The test at
      `test_fig_generator.py:255` asserts the buggy behaviour and must be updated. 🔎
- [ ] `boxplot(vert=…)` is deprecated in mpl 3.11 and removed in 3.13
      (`:1402`). Use `orientation=`.
- [ ] `plot_map` text loop crashes when `zscale="log"` or only `vmin` is given
      (`:1768-1777`), and the `text_color` argument is always overwritten. Use
      `self.colorFig.norm`. 🔎
- [ ] `plot_scatter(digitize_levels=…)` calls `digitize_map` without `colors` and
      uses its 3-tuple result as `c=` (`:1101`). 🔎
- [ ] `digitize_map` (`:1633-1670`):
  - strict bounds leave boundary values raw, giving wrong colours and CSV;
  - it permanently replaces `colorMaps["color_map"]`;
  - it never resets `self.digitized`.
  - Use `np.digitize` and keep the colormap local. 🔎
- [ ] `gen_colormap` samples LUT indices `0..n-1` instead of `linspace(0,1,n)`,
      giving five near-identical colours (`:440`). 🔎
- [ ] `init_figure` (`:538-543`):
  - the colour index isn't sized to the axes when `twinx` is used;
  - `twinx` and `twiny` are swapped;
  - re-initialising 1×1 after 2×2 breaks.
  - Reset per-axis state on every init. 🔎
- [ ] `plot_errorbar` forwards `vmin`/`vmax` to `errorbar` → `AttributeError`
      (`:1268`). 🔎
- [ ] `save()`: `self.figure_description = None` should be
      `= figure_description` (`:3093`). 🔎
- [ ] Automatic axis limits use every series in the figure rather than the target
      axis, and NaN data gives `(nan, nan)` limits (`:2289,2396-2421`). Filter by
      axis and use `nanmin`/`nanmax`. 🔎
- [ ] `LogLocator` / `FixedLocator` are applied to linear x-axes (`:2451`), and
      `FixedLocator(None)` is used. 🔎
- [ ] `plot_hist(plot_line=True)` drops `ax_idx`, `ls` and `lw` (`:1352`). 🔎
- [ ] `close()` calls `plt.close()`, which closes whichever figure is current
      (`:3109`). Use `plt.close(self.fig)`. 🔎
- [ ] Invalid `"\$"` escape in `remove_math_text` (`:3153`).
- [ ] Silently ignored kwargs:
  - `add_legend(handlelength=)` is hard-coded to 1;
  - `add_shared_legend` drops `**kwargs`;
  - `plot_bar`, `plot_area`, `plot_line`, `plot_scatter`, `plot_map` and
    `add_colorbar` accept and drop `**kwargs`;
  - `zoverlay` is unused.
  - Either forward these or remove them.
- [ ] State leaks:
  - `map_mode` / `map_func_x` stay on after `plot_map`;
  - `set_default_figure_settings` mutates global rcParams on every construction
    (and sets `"serif": "Arial"`);
  - `_legend_proxies` is figure-global.
- [ ] `plot_area` never logs data for CSV export.

### `plot_data_storage.py`
- [ ] `BarDataStorage` writes array reprs to the CSV when given arrays. 🔎
- [ ] `MapDataStorage.register_data` overwrites earlier maps, and the corner label
      doesn't match its docstring (`corner_label` is unused, `:327`).
- [ ] Use `nanpercentile` for box data. ❓

### Plotter classes
- [ ] `LinePlotter.generate_figure` passes all `axis_options` to `add_legend`
      (`ps_line_plotter.py:330`). ✅
- [ ] Line colour indexing has no modulo, so the 12th line raises `IndexError`
      (`ps_line_plotter.py:89`, `ps_box_plotter.py:70`). 🔎
- [ ] `BoxPlotter`:
  - `axis_ticklabels` is unset without `axis_options` (`:299/336`);
  - `box_label != self.ylabels` compares against a list, so it is always True (`:331`);
  - `interp` with mixed or unsorted inputs (`:221/234`) ❓.
- [ ] `BreakDownPlotter`:
  - colour leaks between area groups (`:155/175`);
  - non-None `hatch_options` is ignored (`:78`);
  - more than 3 hatch groups raises `IndexError` (`:164`).
- [ ] No-op `plot_label.replace(...)` whose result is discarded
      (`break_down:217`, `line:243`, `box:264`).
- [ ] Remove debug output: `print` at `break_down:195,231,233,237,240`, and
      `display()` at `break_down:256`, `line:272`, `box:289`.
- [ ] Plotters mutate the caller's `axis_options`, `line_groups` and
      `hatch_groups`, and keep `xunit` across calls.
- [ ] Mutable default `fig_options={}` (`ps_line_plotter.py:267`,
      `ps_break_down_plotter.py:243`).
- [ ] Plotters `close()` a user-supplied `fig_object`. Skip the close when the
      figure was passed in.
- [ ] `LinePlotter` has no logger. Export the plotters from
      `data_plotter/__init__.py`.

## Phase 5: Packaging

**Status: done (2026-12-14).**
- `pyproject.toml`:
  - adds `requires-python >= 3.10`, a description and authors (no license
    file exists in the repo, so none is declared; this needs the owner's
    choice);
  - sets dependency floors: `matplotlib>=3.10` (hatchcolor),
    `quantities>=0.16` (numpy 2), `scipy>=1.15` (numpy 2.x),
    `numpy>=1.24`, `h5py>=3.8`;
  - drops `pyyaml`, which nothing imports.
- `[tool.setuptools_scm]` makes the version come from git tags, e.g.
  `0.23.devN+g…` instead of `0.0.0`.
- Package data:
  - the large fixtures (`examples/data/*.h5` and
    `costing_packages/tests/*.h5`, about 92 MB) are excluded, using
    per-namespace-package keys;
  - the wheel goes from 9.1 MB to 151 KB, and only the two small
    `data_manager/tests` fixtures are kept;
  - tests that need the big files skip when they are absent. Against the
    installed wheel: 516 passed, 23 skipped.
- Deleted the committed outputs `examples/Test.jpg`, `examples/Test.svg` and
  `examples/figs/*.jpg|svg`. Removed the stale `build/` folder.
- `.gitignore` is rewritten: `figs/`, `build/`, `dist/`, coverage files,
  `.pytest_cache`, `site/`, and a single `*.csv`.
- Python versions: `requires-python >= 3.10` matches the CI matrix
  (3.10–3.13). `psplotkit.yml` stays on 3.12 as the dev environment.

- [ ] `pyproject.toml`:
  - [ ] add `requires-python`;
  - [ ] `matplotlib>=3.10` (needed for `hatchcolor`);
  - [ ] a numpy/scipy floor that removes the "NumPy <2.3 required" warning
        (scipy ≥ 1.15);
  - [ ] license, authors and a working version (`setuptools_scm` currently
        gives 0.0.0).
- [ ] Exclude `examples/data/*.h5` and the large test fixtures (~91 MB) from
      package data, or move them to git-lfs (decision 3).
- [ ] Delete the committed artifacts `examples/Test.jpg`, `examples/Test.svg` and
      `examples/figs/*`.
- [ ] `.gitignore`:
  - fix the `psPlotKit/examples/figs` paths (missing the `src/` prefix);
  - remove the duplicate `*.csv`;
  - add `site/`, `.coverage` and `coverage.xml`.
- [ ] Make the examples write output to `figs/` relative to the script.
- [ ] Align the Python version across `psplotkit.yml` (3.12), CI (3.10) and the
      docs (3.11).

## Phase 6: Documentation

**Status: done (2026-12-14).**
- Every guide snippet was checked against the current code.
- Installation, quickstart, data-import, data-management and plotting pages
  are rewritten or corrected. Plotting now covers `PlotOptionsManager`,
  hatching with `hatchcolor`, maps, contours, `outline_region`, multi-panel
  figures, Box/Map/Breakdown options and hatch matching.
- New pages: an exporter guide (CSV only) and a `PlotOptionsManager` API page.
- The README is a concise overview: install, a minimal example and the docs
  link.
- AGENTS.md is the single source of truth, with its errors fixed. The
  copilot file is now a pointer to it.
- mkdocstrings missing-type warnings are silenced.
  `mkdocs build --strict` passes with 0 warnings, and `docs.yml` now builds
  with `--strict`.
- Code bugs found while checking the docs, now fixed with tests:
  - `plot_contour` always crashed (invalid `zlevel` keyword);
  - `add_colorbar` crashed without `zticks`;
  - `BreakDownPlotter` dropped area-group options given in dict form.
- Code issues found and still open:
  - Tornado bars in `BoxPlotter` span the parameter range for symmetric
    sweeps unless `max_delta` is set (documented workaround).
  - `normalize_data` and `BoxPlotter` match keys by substring, so a
    directory label containing the parameter name gives wrong keys.

- [ ] Fix code that doesn't run:
  - `linePlotter` in `quickstart.md:83,90`, `plotting.md:9,27,32`,
    `cost-plotting.md:9`, `index.md:16`, `mkdocs.yml:84` and AGENTS.md;
  - the redundant `lp.generate_figure()` call in the quickstart.
- [ ] Fix wrong parameter names:
  - `directories` → `directory` / `search_directories` (`data-management.md:224`,
    `data-import.md:121`);
  - `h5key` → `filekey` in the `load_data` / `get_data` docstrings.
- [ ] `get_selected_data()` returns a `PsDataManager`, not a dict
      (`data-management.md:282`).
- [ ] New or expanded guides:
  - `PlotOptionsManager`;
  - `plot_area` hatching and `hatchcolor`;
  - `outline_region`;
  - `plot_contour` / `plot_contourf`;
  - `init_panel`, `add_shared_legend` and `add_panel_label`;
  - box and map plotter options;
  - the new costing API (phase 2);
  - an exporter page (CSV only; AGENTS.md wrongly claims JSON and HDF5).
- [ ] README:
  - replace the raw copy of the data manager guide with a short overview, an
    install section and a link to the docs site;
  - fix the typos and the truncated sentence;
  - change `psPlotKit.yml` → `psplotkit.yml`.
- [ ] Make AGENTS.md the single source and replace
      `.github/copilot-instructions.md` with a pointer to it. Fix the errors they
      share:
  - `register_data_key` signature;
  - the "add to `__init__.py`" step;
  - the `legacy_data_collator` location;
  - the Python version.
- [ ] mkdocs:
  - nav labels → `LinePlotter` / `BoxPlotter`;
  - silence missing-type warnings in the mkdocstrings options;
  - enable `mkdocs build --strict` in `docs.yml`.

## Phase 7 (optional): Structural refactors

Keep these separate from the bug fixes so the fix diffs stay reviewable.

- [ ] A `BasePlotter` for the line, box and break-down plotters. They copy
      `_get_data`, `_get_ydata`, `_replace_key`, `check_key_in_dir` and the
      colour list.
- [ ] Helpers in `fig_generator.py` for duplicated code:
  - colour picking (about 10 copies);
  - the x/y log-format branches;
  - `loc_map`;
  - axis-label blocks;
  - the 3-D flat scatter.
- [ ] One storage per figure currently drops data when plot types are mixed.
      Consider per-type storage.

---

## Verification per phase

- `PYTHONPATH=src pytest src` is green, and each fixed bug gets a regression test.
- `black --check src` passes.
- Run both examples with `MPLBACKEND=Agg`.
- After phase 6: `mkdocs build --strict` is clean.
