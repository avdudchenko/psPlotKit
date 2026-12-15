import copy

from psPlotKit.data_plotter.fig_generator import FigureGenerator
from psPlotKit.util.util_funcs import create_save_location
import numpy as np

__author__ = "Alexander V. Dudchenko "


class BoxPlotter:
    def __init__(
        self, PsData, save_location="", save_folder=None, save_name=None, show_fig=True
    ):
        self.save_location = create_save_location(save_location, save_folder)
        self.show_fig = show_fig
        self.select_data_key_list = []
        self.PsData = PsData
        self.define_line_colors()
        self.line_indexes = {}
        self.line_groups = {}
        self.xunit = None
        self.yunit = None
        self.xdata_label = None
        self.ydata_label = None
        self.save_name = save_name
        self.data_index_to_label = {}

    def _select_data(self, xkeys, ykeys):
        self.PsData.select_data(xkeys, require_all_in_dir=False)
        self.PsData.select_data(ykeys, require_all_in_dir=False, add_to_existing=True)

    def define_line_groups(self, line_groups=None):
        # copy so the caller's dicts are not modified while plotting
        self.line_groups = copy.deepcopy(line_groups) if line_groups else {}
        self.line_indexes = {}

    def define_index_labels(self, index_labels):
        self.data_index_to_label = index_labels

    def specify_line_colors(self, line_colors):
        self.line_indexes = {}
        for l in line_colors:
            self.line_indexes[l] = {"idx": line_colors[l], "auto": False}

    def _get_color(self, label, single_group=False):
        if isinstance(self.line_colors, dict):
            return self.line_colors[label]
        else:
            idx = None
            for key in label:
                if key in self.line_indexes:
                    idx = self.line_indexes[key]["idx"]
                    break
            if idx == None:
                # _logger.info("Did not find line color group")
                if single_group:
                    auto_label = "single_group"
                else:
                    auto_label = "auto_{}".format(label)

                if auto_label in self.line_indexes:
                    self.line_indexes[auto_label]["idx"] += 1
                    idx = self.line_indexes[auto_label]["idx"]

                else:
                    idx = 0
                    self.line_indexes[auto_label] = {"idx": 0}
            if isinstance(idx, int):
                color = self.line_colors[idx % len(self.line_colors)]
            else:
                color = idx
            return color

    def define_line_colors(self, line_color_list=None):
        if line_color_list is None:
            self.line_colors = [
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
            ]
        else:
            self.line_colors = line_color_list

    def _get_axis_label(self, label, units):
        return "{} ({})".format(label, units)

    @staticmethod
    def _key_elements(key):
        """All labels in a data key, including those inside tuple directory
        labels such as ``("erd_type", "pressure_exchanger")``."""
        if not isinstance(key, tuple):
            return {key}
        elements = set()
        for k in key:
            if isinstance(k, tuple):
                elements.update(k)
            elements.add(k)
        return elements

    @staticmethod
    def _data_key(key):
        return key[-1] if isinstance(key, tuple) else key

    def _get_ydata(self, selected_keys, ydata):
        """Keys whose data key is ``ydata``. A list/tuple ``ydata`` instead
        selects keys that contain every one of its labels (exact match)."""
        ykey_data = []
        for skey in selected_keys:
            if self._test_key_in_key(ydata, skey, data_key_only=True):
                ykey_data.append(skey)
        return ykey_data

    def _replace_key(self, skey, xdata):
        if not isinstance(skey, tuple):
            return xdata
        dir_key = list(skey)
        dir_key[-1] = xdata
        return tuple(dir_key)

    def _test_key_in_key(self, test_key, key, data_key_only=False):
        """Exact label matching (no substrings). A str ``test_key`` matches
        the data key when ``data_key_only`` is set, otherwise any label in
        ``key``; a list/tuple must have every label present in ``key``."""
        if isinstance(test_key, (list, tuple)):
            elements = self._key_elements(key)
            return all(tk in elements for tk in test_key)
        if data_key_only:
            return self._data_key(key) == test_key
        return test_key in self._key_elements(key)

    def _match_index_label(self, skey):
        """Options from ``define_index_labels`` for ``skey``. An entry naming
        the data key wins over one naming another label in the key."""
        matched = None
        for key, opts in self.data_index_to_label.items():
            if self._test_key_in_key(key, skey, data_key_only=True):
                return opts
            if matched is None and self._test_key_in_key(key, skey):
                matched = opts
        return matched

    def _default_label(self, skey, ydata):
        # first label of the key, minus any ydata labels
        sk = skey[0] if isinstance(skey, tuple) else skey
        if not isinstance(sk, tuple):
            return sk
        ylabels = ydata if isinstance(ydata, (list, tuple)) else [ydata]
        label = [s for s in sk if s not in ylabels]
        if len(label) == 1:
            return label[0]
        return " ".join(map(str, label))

    def _get_group_options(self, selected_keys, xdata, ydata):
        self.box_groups = {}
        self.boxes = {}
        self.box_positions = []
        box_index = 0
        for ykey in ydata:
            for skey in self._get_ydata(selected_keys, ykey):
                _label = None
                max_delta = None
                index_opts = self._match_index_label(skey)
                if index_opts is not None:
                    _label = index_opts.get("label")
                    if index_opts.get("position") is not None:
                        box_index = index_opts["position"]
                    if index_opts.get("max_delta") is not None:
                        max_delta = index_opts["max_delta"]
                if _label is None:
                    _label = self._default_label(skey, ydata)

                plot_label = _label
                cur_box = {}
                raw_ydata = self.selected_data[skey]
                raw_xdata = self.selected_data[self._replace_key(skey, xdata)]
                y_vals = np.asarray(raw_ydata.data, dtype=float)
                x_vals = np.asarray(raw_xdata.data, dtype=float)
                finite = np.isfinite(y_vals) & np.isfinite(x_vals)
                y_vals, x_vals = y_vals[finite], x_vals[finite]
                # Read the output (x) at +/- mx of the parameter change (y).
                # Without max_delta, use the smaller sweep extent so both
                # sides are compared at an equal parameter change.
                if max_delta is not None:
                    mx = abs(max_delta)
                else:
                    mx = min(abs(np.min(y_vals)), abs(np.max(y_vals)))
                # np.interp needs increasing sample points
                order = np.argsort(y_vals)
                min_delta, max_delta = np.interp(
                    [-mx, mx], y_vals[order], x_vals[order]
                )
                _order = np.argsort([min_delta, max_delta])
                cur_box["reversed"] = bool(_order[0] > _order[1])
                cur_box["x_pos"] = box_index
                self.box_positions.append(box_index)
                vals = np.array([min_delta, max_delta])[_order]
                cur_box["x_value"] = vals[1] - vals[0]
                cur_box["bottom"] = vals[0]
                cur_box["width"] = 0.9
                if self.xunit is None:
                    self.xunit = raw_xdata.mpl_units
                if self.xdata_label is None:
                    self.xdata_label = raw_xdata.data_label
                if self.yunit is None:
                    self.yunit = raw_ydata.mpl_units
                if self.ydata_label is None:
                    self.ydata_label = raw_ydata.data_label

                if self.line_groups != {}:
                    for g_key in self.line_groups:
                        if self._test_key_in_key(g_key, skey):
                            _label = tuple([g_key, _label])
                            if "color" in self.line_groups[g_key]:
                                cur_box["color"] = self.line_groups[g_key]["color"]
                            else:
                                cur_box["color"] = self._get_color(g_key)
                else:
                    cur_box["color"] = self._get_color(plot_label, single_group=True)
                    if cur_box.get("marker") is None:
                        cur_box["marker"] = "o"
                self.boxes[_label] = cur_box
                box_index += 1

    def plot_tornado_plot(
        self, xdata, ydata, axis_options=None, generate_plot=True, fig_options=None
    ):
        self._select_data(xdata, ydata)
        self.selected_data = self.PsData.get_selected_data()
        self.generate_groups_lines = self._get_group_options(
            self.selected_data.keys(), xdata, ydata
        )
        self.index = 0
        # copy so the caller's dict is not modified; tick labels share it
        self.axis_options = dict(axis_options) if axis_options else {}
        self.axis_ticklabels = self.axis_options
        if self.axis_options.get("xlabel") == None:
            self.axis_options["xlabel"] = self._get_axis_label(
                self.xdata_label, self.xunit
            )

        self.plot_imported_data(fig_options)

        if generate_plot:
            self.generate_figure()

    def plot_imported_data(self, opts):
        opts = dict(opts) if opts else {}
        if "fig_object" in opts:
            self.fig = opts["fig_object"]
            self._owns_fig = False
        else:
            self.fig = FigureGenerator(**opts)
            self.fig.init_figure(**opts)
            self._owns_fig = True

        self.ylabels = []
        idx = len(self.boxes.keys()) - 1
        for box_label, box in self.boxes.items():
            # labels are dict keys, so each one is unique
            self.ylabels.append(box_label)
            box["vertical"] = False
            box["x_pos"] = idx - box["x_pos"]
            self.fig.plot_bar(**box)
        self.axis_ticklabels["yticklabels"] = self.ylabels[::-1]
        self.axis_ticklabels["yticks"] = np.array(self.box_positions) - 0.5

    def generate_figure(self):
        """Apply axis options and tick labels, add the legend, then
        save/show/close (a figure passed in via ``fig_object`` is not closed).
        """
        self.fig.set_axis(**self.axis_options)
        self.fig.set_axis_ticklabels(**self.axis_ticklabels)
        self.fig.add_legend()

        if self.save_name is not None:
            self.fig.save(self.save_location, self.save_name)

        if self.show_fig:
            self.fig.show()

        if getattr(self, "_owns_fig", True):
            self.fig.close()
