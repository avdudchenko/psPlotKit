"""Regression tests for the refactor phase 4 plotter fixes."""

import os
import warnings

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pytest

from psPlotKit.data_manager.ps_data_manager import PsDataManager
from psPlotKit.data_plotter import (
    BoxPlotter,
    BreakDownPlotter,
    FigureGenerator,
    LinePlotter,
    MapPlotter,
)
from psPlotKit.data_plotter.plot_data_storage import (
    BarDataStorage,
    BoxDataStorage,
    MapDataStorage,
)


@pytest.fixture(autouse=True)
def _close_all():
    yield
    plt.close("all")


# ---------------------------------------------------------------------------
# FigureGenerator
# ---------------------------------------------------------------------------


def test_add_legend_respects_handlelength_and_extra_kwargs():
    fig = FigureGenerator().init_figure()
    fig.plot_line([0, 1], [0, 1], label="a")
    fig.add_legend(handlelength=3.5, labelspacing=0.9)
    legend = fig.get_axis(0).get_legend()
    assert legend.handlelength == 3.5
    assert legend.labelspacing == 0.9


def test_add_shared_legend_forwards_kwargs():
    fig = FigureGenerator().init_figure(ncols=2)
    fig.plot_line([0, 1], [0, 1], label="a", ax_idx=0)
    fig.add_shared_legend(title="shared")
    assert fig.fig.legends[0].get_title().get_text() == "shared"


def test_save_sets_figure_description(tmp_path):
    fig = FigureGenerator().init_figure()
    fig.plot_line([0, 1], [0, 1])
    fig.save(str(tmp_path), "f", figure_description="my description")
    assert fig.figure_description == "my description"
    assert os.path.exists(tmp_path / "f.jpg")


def test_close_only_closes_own_figure():
    f1 = FigureGenerator().init_figure()
    f2 = FigureGenerator().init_figure()
    f1.close()
    assert not plt.fignum_exists(f1.fig.number)
    assert plt.fignum_exists(f2.fig.number)


def test_remove_math_text_keeps_literal_dollar():
    fig = FigureGenerator()
    assert fig.remove_math_text(r"Cost (\$/m$^3$)") == "Cost ($/m^3)"


def test_fig_generator_source_has_no_invalid_escapes():
    import psPlotKit.data_plotter.fig_generator as fg

    with open(fg.__file__, encoding="utf-8") as f:
        source = f.read()
    with warnings.catch_warnings():
        warnings.simplefilter("error", SyntaxWarning)
        compile(source, fg.__file__, "exec")


def test_reinit_figure_with_fewer_axes():
    fig = FigureGenerator()
    fig.init_figure(nrows=2, ncols=2)
    fig.plot_line([0, 1], [0, 1], ax_idx=3)
    fig.init_figure()  # 1x1 after 2x2 used to raise TypeError
    fig.plot_line([0, 1], [0, 1])


def test_twin_axis_has_its_own_color_index():
    fig = FigureGenerator().init_figure(twiny=True)
    fig.plot_line([0, 1], [0, 1], ax_idx=0)
    fig.plot_line([0, 1], [1, 0], ax_idx=1)  # used to raise IndexError
    assert len(fig.ax) == 2


def test_twinx_matches_matplotlib_naming():
    # twinx: shared x, new y-axis on the right
    fig = FigureGenerator().init_figure(twinx=True)
    base, twin = fig.ax
    assert twin.get_shared_x_axes().joined(base, twin)
    assert not twin.get_shared_y_axes().joined(base, twin)
    assert twin.yaxis.get_label_position() == "right"
    fig.set_axis(ax_idx=1, yaxiscolor="red")
    assert matplotlib.colors.same_color(twin.spines["right"].get_edgecolor(), "red")


def test_twiny_matches_matplotlib_naming():
    # twiny: shared y, new x-axis on top
    fig = FigureGenerator().init_figure(twiny=True)
    base, twin = fig.ax
    assert twin.get_shared_y_axes().joined(base, twin)
    assert not twin.get_shared_x_axes().joined(base, twin)
    assert twin.xaxis.get_label_position() == "top"
    fig.set_axis(ax_idx=1, xaxiscolor="blue")
    assert matplotlib.colors.same_color(twin.spines["top"].get_edgecolor(), "blue")


def test_twinx_and_twiny_together():
    fig = FigureGenerator().init_figure(twinx=True, twiny=True)
    assert len(fig.ax) == 3
    assert fig.ax[1].yaxis.get_label_position() == "right"
    assert fig.ax[2].xaxis.get_label_position() == "top"
    for idx in range(3):
        fig.plot_line([0, 1], [0, 1], ax_idx=idx)


def test_twin_axes_reject_multi_panel():
    with pytest.raises(ValueError):
        FigureGenerator().init_figure(nrows=1, ncols=2, twinx=True)


def test_gen_colormap_samples_whole_map():
    fig = FigureGenerator()
    colors = fig.gen_colormap(num_samples=5, map_name="viridis", return_map=True)[0]
    expected = matplotlib.colormaps["viridis"](np.linspace(0, 1, 5))
    np.testing.assert_allclose(colors, expected)


def test_plot_errorbar_accepts_vmin_vmax():
    fig = FigureGenerator().init_figure()
    fig.plot_errorbar([0, 1], [1, 2], yerr=[0.1, 0.1], vmin=0, vmax=1)


def test_plot_hist_line_uses_ax_idx_and_style():
    fig = FigureGenerator().init_figure(ncols=2)
    fig.plot_hist(np.random.default_rng(0).normal(size=200), ax_idx=1, ls="--", lw=3)
    assert len(fig.get_axis(0).lines) == 0
    line = fig.get_axis(1).lines[0]
    assert line.get_linestyle() == "--"
    assert line.get_linewidth() == 3


def test_plot_box_label_proxy_on_correct_axis_and_storage():
    fig = FigureGenerator(save_data=True).init_figure(ncols=2)
    fig.plot_box(5, [1, 2, 3, 4, 5], ax_idx=1, label="box")
    assert isinstance(fig.data_storage, BoxDataStorage)
    assert "box" in fig.data_storage._data
    assert fig.get_axis(1).get_legend_handles_labels()[1] == ["box"]
    assert fig.get_axis(0).get_legend_handles_labels()[1] == []


def test_plot_box_no_deprecation_warning():
    fig = FigureGenerator().init_figure()
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        warnings.simplefilter("error", PendingDeprecationWarning)
        fig.plot_box(0, [1, 2, 3, 4], vertical=True)
        fig.plot_box(1, [1, 2, 3, 4], vertical=False)


def test_box_storage_ignores_nan():
    s = BoxDataStorage()
    s.register_data("b", [1.0, 2.0, np.nan, 3.0])
    assert np.all(np.isfinite(s._data["b"]["percentiles"]))


def _grid():
    x, y = np.meshgrid([1.0, 2.0, 3.0], [10.0, 20.0, 30.0])
    z = (x * y).ravel()
    return x.ravel(), y.ravel(), z


def test_plot_map_log_scale_with_text():
    fig = FigureGenerator().init_figure()
    x, y, z = _grid()
    fig.plot_map(x, y, z, zscale="log", text=True)


def test_plot_map_vmin_only_with_text():
    fig = FigureGenerator().init_figure()
    x, y, z = _grid()
    fig.plot_map(x, y, z, vmin=5, text=True)


def test_plot_map_explicit_text_color():
    fig = FigureGenerator().init_figure()
    x, y, z = _grid()
    fig.plot_map(x, y, z, text=True, text_color="red")
    colors = {t.get_color() for t in fig.get_axis(0).texts}
    assert colors == {"red"}


def test_digitize_map_bins_boundaries_outliers_and_nan():
    fig = FigureGenerator().init_figure()
    original_cmap = fig.colorMaps["color_map"]
    data = np.array([5, 10, 15, 20, 25, -1, np.nan])
    out, vmin, vmax = fig.digitize_map(data, [0, 10, 20], None)
    np.testing.assert_array_equal(out[:6], [0, 1, 1, 1, 1, 0])
    assert np.isnan(out[6])
    assert (vmin, vmax) == (0, 2)
    assert fig.digitized_cmap.N == 2
    # the figure's colormap is not replaced
    assert fig.colorMaps["color_map"] == original_cmap


def test_digitized_flag_resets_for_next_map():
    fig = FigureGenerator().init_figure(ncols=2)
    x, y, z = _grid()
    fig.plot_map(x, y, z, digitize_levels=[0, 30, 60, 90], ax_idx=0, text=False)
    assert fig.digitized
    fig.plot_map(x, y, z, ax_idx=1, text=False)
    assert not fig.digitized


def test_plot_scatter_digitize_levels():
    fig = FigureGenerator().init_figure()
    fig.plot_scatter(
        [0, 1, 2, 3], [0, 1, 2, 3], zdata=[1, 5, 9, 12], digitize_levels=[0, 4, 8, 12]
    )
    assert fig.colorFig.get_cmap().N == 3


def test_auto_limits_are_per_axis():
    fig = FigureGenerator().init_figure(ncols=2)
    fig.plot_line([0, 1, 2], [0, 1, 2], ax_idx=0)
    fig.plot_line([0, 1, 2], [0, 150, 300], ax_idx=1)
    fig.set_axis(ax_idx=0)
    assert fig.get_axis(0).get_ylim() == pytest.approx((0, 2))
    fig.set_axis(ax_idx=1)
    assert fig.get_axis(1).get_ylim() == pytest.approx((0, 300))


def test_auto_limits_ignore_nan():
    fig = FigureGenerator().init_figure()
    fig.plot_line([0, 1, 2, 3], [1.0, np.nan, 3.0, 2.0], sort_data=False)
    fig.set_axis()
    assert np.all(np.isfinite(fig.get_axis(0).get_ylim()))
    assert fig.get_axis(0).get_ylim() == pytest.approx((1, 3))


def test_linear_x_axis_has_no_log_locator():
    fig = FigureGenerator().init_figure()
    fig.plot_line([0, 1, 2], [0, 1, 2])
    fig.set_axis(xscale="linear", xticks=[0, 1, 2])
    ax = fig.get_axis(0)
    assert not isinstance(ax.xaxis.get_minor_locator(), ticker.LogLocator)


def test_lines_not_remapped_on_axis_without_map():
    fig = FigureGenerator().init_figure(ncols=2)
    x, y, z = _grid()
    fig.plot_map(x, y, z, ax_idx=0, text=False)
    fig.set_axis_ticklabels(
        xticks=[1, 2, 3], yticks=[10, 20, 30], xticklabels=[1, 2, 3], ax_idx=0
    )
    fig.plot_line([1, 2, 3], [10, 20, 30], ax_idx=1)
    np.testing.assert_allclose(fig.get_axis(1).lines[0].get_xdata(), [1, 2, 3])


def test_bar_storage_splits_array_input():
    s = BarDataStorage()
    s.register_data("bars", np.array([0, 0, 0]), np.array([1.0, 2.0, 3.0]))
    rows = s._build_csv_data()
    assert rows[1:] == [["bars_0", 0, 1.0], ["bars_1", 0, 2.0], ["bars_2", 0, 3.0]]


def test_bar_storage_from_plot_bar_arrays():
    fig = FigureGenerator(save_data=True).init_figure()
    fig.plot_bar(np.array([0, 1]), np.array([2.0, 3.0]), save_label="b")
    assert isinstance(fig.data_storage, BarDataStorage)
    assert list(fig.data_storage._data) == ["b_0", "b_1"]


def test_map_storage_keeps_all_maps():
    s = MapDataStorage()
    s.register_data([1, 2], [3], [[1, 2]], label="A")
    s.register_data([1, 2], [3], [[5, 6]], label="B")
    rows = s._build_csv_data()
    flat = [r[0] for r in rows if r]
    assert "map: A" in flat and "map: B" in flat
    assert s._data["label"] == "B"


# ---------------------------------------------------------------------------
# High-level plotters (synthetic data)
# ---------------------------------------------------------------------------


def _line_dm(n_series=1):
    dm = PsDataManager()
    x = np.linspace(0, 1, 5)
    dm.add_data("d", "xval", x)
    for i in range(n_series):
        dm.add_data("d", "series_{}".format(i), x * (i + 1))
    return dm


def test_line_plotter_saves_and_does_not_mutate_options(tmp_path):
    dm = _line_dm()
    axis_options = {"xticks": [0, 0.5, 1]}
    lp = LinePlotter(dm, save_location=str(tmp_path), save_name="lp", show_fig=False)
    lp.plot_line(xdata="xval", ydata="series_0", axis_options=axis_options)
    assert axis_options == {"xticks": [0, 0.5, 1]}
    assert any(p.name.startswith("lp") for p in tmp_path.rglob("*.jpg"))


def test_line_plotter_keeps_user_figure_open():
    dm = _line_dm()
    fg = FigureGenerator().init_figure()
    lp = LinePlotter(dm, show_fig=False)
    lp.plot_line(
        xdata="xval", ydata="series_0", fig_options={"fig_object": fg, "ax_idx": 0}
    )
    assert plt.fignum_exists(fg.fig.number)


def test_line_plotter_color_index_wraps():
    lp = LinePlotter(_line_dm(), show_fig=False)
    colors = [
        lp._get_color("lbl{}".format(i), count_idx=i, single_group=False)
        for i in range(len(lp.line_colors) + 3)
    ]
    assert all(c in lp.line_colors for c in colors)


def test_line_plotter_does_not_mutate_line_groups():
    groups = {"series": {}}
    lp = LinePlotter(_line_dm(2), show_fig=False)
    lp.define_line_groups(groups)
    lp.plot_line(xdata="xval", ydata="series", generate_plot=False)
    assert groups == {"series": {}}


def _breakdown_dm():
    dm = PsDataManager()
    x = np.linspace(0, 1, 4)
    dm.add_data("d", "xval", x)
    for group in ["RO", "Pumps"]:
        for h in ["h1", "h2", "h3", "h4"]:
            dm.add_data("d", ("costing", group, h), x + 1)
    return dm


def test_breakdown_more_than_three_hatch_groups():
    bd = BreakDownPlotter(_breakdown_dm(), show_fig=False)
    bd.define_area_groups({"RO": {}, "Pumps": {}})
    bd.define_hatch_groups({"h1": {}, "h2": {}, "h3": {}, "h4": {}})
    bd.plotbreakdown(xdata="xval", ydata=["costing"])  # used to IndexError
    assert bd.hatch_groups["h4"]["hatch"] == bd.hatch_options[0]


def test_breakdown_hatch_options_honoured():
    bd = BreakDownPlotter(_breakdown_dm(), show_fig=False)
    bd.define_plot_styles(hatch_options=["xx", "oo"])
    assert bd.hatch_options == ["xx", "oo"]


def test_breakdown_area_color_does_not_leak():
    bd = BreakDownPlotter(_breakdown_dm(), show_fig=False)
    bd.define_area_groups([{"RO": {"color": "red"}}, "Pumps"])
    bd.define_hatch_groups({"h1": {}})
    bd.plotbreakdown(xdata="xval", ydata=["costing"], generate_figure=False)
    assert bd.plot_areas[("h1", "RO")]["color"] == "red"
    assert bd.plot_areas[("h1", "Pumps")]["color"] != "red"


def test_breakdown_does_not_mutate_caller_groups():
    hatch = {"h1": {}}
    bd = BreakDownPlotter(_breakdown_dm(), show_fig=False)
    bd.define_area_groups({"RO": {}})
    bd.define_hatch_groups(hatch)
    bd.plotbreakdown(xdata="xval", ydata=["costing"])
    assert hatch == {"h1": {}}


def test_box_plotter_without_axis_options(tmp_path):
    dm = PsDataManager()
    x = np.linspace(-1, 1, 11)
    dm.add_data("d", "xval", x)
    dm.add_data("d", "sens_a", np.linspace(-2, 2, 11))
    dm.add_data("d", "sens_b", np.linspace(-1, 3, 11))
    bp = BoxPlotter(dm, save_location=str(tmp_path), save_name="box", show_fig=False)
    bp.define_index_labels({"sens_a": {"label": "A"}, "sens_b": {"label": "B"}})
    bp.plot_tornado_plot(xdata="xval", ydata=["sens_a", "sens_b"])
    assert len(bp.ylabels) == 2


def _bar_span(box):
    return box["bottom"], box["bottom"] + box["x_value"]


@pytest.mark.parametrize(
    "sweep, expected",
    [
        (np.linspace(-20, 20, 5), (-2.0, 2.0)),  # symmetric: was (-20, 20)
        (np.linspace(-10, 30, 5), (-1.0, 1.0)),  # asymmetric: read at +/-10
    ],
)
def test_tornado_bar_spans_output_change(sweep, expected):
    dm = PsDataManager()
    dm.add_data("d", "param", sweep)
    dm.add_data("d", "LCOW", 0.1 * sweep)
    bp = BoxPlotter(dm, show_fig=False)
    bp.plot_tornado_plot(xdata="LCOW", ydata=["param"], generate_plot=False)
    (box,) = bp.boxes.values()
    np.testing.assert_allclose(_bar_span(box), expected)


def test_tornado_max_delta_reads_output_at_given_change():
    dm = PsDataManager()
    sweep = np.linspace(-20, 20, 5)
    dm.add_data("d", "param", sweep)
    dm.add_data("d", "LCOW", 0.1 * sweep)
    bp = BoxPlotter(dm, show_fig=False)
    bp.define_index_labels({"param": {"label": "P", "max_delta": 10}})
    bp.plot_tornado_plot(xdata="LCOW", ydata=["param"], generate_plot=False)
    np.testing.assert_allclose(_bar_span(bp.boxes["P"]), (-1.0, 1.0))


def test_tornado_matches_whole_labels_not_substrings(tmp_path):
    dm = PsDataManager()
    sweep = np.linspace(-10, 30, 5)
    for name, slope in [("cost", 0.1), ("membrane_cost", 0.5)]:
        dm.add_data(name, name, sweep)
        dm.add_data(name, "LCOW", slope * sweep)
    labels = {"membrane_cost": {"label": "Membrane"}, "cost": {"label": "Cost"}}
    bp = BoxPlotter(dm, save_location=str(tmp_path), save_name="t", show_fig=False)
    bp.define_index_labels(labels)
    # used to also draw membrane_cost and its LCOW, then crash on tick labels
    bp.plot_tornado_plot(xdata="LCOW", ydata=["cost"])
    assert list(bp.boxes) == ["Cost"]
    np.testing.assert_allclose(_bar_span(bp.boxes["Cost"]), (-1.0, 1.0))


def test_tornado_on_normalized_data_with_matching_directory_names():
    dm = PsDataManager()
    for name, base, slope in [("membrane_cost", 20.0, 0.2), ("elec_cost", 0.1, 0.4)]:
        vals = base * np.array([0.8, 0.9, 1.0, 1.1, 1.2])
        dm.add_data(name, name, vals)
        dm.add_data(name, "LCOW", 1 + slope * (vals - base) / base)
        dm.normalize_data({name: base}, related_keys=["LCOW"])
    dm.select_data(["normalized_data"])
    bp = BoxPlotter(dm.get_selected_data(), show_fig=False)
    bp.define_index_labels(
        {"membrane_cost": {"label": "Membrane"}, "elec_cost": {"label": "Elec"}}
    )
    bp.plot_tornado_plot(
        xdata="LCOW", ydata=["membrane_cost", "elec_cost"], generate_plot=False
    )
    np.testing.assert_allclose(_bar_span(bp.boxes["Membrane"]), (-4.0, 4.0))
    np.testing.assert_allclose(_bar_span(bp.boxes["Elec"]), (-8.0, 8.0))


def test_map_plotter_smoke(tmp_path):
    dm = PsDataManager()
    x, y, z = _grid()
    dm.add_data("d", "xval", x)
    dm.add_data("d", "yval", y)
    dm.add_data("d", "zval", np.where(z > 80, np.nan, z))
    mp = MapPlotter(dm, save_location=str(tmp_path), save_name="map", show_fig=False)
    mp.plot_map("d", "xval", "yval", "zval")
    assert np.all(np.isfinite(mp.zlevels))


def test_breakdown_dict_area_group_options_kept():
    bd = BreakDownPlotter(_breakdown_dm(), show_fig=False)
    bd.define_area_groups({"RO": {"color": "red", "label": "Membranes"}, "Pumps": {}})
    bd.define_hatch_groups({"h1": {}})
    bd.plotbreakdown(xdata="xval", ydata=["costing"], generate_figure=False)
    assert bd.plot_areas[("h1", "RO")]["color"] == "red"
    assert bd.plot_areas[("h1", "RO")]["label"] == "Membranes"


def test_plot_contour_runs():
    fig = FigureGenerator()
    fig.init_figure()
    x = np.linspace(0, 1, 5)
    z = np.add.outer(x, x)
    # used to raise on the invalid zlevel keyword
    fig.plot_contour(fig.get_axis(0), z, levels=[0.5, 1.0, 1.5])
    fig.close()


def test_add_colorbar_without_zticks():
    fig = FigureGenerator()
    fig.init_figure()
    x = np.linspace(0, 1, 5)
    fig.plot_map(x, x, np.add.outer(x, x), text=False)
    fig.add_colorbar("z")  # used to TypeError on set_ticks(None)
    fig.close()
