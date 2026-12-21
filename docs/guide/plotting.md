# Plotting

psPlotKit has four high-level plotters and a low-level `FigureGenerator` for
publication-quality matplotlib figures. All of them can be imported from
`psPlotKit.data_plotter`.

## Plot Types

| Plotter | Class | Use case |
|---------|-------|----------|
| Line plots | `LinePlotter` | X-Y curves from parameter sweeps |
| Tornado plots | `BoxPlotter` | Sensitivity of an output to several parameters |
| Breakdown plots | `BreakDownPlotter` | Stacked cost breakdowns (CAPEX/OPEX per unit) |
| Map plots | `MapPlotter` | 2D heatmaps of a two-parameter sweep |
| Low-level | `FigureGenerator` | Direct control over the figure |

## Using High-Level Plotters

All plotters follow the same pattern:

1. Select data with `PsDataManager.select_data()` and `get_selected_data()`.
   The result is a `PsDataManager` and is the plotter's input.
2. Create the plotter (`save_location`, `save_folder`, `save_name`,
   `show_fig`).
3. Call its plot method. By default the plot method also finishes the figure:
   it applies axis options, adds the legend, saves (if `save_name` is set),
   shows (if `show_fig=True`) and closes it.

To add to the figure before it is finished, pass `generate_plot=False`
(`generate_figure=False` for `BreakDownPlotter`), draw on `plotter.fig` (a
`FigureGenerator`), then call `plotter.generate_figure()`.

To draw into a panel of a figure you made yourself, pass
`fig_options={"fig_object": fig, "ax_idx": i}`. The plotter does not close a
figure passed in this way.

### Line Plots

```python
from psPlotKit.data_plotter import LinePlotter

dm.select_data(["LCOW", "recovery"])
selected = dm.get_selected_data()

lp = LinePlotter(selected, save_name="lcow_vs_recovery")
lp.plot_line(
    xdata="recovery",
    ydata="LCOW",
    axis_options={"xticks": [50, 60, 70, 80, 90], "yticks": [0, 0.5, 1.0]},
)
```

One line is drawn per directory that contains both keys. Options:

- `define_line_groups({"pressure_exchanger": {"label": "PX", "color": "red"}})`
  styles all lines whose key contains the group name.
- `define_index_labels({"pressure_exchanger": "PX"})` (or a dict with
  `label`, `marker`, `markersize`, `color`) renames individual lines.
- `specify_line_colors({"group": 2})` fixes a group's color index.
- `fig_options` go to `FigureGenerator.init_figure` (e.g. `{"width": 4}`).

### Tornado Plots

`BoxPlotter.plot_tornado_plot` draws one horizontal bar per swept parameter,
spanning the change in `xdata` (the output) over the parameter's range. It is
normally used on normalized data, with each parameter swept in its own
directory:

```python
from psPlotKit.data_plotter import BoxPlotter

for param, base in {"membrane_cost": 20, "electricity_cost": 0.07}.items():
    dm.normalize_data({param: base}, norm_units="%", related_keys=["LCOW"])

dm.select_data(["normalized_data"])
bp = BoxPlotter(dm.get_selected_data(), save_name="lcow_sensitivity")
bp.define_index_labels({
    "membrane_cost": {"label": "Membrane cost", "max_delta": 25},
    "electricity_cost": {"label": "Electricity cost", "max_delta": 25},
})
bp.plot_tornado_plot(
    xdata="LCOW",
    ydata=["membrane_cost", "electricity_cost"],   # must be a list
    axis_options={"xlabel": "Change in LCOW (%)"},
)
```

`define_index_labels` entries take:
- `label`: the bar's label.
- `position`: the bar's row.
- `max_delta`: the ± parameter change (in normalized units) at which the
  output is read. Without it the output is read at ± the smaller of the two
  sweep extents, so a −10 % to +30 % sweep is compared at ±10 %.

Each name in `ydata` selects the datasets whose data key is exactly that name.
Names are not matched as substrings, so `"cost"` does not pick up
`"membrane_cost"`. An index-label entry that names the data key takes
precedence over one that names a directory label.

### Breakdown Plots

`BreakDownPlotter` stacks areas for each cost component. Area groups (here
unit groups) set the color, and hatch groups (here CAPEX/OPEX) set the
pattern. This example uses the keys produced by
[`get_costing`](costing.md):

```python
from psPlotKit.data_plotter import BreakDownPlotter

dm.select_data(["stacked_data"], True)
plotter = BreakDownPlotter(dm.get_selected_data(), save_name="cost_breakdown")
plotter.define_area_groups(["RO", {"Pumps": {"label": "Pumps", "color": "#33a02c"}}])
plotter.define_hatch_groups({
    "LCOW_capex": {"label": "CAPEX"},
    "LCOW_opex": {"label": "OPEX", "hatch": "//"},
})
plotter.plotbreakdown(
    xdata="Water recovery",
    ydata=["costing", "LCOW_"],
    axis_options={"ylabel": r"LCOW (\$/m$^3$)"},
)
```

- **Area groups.** An area group matches keys that contain its name as a
  whole element. Groups can be given as a dict
  (`{"RO": {"color": "red", "label": "Membranes"}, "Pumps": {}}`) or as a
  list of names or one-entry dicts; both keep the `label` and `color`
  options and the plotting order.
- **Hatch matching.** If a hatch group name equals a whole element of a data
  key (e.g. `"LCOW_capex"` in `("costing", "RO", "LCOW_capex")`), hatch groups
  match exact elements only. `"LCOW_capex"` then does not also match
  `"LCOW_capex_fraction"`. Otherwise a hatch group matches any key that
  contains its name.
- **Default styles.** Groups without a `"hatch"` take patterns from
  `define_plot_styles(hatch_options=[...])` in turn. Areas without a
  `"color"` take colors from `define_plot_styles(line_color_list=[...])`.
- **Legend.** `plotbreakdown(legend_loc=..., legend_cols=...)` sets the
  legend position and columns.

See [Cost Breakdown Plotting](../examples/cost-plotting.md) for a full
example.

### Map Plots

`MapPlotter` draws a heatmap of `zdata` over a two-parameter sweep stored in
one directory, with a colorbar:

```python
from psPlotKit.data_plotter import MapPlotter

mp = MapPlotter(dm, save_name="lcow_map")
mp.plot_map(
    data_dir=dir_key,                 # directory holding the sweep
    xdata="feed_pressure",
    ydata="recovery",
    zdata="LCOW",
    zlevels=[0.4, 0.6, 0.8, 1.0],     # colorbar ticks and color range
    plot_options={"text": False},     # passed to FigureGenerator.plot_map
    zformat=2,                        # decimals on the colorbar
)
```

- If `zlevels` is omitted, five levels are spread between the minimum and
  maximum of `zdata`.
- `axis_options` may also contain `zlabel` and `zformat`.

## Plot Options

`PlotOptionsManager` keeps one consistent style per series. It is a dict of
`PlotOptions`, and each `PlotOptions` can be unpacked straight into a
`FigureGenerator` plot call:

```python
from psPlotKit.data_plotter import FigureGenerator, PlotOptionsManager

pom = PlotOptionsManager()
pom.add("RO", marker="s", lw=2)             # color picked from the palette
pom.register({"UF": {"ls": "--"}, "NF": {}})
# pom.register(["A", "B"]) also works

fig = FigureGenerator()
fig.init_figure()
for i, (label, opt) in enumerate(pom.items()):
    fig.plot_line(x, y[i], **opt)            # label, color, marker, ls, lw, ...
fig.add_legend()
```

- If `color` or `option_index` is omitted, it is assigned from the number of
  options already registered.
- `PlotOptions` fields: `label`, `option_index`, `color`, `marker`,
  `markersize`, `ls`, `lw`, `markerfacecolor`, `edgecolor`, `vmin`, `vmax`,
  `zorder`, `hatch`, `save_label`, `log_data`.
- `FigureGenerator.get_plot_options_manager()` returns a new manager.

## Using FigureGenerator Directly

```python
from psPlotKit.data_plotter import FigureGenerator

fig = FigureGenerator(font_size=10, save_data=True)
fig.init_figure(width=3.25, height=3.25)

fig.plot_line(xdata=[1, 2, 3], ydata=[4, 5, 6], label="Series A")
fig.plot_bar(x_pos=0, x_value=10, label="Bar 1")
fig.plot_scatter(xdata=[1, 2], ydata=[3, 4], zdata=[0.1, 0.9])
fig.plot_errorbar(xdata=[1, 2], ydata=[3, 4], yerr=[0.5, 0.3])
fig.plot_hist(data=[1, 2, 2, 3, 3, 3])
fig.plot_cdf(data=[1, 2, 2, 3, 3, 3])
fig.plot_box(position=1, data=[1, 2, 3, 4, 5])

fig.set_axis(xlabel="X Label", ylabel="Y Label", xlims=[0, 10], ylims=[0, 10])
fig.add_legend(loc="best")

fig.save(save_location="figs/", file_name="my_figure")
fig.show()
```

### Filled Areas and Hatching

`plot_area` fills between `ydata` and `y2data` (default 0):

```python
fig.plot_area(
    xdata=x, ydata=y_top, y2data=y_bottom,
    color="#a6cee3",       # fill
    edgecolor="black",     # outline (and hatch, unless hatchcolor is set)
    hatch="//",
    hatchcolor="white",    # optional: hatch color independent of the edge
    label="CAPEX",
)
```

- **Hatch color.** Hatch lines use `edgecolor` unless `hatchcolor` is given.
  `hatchcolor` needs matplotlib >= 3.10.
- **matplotlib 3.11.** Here `Collection.set_color` also sets the hatch
  color. psPlotKit passes the fill as `facecolor`, so hatches are not drawn
  in the fill color.
- **No edge.** With `edgecolor=None` the edge matches the fill.

### Maps, Regions and Contours

```python
fig.init_figure()
fig.plot_map(xdata=x, ydata=y, zdata=z, vmin=0, vmax=2, text=False)
fig.add_colorbar(zlabel="LCOW", zticks=[0, 1, 2])   # zticks optional

# Outline (and optionally hatch) where a mask equals `threshold`
mask = np.where(z > 1.5, 1, np.nan)
fig.outline_region(x, y, mask, color="red", hatch="//", label="z > 1.5")

# Contours on the map's grid (contour functions take an axes object)
ax = fig.get_axis(0)
fig.plot_contourf(ax, z, levels=[0, 0.5, 1, 2])
fig.plot_contour(ax, z, levels=[0.5, 1.0], colors="black")
```

- `plot_map`:
  - Accepts either flat sweep arrays (`build_map=True`) or a 2D `zdata`
    array with 1D `xdata`/`ydata`.
  - `text=True` writes each cell's value on the map.
  - `digitize_levels` and `digitize_colors` give discrete color bands.
- `outline_region` traces the boundary of the cells equal to `threshold`.
  `fill=True` fills the region, and `hatch` hatches it. The default
  `style="pixel"` follows the cell edges of the map, so the outline lines up
  with the cells. `style="smooth"` contours between cell centers instead,
  which cuts corners diagonally (a single cell becomes a diamond).
- `set_axis_ticklabels(map_edges="ticks")` puts the axis limits on the first
  and last tick. The default, `"cells"`, shows the whole edge cells.
- `plot_contour` / `plot_contourf` work in map cell coordinates (column/row
  index). Use them on top of `plot_map`.

### Multi-Panel Figures

```python
fig = FigureGenerator()
fig.init_panel(panel_shape=(1, 2), panel_size=(3, 2.5), sharey=True)
for i in range(2):
    fig.plot_line(x, ya[i], label="A", ax_idx=i)
    fig.plot_line(x, yb[i], label="B", ax_idx=i)
    fig.add_panel_label("(" + "ab"[i] + ")", ax_idx=i, position="above left", bold=True)
fig.add_shared_legend(loc="top")
```

- `init_panel(panel_shape, panel_size)` sizes the figure from the size of
  each panel. `init_figure(nrows=..., ncols=..., width=..., height=...)`
  sizes it from the total.
- `add_panel_label(text, ax_idx, position)` places a label at
  `"left"`/`"right"` (inside the panel) or `"above left"`/`"above right"`.
- `add_shared_legend(loc="top" | "bottom" | "right")` builds one legend for
  the whole figure:
  - duplicate labels are removed (`deduplicate=True`);
  - labels already shown in a per-panel legend are skipped
    (`exclude_subplot_labels=True`);
  - `ax_indices` limits which panels are included;
  - `x_offset` / `y_offset` nudge its position.

## Figure Configuration

### `init_figure` Options

| Parameter | Default | Description |
|-----------|---------|-------------|
| `width` | 3.25 | Figure width in inches |
| `height` | 3.25 | Figure height in inches |
| `dpi` | 150 | Resolution |
| `nrows` / `ncols` | 1 | Subplot grid |
| `sharex` / `sharey` | False | Share axes across subplots |
| `twinx` / `twiny` | False | Same as matplotlib: `twinx=True` adds a second **y** axis on the right that shares x; `twiny=True` adds a second **x** axis on top that shares y. The twin is `ax_idx=1` (with both set, twinx is 1 and twiny is 2). Single-panel figures only. |
| `projection` | None | e.g. `"3d"` for 3D plots |

### Shared Axes

When subplots share axes, use `set_shared_axis` instead of calling `set_axis`
on each panel. It takes the same arguments as `set_axis` (without `ax_idx`).
It applies the limits, ticks, scales and formats to every subplot, and draws
one x label and one y label centered on the whole grid:

```python
fig.init_figure(nrows=2, ncols=3, sharex=True, sharey=True)
for i in range(6):
    fig.plot_line(x, y[i], ax_idx=i)

fig.set_shared_axis(
    xticks=[0, 5, 10],
    yticks=[0, 30, 60],
    xlabel="Recovery (%)",
    ylabel="LCOW (USD/m$^3$)",
)
```

- `xlabelpad` / `ylabelpad` set the gap, in points, between the tick labels
  and the shared label. `label_size` sets its font size.
- Each panel's own axis labels are cleared. Calling the method again
  replaces the shared labels instead of adding new ones.
- The bottom/left figure margins grow if needed so the labels fit.
- The labels are repositioned on every draw, so they follow later layout
  changes (e.g. `add_shared_legend`).

### Color Maps

```python
fig.gen_colormap(
    num_samples=10,
    map_name="viridis",  # any matplotlib colormap
)
```

### Saving Figures

Figures are saved as both JPG and SVG by default. When `save_data=True`, the
plotted data is also exported to CSV:

```python
fig = FigureGenerator(save_data=True)
# ... plot ...
fig.save(save_location="figs/", file_name="my_plot")
```

`fig.save_fig(name, save_jpg=True, save_svg=True)` saves under a plain file
name.
