import os
import csv
import numpy as np
import pytest
import matplotlib
import matplotlib.colors

matplotlib.use("Agg")  # non-interactive backend for CI

from psPlotKit.data_plotter.fig_generator import (
    FigureGenerator,
    PlotOptions,
    PlotOptionsManager,
)
from psPlotKit.data_manager.ps_data import PsData
from psPlotKit.data_plotter.plot_data_storage import (
    LineDataStorage,
    ErrorBarDataStorage,
    MapDataStorage,
    BarDataStorage,
    BoxDataStorage,
)

__author__ = "Alexander V. Dudchenko "

test_dir = os.path.dirname(os.path.abspath(__file__))
output_dir = os.path.join(test_dir, "test_fig_output")


def _read_csv(path):
    with open(path, "r", newline="") as f:
        return list(csv.reader(f))


@pytest.fixture(autouse=True)
def _clean_output():
    os.makedirs(output_dir, exist_ok=True)
    yield
    for fname in os.listdir(output_dir):
        os.remove(os.path.join(output_dir, fname))
    os.rmdir(output_dir)


# ---------------------------------------------------------------------------
# Line plot — storage auto-created
# ---------------------------------------------------------------------------


class TestLinePlotStorage:
    def test_line_plot_auto_creates_storage(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x1 = np.array([1.0, 2.0, 3.0])
        y1 = np.array([10.0, 20.0, 30.0])
        x2 = np.array([1.5, 2.5])
        y2 = np.array([15.0, 25.0])

        fig.plot_line(x1, y1, label="Series A")
        fig.plot_line(x2, y2, label="Series B")
        fig.set_axis(xlabel="Pressure (bar)", ylabel="Flow (L/h)")
        path = os.path.join(output_dir, "line_fig_2_datasets")
        fig.data_storage.save(path)
        assert isinstance(fig.data_storage, LineDataStorage)
        assert "Series A" in fig.data_storage._data
        assert "Series B" in fig.data_storage._data
        np.testing.assert_array_equal(fig.data_storage._data["Series A"]["x"], x1)
        np.testing.assert_array_equal(fig.data_storage._data["Series B"]["y"], y2)
        assert fig.data_storage.xlabel == "Pressure (bar)"
        assert fig.data_storage.ylabel == "Flow (L/h)"
        fig.close()

    def test_line_plot_saves_csv(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        fig.plot_line([1, 2, 3], [4, 5, 6], label="L1")
        fig.set_axis(xlabel="x", ylabel="y")

        path = os.path.join(output_dir, "line_fig")
        fig.data_storage.save(path)

        rows = _read_csv(path + ".csv")
        assert rows[0] == ["L1", ""]
        assert rows[1] == ["x", "y"]
        assert len(rows) == 5  # 2 headers + 3 data rows
        assert float(rows[2][0]) == 1.0
        assert float(rows[2][1]) == 4.0
        fig.close()

    def test_line_storage_always_created(self):
        """FigureGenerator with save_data=False should still create storage for internal use."""
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="test")
        assert fig.data_storage is not None
        assert isinstance(fig.data_storage, LineDataStorage)
        fig.close()

    def test_external_storage_still_works(self):
        """Users can still provide their own storage if desired."""
        storage = LineDataStorage()
        fig = FigureGenerator(save_data=True)
        fig.data_storage = storage
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="ext")
        # Should use the externally provided storage, not create a new one
        assert fig.data_storage is storage
        assert "ext" in storage._data
        fig.close()


# ---------------------------------------------------------------------------
# Scatter plot (auto-creates LineDataStorage)
# ---------------------------------------------------------------------------


class TestScatterPlotStorage:
    def test_scatter_auto_creates_storage(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = np.array([1.0, 2.0, 3.0])
        y = np.array([10.0, 20.0, 30.0])
        fig.plot_scatter(xdata=x, ydata=y, label="Scatter1")

        assert isinstance(fig.data_storage, LineDataStorage)
        assert "Scatter1" in fig.data_storage._data
        np.testing.assert_array_equal(fig.data_storage._data["Scatter1"]["x"], x)
        fig.close()


# ---------------------------------------------------------------------------
# Error bar plot
# ---------------------------------------------------------------------------


class TestErrorBarPlotStorage:
    def test_errorbar_auto_creates_storage(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = np.array([1.0, 2.0, 3.0])
        y = np.array([10.0, 20.0, 30.0])
        yerr = np.array([0.5, 0.3, 0.4])

        fig.plot_errorbar(xdata=x, ydata=y, yerr=yerr, label="E1")

        assert isinstance(fig.data_storage, ErrorBarDataStorage)
        assert "E1" in fig.data_storage._data
        np.testing.assert_array_equal(fig.data_storage._data["E1"]["y"], y)
        np.testing.assert_array_equal(fig.data_storage._data["E1"]["yerr"], yerr)
        fig.close()

    def test_errorbar_with_xerr(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = np.array([1.0, 2.0])
        y = np.array([5.0, 6.0])
        xerr = np.array([0.1, 0.2])
        yerr = np.array([0.3, 0.4])

        fig.plot_errorbar(xdata=x, ydata=y, xerr=xerr, yerr=yerr, label="E2")

        entry = fig.data_storage._data["E2"]
        assert "xerr" in entry
        assert "yerr" in entry
        fig.close()

    def test_errorbar_saves_csv(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        fig.plot_errorbar(xdata=[1, 2], ydata=[3, 4], yerr=[0.1, 0.2], label="E1")
        fig.set_axis(xlabel="x_label", ylabel="y_label")

        path = os.path.join(output_dir, "err_fig")
        fig.data_storage.save(path)

        rows = _read_csv(path + ".csv")
        assert rows[0] == ["E1", "", ""]
        assert "y error" in rows[1]
        assert len(rows) == 4  # 2 headers + 2 data rows
        fig.close()


# ---------------------------------------------------------------------------
# Bar plot
# ---------------------------------------------------------------------------


class TestBarPlotStorage:
    def test_bar_auto_creates_storage(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        fig.plot_bar(0, 20, bottom=-10, label="Bar A")
        fig.plot_bar(1, 40, bottom=-25, label="Bar B")

        assert isinstance(fig.data_storage, BarDataStorage)
        assert "Bar A" in fig.data_storage._data
        assert fig.data_storage._data["Bar A"]["lower"] == -10
        assert fig.data_storage._data["Bar A"]["upper"] == 10  # -10 + 20
        assert fig.data_storage._data["Bar B"]["lower"] == -25
        assert fig.data_storage._data["Bar B"]["upper"] == 15  # -25 + 40
        fig.close()

    def test_bar_no_bottom(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        fig.plot_bar(0, 15, label="Bar C")

        assert fig.data_storage._data["Bar C"]["lower"] == 0
        assert fig.data_storage._data["Bar C"]["upper"] == 15
        fig.close()

    def test_bar_saves_csv(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        fig.plot_bar(0, 20, bottom=-10, label="B1")
        fig.set_axis_ticklabels(xlabel="Category", ylabel="Cost")

        path = os.path.join(output_dir, "bar_fig")
        fig.data_storage.save(path)

        rows = _read_csv(path + ".csv")
        assert rows[0][0] == "label"
        assert rows[1][0] == "B1"
        fig.close()


# ---------------------------------------------------------------------------
# Box plot
# ---------------------------------------------------------------------------


class TestBoxPlotStorage:
    def test_box_auto_creates_storage(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        data = np.random.normal(50, 10, 200)
        fig.plot_box(0, data, whiskers=[5, 95], save_label="Box A")

        assert isinstance(fig.data_storage, BoxDataStorage)
        assert "Box A" in fig.data_storage._data
        pcts = fig.data_storage._data["Box A"]["percentiles"]
        assert len(pcts) == 5
        # Median should be near 50 for normal(50,10)
        assert 30 < pcts[2] < 70
        fig.close()

    def test_box_uses_label_when_no_save_label(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        data = [10, 20, 30, 40, 50]
        fig.plot_box(0, data, label="BoxL")

        # the legend proxy must not turn the storage into a BarDataStorage
        assert isinstance(fig.data_storage, BoxDataStorage)
        assert "BoxL" in fig.data_storage._data
        fig.close()

    def test_box_saves_csv(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        fig.plot_box(0, list(range(101)), whiskers=[5, 95], save_label="B1")
        fig.set_axis_ticklabels(ylabel="Recovery (%)")

        path = os.path.join(output_dir, "box_fig")
        fig.data_storage.save(path)

        rows = _read_csv(path + ".csv")
        assert "5th percentile" in rows[0][1]
        pcts = [float(v) for v in rows[1][1:]]
        assert pcts[0] == pytest.approx(5.0)
        assert pcts[2] == pytest.approx(50.0)
        fig.close()


# ---------------------------------------------------------------------------
# Map plot
# ---------------------------------------------------------------------------


class TestMapPlotStorage:
    def test_map_auto_creates_storage(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = np.array([1, 2, 3, 1, 2, 3, 1, 2, 3], dtype=float)
        y = np.array([10, 10, 10, 20, 20, 20, 30, 30, 30], dtype=float)
        z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9], dtype=float)

        fig.plot_map(xdata=x, ydata=y, zdata=z, text=False)

        assert isinstance(fig.data_storage, MapDataStorage)
        assert "x" in fig.data_storage._data
        assert "y" in fig.data_storage._data
        assert "z" in fig.data_storage._data
        assert fig.data_storage._data["z"].shape == (3, 3)
        fig.close()

    def test_map_saves_csv(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = np.array([1, 2, 1, 2], dtype=float)
        y = np.array([10, 10, 20, 20], dtype=float)
        z = np.array([100, 200, 300, 400], dtype=float)

        fig.plot_map(xdata=x, ydata=y, zdata=z, text=False)
        fig.set_axis_ticklabels(
            xticklabels=[1.0, 2.0],
            yticklabels=[10.0, 20.0],
            xlabel="X",
            ylabel="Y",
        )
        fig.data_storage.update_labels(zlabel="Cost")

        path = os.path.join(output_dir, "map_fig")
        fig.data_storage.save(path)

        rows = _read_csv(path + ".csv")
        assert "first column: Y" in rows[0][0]
        assert "first row: X" in rows[0][0]
        assert "data: Cost" in rows[0][0]
        assert rows[1][0] == ""
        assert len(rows) == 4  # label desc + header + 2 y-rows
        fig.close()


# ---------------------------------------------------------------------------
# Label propagation
# ---------------------------------------------------------------------------


class TestLabelPropagation:
    def test_set_axis_propagates_labels(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        fig.plot_line([1, 2], [3, 4], label="L")
        fig.set_axis(xlabel="X Label", ylabel="Y Label")

        assert fig.data_storage.xlabel == "X Label"
        assert fig.data_storage.ylabel == "Y Label"
        fig.close()

    def test_set_axis_ticklabels_propagates_labels(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        fig.plot_line([1, 2], [3, 4], label="L")
        fig.set_axis_ticklabels(xlabel="Tick X", ylabel="Tick Y")

        assert fig.data_storage.xlabel == "Tick X"
        assert fig.data_storage.ylabel == "Tick Y"
        fig.close()

    def test_xticklabel_colors_applied_to_matching_labels(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.set_axis_ticklabels(
            xticklabels=["A", "B", "C"],
            xticklabel_colors={"A": "red", "C": "blue"},
        )
        ax = fig.get_axis(0)
        texts = ax.get_xticklabels()
        assert texts[0].get_color() == "red"
        assert texts[1].get_color() == "black"
        assert texts[2].get_color() == "blue"
        fig.close()

    def test_yticklabel_colors_applied_to_matching_labels(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.set_axis_ticklabels(
            yticklabels=["X", "Y", "Z"],
            yticklabel_colors={"X": "green", "Z": "orange"},
        )
        ax = fig.get_axis(0)
        texts = ax.get_yticklabels()
        assert texts[0].get_color() == "green"
        assert texts[1].get_color() == "black"
        assert texts[2].get_color() == "orange"
        fig.close()

    def test_xticklabel_colors_none_keeps_default(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.set_axis_ticklabels(xticklabels=["A", "B"])
        ax = fig.get_axis(0)
        texts = ax.get_xticklabels()
        assert texts[0].get_color() == "black"
        fig.close()

    def test_yticklabel_colors_none_keeps_default(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.set_axis_ticklabels(yticklabels=["A", "B"])
        ax = fig.get_axis(0)
        texts = ax.get_yticklabels()
        assert texts[0].get_color() == "black"
        fig.close()

    def test_yticklabel_colors_persist_after_set_axis_xlabel_only(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.set_axis_ticklabels(
            yticks=[0, 1, 2],
            yticklabels=["A", "B", "C"],
            yticklabel_colors={"A": "red", "C": "blue"},
        )
        fig.set_axis(xlabel="LCOW")

        ax = fig.get_axis(0)
        texts = ax.get_yticklabels()
        assert texts[0].get_color() == "red"
        assert texts[1].get_color() == "black"
        assert texts[2].get_color() == "blue"
        fig.close()

    def test_xticklabel_colors_persist_after_set_axis_ylabel_only(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.set_axis_ticklabels(
            xticklabels=["A", "B", "C"],
            xticklabel_colors={"A": "red", "C": "blue"},
        )
        fig.set_axis(ylabel="Y Axis")

        ax = fig.get_axis(0)
        texts = ax.get_xticklabels()
        assert texts[0].get_color() == "red"
        assert texts[1].get_color() == "black"
        assert texts[2].get_color() == "blue"
        fig.close()

    def test_yticklabel_colors_persist_with_shared_axes(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=2, sharex=True, sharey=True)

        for i in range(4):
            fig.plot_line([1, 2], [i + 1, i + 2], label=f"Series {i}", ax_idx=i)

        fig.set_axis_ticklabels(
            ax_idx=0,
            yticks=[0, 1, 2],
            yticklabels=["A", "B", "C"],
            yticklabel_colors={"A": "red", "C": "blue"},
        )
        fig.set_axis(ax_idx=0, xlabel="LCOW")

        ax = fig.get_axis(0)
        texts = ax.get_yticklabels()
        assert texts[0].get_color() == "red"
        assert texts[1].get_color() == "black"
        assert texts[2].get_color() == "blue"
        fig.close()


# ---------------------------------------------------------------------------
# Shared axis
# ---------------------------------------------------------------------------


class TestSetSharedAxis:
    def _make_grid(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure(nrows=2, ncols=2, sharex=True, sharey=True)
        for i in range(4):
            fig.plot_line([0, 10], [i, i + 5], label=f"S{i}", ax_idx=i)
        return fig

    def test_ticks_applied_to_all_axes(self):
        fig = self._make_grid()
        fig.set_shared_axis(xticks=[0, 5, 10], yticks=[0, 4, 8])
        for axis in fig._iter_axes():
            assert list(axis.get_xticks()) == [0, 5, 10]
            assert list(axis.get_yticks()) == [0, 4, 8]
            assert axis.get_xlim() == (0, 10)
            assert axis.get_ylim() == (0, 8)
        fig.close()

    def test_shared_labels_replace_axis_labels(self):
        fig = self._make_grid()
        fig.set_axis(ax_idx=2, xlabel="old x", ylabel="old y")
        fig.set_shared_axis(xticks=[0, 10], yticks=[0, 8], xlabel="X", ylabel="Y")
        for axis in fig._iter_axes():
            assert axis.get_xlabel() == ""
            assert axis.get_ylabel() == ""
        assert fig._shared_xlabel.get_text() == "X"
        assert fig._shared_ylabel.get_text() == "Y"
        assert fig.data_storage.xlabel == "X"
        assert fig.data_storage.ylabel == "Y"

        # Shared labels sit outside every panel and are centered on the grid.
        fig.fig.canvas.draw()
        panels = [axis.get_position() for axis in fig._iter_axes()]
        x_pos, y_pos = fig._shared_xlabel.get_position()
        assert y_pos < min(p.y0 for p in panels)
        assert x_pos == pytest.approx(
            (min(p.x0 for p in panels) + max(p.x1 for p in panels)) / 2
        )
        assert fig._shared_ylabel.get_position()[0] < min(p.x0 for p in panels)
        fig.close()

    def test_shared_labels_fit_on_canvas(self):
        fig = self._make_grid()
        fig.set_shared_axis(
            xticks=[0, 10], yticks=[0, 8], xlabel="X", ylabel="Y", label_size=20
        )
        fig.fig.canvas.draw()
        renderer = fig.fig.canvas.get_renderer()
        to_fig = fig.fig.transFigure.inverted()
        xbox = fig._shared_xlabel.get_window_extent(renderer).transformed(to_fig)
        ybox = fig._shared_ylabel.get_window_extent(renderer).transformed(to_fig)
        assert xbox.y0 >= 0
        assert ybox.x0 >= 0
        fig.close()

    def test_shared_labels_follow_layout_changes(self):
        fig = self._make_grid()
        fig.set_shared_axis(xticks=[0, 10], yticks=[0, 8], xlabel="X", ylabel="Y")
        fig.fig.subplots_adjust(top=0.6)
        fig.fig.canvas.draw()
        panels = [axis.get_position() for axis in fig._iter_axes()]
        assert fig._shared_ylabel.get_position()[1] == pytest.approx(
            (min(p.y0 for p in panels) + max(p.y1 for p in panels)) / 2
        )
        fig.close()

    def test_repeat_call_does_not_duplicate_labels(self):
        fig = self._make_grid()
        fig.set_shared_axis(xticks=[0, 10], yticks=[0, 8], xlabel="A", ylabel="B")
        n_texts = len(fig.fig.artists)
        fig.set_shared_axis(xlabel="C", ylabel="D")
        assert len(fig.fig.artists) == n_texts
        assert fig._shared_xlabel.get_text() == "C"
        assert fig._shared_ylabel.get_text() == "D"
        fig.close()


# ---------------------------------------------------------------------------
# Mixed: no storage set (backwards compat)
# ---------------------------------------------------------------------------


class TestNoStorageBackwardsCompat:
    def test_all_plots_create_storage_without_save(self):
        """All plot methods should create storage even when save_data=False (default)."""
        fig = FigureGenerator()
        fig.init_figure()

        fig.plot_line([1, 2], [3, 4], label="L1")
        fig.plot_scatter(xdata=[1, 2], ydata=[3, 4], label="S1")
        fig.plot_errorbar(xdata=[1, 2], ydata=[3, 4], yerr=[0.1, 0.2], label="E1")
        fig.plot_bar(0, 10, bottom=-5, label="B1")

        assert fig.data_storage is not None
        fig.close()

    def test_box_plot_creates_storage_without_save(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_box(0, [1, 2, 3, 4, 5], save_label="Box1")
        assert fig.data_storage is not None
        assert isinstance(fig.data_storage, BoxDataStorage)
        fig.close()


# ---------------------------------------------------------------------------
# PsData unwrapping — plotting methods accept PsData objects
# ---------------------------------------------------------------------------


def _make_psdata(data_array, key="test_key"):
    """Helper to create a minimal PsData instance for testing."""
    return PsData(
        data_key=key,
        data_type="test",
        data_array=np.array(data_array, dtype=float),
    )


class TestPsDataUnwrap:
    """Verify that every plotting method transparently unwraps PsData objects."""

    def test_unwrap_psdata_returns_data(self):
        ps = _make_psdata([1, 2, 3])
        result = FigureGenerator._unwrap_psdata(ps)
        np.testing.assert_array_equal(result, np.array([1.0, 2.0, 3.0]))

    def test_unwrap_psdata_passthrough(self):
        raw = np.array([4.0, 5.0])
        assert FigureGenerator._unwrap_psdata(raw) is raw

    def test_unwrap_psdata_none(self):
        assert FigureGenerator._unwrap_psdata(None) is None


# ---------------------------------------------------------------------------
# PlotOptionsManager
# ---------------------------------------------------------------------------


class TestPlotOptionsCopy:
    def test_copy_returns_new_instance(self):
        opt = PlotOptions(label="A", color="red", marker="x")
        clone = opt.copy()
        assert clone is not opt
        assert isinstance(clone, PlotOptions)

    def test_copy_preserves_values(self):
        opt = PlotOptions(label="A", color="red", marker="x", lw=3.0)
        clone = opt.copy()
        assert clone.label == "A"
        assert clone.color == "red"
        assert clone.marker == "x"
        assert clone.lw == 3.0

    def test_copy_is_independent(self):
        opt = PlotOptions(label="A", color="red")
        clone = opt.copy()
        clone.color = "blue"
        clone.label = "B"
        assert opt.color == "red"
        assert opt.label == "A"


class TestPlotOptionsManager:
    def test_add_returns_plot_options(self):
        pom = PlotOptionsManager()
        opt = pom.add("Series A")
        assert isinstance(opt, PlotOptions)
        assert opt.label == "Series A"

    def test_dict_access_by_label(self):
        pom = PlotOptionsManager()
        pom.add("Series A")
        assert pom["Series A"].label == "Series A"

    def test_items_iteration(self):
        pom = PlotOptionsManager()
        pom.add("A")
        pom.add("B")
        labels = [label for label, _ in pom.items()]
        assert labels == ["A", "B"]

    def test_auto_index_increments(self):
        pom = PlotOptionsManager()
        pom.add("A")
        pom.add("B")
        pom.add("C")
        assert pom["A"].option_index == 0
        assert pom["B"].option_index == 1
        assert pom["C"].option_index == 2

    def test_auto_color_assigned(self):
        pom = PlotOptionsManager()
        pom.add("A")
        pom.add("B")
        assert pom["A"].color == PlotOptions.get_color(0)
        assert pom["B"].color == PlotOptions.get_color(1)

    def test_explicit_color_preserved(self):
        pom = PlotOptionsManager()
        pom.add("A", color="red")
        assert pom["A"].color == "red"

    def test_explicit_index_preserved(self):
        pom = PlotOptionsManager()
        pom.add("A", option_index=5)
        assert pom["A"].option_index == 5

    def test_explicit_index_drives_color(self):
        pom = PlotOptionsManager()
        pom.add("A", option_index=3)
        assert pom["A"].color == PlotOptions.get_color(3)

    def test_kwargs_forwarded(self):
        pom = PlotOptionsManager()
        pom.add("A", marker="s", lw=3, ls="--", zorder=10)
        opt = pom["A"]
        assert opt.marker == "s"
        assert opt.lw == 3
        assert opt.ls == "--"
        assert opt.zorder == 10

    def test_len(self):
        pom = PlotOptionsManager()
        assert len(pom) == 0
        pom.add("A")
        pom.add("B")
        assert len(pom) == 2

    def test_color_wraps_around(self):
        pom = PlotOptionsManager()
        n = len(PlotOptions._default_colors)
        for i in range(n + 2):
            pom.add(f"S{i}")
        assert pom[f"S{n}"].color == PlotOptions.get_color(0)
        assert pom[f"S{n+1}"].color == PlotOptions.get_color(1)

    def test_contains(self):
        pom = PlotOptionsManager()
        pom.add("A")
        assert "A" in pom
        assert "B" not in pom

    def test_keys_values(self):
        pom = PlotOptionsManager()
        pom.add("X")
        pom.add("Y")
        assert list(pom.keys()) == ["X", "Y"]
        assert all(isinstance(v, PlotOptions) for v in pom.values())

    def test_register_from_list(self):
        pom = PlotOptionsManager()
        pom.register(["A", "B", "C"])
        assert len(pom) == 3
        assert list(pom.keys()) == ["A", "B", "C"]
        assert pom["A"].option_index == 0
        assert pom["B"].option_index == 1
        assert pom["C"].option_index == 2
        assert pom["A"].color == PlotOptions.get_color(0)

    def test_register_from_dict(self):
        pom = PlotOptionsManager()
        pom.register(
            {
                "RO": {"marker": "s", "lw": 2},
                "UF": {"ls": "--"},
                "NF": {},
            }
        )
        assert len(pom) == 3
        assert pom["RO"].marker == "s"
        assert pom["RO"].lw == 2
        assert pom["UF"].ls == "--"
        assert pom["NF"].option_index == 2

    def test_register_dict_with_explicit_color(self):
        pom = PlotOptionsManager()
        pom.register(
            {
                "A": {"color": "red"},
                "B": {},
            }
        )
        assert pom["A"].color == "red"
        assert pom["B"].color == PlotOptions.get_color(1)

    def test_register_appends_to_existing(self):
        pom = PlotOptionsManager()
        pom.add("X")
        pom.register(["Y", "Z"])
        assert len(pom) == 3
        assert pom["Y"].option_index == 1
        assert pom["Z"].option_index == 2

    def test_unpack_plot_options(self):
        opt = PlotOptions("Series A", color="red", marker="s", lw=3)
        d = {**opt}
        assert d["label"] == "Series A"
        assert d["color"] == "red"
        assert d["marker"] == "s"
        assert d["lw"] == 3
        assert d["option_index"] == 0
        assert "save_label" in d

    def test_unpack_into_function(self):
        opt = PlotOptions("B", color="blue", zorder=10)

        def check(**kwargs):
            return kwargs

        result = check(**opt)
        assert result["label"] == "B"
        assert result["color"] == "blue"
        assert result["zorder"] == 10

    def test_plot_line_with_psdata(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = _make_psdata([1, 2, 3])
        y = _make_psdata([10, 20, 30])
        fig.plot_line(x, y, label="ps_line")

        assert isinstance(fig.data_storage, LineDataStorage)
        np.testing.assert_array_equal(fig.data_storage._data["ps_line"]["x"], x.data)
        np.testing.assert_array_equal(fig.data_storage._data["ps_line"]["y"], y.data)
        fig.close()

    def test_plot_scatter_with_psdata(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = _make_psdata([1, 2, 3])
        y = _make_psdata([4, 5, 6])
        fig.plot_scatter(xdata=x, ydata=y, label="ps_scatter")

        assert "ps_scatter" in fig.data_storage._data
        np.testing.assert_array_equal(fig.data_storage._data["ps_scatter"]["x"], x.data)
        fig.close()

    def test_plot_scatter_with_zdata_psdata(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = _make_psdata([1, 2, 3])
        y = _make_psdata([4, 5, 6])
        z = _make_psdata([7, 8, 9])
        fig.plot_scatter(xdata=x, ydata=y, zdata=z, label="ps_scatter_z")

        assert "ps_scatter_z" in fig.data_storage._data
        fig.close()

    def test_plot_errorbar_with_psdata(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = _make_psdata([1, 2, 3])
        y = _make_psdata([10, 20, 30])
        yerr = _make_psdata([0.5, 0.3, 0.4])
        fig.plot_errorbar(xdata=x, ydata=y, yerr=yerr, label="ps_err")

        assert isinstance(fig.data_storage, ErrorBarDataStorage)
        np.testing.assert_array_equal(fig.data_storage._data["ps_err"]["y"], y.data)
        np.testing.assert_array_equal(
            fig.data_storage._data["ps_err"]["yerr"], yerr.data
        )
        fig.close()

    def test_plot_bar_with_psdata(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        val = _make_psdata([20])
        bottom = _make_psdata([-10])
        fig.plot_bar(0, val.data[0], bottom=bottom.data[0], label="ps_bar")

        assert isinstance(fig.data_storage, BarDataStorage)
        assert "ps_bar" in fig.data_storage._data
        fig.close()

    def test_plot_box_with_psdata(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        data = _make_psdata(list(range(100)))
        fig.plot_box(0, data, whiskers=[5, 95], save_label="ps_box")

        assert isinstance(fig.data_storage, BoxDataStorage)
        assert "ps_box" in fig.data_storage._data
        pcts = fig.data_storage._data["ps_box"]["percentiles"]
        assert len(pcts) == 5
        fig.close()

    def test_plot_area_with_psdata(self):
        fig = FigureGenerator()
        fig.init_figure()

        x = _make_psdata([1, 2, 3])
        y = _make_psdata([0, 1, 0])
        y2 = _make_psdata([1, 2, 1])
        # Should not raise
        fig.plot_area(xdata=x, ydata=y, y2data=y2, label="ps_area")
        fig.close()

    def test_plot_area_hatch_colors(self):
        import matplotlib.colors as mcolors

        fig = FigureGenerator()
        fig.init_figure()
        ax = fig.get_axis(0)
        x = [0, 1, 2]

        # Hatch follows edgecolor by default, not the fill color
        fig.plot_area(
            x, [1, 1, 1], y2data=[0, 0, 0], color="white", edgecolor="red", hatch="//"
        )
        area = ax.collections[0]
        assert area.get_hatch() == "//"
        assert mcolors.to_hex(area.get_facecolor()[0]) == "#ffffff"
        if hasattr(area, "get_hatchcolor"):
            assert mcolors.to_hex(area.get_hatchcolor()[0]) == "#ff0000"

        # Explicit hatchcolor independent of edge and face colors
        if hasattr(area, "get_hatchcolor"):
            fig.plot_area(
                x,
                [2, 2, 2],
                y2data=[1, 1, 1],
                color="yellow",
                edgecolor="black",
                hatchcolor="blue",
                hatch="xx",
            )
            area2 = ax.collections[2]
            assert area2.get_hatch() == "xx"
            assert mcolors.to_hex(area2.get_hatchcolor()[0]) == "#0000ff"
            assert mcolors.to_hex(area2.get_edgecolor()[0]) == "#000000"
            assert mcolors.to_hex(area2.get_facecolor()[0]) == "#ffff00"
        fig.close()

    def test_plot_cdf_with_psdata(self):
        fig = FigureGenerator()
        fig.init_figure()

        data = _make_psdata(np.random.normal(0, 1, 200))
        bins, cdf = fig.plot_cdf(data, label="ps_cdf")
        assert len(bins) > 0
        assert cdf[-1] == pytest.approx(1.0)
        fig.close()

    def test_plot_hist_with_psdata(self):
        fig = FigureGenerator()
        fig.init_figure()

        data = _make_psdata(np.random.normal(0, 1, 200))
        # Should not raise
        fig.plot_hist(data, label="ps_hist")
        fig.close()

    def test_plot_map_with_psdata(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x = _make_psdata([1, 2, 3, 1, 2, 3, 1, 2, 3])
        y = _make_psdata([10, 10, 10, 20, 20, 20, 30, 30, 30])
        z = _make_psdata([1, 2, 3, 4, 5, 6, 7, 8, 9])

        fig.plot_map(xdata=x, ydata=y, zdata=z, text=False)

        assert isinstance(fig.data_storage, MapDataStorage)
        assert fig.data_storage._data["z"].shape == (3, 3)
        fig.close()

    def test_mixed_psdata_and_raw(self):
        """PsData and raw arrays can be mixed in the same call."""
        fig = FigureGenerator(save_data=True)
        fig.init_figure()

        x_ps = _make_psdata([1, 2, 3])
        y_raw = np.array([10.0, 20.0, 30.0])
        fig.plot_line(x_ps, y_raw, label="mixed")

        np.testing.assert_array_equal(fig.data_storage._data["mixed"]["x"], x_ps.data)
        np.testing.assert_array_equal(fig.data_storage._data["mixed"]["y"], y_raw)
        fig.close()


# ---------------------------------------------------------------------------
# Auto-label from PsData
# ---------------------------------------------------------------------------


def _make_psdata_with_units(data_array, key="test_key", units="m", label=None):
    """Helper to create PsData with explicit units and label."""
    return PsData(
        data_key=key,
        data_type="test",
        data_array=np.array(data_array, dtype=float),
        import_units=units,
        data_label=label,
    )


class TestAutoLabel:
    def test_format_psdata_label_with_units(self):
        ps = _make_psdata_with_units([1], key="LCOW", units="USD/m**3", label="LCOW")
        label = FigureGenerator._format_psdata_label(ps)
        assert label == r"LCOW ($\$$/$m^3$)"

    def test_format_psdata_label_dimensionless(self):
        ps = _make_psdata_with_units(
            [1], key="recovery", units="dimensionless", label="Recovery"
        )
        label = FigureGenerator._format_psdata_label(ps)
        assert label == "Recovery"

    def test_capture_psdata_label_stores_on_instance(self):
        fig = FigureGenerator()
        ps = _make_psdata_with_units(
            [1, 2], key="flow", units="m**3/s", label="Flow Rate"
        )
        fig._capture_psdata_label(ps, "x")
        assert fig._auto_labels["x"] is not None
        assert "Flow Rate" in fig._auto_labels["x"]

    def test_capture_psdata_label_ignores_non_psdata(self):
        fig = FigureGenerator()
        fig._capture_psdata_label(np.array([1, 2]), "x")
        assert fig._auto_labels["x"] is None

    def test_resolve_auto_label_returns_stored(self):
        fig = FigureGenerator()
        fig._auto_labels["x"] = "Pressure (bar)"
        assert fig._resolve_auto_label("auto", "x") == "Pressure (bar)"

    def test_resolve_auto_label_passes_through_string(self):
        fig = FigureGenerator()
        assert fig._resolve_auto_label("My Label", "x") == "My Label"

    def test_resolve_auto_label_returns_none_when_unset(self):
        fig = FigureGenerator()
        assert fig._resolve_auto_label("auto", "y") is None

    def test_plot_line_captures_xy_labels(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units(
            [1, 2, 3], key="pressure", units="bar", label="Pressure"
        )
        y = _make_psdata_with_units(
            [10, 20, 30], key="flow", units="m**3/s", label="Flow"
        )
        fig.plot_line(xdata=x, ydata=y, label="test")
        assert "Pressure" in fig._auto_labels["x"]
        assert "Flow" in fig._auto_labels["y"]
        fig.close()

    def test_plot_scatter_captures_xyz_labels(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units([1, 2, 3], key="x", units="m", label="X")
        y = _make_psdata_with_units([4, 5, 6], key="y", units="kg", label="Y")
        z = _make_psdata_with_units([7, 8, 9], key="z", units="USD", label="Cost")
        fig.plot_scatter(xdata=x, ydata=y, zdata=z, label="sc")
        assert "X" in fig._auto_labels["x"]
        assert "Y" in fig._auto_labels["y"]
        assert "Cost" in fig._auto_labels["z"]
        fig.close()

    def test_plot_errorbar_captures_xy_labels(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units([1, 2, 3], key="t", units="s", label="Time")
        y = _make_psdata_with_units(
            [10, 20, 30], key="v", units="m/s", label="Velocity"
        )
        fig.plot_errorbar(xdata=x, ydata=y, label="err")
        assert "Time" in fig._auto_labels["x"]
        assert "Velocity" in fig._auto_labels["y"]
        fig.close()

    def test_plot_bar_captures_xy_labels(self):
        fig = FigureGenerator()
        fig.init_figure()
        pos = _make_psdata_with_units(
            [0], key="cat", units="dimensionless", label="Category"
        )
        val = _make_psdata_with_units([5], key="cost", units="USD", label="Cost")
        fig.plot_bar(pos, val.data[0], label="bar")
        assert fig._auto_labels["x"] == "Category"
        fig.close()

    def test_plot_area_captures_xy_labels(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units([1, 2, 3], key="x", units="m", label="Distance")
        y = _make_psdata_with_units([0, 1, 0], key="y", units="m", label="Height")
        y2 = np.array([1, 2, 1])
        fig.plot_area(xdata=x, ydata=y, y2data=y2, label="area")
        assert "Distance" in fig._auto_labels["x"]
        assert "Height" in fig._auto_labels["y"]
        fig.close()

    def test_set_axis_auto_xlabel(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units([1, 2, 3], key="p", units="bar", label="Pressure")
        y = _make_psdata_with_units([10, 20, 30], key="f", units="L/min", label="Flow")
        fig.plot_line(xdata=x, ydata=y, label="test")
        fig.set_axis(xlabel="auto", ylabel="auto")
        ax = fig.get_axis(0)
        assert "Pressure" in ax.get_xlabel()
        assert "Flow" in ax.get_ylabel()
        fig.close()

    def test_set_axis_explicit_label_not_overridden(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units([1, 2, 3], key="p", units="bar", label="Pressure")
        y = np.array([10, 20, 30])
        fig.plot_line(xdata=x, ydata=y, label="test")
        fig.set_axis(xlabel="My Custom X", ylabel="My Custom Y")
        ax = fig.get_axis(0)
        assert ax.get_xlabel() == "My Custom X"
        assert ax.get_ylabel() == "My Custom Y"
        fig.close()

    def test_set_axis_ticklabels_auto_xlabel(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units([1, 2, 3], key="p", units="bar", label="Pressure")
        y = _make_psdata_with_units([10, 20, 30], key="f", units="L/min", label="Flow")
        fig.plot_line(xdata=x, ydata=y, label="test")
        fig.set_axis_ticklabels(xlabel="auto", ylabel="auto")
        ax = fig.get_axis(0)
        assert "Pressure" in ax.get_xlabel()
        assert "Flow" in ax.get_ylabel()
        fig.close()

    def test_add_colorbar_auto_zlabel(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units(
            [1, 2, 3, 1, 2, 3, 1, 2, 3], key="x", units="m", label="X"
        )
        y = _make_psdata_with_units(
            [10, 10, 10, 20, 20, 20, 30, 30, 30], key="y", units="m", label="Y"
        )
        z = _make_psdata_with_units(
            [1, 2, 3, 4, 5, 6, 7, 8, 9], key="cost", units="USD", label="Cost"
        )
        fig.plot_scatter(xdata=x, ydata=y, zdata=z, vmin=1, vmax=9, label="sc")
        fig.add_colorbar(zlabel="auto", zticks=[1, 3, 5, 7, 9])
        assert "Cost" in fig._auto_labels["z"]
        fig.close()

    def test_later_plot_overwrites_auto_label(self):
        fig = FigureGenerator()
        fig.init_figure()
        x1 = _make_psdata_with_units([1, 2, 3], key="p", units="bar", label="Pressure")
        y1 = np.array([10, 20, 30])
        fig.plot_line(xdata=x1, ydata=y1, label="first")
        assert "Pressure" in fig._auto_labels["x"]

        x2 = _make_psdata_with_units([4, 5, 6], key="t", units="s", label="Time")
        y2 = np.array([40, 50, 60])
        fig.plot_line(xdata=x2, ydata=y2, label="second")
        assert "Time" in fig._auto_labels["x"]
        fig.close()

    def test_raw_data_does_not_clear_auto_label(self):
        fig = FigureGenerator()
        fig.init_figure()
        x = _make_psdata_with_units([1, 2, 3], key="p", units="bar", label="Pressure")
        y = np.array([10, 20, 30])
        fig.plot_line(xdata=x, ydata=y, label="first")
        assert "Pressure" in fig._auto_labels["x"]

        # Plotting with raw data should not clear the stored label
        fig.plot_line(
            xdata=np.array([4, 5, 6]), ydata=np.array([40, 50, 60]), label="second"
        )
        assert "Pressure" in fig._auto_labels["x"]
        fig.close()


# ---------------------------------------------------------------------------
# auto_gen_lims with data_storage
# ---------------------------------------------------------------------------


class TestAutoGenLims:
    def test_line_data_x_limits(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()
        fig.plot_line(
            xdata=np.array([2.0, 5.0, 8.0]),
            ydata=np.array([10.0, 20.0, 30.0]),
            label="s1",
        )
        vmin, vmax = fig.auto_gen_lims("datax")
        assert vmin == pytest.approx(2.0)
        assert vmax == pytest.approx(8.0)
        fig.close()

    def test_line_data_y_limits(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()
        fig.plot_line(
            xdata=np.array([1.0, 2.0]),
            ydata=np.array([-5.0, 15.0]),
            label="s1",
        )
        vmin, vmax = fig.auto_gen_lims("datay")
        assert vmin == pytest.approx(-5.0)
        assert vmax == pytest.approx(15.0)
        fig.close()

    def test_multiple_series(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()
        fig.plot_line(
            xdata=np.array([3.0, 4.0]),
            ydata=np.array([10.0, 20.0]),
            label="a",
        )
        fig.plot_line(
            xdata=np.array([1.0, 6.0]),
            ydata=np.array([5.0, 25.0]),
            label="b",
        )
        vmin, vmax = fig.auto_gen_lims("datax")
        assert vmin == pytest.approx(1.0)
        assert vmax == pytest.approx(6.0)
        vmin, vmax = fig.auto_gen_lims("datay")
        assert vmin == pytest.approx(5.0)
        assert vmax == pytest.approx(25.0)
        fig.close()

    def test_errorbar_data_limits(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()
        fig.plot_errorbar(
            xdata=np.array([0.0, 10.0]),
            ydata=np.array([100.0, 200.0]),
            label="err",
        )
        vmin, vmax = fig.auto_gen_lims("datax")
        assert vmin == pytest.approx(0.0)
        assert vmax == pytest.approx(10.0)
        fig.close()

    def test_map_data_limits(self):
        fig = FigureGenerator(save_data=True)
        fig.init_figure()
        x = np.array([1.0, 2.0, 3.0, 1.0, 2.0, 3.0])
        y = np.array([10.0, 10.0, 10.0, 20.0, 20.0, 20.0])
        z = np.array([5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
        fig.plot_map(xdata=x, ydata=y, zdata=z, text=False)
        vmin, vmax = fig.auto_gen_lims("datax")
        assert vmin == pytest.approx(1.0)
        assert vmax == pytest.approx(3.0)
        vmin, vmax = fig.auto_gen_lims("datay")
        assert vmin == pytest.approx(10.0)
        assert vmax == pytest.approx(20.0)
        fig.close()

    def test_no_data_raises_value_error(self):
        fig = FigureGenerator()
        fig.init_figure()
        with pytest.raises(ValueError, match="No data available"):
            fig.auto_gen_lims("datax")
        fig.close()

    def test_set_axis_auto_ticks_from_data_storage(self):
        """set_axis with no xlims/xticks should auto-generate from data_storage."""
        fig = FigureGenerator(save_data=True)
        fig.init_figure()
        fig.plot_line(
            xdata=np.array([2.0, 8.0]),
            ydata=np.array([10.0, 50.0]),
            label="test",
        )
        fig.set_axis()
        ax = fig.get_axis(0)
        xlim = ax.get_xlim()
        assert xlim[0] == pytest.approx(2.0)
        assert xlim[1] == pytest.approx(8.0)
        ylim = ax.get_ylim()
        assert ylim[0] == pytest.approx(10.0)
        assert ylim[1] == pytest.approx(50.0)
        fig.close()


# ---------------------------------------------------------------------------
# Panel and shared legend
# ---------------------------------------------------------------------------


class TestPanelAndSharedLegend:
    def test_init_panel_sets_expected_shape_and_size(self):
        fig = FigureGenerator()
        fig.init_panel(
            panel_shape=(2, 3), panel_size=(2.0, 1.5), sharex=True, sharey=True
        )

        assert fig.idx_totals == (2, 3)
        width, height = fig.fig.get_size_inches()
        assert width == pytest.approx(6.0)
        assert height == pytest.approx(3.0)

        # Flat and tuple indexing should resolve to the same axis.
        assert fig.get_axis(4) is fig.get_axis((1, 1))
        fig.close()

    def test_flat_axis_index_works_on_multiplot_grid(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=2)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="B", ax_idx=3)

        ax00 = fig.get_axis((0, 0))
        ax11 = fig.get_axis((1, 1))
        assert len(ax00.lines) == 1
        assert len(ax11.lines) == 1
        fig.close()

    def test_add_shared_legend_top_deduplicates_labels(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=1, ncols=2)

        fig.plot_line([1, 2], [1, 2], label="Series A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="Series A", ax_idx=1)
        fig.plot_line([1, 2], [3, 4], label="Series B", ax_idx=1)

        legend = fig.add_shared_legend(loc="top")
        labels = [text.get_text() for text in legend.get_texts()]

        assert labels == ["Series A", "Series B"]
        assert len(fig.fig.legends) == 1
        fig.close()

    def test_add_shared_legend_omits_labels_shown_in_subplot_legend(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="B", ax_idx=0)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=1)
        fig.plot_line([1, 2], [4, 5], label="D", ax_idx=1)

        fig.add_legend(ax_idx=0, loc="best")
        legend = fig.add_shared_legend(loc="top")
        labels = [text.get_text() for text in legend.get_texts()]

        assert labels == ["C", "D"]
        fig.close()

    def test_add_shared_legend_keeps_subplot_labels_when_opted_out(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=1)

        fig.add_legend(ax_idx=0, loc="best")
        legend = fig.add_shared_legend(loc="top", exclude_subplot_labels=False)
        labels = [text.get_text() for text in legend.get_texts()]

        assert labels == ["A", "C"]
        fig.close()

    def test_add_legend_track_labels_false_leaves_shared_legend_intact(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=1)

        fig.add_legend(ax_idx=0, loc="best", track_labels=False)
        legend = fig.add_shared_legend(loc="top")
        labels = [text.get_text() for text in legend.get_texts()]

        assert labels == ["A", "C"]
        fig.close()

    def test_add_shared_legend_returns_none_when_all_labels_already_shown(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [3, 4], label="A", ax_idx=1)

        fig.add_legend(ax_idx=0, loc="best")

        assert fig.add_shared_legend(loc="top") is None
        assert len(fig.fig.legends) == 0
        fig.close()

    def test_clear_subplot_legend_labels_restores_shared_entries(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=1)

        fig.add_legend(ax_idx=0, loc="best")
        fig.clear_subplot_legend_labels()
        legend = fig.add_shared_legend(loc="top")
        labels = [text.get_text() for text in legend.get_texts()]

        assert labels == ["A", "C"]
        fig.close()

    def test_add_shared_legend_unaffected_without_subplot_legend(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=1)

        legend = fig.add_shared_legend(loc="top")
        labels = [text.get_text() for text in legend.get_texts()]

        assert labels == ["A", "C"]
        fig.close()

    def test_add_shared_legend_right_location(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=1, ncols=2)

        fig.plot_line([1, 2], [1, 2], label="Left", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="Right", ax_idx=1)

        legend = fig.add_shared_legend(loc="right", ncol=1)
        assert legend is not None
        assert len(legend.get_texts()) == 2
        fig.close()

    def test_add_shared_legend_offset_shifts_position(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=1, ncols=2)

        fig.plot_line([1, 2], [1, 2], label="L", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="R", ax_idx=1)

        legend_default = fig.add_shared_legend(loc="top")
        fig.fig.canvas.draw()
        renderer = fig.fig.canvas.get_renderer()
        default_bbox = legend_default.get_window_extent(renderer=renderer).transformed(
            fig.fig.transFigure.inverted()
        )
        default_x = (default_bbox.x0 + default_bbox.x1) / 2
        default_y = default_bbox.y0

        fig2 = FigureGenerator()
        fig2.init_figure(nrows=1, ncols=2)
        fig2.plot_line([1, 2], [1, 2], label="L", ax_idx=0)
        fig2.plot_line([1, 2], [2, 3], label="R", ax_idx=1)
        legend_offset = fig2.add_shared_legend(loc="top", x_offset=0.1, y_offset=0.05)
        fig2.fig.canvas.draw()
        renderer2 = fig2.fig.canvas.get_renderer()
        offset_bbox = legend_offset.get_window_extent(renderer=renderer2).transformed(
            fig2.fig.transFigure.inverted()
        )
        offset_x = (offset_bbox.x0 + offset_bbox.x1) / 2
        offset_y = offset_bbox.y0

        assert offset_x > default_x
        assert offset_y > default_y
        fig.close()
        fig2.close()

    def test_sharex_defaults_to_small_vertical_panel_gap(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=3, ncols=1, sharex=True)

        ax0 = fig.get_axis(0)
        ax1 = fig.get_axis(1)
        vertical_gap = ax0.get_position().y0 - ax1.get_position().y1

        assert vertical_gap < 0.08
        fig.close()

    def test_sharey_defaults_to_small_horizontal_panel_gap(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=1, ncols=3, sharey=True)

        ax0 = fig.get_axis(0)
        ax1 = fig.get_axis(1)
        horizontal_gap = ax1.get_position().x0 - ax0.get_position().x1

        assert horizontal_gap < 0.08
        fig.close()

    def test_add_shared_legend_top_auto_positions_close_to_panel(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=1, ncols=2)

        # Many labels in one column force a tall legend.
        for i in range(8):
            fig.plot_line([1, 2], [i, i + 1], label=f"Series {i}", ax_idx=0)

        legend = fig.add_shared_legend(loc="top", ncol=1)
        fig.fig.canvas.draw()

        renderer = fig.fig.canvas.get_renderer()
        legend_bbox = legend.get_window_extent(renderer=renderer).transformed(
            fig.fig.transFigure.inverted()
        )
        panel_top = max(axis.get_position().y1 for axis in fig._iter_axes())
        gap = legend_bbox.y0 - panel_top

        assert gap >= 0
        assert gap < 0.04
        assert legend_bbox.y1 <= 1.0
        fig.close()

    def test_nonshared_vertical_labels_do_not_overlap_adjacent_panel(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=False)

        fig.get_axis(0).set_xlabel("Very Long X Label For Top Panel")
        fig.get_axis(1).set_xlabel("Bottom X Label")
        fig.fig.canvas.draw()

        renderer = fig.fig.canvas.get_renderer()
        top_xlabel_bbox = fig.get_axis(0).xaxis.label.get_window_extent(renderer)
        bottom_axes_bbox = fig.get_axis(1).get_window_extent(renderer)

        assert not top_xlabel_bbox.overlaps(bottom_axes_bbox)
        fig.close()

    def test_nonshared_horizontal_labels_do_not_overlap_adjacent_panel(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=1, ncols=2, sharey=False)

        fig.get_axis(0).set_ylabel("Very Long Y Label For Left Panel")
        fig.get_axis(1).set_ylabel("Right Y Label")
        fig.fig.canvas.draw()

        renderer = fig.fig.canvas.get_renderer()
        left_ylabel_bbox = fig.get_axis(0).yaxis.label.get_window_extent(renderer)
        right_axes_bbox = fig.get_axis(1).get_window_extent(renderer)

        assert not left_ylabel_bbox.overlaps(right_axes_bbox)
        fig.close()

    def test_sharex_only_bottom_row_gets_xlabel_set_axis(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=2, sharex=True)
        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="B", ax_idx=1)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=2)
        fig.plot_line([1, 2], [4, 5], label="D", ax_idx=3)

        for ax_idx in range(4):
            fig.set_axis(ax_idx=ax_idx, xlabel="X", ylabel="Y")

        assert fig.get_axis(0).get_xlabel() == ""
        assert fig.get_axis(1).get_xlabel() == ""
        assert fig.get_axis(2).get_xlabel() == "X"
        assert fig.get_axis(3).get_xlabel() == "X"
        fig.close()

    def test_sharey_only_leftmost_col_gets_ylabel_set_axis(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=2, sharey=True)
        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="B", ax_idx=1)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=2)
        fig.plot_line([1, 2], [4, 5], label="D", ax_idx=3)

        for ax_idx in range(4):
            fig.set_axis(ax_idx=ax_idx, xlabel="X", ylabel="Y")

        assert fig.get_axis(0).get_ylabel() == "Y"
        assert fig.get_axis(1).get_ylabel() == ""
        assert fig.get_axis(2).get_ylabel() == "Y"
        assert fig.get_axis(3).get_ylabel() == ""
        fig.close()

    def test_sharex_single_column_only_bottom_row_gets_xlabel(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)
        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="B", ax_idx=1)

        for ax_idx in range(2):
            fig.set_axis(ax_idx=ax_idx, xlabel="X", ylabel="Y")

        assert fig.get_axis(0).get_xlabel() == ""
        assert fig.get_axis(1).get_xlabel() == "X"
        # y-axis is not shared, so every panel keeps its own y label
        assert fig.get_axis(0).get_ylabel() == "Y"
        assert fig.get_axis(1).get_ylabel() == "Y"
        fig.close()

    def test_sharey_single_row_only_leftmost_col_gets_ylabel(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=1, ncols=3, sharey=True)
        for ax_idx in range(3):
            fig.plot_line([1, 2], [1, 2], label="A", ax_idx=ax_idx)
            fig.set_axis(ax_idx=ax_idx, xlabel="X", ylabel="Y")

        assert fig.get_axis(0).get_ylabel() == "Y"
        assert fig.get_axis(1).get_ylabel() == ""
        assert fig.get_axis(2).get_ylabel() == ""
        # x-axis is not shared, so every panel keeps its own x label
        for ax_idx in range(3):
            assert fig.get_axis(ax_idx).get_xlabel() == "X"
        fig.close()

    def test_sharex_single_column_ticklabels_only_bottom_row_gets_xlabel(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=3, ncols=1, sharex=True)
        for ax_idx in range(3):
            fig.plot_line([1, 2], [1, 2], label="A", ax_idx=ax_idx)
            fig.set_axis_ticklabels(ax_idx=ax_idx, xlabel="X")

        assert fig.get_axis(0).get_xlabel() == ""
        assert fig.get_axis(1).get_xlabel() == ""
        assert fig.get_axis(2).get_xlabel() == "X"
        fig.close()

    def test_sharex_label_suppression_by_axes_object(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)
        assert fig._is_bottom_row(fig.get_axis(0)) is False
        assert fig._is_bottom_row(fig.get_axis(1)) is True
        fig.close()

    def test_sharex_still_records_suppressed_label_for_csv(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=1, sharex=True)
        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.set_axis(ax_idx=0, xlabel="Time", ylabel="Value")

        # the label is hidden on the plot but still used as a CSV header
        assert fig.get_axis(0).get_xlabel() == ""
        assert fig.data_storage.xlabel == "Time"
        fig.close()

    def test_sharex_only_bottom_row_gets_xlabel_set_axis_ticklabels(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=2, sharex=True)
        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="B", ax_idx=1)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=2)
        fig.plot_line([1, 2], [4, 5], label="D", ax_idx=3)

        for ax_idx in range(4):
            fig.set_axis_ticklabels(ax_idx=ax_idx, xlabel="X", ylabel="Y")

        assert fig.get_axis(0).get_xlabel() == ""
        assert fig.get_axis(1).get_xlabel() == ""
        assert fig.get_axis(2).get_xlabel() == "X"
        assert fig.get_axis(3).get_xlabel() == "X"
        fig.close()

    def test_sharey_per_row_allows_independent_yticklabels(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=2, sharey=True)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="B", ax_idx=1)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=2)
        fig.plot_line([1, 2], [4, 5], label="D", ax_idx=3)

        fig.set_axis_ticklabels(
            ax_idx=0,
            yticks=[0, 1, 2],
            yticklabels=["A", "B", "C"],
        )
        fig.set_axis_ticklabels(
            ax_idx=2,
            yticks=[0, 1, 2, 3],
            yticklabels=["W", "X", "Y", "Z"],
        )

        ax0 = fig.get_axis(0)
        ax2 = fig.get_axis(2)
        assert [t.get_text() for t in ax0.get_yticklabels()] == ["A", "B", "C"]
        assert [t.get_text() for t in ax2.get_yticklabels()] == ["W", "X", "Y", "Z"]
        fig.close()

    def test_sharex_per_column_allows_independent_xticklabels(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=2, ncols=2, sharex=True)

        fig.plot_line([1, 2], [1, 2], label="A", ax_idx=0)
        fig.plot_line([1, 2], [2, 3], label="B", ax_idx=1)
        fig.plot_line([1, 2], [3, 4], label="C", ax_idx=2)
        fig.plot_line([1, 2], [4, 5], label="D", ax_idx=3)

        fig.set_axis_ticklabels(
            ax_idx=0,
            xticks=[0, 1],
            xticklabels=["A", "B"],
        )
        fig.set_axis_ticklabels(
            ax_idx=1,
            xticks=[0, 1, 2],
            xticklabels=["X", "Y", "Z"],
        )

        ax2 = fig.get_axis(2)
        ax3 = fig.get_axis(3)
        assert [t.get_text() for t in ax2.get_xticklabels()] == ["A", "B"]
        assert [t.get_text() for t in ax3.get_xticklabels()] == ["X", "Y", "Z"]
        fig.close()


class TestAddPanelLabel:
    def test_left_label_inside_axes(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        result = fig.add_panel_label("Figure A", position="left")
        ax = fig.get_axis(0)
        texts = ax.texts
        assert len(texts) == 1
        assert texts[0].get_text() == "Figure A"
        assert result is fig
        fig.close()

    def test_right_label_inside_axes(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.add_panel_label("Figure B", position="right")
        ax = fig.get_axis(0)
        texts = ax.texts
        assert len(texts) == 1
        assert texts[0].get_text() == "Figure B"
        fig.close()

    def test_invalid_position_raises(self):
        fig = FigureGenerator()
        fig.init_figure()
        with pytest.raises(
            ValueError,
            match="position must be 'left', 'right', 'above left', or 'above right'",
        ):
            fig.add_panel_label("X", position="center")
        fig.close()

    def test_default_fontsize_uses_label_size(self):
        fig = FigureGenerator(label_size=14)
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")
        fig.add_panel_label("A")
        ax = fig.get_axis(0)
        assert ax.texts[0].get_fontsize() == 14
        fig.close()

    def test_bold_weight_applied(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")
        fig.add_panel_label("A", bold=True)
        ax = fig.get_axis(0)
        assert ax.texts[0].get_weight() == "bold"
        fig.close()

    def test_fluent_chaining(self):
        fig = FigureGenerator()
        fig.init_figure()
        returned = fig.add_panel_label("A").add_panel_label("B", position="right")
        assert returned is fig
        ax = fig.get_axis(0)
        assert len(ax.texts) == 2
        fig.close()

    def test_multi_panel_labeling(self):
        fig = FigureGenerator()
        fig.init_figure(nrows=1, ncols=2)
        fig.plot_line([1, 2], [3, 4], label="L", ax_idx=0)
        fig.plot_line([1, 2], [4, 5], label="R", ax_idx=1)

        fig.add_panel_label("A", ax_idx=0, position="left")
        fig.add_panel_label("B", ax_idx=1, position="left")

        assert len(fig.get_axis(0).texts) == 1
        assert len(fig.get_axis(1).texts) == 1
        assert fig.get_axis(0).texts[0].get_text() == "A"
        assert fig.get_axis(1).texts[0].get_text() == "B"
        fig.close()

    def test_above_left_places_text_above_axes(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.add_panel_label("Figure A", position="above left", y_pad=0.03)
        ax = fig.get_axis(0)
        text = ax.texts[0]
        assert text.get_text() == "Figure A"
        assert text.get_ha() == "left"
        assert text.get_va() == "bottom"
        fig.close()

    def test_above_right_places_text_above_axes(self):
        fig = FigureGenerator()
        fig.init_figure()
        fig.plot_line([1, 2], [3, 4], label="L")

        fig.add_panel_label("Figure B", position="above right", y_pad=0.03)
        ax = fig.get_axis(0)
        text = ax.texts[0]
        assert text.get_text() == "Figure B"
        assert text.get_ha() == "right"
        assert text.get_va() == "bottom"
        fig.close()


class TestOutlineRegion:
    def test_outline_region_creates_contour(self):
        fig = FigureGenerator()
        fig.init_figure()
        base_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        base_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        base_z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9])
        fig.plot_map(xdata=base_x, ydata=base_y, zdata=base_z)

        region_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        region_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        region_z = np.array([0, 0, 0, 0, 1, 0, 0, 0, 0])
        cs = fig.outline_region(region_x, region_y, region_z)

        ax = fig.get_axis(0)
        assert cs is not None
        fig.close()

    def test_outline_region_with_none_values(self):
        fig = FigureGenerator()
        fig.init_figure()
        base_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        base_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        base_z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9])
        fig.plot_map(xdata=base_x, ydata=base_y, zdata=base_z)

        region_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        region_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        region_z = np.array([None, None, None, None, 1, None, None, None, None])
        cs = fig.outline_region(region_x, region_y, region_z)

        ax = fig.get_axis(0)
        assert cs is not None
        fig.close()

    def test_outline_region_fill_and_hatch(self):
        fig = FigureGenerator()
        fig.init_figure()
        base_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        base_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        base_z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9])
        fig.plot_map(xdata=base_x, ydata=base_y, zdata=base_z)

        region_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        region_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        region_z = np.array([0, 0, 0, 0, 1, 0, 0, 0, 0])
        fig.outline_region(
            region_x, region_y, region_z, fill=True, hatch="//", color="red"
        )

        ax = fig.get_axis(0)
        assert len(ax.collections) >= 1
        fig.close()

    def test_outline_region_hatch_without_fill(self):
        fig = FigureGenerator()
        fig.init_figure()
        base_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        base_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        base_z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9])
        fig.plot_map(xdata=base_x, ydata=base_y, zdata=base_z)

        region_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        region_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        region_z = np.array([0, 0, 0, 0, 1, 0, 0, 0, 0])
        fig.outline_region(
            region_x, region_y, region_z, fill=False, hatch="//", color="blue"
        )

        ax = fig.get_axis(0)
        assert len(ax.collections) >= 1
        fig.close()

    def test_outline_region_hatch_matches_outline_color(self):
        fig = FigureGenerator()
        fig.init_figure()
        base_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        base_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        base_z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9])
        fig.plot_map(xdata=base_x, ydata=base_y, zdata=base_z)

        region_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        region_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        region_z = np.array([0, 0, 0, 0, 1, 0, 0, 0, 0])
        fig.outline_region(
            region_x, region_y, region_z, fill=False, hatch="//", color="green"
        )

        ax = fig.get_axis(0)
        edgecolors = [
            c.get_edgecolor() for c in ax.collections if len(c.get_edgecolor()) > 0
        ]
        assert len(edgecolors) > 0
        assert np.allclose(edgecolors[0][0][:3], matplotlib.colors.to_rgb("green"))
        fig.close()

    def test_outline_region_label_adds_legend_proxy(self):
        fig = FigureGenerator()
        fig.init_figure()
        base_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        base_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        base_z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9])
        fig.plot_map(xdata=base_x, ydata=base_y, zdata=base_z)

        fig.outline_region(
            np.array([0, 1, 2, 0, 1, 2, 0, 1, 2]),
            np.array([0, 0, 0, 1, 1, 1, 2, 2, 2]),
            np.array([0, 0, 0, 0, 1, 0, 0, 0, 0]),
            label="Region A",
        )
        assert len(fig._legend_proxies) == 1
        assert fig._legend_proxies[0].get_label() == "Region A"
        fig.close()

    def test_outline_region_custom_color_and_linewidth(self):
        fig = FigureGenerator()
        fig.init_figure()
        base_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        base_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        base_z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9])
        fig.plot_map(xdata=base_x, ydata=base_y, zdata=base_z)

        cs = fig.outline_region(
            np.array([0, 1, 2, 0, 1, 2, 0, 1, 2]),
            np.array([0, 0, 0, 1, 1, 1, 2, 2, 2]),
            np.array([0, 0, 0, 0, 1, 0, 0, 0, 0]),
            color="red",
            linewidth=3,
        )
        assert cs is not None
        fig.close()

    def test_outline_region_hatch_skipped_when_coordinates_have_nan(self):
        fig = FigureGenerator()
        fig.init_figure()
        base_x = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
        base_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        base_z = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9])
        fig.plot_map(xdata=base_x, ydata=base_y, zdata=base_z)

        region_x = np.array([0, 1, np.nan, 0, 1, 2, 0, 1, 2])
        region_y = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
        region_z = np.array([0, 0, 0, 0, 1, 0, 0, 0, 0])
        fig.outline_region(
            region_x, region_y, region_z, fill=False, hatch="//", color="green"
        )

        ax = fig.get_axis(0)
        assert len(ax.collections) >= 1
        fig.close()


class TestPixelOutlineAndMapEdges:
    def _map(self):
        fig = FigureGenerator()
        fig.init_figure()
        x, y = np.meshgrid([10.0, 20.0, 30.0], [1.0, 2.0, 3.0])
        x, y = x.ravel(), y.ravel()
        fig.plot_map(xdata=x, ydata=y, zdata=np.arange(9.0))
        return fig, x, y

    def test_pixel_outline_follows_pixel_edges(self):
        fig, x, y = self._map()
        region = np.zeros(9)
        region[4] = 1  # the center pixel, spanning 0.5 to 1.5 on both axes
        cs = fig.outline_region(x, y, region, style="pixel", pixel_upsample=10)
        vertices = np.concatenate([p.vertices for p in cs.get_paths()])
        assert np.allclose(vertices.min(axis=0), [0.5, 0.5], atol=0.06)
        assert np.allclose(vertices.max(axis=0), [1.5, 1.5], atol=0.06)
        fig.close()

    def test_smooth_outline_unchanged(self):
        fig, x, y = self._map()
        region = np.zeros(9)
        region[4] = 1
        cs = fig.outline_region(x, y, region, style="smooth")
        vertices = np.concatenate([p.vertices for p in cs.get_paths()])
        # contour between pixel centers: halfway to the neighbors
        assert np.allclose(vertices.min(axis=0), [0.5, 0.5])
        assert np.allclose(vertices.max(axis=0), [1.5, 1.5])
        # a lone pixel is a diamond: no vertex near the pixel corners
        corners = np.array([[0.5, 0.5], [0.5, 1.5], [1.5, 0.5], [1.5, 1.5]])
        dist = np.linalg.norm(vertices[:, None, :] - corners[None], axis=2)
        assert dist.min() > 0.3
        fig.close()

    def test_default_style_is_pixel(self):
        fig, x, y = self._map()
        region = np.zeros(9)
        region[4] = 1
        default = fig.outline_region(x, y, region)
        pixel = fig.outline_region(x, y, region, style="pixel")
        v_default = np.concatenate([p.vertices for p in default.get_paths()])
        v_pixel = np.concatenate([p.vertices for p in pixel.get_paths()])
        np.testing.assert_allclose(v_default, v_pixel)
        # pixel outline reaches (almost) into the pixel corners
        corners = np.array([[0.5, 0.5], [0.5, 1.5], [1.5, 0.5], [1.5, 1.5]])
        dist = np.linalg.norm(v_default[:, None, :] - corners[None], axis=2)
        assert dist.min(axis=0).max() < 0.05
        fig.close()

    def test_bad_style_raises(self):
        fig, x, y = self._map()
        with pytest.raises(ValueError):
            fig.outline_region(x, y, np.zeros(9), style="other")
        fig.close()

    def test_map_edges_ticks_puts_limits_on_end_ticks(self):
        fig, x, y = self._map()
        fig.set_axis_ticklabels(
            xticklabels=[10, 20, 30], yticklabels=[1, 2, 3], map_edges="ticks"
        )
        ax = fig.get_axis(0)
        assert np.allclose(ax.get_xlim(), [0, 2])
        assert np.allclose(ax.get_ylim(), [0, 2])
        fig.close()

    def test_map_edges_cells_default(self):
        fig, x, y = self._map()
        fig.set_axis_ticklabels(xticklabels=[10, 20, 30], yticklabels=[1, 2, 3])
        ax = fig.get_axis(0)
        assert np.allclose(ax.get_xlim(), [-0.5, 2.5])
        assert np.allclose(ax.get_ylim(), [-0.5, 2.5])
        fig.close()
