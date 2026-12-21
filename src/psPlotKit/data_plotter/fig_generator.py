import os
import csv
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.text
import matplotlib.patheffects as PathEffects
import matplotlib.patches as mpatches
import numpy as np
import sigfig
from decimal import Decimal
import matplotlib.ticker as ticker
from matplotlib.colors import LogNorm, NoNorm
import scipy
from scipy.interpolate import (
    griddata,
    RegularGridInterpolator,
    LinearNDInterpolator,
    CloughTocher2DInterpolator,
    NearestNDInterpolator,
    # RBFInterpolator,
)

from psPlotKit.util.logger import define_logger
from psPlotKit.data_manager.ps_data import PsData
from psPlotKit.data_plotter.plot_data_storage import (
    LineDataStorage,
    ErrorBarDataStorage,
    MapDataStorage,
    BarDataStorage,
    BoxDataStorage,
)
from matplotlib.colors import ListedColormap
import math
import copy
from matplotlib import cm

_logger = define_logger(__name__, "FigureGenerator", level="INFO")


class _SharedAxisLabel(matplotlib.text.Text):
    """Figure-level axis label that follows a grid of subplots.

    The position is recomputed on every draw from the current subplot layout,
    so the label stays centered on the grid and clear of the tick labels even
    after later layout changes (e.g. a shared legend adjusting the margins).
    """

    def __init__(self, axes, axis, pad, **kwargs):
        super().__init__(**kwargs)
        self._shared_axes = axes
        self._shared_axis = axis
        self._shared_pad = pad

    def _update_shared_position(self, renderer):
        figure = self.get_figure()
        to_fig = figure.transFigure.inverted()
        panels = [axis.get_position() for axis in self._shared_axes]
        boxes = [
            axis.get_tightbbox(renderer).transformed(to_fig)
            for axis in self._shared_axes
        ]
        fig_width, fig_height = figure.get_size_inches()
        if self._shared_axis == "x":
            x = (min(p.x0 for p in panels) + max(p.x1 for p in panels)) / 2
            y = min(b.y0 for b in boxes) - self._shared_pad / 72 / fig_height
        else:
            x = min(b.x0 for b in boxes) - self._shared_pad / 72 / fig_width
            y = (min(p.y0 for p in panels) + max(p.y1 for p in panels)) / 2
        self.set_transform(figure.transFigure)
        self.set_position((x, y))

    def get_window_extent(self, renderer=None, dpi=None):
        if renderer is not None and self.get_figure() is not None:
            self._update_shared_position(renderer)
        return super().get_window_extent(renderer, dpi)

    def draw(self, renderer):
        self._update_shared_position(renderer)
        super().draw(renderer)


class PlotOptions:
    def __init__(
        self,
        label,
        option_index=0,
        color=None,
        marker="o",
        markersize=4,
        ls="-",
        lw=1.5,
        markerfacecolor="white",
        edgecolor=None,
        vmin=None,
        vmax=None,
        zorder=4,
        hatch=None,
        save_label=None,
        log_data=True,
    ):
        self.label = label
        self.option_index = option_index
        self.color = color
        self.marker = marker
        self.markersize = markersize
        self.ls = ls
        self.lw = lw
        self.markerfacecolor = markerfacecolor
        self.edgecolor = edgecolor
        self.vmin = vmin
        self.vmax = vmax
        self.zorder = zorder
        self.hatch = hatch
        self.save_label = save_label
        self.log_data = log_data

    _default_colors = [
        "#a6cee3",
        "#1f78b4",
        "#b2df8a",
        "#33a02c",
        "#fb9a99",
        "#e31a1c",
        "#fdbf6f",
        "#ff7f00",
        "#cab2d6",
        "#6a3d9a",
        "#ffff99",
        "#b15928",
    ]

    @staticmethod
    def get_color(index):
        return PlotOptions._default_colors[index % len(PlotOptions._default_colors)]

    def keys(self):
        return [
            "label",
            "option_index",
            "color",
            "marker",
            "markersize",
            "ls",
            "lw",
            "markerfacecolor",
            "edgecolor",
            "vmin",
            "vmax",
            "zorder",
            "hatch",
            "save_label",
            "log_data",
        ]

    def __getitem__(self, key):
        return getattr(self, key)

    def copy(self):
        """Return a shallow copy of this PlotOptions instance."""
        return PlotOptions(**{k: getattr(self, k) for k in self.keys()})


class PlotOptionsManager(dict):
    """Dict-like container for managing :class:`PlotOptions` instances.

    Supports dictionary access patterns::

        pom = PlotOptionsManager()
        pom.add("RO Membrane", marker="s", lw=2)
        pom.add("UF Membrane")

        opt = pom["RO Membrane"]          # retrieve by label
        for label, opt in pom.items():     # iterate
            ...

    When *option_index* or *color* are not supplied to :meth:`add`, they
    are assigned automatically based on the number of options already
    registered.
    """

    _sentinel = object()

    def add(
        self,
        label,
        option_index=_sentinel,
        color=_sentinel,
        marker="o",
        markersize=4,
        ls="-",
        lw=1.5,
        markerfacecolor="white",
        edgecolor=None,
        vmin=None,
        vmax=None,
        zorder=4,
        hatch=None,
        save_label=None,
        log_data=True,
    ):
        """Register a :class:`PlotOptions` entry.

        Args:
            label: Display label for the data series.
            option_index: Index for this option.  Auto-assigned from the
                current count of registered options when omitted.
            color: Color string.  Auto-selected from the default palette
                via :meth:`PlotOptions.get_color` when omitted.
            marker: Marker style.
            markersize: Marker size.
            ls: Line style.
            lw: Line width.
            markerfacecolor: Marker face color.
            edgecolor: Edge color.
            vmin: Minimum value for colormapping.
            vmax: Maximum value for colormapping.
            zorder: Drawing order.
            hatch: Hatch pattern.
            save_label: Label used when saving data.
            log_data: Whether to log data for this series.
        """
        if option_index is self._sentinel:
            option_index = len(self)
        if color is self._sentinel:
            color = PlotOptions.get_color(option_index)
        option = PlotOptions(
            label,
            option_index=option_index,
            color=color,
            marker=marker,
            markersize=markersize,
            ls=ls,
            lw=lw,
            markerfacecolor=markerfacecolor,
            edgecolor=edgecolor,
            vmin=vmin,
            vmax=vmax,
            zorder=zorder,
            hatch=hatch,
            save_label=save_label,
            log_data=log_data,
        )
        self[label] = option
        return option

    def register(self, options):
        """Bulk-register plot options from a list or dictionary.

        Args:
            options: either a list of label strings, or a dictionary
                mapping labels to dicts of :class:`PlotOptions` keyword
                arguments.

        Examples::

            pom.register(["A", "B", "C"])

            pom.register({
                "RO Membrane": {"marker": "s", "lw": 2},
                "UF Membrane": {"ls": "--"},
                "NF Membrane": {},
            })
        """
        if isinstance(options, dict):
            for label, kwargs in options.items():
                self.add(label, **kwargs)
        elif isinstance(options, list):
            for label in options:
                self.add(label)
        elif isinstance(options, str):
            self.add(options)


class FigureGenerator:
    """Matplotlib wrapper for generating publication-quality figures.

    Provides methods for line, bar, scatter, box, area, and map/contour plots
    with automatic color cycling, data logging, and CSV export.
    """

    def __init__(
        self,
        font_size=10,
        label_size=12,
        colormap="qualitative_a",
        save_location="",
        file_name="figure",
        figure_description="Figure generated with AnalysisWaterTAP tools",
        svg_font_setting="none",
        save_data=False,
        **kwargs,
    ):
        """Initialize figure generator with default styling and color settings.

        Args:
            font_size: Base font size for text elements.
            label_size: Font size for axis labels.
            colormap: Name of the colormap to use for plot colors.
            save_location: Directory path for saving figures.
            file_name: Default file name for saved figures.
            figure_description: Description included in exported CSV files.
            svg_font_setting: SVG font type setting ('none' or 'path').
            save_data: If True, export plotted data to CSV when :meth:`save`
                is called.  Data is always logged internally regardless of
                this setting so it can be used for axis computations.
        """
        self.colorMaps = {
            "qualitative_a": [
                "#a6cee3",
                "#1f78b4",
                "#b2df8a",
                "#33a02c",
                "#fb9a99",
                "#e31a1c",
                "#fdbf6f",
                "#ff7f00",
                "#cab2d6",
                "#6a3d9a",
                "#ffff99",
                "#b15928",
            ],
            "qualitative_b": [
                "#8dd3c7",
                "#ffffb3",
                "#bebada",
                "#fb8072",
                "#80b1d3",
                "#fdb462",
                "#b3de69",
                "#fccde5",
                "#d9d9d9",
                "#bc80bd",
                "#ccebc5",
                "#ffed6f",
            ],
            "color_map": "viridis",
        }
        self.current_color_index = [0]

        self.set_default_figure_settings(
            font_size=font_size,
            label_size=label_size,
            svg_font_setting=svg_font_setting,
        )
        self.label_size = label_size
        self.colormaps = colormap
        self.map_mode = False
        self._map_axes = set()  # axes holding a map (line overlays remap)
        self.contour_mode = False
        self.box_mode = False
        self.map_x_width = None
        self.map_y_width = None
        self.plotted_data = {}
        self.save_data = save_data
        self.data_storage = None
        self.save_location = save_location
        self.file_name = file_name
        self.figure_description = figure_description
        self.twinx, self.twiny = False, False
        self._twin_axes = {}
        self._auto_labels = {"x": None, "y": None, "z": None}
        self._custom_xticklabels = {}
        self._custom_yticklabels = {}
        self._legend_proxies = []
        self._subplot_legend_labels = []

    @staticmethod
    def get_plot_options_manager():
        """Return a new :class:`PlotOptionsManager` instance."""
        return PlotOptionsManager()

    def _init_data_storage(self, storage_class):
        """Initialise ``data_storage`` on first plot call.

        Storage is **always** created so that plotted data is available
        for internal computations (e.g. map axis generation).  Whether
        the data is written to disk on :meth:`save` is controlled
        separately by the *save_data* flag.

        If a storage of a different type already exists, a warning is
        logged and the existing instance is left unchanged so that the
        first plot type wins.

        Args:
            storage_class: One of the ``PlotDataStorage`` subclasses.
        """
        if self.data_storage is None:
            self.data_storage = storage_class()
        elif not isinstance(self.data_storage, storage_class):
            _logger.warning(
                "data_storage is already a {}, ignoring request for {}".format(
                    type(self.data_storage).__name__, storage_class.__name__
                )
            )

    @staticmethod
    def _unwrap_psdata(value):
        """Extract the raw numpy array from a PsData object.

        If *value* is a :class:`~psPlotKit.data_manager.ps_data.PsData`
        instance, return its ``.data`` attribute; otherwise return *value*
        unchanged.
        """
        if isinstance(value, PsData):
            return value.data
        return value

    def _capture_psdata_label(self, value, axis):
        """Store the auto-label from a PsData object for the given axis."""
        if isinstance(value, PsData):
            self._auto_labels[axis] = self._format_psdata_label(value)

    @staticmethod
    def _format_psdata_label(psdata):
        """Format a PsData's label and units into an axis label string."""
        if psdata.mpl_units == "-":
            return psdata.data_label
        return "{} ({})".format(psdata.data_label, psdata.mpl_units)

    def _resolve_auto_label(self, label, axis):
        """If label is 'auto', return stored auto-label for given axis."""
        if label == "auto":
            return self._auto_labels.get(axis)
        return label

    def gen_colormap(
        self, num_samples=10, vmin=0, vmax=1, map_name="viridis", return_map=False
    ):
        """Generate a colormap with a specified number of discrete color samples.

        Args:
            num_samples: Number of discrete colors to sample.
            vmin: Minimum value for scalar mapping normalization.
            vmax: Maximum value for scalar mapping normalization.
            map_name: Name of the matplotlib colormap.
            return_map: If True, return colors and ScalarMappable tuple.

        Returns:
            Colors and ScalarMappable tuple if return_map, else the colormap object.
        """
        map_object = matplotlib.colormaps.get_cmap(map_name)
        # sample evenly across the whole colormap (integer inputs would index
        # the first few LUT entries only)
        colors = map_object(np.linspace(0, 1, num_samples))
        self.colorMaps[map_name] = colors
        self.colormaps = map_name
        if return_map:
            return colors, cm.ScalarMappable(
                norm=matplotlib.colors.Normalize(vmin, vmax), cmap=map_object
            )
        else:
            return map_object

    def init_figure(
        self,
        width=3.25,
        height=3.25,
        dpi=150,
        nrows=1,
        ncols=1,
        sharex=False,
        sharey=False,
        panel_shape=None,
        panel_size=None,
        twinx=False,
        twiny=False,
        grid=None,
        subplot_adjust=None,
        wspace=None,
        hspace=None,
        constrained_layout=False,
        projection=None,
        **kwargs,
    ):
        """Initialize a matplotlib figure and axes.

        Args:
            width: Figure width in inches.
            height: Figure height in inches.
            dpi: Figure resolution in dots per inch.
            nrows: Number of subplot rows.
            ncols: Number of subplot columns.
            sharex: Whether subplots share the x-axis.
            sharey: Whether subplots share the y-axis.
            panel_shape: Optional (rows, cols) tuple overriding nrows/ncols.
            panel_size: Optional (width, height) in inches for each panel.
                If set, overall figure size becomes
                ``(panel_width * ncols, panel_height * nrows)``.
            twinx: If True, add a second y-axis on the right that shares the
                x-axis (matplotlib ``ax.twinx()``). It is ``ax_idx=1``.
            twiny: If True, add a second x-axis on top that shares the
                y-axis (matplotlib ``ax.twiny()``). It is ``ax_idx=1``, or
                ``ax_idx=2`` when ``twinx`` is also set.
            grid: If set, overrides ncols and enables shared y-axis.
            subplot_adjust: Horizontal spacing between subplots.
            wspace: Width space between subplots.
            hspace: Height space between subplots.
            constrained_layout: Enable matplotlib constrained layout.
            projection: Axes projection type (e.g., '3d').
        """
        if panel_shape is not None:
            nrows, ncols = panel_shape
        if grid is not None:
            sharey = "row"
            ncols = grid
        if panel_size is not None:
            panel_width, panel_height = panel_size
            width = panel_width * ncols
            height = panel_height * nrows
        self.projection = projection
        if sharex is True:
            sharex = "col"
        if sharey is True:
            sharey = "row"
        if projection == None:
            self.mode_3d = False
            self.fig, self.ax = plt.subplots(
                nrows,
                ncols,
                sharex=sharex,
                sharey=sharey,
                constrained_layout=constrained_layout,
            )
        else:
            self.mode_3d = True
            self.projection = projection
            self.fig, self.ax = plt.subplots(
                nrows,
                ncols,
                sharex=sharex,
                sharey=sharey,
                subplot_kw={"projection": projection},
                constrained_layout=constrained_layout,
            )
        self.idx_totals = (nrows, ncols)
        self.sharex = sharex
        self.sharey = sharey
        # reset per-figure state so re-initialising (e.g. 2x2 then 1x1) works
        self.twinx, self.twiny = False, False
        self.map_mode = False
        self._map_axes = set()
        if nrows == 1 and ncols == 1:
            self.ax = [self.ax]
            self.current_color_index = [0]
        elif nrows > 1 and ncols > 1:
            self.current_color_index = np.zeros((nrows, ncols))
        else:
            self.current_color_index = [0 for _ in self.ax]
        # Same naming as matplotlib: twinx shares x and adds a y-axis on the
        # right, twiny shares y and adds an x-axis on top. Twin axes are
        # appended after the base axis in that order.
        self._twin_axes = {}
        if twinx or twiny:
            if nrows * ncols != 1:
                raise ValueError(
                    "twinx/twiny are only supported for single-panel figures"
                )
            base_ax = self.ax[0]
            self.ax = [base_ax]
            if twinx:
                self.ax.append(base_ax.twinx())
                self._twin_axes[len(self.ax) - 1] = "twinx"
                self.twinx = True
            if twiny:
                self.ax.append(base_ax.twiny())
                self._twin_axes[len(self.ax) - 1] = "twiny"
                self.twiny = True
            self.current_color_index = [0 for _ in self.ax]

        # Default subplot spacing policy:
        # - shared axes: keep panels close.
        # - non-shared axes: leave larger gaps so axis labels do not collide.
        auto_wspace = None
        auto_hspace = None
        if not constrained_layout:
            if sharey and ncols > 1 and wspace is None and subplot_adjust is None:
                auto_wspace = 0.075
            elif not sharey and ncols > 1 and wspace is None and subplot_adjust is None:
                auto_wspace = 0.35
            if sharex and nrows > 1 and hspace is None:
                auto_hspace = 0.075
            elif not sharex and nrows > 1 and hspace is None:
                auto_hspace = 0.45

        final_wspace = wspace
        if final_wspace is None and subplot_adjust is not None:
            final_wspace = subplot_adjust
        if final_wspace is None:
            final_wspace = auto_wspace

        final_hspace = hspace if hspace is not None else auto_hspace

        if not constrained_layout and (
            final_wspace is not None or final_hspace is not None
        ):
            self.fig.subplots_adjust(
                wspace=(
                    final_wspace
                    if final_wspace is not None
                    else self.fig.subplotpars.wspace
                ),
                hspace=(
                    final_hspace
                    if final_hspace is not None
                    else self.fig.subplotpars.hspace
                ),
            )
        self.fig.set_dpi(dpi)
        self.fig.set_size_inches(width, height, forward=True)
        return self

    def init_panel(
        self,
        panel_shape=(1, 1),
        panel_size=(3.25, 3.25),
        dpi=150,
        sharex=False,
        sharey=False,
        **kwargs,
    ):
        """Initialize a subplot panel layout using per-panel dimensions.

        Args:
            panel_shape: (rows, cols) panel shape.
            panel_size: (width, height) of each panel in inches.
            dpi: Figure DPI.
            sharex: Whether subplots share x-axis.
            sharey: Whether subplots share y-axis.

        Returns:
            Self for fluent chaining.
        """
        nrows, ncols = panel_shape
        panel_width, panel_height = panel_size
        return self.init_figure(
            nrows=nrows,
            ncols=ncols,
            width=panel_width * ncols,
            height=panel_height * nrows,
            dpi=dpi,
            sharex=sharex,
            sharey=sharey,
            panel_shape=panel_shape,
            panel_size=panel_size,
            **kwargs,
        )

    def _normalize_ax_idx(self, idx):
        """Normalize axis selection to the internal axis representation."""
        if hasattr(idx, "plot"):
            return idx
        if isinstance(idx, tuple):
            return idx
        if isinstance(idx, (int, np.integer)):
            if self.idx_totals[0] > 1 and self.idx_totals[1] > 1:
                ncols = self.idx_totals[1]
                return (int(idx) // ncols, int(idx) % ncols)
            return int(idx)
        raise TypeError("Unsupported axis index type: {}".format(type(idx)))

    def _iter_axes(self):
        """Yield all axes in row-major order."""
        if self.idx_totals[0] > 1 and self.idx_totals[1] > 1:
            for row in self.ax:
                for axis in row:
                    yield axis
        elif self.idx_totals[0] == 1 and self.idx_totals[1] == 1:
            yield self.ax[0]
        else:
            for axis in self.ax:
                yield axis

    def _ax_grid_position(self, ax_idx):
        """Return the (row, col) grid position of an axis selection.

        Handles 1-D layouts (n x 1 and 1 x n), where the axes are stored as a
        flat list and ``_normalize_ax_idx`` returns a plain integer, as well as
        axes objects passed in directly.

        Returns:
            (row, col) tuple, or None if the position cannot be determined.
        """
        nrows, ncols = self.idx_totals
        norm_idx = self._normalize_ax_idx(ax_idx)
        if isinstance(norm_idx, tuple):
            return int(norm_idx[0]), int(norm_idx[1])
        if isinstance(norm_idx, (int, np.integer)):
            if ncols == 1:
                return int(norm_idx), 0
            if nrows == 1:
                return 0, int(norm_idx)
            return int(norm_idx) // ncols, int(norm_idx) % ncols
        # An axes object was passed in; ask matplotlib where it lives.
        get_spec = getattr(norm_idx, "get_subplotspec", None)
        if get_spec is not None:
            spec = get_spec()
            if spec is not None:
                return spec.rowspan.stop - 1, spec.colspan.start
        return None

    def _is_bottom_row(self, ax_idx):
        """Return True if the axis is in the bottom row of a shared-x layout."""
        if self.sharex not in (True, "all", "col"):
            return True
        if self.idx_totals[0] <= 1:
            return True
        position = self._ax_grid_position(ax_idx)
        if position is None:
            return True
        return position[0] == self.idx_totals[0] - 1

    def _is_leftmost_col(self, ax_idx):
        """Return True if the axis is in the leftmost column of a shared-y layout."""
        if self.sharey not in (True, "all", "row"):
            return True
        if self.idx_totals[1] <= 1:
            return True
        position = self._ax_grid_position(ax_idx)
        if position is None:
            return True
        return position[1] == 0

    def _mark_custom_xticklabels(self, ax_idx):
        """Record that custom x tick labels have been set for this axis."""
        self._custom_xticklabels[self._normalize_ax_idx(ax_idx)] = True

    def _mark_custom_yticklabels(self, ax_idx):
        """Record that custom y tick labels have been set for this axis."""
        self._custom_yticklabels[self._normalize_ax_idx(ax_idx)] = True

    def _has_custom_xticklabels(self, ax_idx):
        """Return True if custom x tick labels were set for this axis."""
        return self._normalize_ax_idx(ax_idx) in self._custom_xticklabels

    def _has_custom_yticklabels(self, ax_idx):
        """Return True if custom y tick labels were set for this axis."""
        return self._normalize_ax_idx(ax_idx) in self._custom_yticklabels

    def get_color(self, ax, val_update=0):
        """Get the current color index for the given axis and optionally advance it.

        Args:
            ax: Axis index or (row, col) tuple for multi-dimensional subplots.
            val_update: Amount to advance the color index after retrieval.

        Returns:
            Integer color index into the current colormap.
        """
        norm_ax = self._normalize_ax_idx(ax)
        if self.idx_totals[0] > 1 and self.idx_totals[1] > 1:
            self.current_color_index[norm_ax[0]][norm_ax[1]] += val_update
            return int(self.current_color_index[norm_ax[0]][norm_ax[1]])
        else:
            self.current_color_index[norm_ax] += val_update
            return int(self.current_color_index[norm_ax])

    def plot_bar(
        self,
        x_pos,
        x_value,
        xerr=None,
        yerr=None,
        bottom=None,
        width=0.2,
        edgecolor="black",
        color=None,
        align="center",
        ax_idx=0,
        hatch=None,
        label=None,
        vertical=True,
        linewidth=1,
        save_label=None,
        log_data=True,
        zorder=4,
        ecolor="black",
        capsize=4,
        **kwargs,
    ):
        """Plot a bar (vertical or horizontal) on the figure.

        Args:
            x_pos: Position(s) of the bar(s) along the category axis.
            x_value: Height(s) or width(s) of the bar(s).
            xerr: Error bar sizes in the x direction.
            yerr: Error bar sizes in the y direction.
            bottom: Starting position for stacked bars.
            width: Bar width (or height for horizontal bars).
            color: Bar fill color; auto-selected from colormap if None.
            ax_idx: Axis index to plot on.
            label: Legend label.
            vertical: If True, plot vertical bars; otherwise horizontal.
            save_label: Key for storing plotted data; defaults to label.
            log_data: If True, store plotted data for CSV export.
        """
        self._capture_psdata_label(x_pos, "x")
        self._capture_psdata_label(x_value, "y")
        x_pos = self._unwrap_psdata(x_pos)
        x_value = self._unwrap_psdata(x_value)
        xerr = self._unwrap_psdata(xerr)
        yerr = self._unwrap_psdata(yerr)
        bottom = self._unwrap_psdata(bottom)
        self.box_mode = True
        if color is None:
            color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
            self.get_color(ax_idx, 1)
        elif isinstance(color, int):
            color = self.colorMaps[self.colormaps][color]

        if vertical:
            self.get_axis(ax_idx).bar(
                x_pos,
                x_value,
                xerr=xerr,
                yerr=yerr,
                bottom=bottom,
                width=width,
                edgecolor=edgecolor,
                linewidth=linewidth,
                facecolor=color,
                align=align,
                hatch=hatch,
                label=label,
                zorder=zorder,
                ecolor=ecolor,
                capsize=capsize,
            )
        else:
            self.get_axis(ax_idx).barh(
                x_pos,
                x_value,
                xerr=xerr,
                yerr=yerr,
                left=bottom,
                height=width,
                edgecolor=edgecolor,
                linewidth=linewidth,
                facecolor=color,
                align=align,
                hatch=hatch,
                label=label,
                zorder=zorder,
                ecolor=ecolor,
                capsize=capsize,
            )
        if log_data:
            if save_label is None:
                save_label = label
            try:
                right_val = x_value + bottom
            except (TypeError, ValueError):
                right_val = None
            self._init_data_storage(BarDataStorage)
            if self.data_storage is not None and isinstance(
                self.data_storage, BarDataStorage
            ):
                self.data_storage.register_data(
                    save_label if save_label else str(x_pos),
                    bottom if bottom is not None else 0,
                    right_val if right_val is not None else x_value,
                )

    def plot_area(
        self,
        xdata=None,
        ydata=None,
        x2data=None,
        y2data=None,
        color=None,
        edgecolor="black",
        ax_idx=0,
        zorder=4,
        linewidth=1,
        label=None,
        hatch=None,
        hatchcolor=None,
        clip_on=True,
        save_label=None,
        alpha=1,
        **kwargs,
    ):
        """Plot a filled area between curves.

        Args:
            xdata: X-coordinates for the boundary.
            ydata: Y-coordinates for the primary boundary.
            x2data: Second x-boundary for horizontal fill (fill_betweenx).
            y2data: Second y-boundary for vertical fill (fill_between).
            color: Fill color; auto-selected from colormap if None.
            edgecolor: Color of the area edges.
            ax_idx: Axis index to plot on.
            label: Legend label.
            save_label: Key for storing plotted data; defaults to label.
            hatch: Hatch pattern string (e.g. ``"//"``, ``"xx"``, ``".."``).
            hatchcolor: Color of the hatch lines. If None, the hatch uses
                ``edgecolor`` (matplotlib default behavior).
            alpha: Fill transparency (0-1).
        """
        self._capture_psdata_label(xdata, "x")
        self._capture_psdata_label(ydata, "y")
        xdata = self._unwrap_psdata(xdata)
        ydata = self._unwrap_psdata(ydata)
        x2data = self._unwrap_psdata(x2data)
        y2data = self._unwrap_psdata(y2data)
        if color is None:
            color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
            self.get_color(ax_idx, 1)
        elif isinstance(color, int):
            color = self.colorMaps[self.colormaps][color]
        # Use facecolor (not color) so the hatch is not drawn in the fill
        # color; matplotlib>=3.10 derives hatchcolor from ``color``.
        hatch_kwargs = {}
        if hatchcolor is not None:
            hatch_kwargs["hatchcolor"] = hatchcolor
        # Preserve legacy behavior: no edgecolor means edge matches fill.
        area_edgecolor = color if edgecolor is None else edgecolor
        if y2data is not None:
            self.get_axis(ax_idx).fill_between(
                xdata,
                ydata,
                y2=y2data,
                facecolor=color,
                edgecolor=area_edgecolor,
                hatch=hatch,
                linewidth=linewidth,
                zorder=zorder,
                clip_on=clip_on,
                alpha=alpha,
                **hatch_kwargs,
            )
        if x2data is not None:
            self.get_axis(ax_idx).fill_betweenx(
                ydata,
                xdata,
                x2=x2data,
                facecolor=color,
                edgecolor=area_edgecolor,
                hatch=hatch,
                linewidth=linewidth,
                zorder=zorder,
                clip_on=clip_on,
                alpha=alpha,
                **hatch_kwargs,
            )
        if edgecolor is None:
            edgecolor = "black"
        self.get_axis(ax_idx).fill_between(
            [],
            [],
            y2=0,
            facecolor=color,
            edgecolor=edgecolor,
            hatch=hatch,
            linewidth=1,
            label=label,
            zorder=zorder,
            clip_on=clip_on,
            alpha=alpha,
            **hatch_kwargs,
        )

    def plot_line(
        self,
        xdata=None,
        ydata=None,
        marker_overlay=None,
        marker_dict=None,
        marker_overlay_labels=None,
        label="",
        marker="",
        markersize=3,
        markerfacecolor="white",
        ls="-",
        lw=1.5,
        color=None,
        ax_idx=0,
        zorder=4,
        clip_on=False,
        save_label=None,
        sort_data=True,
        log_data=True,
        **kwargs,
    ):
        """Plot a line with optional marker overlays.

        Args:
            xdata: X-coordinates.
            ydata: Y-coordinates.
            marker_overlay: Data array for assigning different markers to segments.
           marker_dict: a dict that connects desired value to marker ({1: 'o', 2: 's'})
            marker_overlay_labels: Labels for each marker overlay segment.
            label: Legend label.
            color: Line color; auto-selected from colormap if None.
            ax_idx: Axis index to plot on.
            sort_data: If True, sort data by x values before plotting.
            log_data: If True, store plotted data for CSV export.
        """
        self._capture_psdata_label(xdata, "x")
        self._capture_psdata_label(ydata, "y")
        xdata = self._unwrap_psdata(xdata)
        ydata = self._unwrap_psdata(ydata)
        marker_overlay = self._unwrap_psdata(marker_overlay)
        if color is None:
            color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
            self.get_color(ax_idx, 1)
        elif isinstance(color, int):
            color = self.colorMaps[self.colormaps][color]
        if sort_data and len(xdata) > 2:
            sort_idx = np.argsort(xdata)
            xdata = np.array(xdata)[sort_idx]
            ydata = np.array(ydata)[sort_idx]
        # only remap lines drawn on an axis that holds a map
        if self.map_mode and self._normalize_ax_idx(ax_idx) in self._map_axes:
            try:
                xdata = self.map_func_x(xdata)
                ydata = self.map_func_y(ydata)
            except (AttributeError, TypeError):
                _logger.warning("No map functions available, using raw data")
        if marker_overlay is not None:
            self.get_axis(ax_idx).plot(
                xdata,
                ydata,
                label=label,
                marker="",
                markerfacecolor=markerfacecolor,
                color=color,
                lw=lw,
                ls=ls,
                clip_on=clip_on,
                zorder=zorder,
                markersize=markersize,
            )
            if marker_dict is None:
                # default: one marker style per unique overlay value
                default_markers = ["o", "s", "^", "D", "v", "P", "X", "*", "<", ">"]
                unique_values = np.unique(
                    np.asarray(marker_overlay)[np.isfinite(marker_overlay)]
                )
                marker_dict = {
                    value: default_markers[i % len(default_markers)]
                    for i, value in enumerate(unique_values)
                }
            for i, (value, marker) in enumerate(marker_dict.items()):
                plot_range = np.where(marker_overlay == value)[0]

                if len(plot_range) > 0:
                    if marker_overlay_labels == None:
                        label = None
                    else:
                        label = marker_overlay_labels[i]
                    self.get_axis(ax_idx).plot(
                        xdata[plot_range],
                        ydata[plot_range],
                        label=label,
                        marker=marker,
                        markerfacecolor=markerfacecolor,
                        color=color,
                        lw=lw,
                        ls="",
                        clip_on=clip_on,
                        zorder=zorder + 1,
                        markersize=markersize,
                    )
        else:
            self.get_axis(ax_idx).plot(
                xdata,
                ydata,
                label=label,
                marker=marker,
                markerfacecolor=markerfacecolor,
                color=color,
                lw=lw,
                ls=ls,
                clip_on=clip_on,
                zorder=zorder,
                markersize=markersize,
            )
        if save_label is None:
            save_label = label
        if log_data:
            self._init_data_storage(LineDataStorage)
            if self.data_storage is not None and isinstance(
                self.data_storage, LineDataStorage
            ):
                self.data_storage.register_data(save_label, xdata, ydata, ax_idx=ax_idx)

    def plot_scatter(
        self,
        xdata=None,
        ydata=None,
        zdata=None,
        ylabel=None,
        label="",
        marker="o",
        marker_size=10,
        vmin=None,
        vmax=None,
        edgecolor=None,
        ls="-",
        ax_idx=0,
        markerfacecolor=None,
        zorder=4,
        color=None,
        plot_flat_scatter=None,  # use 'xyz' to plot all
        zs=[0, 0, 0],
        log_data=True,
        save_label=None,
        digitize_levels=None,
        **kwargs,
    ):
        """Plot a scatter plot, optionally with color-mapped z-data.

        Args:
            xdata: X-coordinates.
            ydata: Y-coordinates.
            zdata: Z-data for color mapping or 3D scatter.
            ylabel: Y-axis label used as fallback save key.
            label: Legend label.
            marker: Marker style.
            marker_size: Marker size in points squared.
            vmin: Minimum value for color normalization.
            vmax: Maximum value for color normalization.
            color: Marker color; auto-selected if None and no zdata.
            plot_flat_scatter: Axes string ('xyz') for 3D flat projections.
            log_data: If True, store plotted data for CSV export.
            save_label: Key for storing plotted data.
            digitize_levels: Levels for discretizing zdata colors.
        """
        self._capture_psdata_label(xdata, "x")
        self._capture_psdata_label(ydata, "y")
        self._capture_psdata_label(zdata, "z")
        xdata = self._unwrap_psdata(xdata)
        ydata = self._unwrap_psdata(ydata)
        zdata = self._unwrap_psdata(zdata)
        cmap = self.colorMaps["color_map"]
        if self.projection == None:
            if zdata is None:
                if color is None:
                    color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
                    self.get_color(ax_idx, 1)
            else:
                if digitize_levels is not None:
                    zdata, vmin, vmax = self.digitize_map(zdata, digitize_levels, None)
                    cmap = self.digitized_cmap
                else:
                    self.digitized = False
                color = zdata

            self.colorFig = self.get_axis(ax_idx).scatter(
                xdata,
                ydata,
                c=color,
                cmap=cmap,
                label=label,
                s=marker_size,
                ls=ls,
                facecolor=markerfacecolor,
                edgecolors=edgecolor,
                vmin=vmin,
                vmax=vmax,
                zorder=zorder,
                marker=marker,
            )
        elif self.projection == "3d":
            if color is None:
                color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
                self.get_color(ax_idx, 1)
            if plot_flat_scatter is None:
                self.colorFig = self.get_axis(ax_idx).scatter(
                    xdata,
                    ydata,
                    zdata,
                    c=color,
                    cmap=self.colorMaps["color_map"],
                    label=label,
                    s=marker_size,
                    ls=ls,
                    facecolors=markerfacecolor,
                    vmin=vmin,
                    vmax=vmax,
                    zorder=zorder,
                    marker=marker,
                )
            else:
                if "z" in plot_flat_scatter:
                    self.get_axis(ax_idx).scatter(
                        xdata,
                        ydata,
                        zs=zs[2],
                        c=color,
                        zdir="z",
                        cmap=self.colorMaps["color_map"],
                        label=label,
                        s=marker_size,
                        ls=ls,
                        facecolors=markerfacecolor,
                        vmin=vmin,
                        vmax=vmax,
                        zorder=zorder,
                        marker=marker,
                    )
                if "y" in plot_flat_scatter:
                    self.get_axis(ax_idx).scatter(
                        xdata,
                        zdata,
                        zs=zs[1],
                        c=color,
                        zdir="y",
                        cmap=self.colorMaps["color_map"],
                        label=label,
                        s=marker_size,
                        ls=ls,
                        facecolors=markerfacecolor,
                        vmin=vmin,
                        vmax=vmax,
                        zorder=zorder,
                        marker=marker,
                    )
                if "x" in plot_flat_scatter:
                    self.get_axis(ax_idx).scatter(
                        ydata,
                        zdata,
                        zs=zs[0],
                        c=color,
                        zdir="x",
                        cmap=self.colorMaps["color_map"],
                        label=label,
                        s=marker_size,
                        ls=ls,
                        facecolors=markerfacecolor,
                        vmin=vmin,
                        vmax=vmax,
                        zorder=zorder,
                        marker=marker,
                    )
        if log_data:
            if save_label is None and label != "":
                save_label = label
            elif save_label is None and ylabel != None:
                save_label = ylabel
            self._init_data_storage(LineDataStorage)
            if self.data_storage is not None and isinstance(
                self.data_storage, LineDataStorage
            ):
                self.data_storage.register_data(save_label, xdata, ydata, ax_idx=ax_idx)

    def plot_errorbar(
        self,
        xdata=None,
        ydata=None,
        xerr=None,
        yerr=None,
        label="",
        marker="o",
        markersize=10,
        vmin=None,
        vmax=None,
        ecolor="black",
        elinewidth=1,
        capsize=2,
        capthick=1,
        ls="-",
        ax_idx=0,
        markerfacecolor="white",
        color=None,
        log_data=True,
        save_label=None,
        zorder=1,
    ):
        """Plot data points with error bars.

        Args:
            xdata: X-coordinates.
            ydata: Y-coordinates.
            xerr: Error values in the x direction.
            yerr: Error values in the y direction.
            label: Legend label.
            marker: Marker style.
            markersize: Marker size in points.
            vmin, vmax: Unused; accepted for backwards compatibility.
            ecolor: Error bar color.
            elinewidth: Error bar line width.
            capsize: Error bar cap size.
            capthick: Error bar cap thickness.
            color: Data point color; auto-selected from colormap if None.
            log_data: If True, store plotted data for CSV export.
            save_label: Key for storing plotted data; defaults to label.
        """
        self._capture_psdata_label(xdata, "x")
        self._capture_psdata_label(ydata, "y")
        xdata = self._unwrap_psdata(xdata)
        ydata = self._unwrap_psdata(ydata)
        xerr = self._unwrap_psdata(xerr)
        yerr = self._unwrap_psdata(yerr)
        if color is None:
            color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
            self.get_color(ax_idx, 1)
        self.colorFig = self.get_axis(ax_idx).errorbar(
            xdata,
            ydata,
            xerr=xerr,
            yerr=yerr,
            color=color,
            ecolor=ecolor,
            marker=marker,
            markersize=markersize,
            label=label,
            markerfacecolor=markerfacecolor,
            elinewidth=elinewidth,
            capsize=capsize,
            capthick=capthick,
            ls=ls,
            zorder=zorder,
        )

        if save_label is None:
            save_label = label
        if log_data:
            self._init_data_storage(ErrorBarDataStorage)
            if self.data_storage is not None and isinstance(
                self.data_storage, ErrorBarDataStorage
            ):
                self.data_storage.register_data(
                    save_label, xdata, ydata, xerr=xerr, yerr=yerr, ax_idx=ax_idx
                )

    def plot_cdf(
        self, data, color=None, num_bins=100, label="", ls="-", lw=2, ax_idx=0
    ):
        """Plot a cumulative distribution function.

        Args:
            data: Input data array.
            color: Line color; auto-selected from colormap if None.
            num_bins: Number of histogram bins.
            label: Legend label.

        Returns:
            Tuple of (bin_edges, normalized_cdf).
        """
        data = self._unwrap_psdata(data)
        bins = np.linspace(min(data), max(data), num_bins)
        counts, binedges = np.histogram(data, bins=bins)
        cdf = np.cumsum(counts)
        if color is None:
            color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
            self.get_color(ax_idx, 1)
        cdf = [0] + list(cdf)
        self.get_axis(ax_idx).plot(
            binedges, cdf / cdf[-1], color=color, label=label, ls=ls, lw=lw
        )
        return binedges, cdf / cdf[-1]

    def plot_hist(
        self,
        data,
        color=None,
        num_bins=100,
        label="",
        ls="-",
        lw=2,
        ax_idx=0,
        plot_line=True,
        norm=True,
    ):
        """Plot a histogram, optionally as a line plot.

        Args:
            data: Input data array.
            color: Bar/line color; auto-selected from colormap if None.
            num_bins: Number of histogram bins.
            label: Legend label.
            plot_line: If True, plot as a line; otherwise as a standard histogram.
            norm: If True, normalize counts by the maximum value.
        """
        data = self._unwrap_psdata(data)
        if color is None:
            color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
            self.get_color(ax_idx, 1)
        if plot_line:
            bins = np.linspace(min(data), max(data), num_bins)
            counts, binedges = np.histogram(data, bins=bins)
            if norm:
                norm_sum = np.max(counts)
                counts = counts / norm_sum
            self.plot_line(
                binedges[1:],
                counts,
                color=color,
                label=label,
                ls=ls,
                lw=lw,
                ax_idx=ax_idx,
            )
        else:
            self.get_axis(ax_idx).hist(
                data,
                bins=num_bins,
                color=color,
                label=label,
            )

    def plot_box(
        self,
        position,
        data,
        whiskers=[5, 95],
        width=1,
        vertical=False,
        showfliers=False,
        ax_idx=0,
        color=None,
        hatch=None,
        label=None,
        save_label=None,
        log_data=True,
    ):
        """Plot a box-and-whisker diagram.

        Args:
            position: Position of the box along the category axis.
            data: Data array for computing box statistics.
            whiskers: Percentiles for whisker extent (e.g., [5, 95]).
            width: Box width.
            vertical: If True, plot vertical boxes.
            showfliers: If True, show outlier points.
            ax_idx: Axis index to plot on.
            color: Box fill color; auto-selected from colormap if None.
            hatch: Hatch pattern for the box fill.
            label: Legend label.
            save_label: Key for storing plotted data.
            log_data: If True, store plotted data for CSV export.
        """
        data = self._unwrap_psdata(data)
        self.box_mode = True
        medianprops = {"color": "black", "linewidth": 1}
        if color is None:
            color = self.colorMaps[self.colormaps][self.get_color(ax_idx)]
            self.get_color(ax_idx, 1)
        elif isinstance(color, int):
            color = self.colorMaps[self.colormaps][color]
        self.get_axis(ax_idx).boxplot(
            data,
            positions=[position],
            orientation="vertical" if vertical else "horizontal",
            whis=whiskers,
            showfliers=showfliers,
            patch_artist=True,
            medianprops=medianprops,
            widths=width,
            boxprops=dict(facecolor=color, hatch=hatch, color="black"),
        )
        if label is not None:
            # Legend proxy on the same axis.  add_artist() does not affect the
            # data limits, and nothing is logged to the data storage.
            proxy = mpatches.Rectangle(
                (0, 0),
                0,
                0,
                facecolor=color,
                edgecolor="black",
                hatch=hatch,
                label=label,
            )
            self.get_axis(ax_idx).add_artist(proxy)

        if log_data:
            self.percentiles = np.nanpercentile(
                data, [whiskers[0], 25, 50, 75, whiskers[1]]
            )
            self._init_data_storage(BoxDataStorage)
            if self.data_storage is not None and isinstance(
                self.data_storage, BoxDataStorage
            ):
                _box_label = (
                    save_label if save_label else label if label else str(position)
                )
                self.data_storage.register_data(_box_label, data, whiskers=whiskers)

    def build_map_data(
        self,
        x=None,
        y=None,
        z=None,
        x_uniqu=None,
        y_uniqu=None,
        x_decimals=8,
        y_decimals=8,
    ):
        """Build a 2D map array from scatter x, y, z data.

        Args:
            x: X-coordinate array.
            y: Y-coordinate array.
            z: Z-value array or 2D array.
            x_uniqu: Pre-computed unique x values.
            y_uniqu: Pre-computed unique y values.
            x_decimals: Decimal precision for rounding x values.
            y_decimals: Decimal precision for rounding y values.

        Returns:
            Tuple of (z_map, x_unique, y_unique).
        """
        x = x.round(decimals=x_decimals)
        y = y.round(decimals=y_decimals)
        if x_uniqu is None:
            x_uniqu = np.unique(x)
            y_uniqu = np.unique(y)
        z_map = np.empty((y_uniqu.shape[0], x_uniqu.shape[0]))
        z_map[:] = np.nan
        z = np.array(z)
        if z.ndim == 1:
            for i, iz in enumerate(z):
                ix = np.where(abs(x[i] - np.array(x_uniqu)) < 1e-8)[0]
                iy = np.where(abs(y[i] - np.array(y_uniqu)) < 1e-8)[0]
                z_map[iy, ix] = iz
                # print(x[i], y[i], iz)
        else:
            z_map = z
        return z_map, x_uniqu, y_uniqu

    def fix_nan_in_map(self, input_map):
        """Interpolate NaN values in a 2D map using linear griddata.

        Args:
            input_map: 2D numpy array potentially containing NaN values.

        Returns:
            2D numpy array with NaN values filled by interpolation.
        """
        x = np.array(range(input_map.shape[1]))
        y = np.array(range(input_map.shape[0]))
        mesh_grid_overall = np.array(np.meshgrid(x, y))
        mesh_grid = mesh_grid_overall.reshape((len(x) * len(y), 2))
        input_m = input_map.reshape(1, len(x) * len(y))[0]
        if any((input_m == input_m) == False):
            new_map = griddata(
                (
                    mesh_grid_overall[0][input_map == input_map],
                    mesh_grid_overall[1][input_map == input_map],
                ),
                input_m[input_m == input_m],
                (mesh_grid_overall[0], mesh_grid_overall[1]),
                method="linear",
            )
        else:
            new_map = input_map
        return new_map

    def search_sequence_numpy(self, arr, seq):
        # source  https://stackoverflow.com/questions/36522220/searching-a-sequence-in-a-numpy-array

        """Find sequence in an array using NumPy only.

        Parameters
        ----------
        arr    : input 1D array
        seq    : input 1D array

        Output
        ------
        Output : 1D Array of indices in the input array that satisfy the
        matching of input sequence in the input array.
        In case of no match, an empty list is returned.
        """

        # Store sizes of input array and sequence
        Na, Nseq = arr.size, seq.size

        # Range of sequence
        r_seq = np.arange(Nseq)

        # Create a 2D array of sliding indices across the entire length of input array.
        # Match up with the input sequence & get the matching starting indices.
        M = (arr[np.arange(Na - Nseq + 1)[:, None] + r_seq] == seq).all(1)

        # Get the range of those indices as final output
        if M.any() > 0:
            return np.where(np.convolve(M, np.ones((Nseq), dtype=int)) > 0)[0]
        else:
            return []  # No match found

    def plot_contour(
        self, ax, input_map, levels, colors="black", norm=None, mode="mod"
    ):
        """Plot contour lines on the given axis.

        Args:
            ax: Matplotlib axes object.
            input_map: 2D data array.
            levels: Contour level values.
            colors: Contour line colors.
            norm: Color normalization instance.
            mode: Contour mode identifier.

        Returns:
            Matplotlib ContourSet object.
        """
        x = np.array(range(input_map.shape[1]))
        y = np.array(range(input_map.shape[0]))

        xx, yy = np.array(np.meshgrid(x, y))
        return ax.contour(xx, yy, input_map, levels, colors=colors, norm=norm)

    def plot_linear_contours(self, ax, input_map, x, y, levels, upscale):
        """Plot contour lines using linear polynomial fits.

        Args:
            ax: Matplotlib axes object.
            input_map: 2D data array.
            x: X-axis data (overridden by computed values).
            y: Y-axis data (overridden by computed values).
            levels: Contour level values.
            upscale: Scale factor for axis coordinates.
        """
        x = np.array(range(input_map.shape[1])) * upscale / input_map.shape[1]
        y = np.array(range(input_map.shape[0])) * upscale / input_map.shape[0]

        xx, yy = np.array(np.meshgrid(x, y))
        for l in levels:
            temp_map = np.zeros(input_map.shape)
            temp_map[input_map == l] = 1
            temp_map[input_map > l] = 2
            loc_idxs = self.search_sequence_numpy(temp_map.flatten(), np.array([1, 2]))
            x_vals = xx.flatten()[loc_idxs]
            y_vals = yy.flatten()[loc_idxs]
            if len(x_vals) > 2:
                fit = np.polyfit(x_vals, y_vals, deg=2)
                xinterp = np.linspace(min(x), max(x), 100)
                yinterp = np.poly1d(fit)(xinterp)
                ax.plot(xinterp, yinterp, color="black", lw=1)

    def plot_contourf(
        self,
        ax,
        input_map,
        levels,
        colors=None,
        extend=None,
        extend_colors=None,
        norm=None,
    ):
        """Plot filled contours on the given axis.

        Args:
            ax: Matplotlib axes object.
            input_map: 2D data array.
            levels: Contour level values.
            colors: Explicit fill colors; uses colormap if None.
            extend: Extend coloring beyond levels ('min', 'max', or 'both').
            extend_colors: Colors for extended regions.
            norm: Color normalization instance.

        Returns:
            Matplotlib ContourSet object.
        """
        x = np.array(range(input_map.shape[1]))
        y = np.array(range(input_map.shape[0]))
        xx, yy = np.array(np.meshgrid(x, y))

        if colors is None:
            cmap = self.colorMaps["color_map"]
        else:
            cmap = None

        cs = ax.contourf(
            xx,
            yy,
            input_map,
            levels,
            colors=colors,
            cmap=cmap,
            extend=extend,
            norm=norm,
        )
        if extend == "max":
            cs.cmap.set_over(extend_colors)
        if extend == "min":
            cs.cmap.set_under(extend_colors)
        if extend == "both":
            cs.cmap.set_over(extend_colors[0])
            cs.cmap.set_under(extend_colors[1])
        cs.changed()
        return cs

    def digitize_map(self, map_data, levels, colors, eps=1e-8):
        """Discretize data into level bins and build a matching colormap.

        Bin ``i`` holds values in ``[levels[i], levels[i + 1])``; the last
        bin also includes ``levels[-1]``.  Values below ``levels[0]`` or
        above ``levels[-1]`` are placed in the first/last bin, and NaN
        values are preserved.

        The discrete colormap is stored on ``self.digitized_cmap`` (the
        figure's ``colorMaps["color_map"]`` is not modified) and
        ``self.digitized`` is set so :meth:`add_colorbar` places ticks at
        the bin edges.

        Args:
            map_data: Data array to digitize.
            levels: Bin boundary values (``n + 1`` values for ``n`` bins).
            colors: Colors for each bin; sampled from the current colormap
                if None.
            eps: Unused; kept for backwards compatibility.

        Returns:
            Tuple of (indexed_data, vmin, vmax) where indexed_data holds the
            bin index of each value and (vmin, vmax) = (0, n).
        """
        map_data = np.asarray(map_data, dtype=float)
        n_bins = len(levels) - 1
        indexed_map_data = np.digitize(map_data, levels[1:-1]).astype(float)
        indexed_map_data[np.isnan(map_data)] = np.nan
        if colors is None:
            base_cmap = matplotlib.colormaps.get_cmap(self.colorMaps["color_map"])
            _colors = [base_cmap(l / n_bins) for l in range(n_bins)]
        else:
            _colors = colors
        self.digitized_cmap = ListedColormap(_colors)
        self.digitized = True
        return indexed_map_data, 0, n_bins

    def plot_map(
        self,
        xdata=None,
        ydata=None,
        zdata=None,
        zoverlay=None,
        vmin=None,
        vmax=None,
        aspect="auto",
        text=True,
        text_color="auto",
        textfontsize=6,
        sig_figs_text="auto",
        auto_sig_0_1=2,
        auto_sig_1_10=1,
        auto_sig_10_inf=0,
        ax_idx=0,
        build_map=True,
        zscale="norm",
        fix_nans=False,
        label="map",
        digitize_levels=None,
        digitize_colors=None,
        unique_x_decimals=5,
        unique_y_decimals=5,
        log_data=True,
        **kwargs,
    ):
        """Plot a 2D heatmap/image with optional text annotations.

        Args:
            xdata: X-coordinates.
            ydata: Y-coordinates.
            zdata: Z-values for color mapping.
            zoverlay: Optional overlay z-data for additional annotations.
            vmin: Minimum color scale value.
            vmax: Maximum color scale value.
            aspect: Axes aspect ratio.
            text: If True, annotate cells with values (for maps < 200 cells).
            text_color: Cell text color; 'auto' selects based on value.
            textfontsize: Font size for cell text.
            sig_figs_text: Number of significant figures for cell text.
            ax_idx: Axis index to plot on.
            build_map: If True, build map from scatter data; else use zdata directly.
            zscale: Color scale ('norm' or 'log').
            fix_nans: If True, interpolate NaN values in the map.
            label: Label for the map data.
            digitize_levels: Levels for discretizing the color map.
            digitize_colors: Colors for discretized levels.
        """
        self._capture_psdata_label(xdata, "x")
        self._capture_psdata_label(ydata, "y")
        self._capture_psdata_label(zdata, "z")
        xdata = self._unwrap_psdata(xdata)
        ydata = self._unwrap_psdata(ydata)
        zdata = self._unwrap_psdata(zdata)
        zoverlay = self._unwrap_psdata(zoverlay)
        self.map_mode = True
        self._map_axes.add(self._normalize_ax_idx(ax_idx))
        datax, datay = None, None
        if build_map:
            map_data, datax, datay = self.build_map_data(
                xdata,
                ydata,
                zdata,
                x_decimals=unique_x_decimals,
                y_decimals=unique_y_decimals,
            )
            if zoverlay is not None:
                (
                    overlay_map,
                    _,
                    _,
                ) = self.build_map_data(xdata, ydata, zoverlay)

            else:
                overlay_map = zoverlay
            if fix_nans:
                map_data = self.fix_nan_in_map(map_data)
        else:
            map_data = np.array(zdata)
            datax, datay = xdata, ydata
        self.map_x_width = map_data.shape[1]
        self.map_y_width = map_data.shape[0]
        if datax is None:
            datax = list(range(self.map_x_width))
        if datay is None:
            datay = list(range(self.map_y_width))
        if vmin is None and vmax is None:
            vmin = np.nanmin(map_data)
            vmax = np.nanmax(map_data)
        cmap = self.colorMaps["color_map"]
        if digitize_levels is not None:
            map_data, vmin, vmax = self.digitize_map(
                map_data, digitize_levels, digitize_colors
            )
            cmap = self.digitized_cmap
        else:
            self.digitized = False

        if zscale == "log":
            norm = LogNorm(vmin=vmin, vmax=vmax)
        else:
            norm = None

        if norm != None:
            vmin = None
            vmax = None
        self.colorFig = self.get_axis(ax_idx).imshow(
            map_data,
            vmin=vmin,
            vmax=vmax,
            cmap=cmap,
            aspect=aspect,
            origin="upper",
            norm=norm,
        )
        if text and map_data.size < 200:
            # normalise through the image's own norm so log scales and
            # partially specified limits work
            img_norm = self.colorFig.norm
            for r, row in enumerate(map_data):
                for c, value in enumerate(row):
                    if text_color == "auto":
                        try:
                            frac = float(img_norm(value))
                        except (ValueError, TypeError):
                            frac = np.nan
                        cell_text_color = "white" if frac < 0.5 else "black"
                    else:
                        cell_text_color = text_color
                    if str(value) != "nan":
                        if sig_figs_text == "auto":
                            if abs(value) >= 10:
                                sig_figs = auto_sig_10_inf
                            elif abs(value) < 1:
                                sig_figs = auto_sig_0_1
                            else:
                                sig_figs = auto_sig_1_10
                        else:
                            sig_figs = sig_figs_text
                        self.get_axis(ax_idx).text(
                            c,
                            r,
                            self.format_value(value, sig_figs),
                            ha="center",
                            va="center",
                            color=cell_text_color,
                            fontsize=textfontsize,
                        )
        self._init_data_storage(MapDataStorage)
        if self.data_storage is not None and isinstance(
            self.data_storage, MapDataStorage
        ):
            self.data_storage.register_data(
                datax, datay, map_data, label=label, ax_idx=ax_idx
            )

    def outline_region(
        self,
        xdata,
        ydata,
        zdata,
        ax_idx=0,
        color="black",
        linewidth=1.5,
        label=None,
        fill=False,
        hatch=None,
        threshold=1,
        style="pixel",
        pixel_upsample=20,
        **kwargs,
    ):
        """Outline a region on top of a ``plot_map`` using a binary mask.

        The region mask is provided in the same format as ``plot_map``:
        ``xdata``, ``ydata``, and ``zdata`` arrays.  Pixels where ``zdata``
        equals ``threshold`` are treated as inside the region and will be
        outlined.  Pixels where ``zdata`` is ``None`` or ``NaN`` are treated
        as background.

        Args:
            xdata: X-coordinate array (same format as ``plot_map``).
            ydata: Y-coordinate array (same format as ``plot_map``).
            zdata: Region mask array. Values equal to ``threshold`` define
                the region to outline.
            ax_idx: Axis index to draw the outline on.
            color: Outline and hatch color.
            linewidth: Outline thickness in points.
            label: Legend label for the outlined region.
            fill: If True and ``hatch`` is not set, fill the region with a
                transparent solid color.
            hatch: Hatch pattern string. When set, the region is filled with
                the hatch pattern in ``color``, regardless of ``fill``.
            threshold: Value in ``zdata`` that marks the region boundary.
            style: ``"smooth"`` contours between pixel centers, so the
                boundary cuts corners diagonally and a lone pixel becomes a
                small diamond. ``"pixel"`` follows the pixel edges of the map,
                so the outline and hatch match the cells of ``plot_map``.
            pixel_upsample: Subdivisions per pixel used by ``style="pixel"``;
                corners are rounded off by half a subdivision.
            **kwargs: Additional keyword arguments forwarded to
                ``Axes.contour`` / ``Axes.contourf``.

        Returns:
            The matplotlib ``ContourSet`` for the outline.
        """
        xdata = self._unwrap_psdata(xdata)
        ydata = self._unwrap_psdata(ydata)
        zdata = self._unwrap_psdata(zdata)

        map_data, _, _ = self.build_map_data(xdata, ydata, zdata)

        # Build binary mask: 1 where zdata == threshold, 0 elsewhere.
        # build_map_data propagates None/NaN through the grid.
        mask = np.where(np.isnan(map_data), 0, np.where(map_data == threshold, 1, 0))

        if style == "pixel":
            # contour a finely subdivided copy of the mask: the 0.5 level then
            # runs along the pixel edges (pixel i spans i - 0.5 to i + 0.5)
            k = int(pixel_upsample)
            mask = np.kron(mask, np.ones((k, k)))
            x = -0.5 + (np.arange(mask.shape[1]) + 0.5) / k
            y = -0.5 + (np.arange(mask.shape[0]) + 0.5) / k
        elif style == "smooth":
            x = np.arange(map_data.shape[1])
            y = np.arange(map_data.shape[0])
        else:
            raise ValueError(f"style must be 'smooth' or 'pixel', not {style!r}")
        xx, yy = np.meshgrid(x, y)

        ax = self.get_axis(ax_idx)

        if hatch is not None:
            try:
                existing = len(ax.collections)
                cs_hatch = ax.contourf(
                    xx,
                    yy,
                    mask,
                    levels=[0.5, 1.5],
                    colors=["none"],
                    hatches=[hatch],
                    extend="neither",
                    **kwargs,
                )
                for coll in ax.collections[existing:]:
                    coll.set_hatch(hatch)
                    coll.set_edgecolor(color)
                    coll.set_linewidth(0.5)
            except ValueError as e:
                _logger.warning(
                    "Failed to apply hatch pattern '%s': %s",
                    hatch,
                    e,
                )
        elif fill:
            ax.contourf(
                xx,
                yy,
                mask,
                levels=[0.5, 1.5],
                colors=[color],
                alpha=0.2,
                **kwargs,
            )

        cs = ax.contour(
            xx,
            yy,
            mask,
            levels=[0.5],
            colors=[color],
            linewidths=[linewidth],
            **kwargs,
        )

        if label is not None:
            proxy = mpatches.Rectangle(
                (0, 0),
                1,
                1,
                facecolor="none",
                edgecolor=color,
                linewidth=linewidth,
                hatch=hatch if hatch is not None else None,
            )
            proxy.set_label(label)
            self._legend_proxies.append(proxy)

        return cs

    def gen_map_function(self, axisdata, scale="linear"):
        """Generate a mapping function from data values to pixel indices.

        Args:
            axisdata: Array of axis data values.
            scale: Interpolation method ('linear', 'interp', or 'log').

        Returns:
            Callable mapping data values to pixel coordinates.
        """
        indexes = np.array(range(len(axisdata)))
        if scale == "interp":
            return scipy.interpolate.interp1d(
                axisdata[axisdata == axisdata],
                indexes[axisdata == axisdata],
                bounds_error=False,
                fill_value="extrapolate",
            )
        if scale == "linear":
            return np.poly1d(np.polyfit(axisdata, indexes, deg=1))
        if scale == "log":

            def log_func(x, a, b):
                return a * np.log(x) - b

            fit_params = scipy.optimize.curve_fit(log_func, axisdata, indexes)
            a, b = fit_params[0]
            return lambda x: a * np.log(x) - b

    def gen_minor_ticks(self, axisticks, strides=10):
        """Generate minor tick positions for a logarithmic axis.

        Args:
            axisticks: Array of major tick values.
            strides: Number of minor tick subdivisions per decade.

        Returns:
            List of minor tick positions (excluding major tick positions).
        """
        minor_ticks = []
        return_ticks = []
        log_vmin = math.log(min(axisticks)) / math.log(10)
        log_vmax = math.log(max(axisticks)) / math.log(10)

        numdec = math.floor(log_vmax) - math.ceil(log_vmin)

        for k in np.arange(log_vmin, log_vmax, 1):
            minor_ticks += list(np.linspace(1, 10, strides) * 10**k)
        for m in minor_ticks:
            if m not in axisticks:
                return_ticks.append(m)
        return return_ticks

    def set_axis_ticklabels(
        self,
        xticklabels=None,
        yticklabels=None,
        xticks=None,
        yticks=None,
        xlabel=None,
        ylabel=None,
        xlims=None,
        ylims=None,
        angle=45,
        rotate=False,
        ha=None,
        va=None,
        rotation_mode="anchor",
        fontsize=10,
        ax_idx=0,
        xformat=None,
        yformat=None,
        xlabelpad=None,
        ylabelpad=None,
        set_aspect="auto",
        xscale="interp",
        yscale="interp",
        xticklabel_colors=None,
        yticklabel_colors=None,
        map_edges="cells",
        **kwargs,
    ):
        """Set custom tick labels and positions for map or categorical axes.

        Args:
            xticklabels: Labels for x-axis ticks.
            yticklabels: Labels for y-axis ticks.
            xticks: Explicit x-axis tick positions.
            yticks: Explicit y-axis tick positions.
            xlabel: X-axis label text.
            ylabel: Y-axis label text.
            xlims: X-axis limits as (min, max).
            ylims: Y-axis limits as (min, max).
            angle: Tick label rotation angle.
            rotate: If True, rotate tick labels.
            fontsize: Tick label font size.
            ax_idx: Axis index to configure.
            xformat: Format specification for x tick labels.
            yformat: Format specification for y tick labels.
            xscale: Scale for x-axis map function ('interp', 'linear', 'log').
            yscale: Scale for y-axis map function ('interp', 'linear', 'log').
            xticklabel_colors: Optional dict mapping x tick label text to a
                matplotlib color string. Matching tick labels are colored
                individually; unmatched labels keep the default color.
            yticklabel_colors: Optional dict mapping y tick label text to a
                matplotlib color string. Matching tick labels are colored
                individually; unmatched labels keep the default color.
            map_edges: Map axis limits (map mode only). ``"cells"`` shows the
                whole first and last cell (limits half a cell past the end
                ticks); ``"ticks"`` puts the limits exactly on the first and
                last tick, so the end ticks sit on the axes edges and the edge
                cells show as half cells.
        """
        if map_edges not in ("cells", "ticks"):
            raise ValueError(f"map_edges must be 'cells' or 'ticks', not {map_edges!r}")
        if xticklabels is not None:
            if rotate == False:
                angle = 0
                if ha is None:
                    ha = "center"
                if va is None:
                    va = "top"
            if ha is None:
                ha = "right"
            if va is None:
                va = "top"
            if self.map_mode:

                xdata = self.data_storage._data["x"]
                self.map_func_x = self.gen_map_function(xdata, xscale)
                if self.contour_mode:
                    offset_x = 0
                    offset_y = -1
                else:
                    offset_x = -0.5
                    offset_y = 0.5

                ticks = self.map_func_x(xticklabels)
                if map_edges == "ticks":
                    self.get_axis(ax_idx).set_xlim(ticks[0], ticks[-1])
                else:
                    self.get_axis(ax_idx).set_xlim(offset_x, ticks[-1] + offset_y)
                self.get_axis(ax_idx).set_xticks(ticks)
                if xscale == "log":
                    minor_ticks = self.gen_minor_ticks(xticklabels)
                    self.get_axis(ax_idx).xaxis.set_minor_locator(
                        ticker.FixedLocator(self.map_func_x(minor_ticks))
                    )
            else:
                if xticks is None:
                    xticks = list(range(len(xticklabels)))
                if xlims is None:
                    self.get_axis(ax_idx).set_xlim(-0.5 + xticks[0], xticks[-1] + 0.5)
                else:
                    self.get_axis(ax_idx).set_xlim(xlims[0], xlims[1])
                self.get_axis(ax_idx).set_xticks(xticks)

            if xformat is not None:
                xticklabels = self.format_ticks(xticklabels, xformat)
            xtick_texts = self.get_axis(ax_idx).set_xticklabels(
                xticklabels,
                rotation=angle,
                ha=ha,
                va=va,
                rotation_mode=rotation_mode,
                fontsize=fontsize,
            )
            if xticklabel_colors is not None and xtick_texts:
                for text in xtick_texts:
                    label = text.get_text()
                    if label and label in xticklabel_colors:
                        text.set_color(xticklabel_colors[label])
            if xticklabels is not None:
                self._mark_custom_xticklabels(ax_idx)

        if yticklabels is not None:
            if rotate == False:
                angle = 0
                ha = "right"
                va = "center"
            if ha is None:
                ha = "right"
            if va is None:
                va = "center"
            if self.map_mode:
                if self.contour_mode:
                    offset_x = 0
                    offset_y = -1
                else:
                    offset_x = -0.5
                    offset_y = 0.5
                ydata = self.data_storage._data["y"]
                self.map_func_y = self.gen_map_function(ydata, yscale)
                ticks = self.map_func_y(yticklabels)
                if map_edges == "ticks":
                    self.get_axis(ax_idx).set_ylim(ticks[0], ticks[-1])
                else:
                    self.get_axis(ax_idx).set_ylim(
                        offset_x + ticks[0], ticks[-1] + offset_y
                    )
                self.get_axis(ax_idx).set_yticks(ticks)
                if yscale == "log":
                    minor_ticks = self.gen_minor_ticks(yticklabels)
                    self.get_axis(ax_idx).yaxis.set_minor_locator(
                        ticker.FixedLocator(self.map_func_y(minor_ticks))
                    )
            else:
                if yticks is None:
                    yticks = list(range(len(yticklabels)))
                if ylims is None:
                    self.get_axis(ax_idx).set_ylim(-0.5 + yticks[0], yticks[-1] + 0.5)
                else:
                    self.get_axis(ax_idx).set_ylim(ylims[0], ylims[1])
                self.get_axis(ax_idx).set_yticks(yticks)
            if yformat is not None:
                yticklabels = self.format_ticks(yticklabels, yformat)
            ytick_texts = self.get_axis(ax_idx).set_yticklabels(
                yticklabels,
                rotation=angle,
                ha=ha,
                va=va,
                rotation_mode=rotation_mode,
                fontsize=fontsize,
            )
            if yticklabel_colors is not None and ytick_texts:
                for text in ytick_texts:
                    label = text.get_text()
                    if label and label in yticklabel_colors:
                        text.set_color(yticklabel_colors[label])
            if yticklabels is not None:
                self._mark_custom_yticklabels(ax_idx)
        if xlabel is not None:
            xlabel = self._resolve_auto_label(xlabel, "x")
            if self._is_bottom_row(ax_idx):
                self.get_axis(ax_idx).set_xlabel(xlabel, labelpad=xlabelpad)
            else:
                # Shared x-axis: only the bottom row carries the label.
                self.get_axis(ax_idx).set_xlabel("")
            if self.data_storage is not None:
                self.data_storage.update_labels(xlabel=xlabel)
        if ylabel is not None:
            ylabel = self._resolve_auto_label(ylabel, "y")
            if self._is_leftmost_col(ax_idx):
                self.get_axis(ax_idx).set_ylabel(ylabel, labelpad=ylabelpad)
            else:
                # Shared y-axis: only the leftmost column carries the label.
                self.get_axis(ax_idx).set_ylabel("")
            if self.data_storage is not None:
                self.data_storage.update_labels(ylabel=ylabel)
        self.get_axis(ax_idx).set_aspect(set_aspect)

    def add_panel_label(
        self,
        text,
        ax_idx=0,
        position="left",
        fontsize=None,
        bold=False,
        x_pad=0.005,
        y_pad=0.005,
        va="top",
        ha="left",
        color="black",
        zorder=100,
        **kwargs,
    ):
        """Add a text label inside the top-left or top-right of a panel, or above it.

        Useful for marking sub-panel identifiers such as ``"Figure A"``.

        Args:
            text: Label text to render.
            ax_idx: Axis index to annotate.
            position: One of ``"left"``, ``"right"``, ``"above left"``, or
                ``"above right"``. ``"left"``/``"right"`` place the text
                inside the panel at the top-left/top-right. ``"above left"``
                /``"above right"`` place the text just above the panel box,
                aligned to the left/right respectively.
            fontsize: Font size in points. Defaults to the current label
                size if omitted.
            bold: If True, render the text in bold weight.
            x_pad: Horizontal padding in axes coordinates.
            y_pad: Vertical padding in axes coordinates. For ``"left"`` and
                ``"right"`` this is the distance from the bottom edge inside
                the panel; pass a larger value such as ``0.98`` to place the
                text near the top. For ``"above left"`` and ``"above right"``
                this is the distance above the panel box; the default small
                value places the label just above the axes spine.
            va: Vertical alignment of the text.
            ha: Horizontal alignment of the text.
            color: Text color.
            zorder: Drawing order for the text.
            **kwargs: Additional keyword arguments forwarded to
                ``Axes.text``.
        """
        ax = self.get_axis(ax_idx)
        if position == "left":
            ha = "left"
            x = x_pad
            y = y_pad
        elif position == "right":
            ha = "right"
            x = 1 - x_pad
            y = y_pad
        elif position == "above left":
            ha = "left"
            x = x_pad
            y = 1 + y_pad
            va = "bottom"
        elif position == "above right":
            ha = "right"
            x = 1 - x_pad
            y = 1 + y_pad
            va = "bottom"
        else:
            raise ValueError(
                "position must be 'left', 'right', 'above left', or 'above right'"
            )
        if fontsize is None:
            fontsize = self.label_size if hasattr(self, "label_size") else 12
        weight = "bold" if bold else "normal"
        ax.text(
            x,
            y,
            text,
            transform=ax.transAxes,
            fontsize=fontsize,
            color=color,
            va=va,
            ha=ha,
            weight=weight,
            zorder=zorder,
            **kwargs,
        )
        return self

    def set_fig_label(
        self, xlabel=None, ylabel=None, x_pad=-0.04, y_pad=0.05, label_size=12
    ):
        """Set figure-level x and y labels outside the subplot area.

        Args:
            xlabel: Text for the figure x-label.
            ylabel: Text for the figure y-label.
            x_pad: Vertical position for the x-label.
            y_pad: Horizontal position for the y-label.
            label_size: Font size for the labels.
        """
        if xlabel is not None:
            self.fig.text(
                0.5,
                x_pad,
                xlabel,
                ha="center",
                va="center",
                color="black",
                fontsize=label_size,
            )
        if ylabel is not None:
            self.fig.text(
                y_pad,
                0.5,
                ylabel,
                ha="center",
                va="center",
                color="black",
                rotation=90,
                fontsize=label_size,
            )

    def auto_gen_lims(self, data_stream, ax_idx=None):
        """Compute min and max of the plotted data for a given data stream.

        Args:
            data_stream: Key name in plotted data dicts (e.g., 'datax', 'datay').
            ax_idx: If given, only data drawn on this axis is used (data
                registered without an axis is always included).

        Returns:
            Tuple of (min_value, max_value), ignoring NaN values.
        """
        # Map legacy key names to data_storage key names
        _stream_map = {"datax": "x", "datay": "y", "dataz": "z"}
        key = _stream_map.get(data_stream, data_stream)
        target = None if ax_idx is None else self._normalize_ax_idx(ax_idx)

        def _on_axis(entry):
            entry_ax = entry.get("ax_idx")
            if target is None or entry_ax is None:
                return True
            return self._normalize_ax_idx(entry_ax) == target

        data = []
        if self.data_storage is not None and self.data_storage._data:
            if isinstance(self.data_storage, (LineDataStorage, ErrorBarDataStorage)):
                for series in self.data_storage._data.values():
                    if key in series and len(series[key]) > 0 and _on_axis(series):
                        data.append(np.asarray(series[key], dtype=float).ravel())
            elif isinstance(self.data_storage, MapDataStorage):
                maps = getattr(self.data_storage, "_maps", None) or [
                    self.data_storage._data
                ]
                for m in maps:
                    if key in m and len(m[key]) > 0 and _on_axis(m):
                        data.append(np.asarray(m[key], dtype=float).ravel())

        if data:
            data = np.concatenate(data)
            data = data[np.isfinite(data)]
        if len(data) == 0:
            raise ValueError("No data available for '{}'".format(data_stream))
        return float(np.min(data)), float(np.max(data))

    def set_axis(
        self,
        xlims=None,
        ylims=None,
        zlims=None,
        xlabel=None,
        ylabel=None,
        zlabel=None,
        xticks=None,
        yticks=None,
        zticks=None,
        default_xticks=5,
        default_yticks=5,
        ax_idx=0,
        xlabelpad=None,
        ylabelpad=None,
        zlabelpad=None,
        xlabelrotate=0,
        ylabelrotate=90,
        zlabelrotate=90,
        xscale=None,
        yscale=None,
        format_ticks=True,
        xformat="fixed",
        yformat="fixed",
        set_aspect="auto",
        xaxiscolor="black",
        yaxiscolor="black",
        **kwargs,
    ):
        """Configure axis limits, ticks, labels, scales, and colors.

        Args:
            xlims: X-axis limits as (min, max).
            ylims: Y-axis limits as (min, max).
            zlims: Z-axis limits for 3D plots.
            xlabel: X-axis label text.
            ylabel: Y-axis label text.
            zlabel: Z-axis label text for 3D plots.
            xticks: Explicit x-axis tick positions.
            yticks: Explicit y-axis tick positions.
            zticks: Explicit z-axis tick positions for 3D plots.
            default_xticks: Number of auto-generated x ticks.
            default_yticks: Number of auto-generated y ticks.
            ax_idx: Axis index to configure.
            xscale: X-axis scale type (e.g., 'log').
            yscale: Y-axis scale type (e.g., 'log').
            format_ticks: If True, apply tick formatting for log scales.
            xformat: X tick format type ('fixed', 'scalar', 'g', '10').
            yformat: Y tick format type ('fixed', 'scalar', 'g', '10').
            xaxiscolor: Color for x-axis elements.
            yaxiscolor: Color for y-axis elements.
        """
        if xlims is not None:
            self.get_axis(ax_idx).set_xlim(xlims[0], xlims[1])
            if xticks is None:
                if xscale == "log":
                    xticks = np.geomspace(xlims[0], xlims[1], default_xticks)
                else:
                    xticks = np.linspace(xlims[0], xlims[1], default_xticks)

        if xticks is not None:
            self.get_axis(ax_idx).set_xticks(np.array(xticks))
            if xlims is None:
                self.get_axis(ax_idx).set_xlim(xticks[0], xticks[-1])
        if ylims is not None:
            self.get_axis(ax_idx).set_ylim(ylims[0], ylims[1])

            if yticks is None:
                yticks = np.linspace(ylims[0], ylims[1], default_yticks)
        if yticks is not None:
            self.get_axis(ax_idx).set_yticks(yticks)
            if ylims is None:
                self.get_axis(ax_idx).set_ylim(yticks[0], yticks[-1])
        if zticks is not None and self.mode_3d:
            self.get_axis(ax_idx).set_zticks(zticks)
            if zlims is None:
                self.get_axis(ax_idx).set_zlim(zticks[0], zticks[-1])
        if (
            yticks is None
            and ylims is None
            and not self._has_custom_yticklabels(ax_idx)
        ):
            try:
                ylims = self.auto_gen_lims("datay", ax_idx=ax_idx)
                yticks = np.linspace(ylims[0], ylims[1], default_yticks)
                self.get_axis(ax_idx).set_yticks(yticks)
                self.get_axis(ax_idx).set_ylim(yticks[0], yticks[-1])
            except (ValueError, KeyError):
                _logger.warning("Failed to auto-generate y-axis ticks")
        if (
            xticks is None
            and xlims is None
            and not self._has_custom_xticklabels(ax_idx)
        ):
            try:
                xlims = self.auto_gen_lims("datax", ax_idx=ax_idx)
                xticks = np.linspace(xlims[0], xlims[1], default_xticks)
                self.get_axis(ax_idx).set_xticks(np.array(xticks))
                self.get_axis(ax_idx).set_xlim(xticks[0], xticks[-1])
            except (ValueError, KeyError):
                _logger.warning("Failed to auto-generate x-axis ticks")

        if xscale is not None:
            ax = self.get_axis(ax_idx)
            ax.set_xscale(xscale)
            # fixed major ticks and log minor ticks only make sense on a log
            # axis (matches the y-axis behaviour)
            if xscale == "log" and xformat == "fixed" and xticks is not None:
                ax.xaxis.set_major_locator(ticker.FixedLocator(xticks))
                ax.xaxis.set_major_formatter(ticker.ScalarFormatter())
                ax.xaxis.set_minor_formatter(ticker.NullFormatter())
            if xformat == "scalar":
                ax.xaxis.set_major_formatter(ticker.ScalarFormatter())
            if xformat == "g":
                ax.xaxis.set_major_formatter(
                    ticker.FuncFormatter(lambda x, _: "{:g}".format(x))
                )
            if xformat == "10":
                ax.xaxis.set_major_formatter(
                    ticker.FuncFormatter(
                        lambda x, pos: (
                            "{{:.{:1d}f}}".format(int(np.maximum(-np.log10(x), 0)))
                        ).format(x)
                    )
                )
            if xscale == "log":
                ax.xaxis.set_minor_locator(ticker.LogLocator(numticks=999, subs="auto"))
        if yscale is not None:
            self.get_axis(ax_idx).set_yscale(yscale)
            if yscale == "log" and format_ticks:
                if yformat == "fixed" and yticks is not None:
                    self.get_axis(ax_idx).yaxis.set_major_locator(
                        ticker.FixedLocator(yticks)
                    )
                    self.get_axis(ax_idx).yaxis.set_major_formatter(
                        ticker.ScalarFormatter()
                    )
                    self.get_axis(ax_idx).yaxis.set_minor_locator(ticker.NullLocator())
                    self.get_axis(ax_idx).yaxis.set_minor_formatter(
                        ticker.NullFormatter()
                    )
                if yformat == "scalar":
                    self.get_axis(ax_idx).yaxis.set_major_formatter(
                        ticker.ScalarFormatter()
                    )
                if yformat == "g":
                    self.get_axis(ax_idx).yaxis.set_major_formatter(
                        ticker.FuncFormatter(lambda y, _: "{:g}".format(y))
                    )
                if yformat == "10":
                    self.get_axis(ax_idx).yaxis.set_major_formatter(
                        ticker.FuncFormatter(
                            lambda y, pos: (
                                "{{:.{:1d}f}}".format(int(np.maximum(-np.log10(y), 0)))
                            ).format(y)
                        )
                    )
                self.get_axis(ax_idx).yaxis.set_minor_locator(
                    ticker.LogLocator(numticks=999, subs="auto")
                )
        if xlabel is not None:
            xlabel = self._resolve_auto_label(xlabel, "x")
            if self._is_bottom_row(ax_idx):
                self.get_axis(ax_idx).set_xlabel(
                    xlabel, labelpad=xlabelpad, rotation=xlabelrotate
                )
            else:
                # Shared x-axis: only the bottom row carries the label.
                self.get_axis(ax_idx).set_xlabel("")
            if self.data_storage is not None:
                self.data_storage.update_labels(xlabel=xlabel)
        if ylabel is not None:
            ylabel = self._resolve_auto_label(ylabel, "y")
            if self._is_leftmost_col(ax_idx):
                self.get_axis(ax_idx).set_ylabel(
                    ylabel, labelpad=ylabelpad, rotation=ylabelrotate
                )
            else:
                # Shared y-axis: only the leftmost column carries the label.
                self.get_axis(ax_idx).set_ylabel("")
            if self.data_storage is not None:
                self.data_storage.update_labels(ylabel=ylabel)
        if zlabel is not None and self.mode_3d:
            zlabel = self._resolve_auto_label(zlabel, "z")
            self.get_axis(ax_idx).set_zlabel(
                zlabel, labelpad=zlabelpad, rotation=zlabelrotate
            )
            if self.data_storage is not None:
                self.data_storage.update_labels(zlabel=zlabel)
        self.get_axis(ax_idx).set_aspect(set_aspect)
        if xaxiscolor is not None:
            self.get_axis(ax_idx).xaxis.label.set_color(xaxiscolor)
            if not self._has_custom_xticklabels(ax_idx):
                self.get_axis(ax_idx).tick_params(axis="x", colors=xaxiscolor)
            if self._twin_axes.get(ax_idx) == "twiny":
                self.get_axis(ax_idx).spines["top"].set_color(xaxiscolor)
            else:
                self.get_axis(ax_idx).spines["bottom"].set_color(xaxiscolor)
        if yaxiscolor is not None:
            self.get_axis(ax_idx).yaxis.label.set_color(yaxiscolor)
            if not self._has_custom_yticklabels(ax_idx):
                self.get_axis(ax_idx).tick_params(axis="y", colors=yaxiscolor)
            if self._twin_axes.get(ax_idx) == "twinx":
                self.get_axis(ax_idx).spines["right"].set_color(yaxiscolor)
            else:
                self.get_axis(ax_idx).spines["left"].set_color(yaxiscolor)

    def set_shared_axis(
        self,
        xlims=None,
        ylims=None,
        xlabel=None,
        ylabel=None,
        xticks=None,
        yticks=None,
        default_xticks=5,
        default_yticks=5,
        xlabelpad=None,
        ylabelpad=None,
        xlabelrotate=0,
        ylabelrotate=90,
        xscale=None,
        yscale=None,
        format_ticks=True,
        xformat="fixed",
        yformat="fixed",
        set_aspect="auto",
        xaxiscolor="black",
        yaxiscolor="black",
        label_size=None,
        **kwargs,
    ):
        """Configure all subplots at once for a shared-axis layout.

        Mirrors :meth:`set_axis`, but applies the same limits, ticks, scales,
        and colors to every subplot, and draws a single figure-level x/y label
        centered across the whole subplot grid instead of per-axis labels.
        Intended for figures created with ``sharex`` and/or ``sharey``.

        Args:
            xlims: X-axis limits as (min, max), applied to all subplots.
            ylims: Y-axis limits as (min, max), applied to all subplots.
            xlabel: Shared x-axis label, centered below the subplot grid.
            ylabel: Shared y-axis label, centered left of the subplot grid.
            xticks: Explicit x-axis tick positions for all subplots.
            yticks: Explicit y-axis tick positions for all subplots.
            default_xticks: Number of auto-generated x ticks.
            default_yticks: Number of auto-generated y ticks.
            xlabelpad: Gap in points between the x tick labels and the shared
                x label. Defaults to ``rcParams["axes.labelpad"]``.
            ylabelpad: Gap in points between the y tick labels and the shared
                y label. Defaults to ``rcParams["axes.labelpad"]``.
            xlabelrotate: Rotation of the shared x label.
            ylabelrotate: Rotation of the shared y label.
            xscale: X-axis scale type (e.g., 'log').
            yscale: Y-axis scale type (e.g., 'log').
            format_ticks: If True, apply tick formatting for log scales.
            xformat: X tick format type ('fixed', 'scalar', 'g', '10').
            yformat: Y tick format type ('fixed', 'scalar', 'g', '10').
            xaxiscolor: Color for x-axis elements and the shared x label.
            yaxiscolor: Color for y-axis elements and the shared y label.
            label_size: Font size of the shared labels. Defaults to
                ``rcParams["axes.labelsize"]``.
        """
        if not self.sharex and not self.sharey:
            _logger.warning(
                "set_shared_axis called on a figure without sharex/sharey; "
                "settings are still applied to every subplot"
            )
        n_axes = self.idx_totals[0] * self.idx_totals[1]
        for ax_idx in range(n_axes):
            self.set_axis(
                xlims=xlims,
                ylims=ylims,
                xticks=xticks,
                yticks=yticks,
                default_xticks=default_xticks,
                default_yticks=default_yticks,
                ax_idx=ax_idx,
                xscale=xscale,
                yscale=yscale,
                format_ticks=format_ticks,
                xformat=xformat,
                yformat=yformat,
                set_aspect=set_aspect,
                xaxiscolor=xaxiscolor,
                yaxiscolor=yaxiscolor,
                **kwargs,
            )
        if xlabel is None and ylabel is None:
            return self

        axes = list(self._iter_axes())[:n_axes]
        if label_size is None:
            label_size = plt.rcParams["axes.labelsize"]
        if xlabelpad is None:
            xlabelpad = plt.rcParams["axes.labelpad"]
        if ylabelpad is None:
            ylabelpad = plt.rcParams["axes.labelpad"]

        # Per-axis labels would duplicate the shared label.
        for axis in axes:
            if xlabel is not None:
                axis.set_xlabel("")
            if ylabel is not None:
                axis.set_ylabel("")

        if xlabel is not None:
            xlabel = self._resolve_auto_label(xlabel, "x")
            if getattr(self, "_shared_xlabel", None) is not None:
                self._shared_xlabel.remove()
            self._shared_xlabel = _SharedAxisLabel(
                axes,
                "x",
                xlabelpad,
                text=xlabel,
                ha="center",
                va="top",
                rotation=xlabelrotate,
                color=xaxiscolor,
                fontsize=label_size,
            )
            self.fig.add_artist(self._shared_xlabel)
            if self.data_storage is not None:
                self.data_storage.update_labels(xlabel=xlabel)
        if ylabel is not None:
            ylabel = self._resolve_auto_label(ylabel, "y")
            if getattr(self, "_shared_ylabel", None) is not None:
                self._shared_ylabel.remove()
            self._shared_ylabel = _SharedAxisLabel(
                axes,
                "y",
                ylabelpad,
                text=ylabel,
                ha="right",
                va="center",
                rotation=ylabelrotate,
                color=yaxiscolor,
                fontsize=label_size,
            )
            self.fig.add_artist(self._shared_ylabel)
            if self.data_storage is not None:
                self.data_storage.update_labels(ylabel=ylabel)
        self._fit_shared_labels()
        return self

    def _fit_shared_labels(self, margin=0.01):
        """Grow the bottom/left figure margins so shared labels stay on canvas."""
        if self.fig.get_layout_engine() is not None:
            return
        self.fig.canvas.draw()
        renderer = self.fig.canvas.get_renderer()
        to_fig = self.fig.transFigure.inverted()
        params = self.fig.subplotpars
        bottom, left = params.bottom, params.left
        xlabel = getattr(self, "_shared_xlabel", None)
        if xlabel is not None:
            y0 = xlabel.get_window_extent(renderer).transformed(to_fig).y0
            if y0 < margin:
                bottom += margin - y0
        ylabel = getattr(self, "_shared_ylabel", None)
        if ylabel is not None:
            x0 = ylabel.get_window_extent(renderer).transformed(to_fig).x0
            if x0 < margin:
                left += margin - x0
        if bottom != params.bottom or left != params.left:
            self.fig.subplots_adjust(bottom=bottom, left=left)

    def add_colorbar(
        self, zlabel, zticks=None, zformat=1, zlabelpad=17, cbar=None, **kwargs
    ):
        """Add a colorbar to the figure.

        Args:
            zlabel: Label for the colorbar axis.
            zticks: Tick positions on the colorbar.
            zformat: Decimal format for colorbar tick labels.
            zlabelpad: Label padding for the colorbar.
            cbar: Optional pre-existing ScalarMappable; uses self.colorFig if None.
        """
        if cbar == None:
            cfig = self.colorFig
        else:
            cfig = cbar
        self.fig.subplots_adjust(right=0.85)

        cbar_ax = self.fig.add_axes([0.855, 0.125, 0.025, 0.75])
        cbar = self.fig.colorbar(
            cfig,
            cax=cbar_ax,
        )
        if zticks is not None:
            if hasattr(self, "digitized") and self.digitized:
                cbar.set_ticks(list(range(len(zticks))))
            else:
                cbar.set_ticks(zticks)
            cbar.set_ticklabels(self.format_ticks(zticks, zformat))
        # without zticks matplotlib's automatic colorbar ticks are kept
        zlabel = self._resolve_auto_label(zlabel, "z")
        cbar.set_label(zlabel, rotation=-90, labelpad=zlabelpad)
        if self.data_storage is not None:
            self.data_storage.update_labels(zlabel=zlabel)

    def _record_subplot_legend_labels(self, labels):
        """Remember labels already shown in a per-subplot legend."""
        for label in labels:
            if label and label not in self._subplot_legend_labels:
                self._subplot_legend_labels.append(label)

    def clear_subplot_legend_labels(self):
        """Forget all labels recorded from per-subplot legends.

        Call this if a later :meth:`add_shared_legend` should show entries that
        were already drawn in a subplot legend.
        """
        self._subplot_legend_labels = []

    def add_legend(
        self,
        loc="best",
        fontsize=9,
        ax_idx=-1,
        bbox_to_anchor=None,
        ncol=1,
        handlelength=1.2,
        reverse_legend=False,
        x_offset=0,
        y_offset=0,
        track_labels=True,
        **kwargs,
    ):
        """Add a legend to the figure.

        Args:
            loc: Legend location string. One of ``best``, ``upper right``,
                ``upper left``, ``lower left``, ``lower right``, ``right``,
                ``center left``, ``center right``, ``lower center``,
                ``upper center``, ``center``, ``top``, ``bottom``, or
                ``right``. The special values ``top``, ``bottom``, and
                ``right`` place the legend outside the axes area.
            fontsize: Legend font size.
            ax_idx: Axis index to attach the legend to.
            bbox_to_anchor: Bounding box anchor for legend positioning.
            ncol: Number of legend columns.
            handlelength: Length of the legend handles (in font-size units).
            reverse_legend: If True, reverse the order of legend entries.
            x_offset: Horizontal offset applied to the default legend anchor
                for ``top``, ``bottom``, and ``right`` placements.
            y_offset: Vertical offset applied to the default legend anchor
                for ``top``, ``bottom``, and ``right`` placements.
            track_labels: If True, record the labels shown here so that a later
                :meth:`add_shared_legend` call can omit them and avoid showing
                the same entry twice.
        """
        handles, labels = self.get_axis(ax_idx).get_legend_handles_labels()
        if self._legend_proxies:
            proxy_handles, proxy_labels = zip(
                *((p, p.get_label()) for p in self._legend_proxies)
            )
            handles = list(handles) + list(proxy_handles)
            labels = list(labels) + list(proxy_labels)
        if reverse_legend:
            handles, labels = handles[::-1], labels[::-1]

        if track_labels:
            self._record_subplot_legend_labels(labels)

        ax = self.get_axis(ax_idx)
        loc_map = {
            "top": ("upper center", (0.5 + x_offset, 1.02 + y_offset)),
            "bottom": ("lower center", (0.5 + x_offset, -0.02 + y_offset)),
            "right": ("center left", (1.02 + x_offset, 0.5 + y_offset)),
        }

        legend_kwargs = dict(
            frameon=False,
            ncol=ncol,
            prop={"size": fontsize},
            labelspacing=0.2,
            columnspacing=0.4,
            handlelength=handlelength,
            handleheight=1,
        )
        if loc in loc_map:
            mpl_loc, default_anchor = loc_map[loc]
            anchor = bbox_to_anchor if bbox_to_anchor is not None else default_anchor
            legend_kwargs.update(loc=mpl_loc, bbox_to_anchor=anchor)
            legend_kwargs.update(kwargs)
            self.fig.legend(handles, labels, **legend_kwargs)
        else:
            legend_kwargs.update(loc=loc, bbox_to_anchor=bbox_to_anchor)
            legend_kwargs.update(kwargs)
            ax.legend(handles, labels, **legend_kwargs)

    def add_shared_legend(
        self,
        loc="top",
        fontsize=9,
        ncol=None,
        bbox_to_anchor=None,
        deduplicate=True,
        reverse_legend=False,
        ax_indices=None,
        y_offset=0,
        x_offset=0,
        exclude_subplot_labels=True,
        **kwargs,
    ):
        """Add a figure-level legend shared across multiple subplots.

        Args:
            loc: Shared legend placement key. One of ``top``, ``bottom``,
                ``right``, or any matplotlib legend location string.
            fontsize: Legend font size.
            ncol: Number of legend columns. Defaults to number of labels.
            bbox_to_anchor: Explicit legend anchor override.
            deduplicate: If True, remove duplicate labels while preserving
                insertion order.
            reverse_legend: If True, reverse final legend order.
            ax_indices: Optional iterable of axis indices to include.
            x_offset: Horizontal offset applied to the default legend anchor
                for ``top``, ``bottom``, and ``right`` placements.
            y_offset: Vertical offset applied to the default legend anchor
                for ``top``, ``bottom``, and ``right`` placements.
            exclude_subplot_labels: If True, omit entries already shown by a
                previous :meth:`add_legend` call, so a label does not appear in
                both a subplot legend and the shared legend.

        Returns:
            The created matplotlib Legend instance, or None if no entries
            remain to show.
        """
        if ax_indices is None:
            axes = list(self._iter_axes())
        else:
            axes = [self.get_axis(ax_idx) for ax_idx in ax_indices]

        handles = []
        labels = []
        for axis in axes:
            axis_handles, axis_labels = axis.get_legend_handles_labels()
            handles.extend(axis_handles)
            labels.extend(axis_labels)

        if self._legend_proxies:
            proxy_handles, proxy_labels = zip(
                *((p, p.get_label()) for p in self._legend_proxies)
            )
            handles.extend(proxy_handles)
            labels.extend(proxy_labels)

        if deduplicate:
            unique_handles = []
            unique_labels = []
            seen = set()
            for handle, label in zip(handles, labels):
                if label not in seen and label != "":
                    seen.add(label)
                    unique_handles.append(handle)
                    unique_labels.append(label)
            handles, labels = unique_handles, unique_labels

        if exclude_subplot_labels and self._subplot_legend_labels:
            already_shown = set(self._subplot_legend_labels)
            kept = [
                (handle, label)
                for handle, label in zip(handles, labels)
                if label not in already_shown
            ]
            if kept:
                handles, labels = [list(item) for item in zip(*kept)]
            else:
                handles, labels = [], []

        if not labels:
            _logger.warning(
                "No legend entries remain for the shared legend; all labels are "
                "already shown in subplot legends. Pass "
                "exclude_subplot_labels=False to show them anyway."
            )
            return None

        if reverse_legend:
            handles, labels = handles[::-1], labels[::-1]

        if ncol is None:
            ncol = max(1, len(labels))

        loc_map = {
            "top": ("upper center", (0.5 + x_offset, 1.02 + y_offset)),
            "bottom": ("lower center", (0.5 + x_offset, -0.02 + y_offset)),
            "right": ("center left", (1.02 + x_offset, 0.5 + y_offset)),
        }

        if loc in loc_map:
            mpl_loc, default_anchor = loc_map[loc]
            anchor = bbox_to_anchor if bbox_to_anchor is not None else default_anchor
        else:
            mpl_loc = loc
            anchor = bbox_to_anchor
        legend_kwargs = dict(
            frameon=False,
            loc=mpl_loc,
            ncol=ncol,
            prop={"size": fontsize},
            labelspacing=0.2,
            columnspacing=0.8,
            handlelength=1,
            handleheight=1,
            bbox_to_anchor=anchor,
        )
        # extra matplotlib legend options override the defaults
        legend_kwargs.update(kwargs)
        legend = self.fig.legend(handles, labels, **legend_kwargs)

        if loc == "top" and bbox_to_anchor is None:
            self._auto_adjust_top_shared_legend(
                legend, x_offset=x_offset, y_offset=y_offset
            )

        return legend

    def _auto_adjust_top_shared_legend(
        self, legend, gap=0.01, max_top=0.995, x_offset=0, y_offset=0
    ):
        """Place top shared legend close to panels, adjusting top margin if needed."""
        self.fig.canvas.draw()
        renderer = self.fig.canvas.get_renderer()
        legend_bbox = legend.get_window_extent(renderer=renderer).transformed(
            self.fig.transFigure.inverted()
        )
        legend_height = legend_bbox.height

        panel_top = max(axis.get_position().y1 for axis in self._iter_axes())
        max_panel_top = max_top - (legend_height + gap)

        if panel_top > max_panel_top:
            self.fig.subplots_adjust(top=max_panel_top)
            self.fig.canvas.draw()
            panel_top = max(axis.get_position().y1 for axis in self._iter_axes())

        target_anchor_y = panel_top + gap + legend_height + y_offset
        legend.set_bbox_to_anchor(
            (0.5 + x_offset, target_anchor_y), transform=self.fig.transFigure
        )
        self.fig.canvas.draw()

        # Renderers can slightly shift legend extents; correct once so the
        # legend remains above the panel with the requested gap.
        corrected_bbox = legend.get_window_extent(
            renderer=self.fig.canvas.get_renderer()
        ).transformed(self.fig.transFigure.inverted())
        current_panel_top = max(axis.get_position().y1 for axis in self._iter_axes())
        current_gap = corrected_bbox.y0 - current_panel_top
        if current_gap < gap:
            desired_panel_top = corrected_bbox.y0 - gap
            self.fig.subplots_adjust(
                top=max(0.1, min(desired_panel_top, self.fig.subplotpars.top))
            )

    def get_axis(self, idx):
        """Return the matplotlib axes object for the given index.

        Args:
            idx: Integer axis index or (row, col) tuple.

        Returns:
            Matplotlib Axes object.
        """
        norm_idx = self._normalize_ax_idx(idx)
        if hasattr(norm_idx, "plot"):
            return norm_idx
        if self.idx_totals[0] > 1 and self.idx_totals[1] > 1:
            return self.ax[norm_idx[0], norm_idx[1]]
        else:
            return self.ax[norm_idx]

    def remove_ticks(self, ax_idx=0, y_axis=None, x_axis=None):
        """Hide tick marks and labels for the specified axes.

        Args:
            ax_idx: Axis index.
            y_axis: If True, hide y-axis ticks and labels.
            x_axis: If True, hide x-axis ticks and labels.
        """
        if y_axis is True:
            self.get_axis(ax_idx).axes.yaxis.set_visible(False)
        if x_axis is True:
            self.get_axis(ax_idx).axes.xaxis.set_visible(False)

    def format_value(self, value, decimals):
        """Format a numeric value to the specified number of decimal places.

        Args:
            value: Numeric value to format.
            decimals: Number of decimal places (0 returns integer string).

        Returns:
            Formatted string representation.
        """
        if decimals == 0:
            return str(int(round(value, 0)))
        else:
            return str(round(value, decimals))

    def format_ticks(self, ticks, decimals):
        """Format a list of tick values to the specified decimal places.

        Args:
            ticks: List of numeric tick values.
            decimals: Number of decimal places for formatting.

        Returns:
            List of formatted tick label strings.
        """
        return [self.format_value(tick, decimals) for tick in ticks]

    def save_fig(self, name="output_fig", save_jpg=True, save_svg=True):
        """Save the figure as both JPG and SVG files.

        Args:
            name: Output file path without extension.
        """
        if name.endswith(".jpg") or name.endswith(".svg") or name.endswith(".png"):
            self.fig.savefig(name, dpi=300, bbox_inches="tight", pad_inches=0.1)
        else:
            if save_jpg:
                self.fig.savefig(
                    name + ".jpg", dpi=300, bbox_inches="tight", pad_inches=0.1
                )
            if save_svg:
                self.fig.savefig(
                    name + ".svg", dpi=300, bbox_inches="tight", pad_inches=0.1
                )

    def save(
        self,
        save_location=None,
        file_name=None,
        figure_description=None,
        data=None,
        save_data=None,
    ):
        """Save the figure and optionally export plotted data to CSV.

        Args:
            save_location: Override directory path for saving.
            file_name: Override file name for saving.
            figure_description: Override description for CSV export.
            data: If provided, save this data directly instead of plotted data.
            save_data: Local override for exporting plotted data to CSV.
                If *True*, data is exported regardless of the instance
                setting.  If *False*, data export is skipped.  If *None*
                (default), falls back to ``self.save_data``.
        """
        if save_location is not None:
            self.save_location = save_location
        if file_name is not None:
            self.file_name = file_name
        if figure_description is not None:
            self.figure_description = figure_description
        self.save_fig(os.path.join(self.save_location, self.file_name))
        should_save = save_data if save_data is not None else self.save_data
        if should_save and self.data_storage is not None:
            self.data_storage.save(os.path.join(self.save_location, self.file_name))
        if data is not None:
            self.save_csv(os.path.join(self.save_location, self.file_name), data)

    def show(self):
        """Display the figure in an interactive window."""
        plt.show()

    def close(self):
        """Close this generator's figure and release its resources."""
        plt.close(self.fig)

    def set_default_figure_settings(
        self, font_size=10, label_size=12, svg_font_setting="none"
    ):
        """Configure global matplotlib font, label, math text, and SVG settings.

        Sets font family to serif/Arial, configures label sizes, enables regular
        math text rendering, and sets SVG font type.

        Args:
            font_size: Base font size for text elements.
            label_size: Font size for axis labels.
            svg_font_setting: SVG font type setting ('none' or 'path').
        """
        default_font = {
            "family": "serif",
            "serif": "Arial",
            "weight": "normal",
            "size": font_size,
        }
        default_label_size = {
            "labelsize": label_size,
        }

        matplotlib.rc("font", **default_font)
        matplotlib.rc("axes", **default_label_size)

        default_math_text = {"mathtext.default": "regular"}
        plt.rcParams.update(default_math_text)
        plt.rcParams.update({"svg.fonttype": svg_font_setting})

    def remove_math_text(self, string):
        """Strip matplotlib math-text delimiters from a string, preserving literal dollars.

        Args:
            string: Input string potentially containing '$' delimiters.

        Returns:
            Cleaned string with math-text delimiters removed.
        """
        replaceUSD = False
        if r"\$" in string:
            string = string.replace(r"\$", "USD")
            replaceUSD = True
        if "$" in string:
            string = string.replace("$", "")
        if replaceUSD:
            string = string.replace("USD", "$")
        return string

    def save_csv(self, file_name, data):
        """Write data rows to a CSV file.

        Args:
            file_name: Output file path (.csv extension added if missing).
            data: List of rows, where each row is a list of values.
        """
        if not file_name.endswith(".csv"):
            file_name += ".csv"
        save_name = file_name
        with open(save_name, "w", newline="") as csvfile:
            spamwriter = csv.writer(csvfile, delimiter=",")
            for k in data:
                spamwriter.writerow(k)
