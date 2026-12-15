import pytest
import os
import csv
import numpy as np
from psPlotKit.data_manager.ps_data_manager import PsDataManager
from psPlotKit.data_manager.ps_data import PsData
from psPlotKit.data_manager.ps_data_exporter import PsDataExporter

__author__ = "Alexander V. Dudchenko"

_this_file_path = os.path.dirname(os.path.abspath(__file__))
_test_file = os.path.join(_this_file_path, "multi_dir_test.h5")
_test_single_file = os.path.join(_this_file_path, "single_dir_test.h5")


# ---------- fixtures ----------


@pytest.fixture
def single_dir_dm():
    """PsDataManager with single-directory data loaded."""
    dm = PsDataManager(_test_single_file)
    dm.register_data_key("output_c", "LCOW")
    dm.register_data_key("output_c", "LCOW2")
    dm.load_data()
    return dm


@pytest.fixture
def multi_dir_dm():
    """PsDataManager with multi-directory data loaded."""
    dm = PsDataManager(_test_file)
    dm.register_data_key("LCOW", "LCOW")
    dm.load_data()
    return dm


@pytest.fixture
def manual_single_dm():
    """Manually constructed single-directory PsDataManager."""
    dm = PsDataManager()
    dm.PsDataImportInstances = []
    dm.add_data(
        "dir_a",
        "metric_1",
        PsData("metric_1", "test", [1.0, 2.0, 3.0], import_units="m"),
    )
    dm.add_data(
        "dir_a",
        "metric_2",
        PsData("metric_2", "test", [4.0, 5.0, 6.0], import_units="kg"),
    )
    return dm


@pytest.fixture
def manual_multi_dm():
    """Manually constructed multi-directory PsDataManager."""
    dm = PsDataManager()
    dm.PsDataImportInstances = []
    dm.add_data(
        "dir_a",
        "metric_1",
        PsData("metric_1", "test", [1.0, 2.0, 3.0], import_units="m"),
    )
    dm.add_data(
        "dir_a",
        "metric_2",
        PsData("metric_2", "test", [4.0, 5.0, 6.0], import_units="kg"),
    )
    dm.add_data(
        "dir_b",
        "metric_1",
        PsData("metric_1", "test", [7.0, 8.0], import_units="m"),
    )
    dm.add_data(
        "dir_b",
        "metric_2",
        PsData("metric_2", "test", [9.0, 10.0], import_units="kg"),
    )
    return dm


# ---------- single directory export ----------


class TestSingleDirectoryExport:
    def test_export_creates_csv_file(self, manual_single_dm, tmp_path):
        save_path = str(tmp_path / "output.csv")
        exporter = PsDataExporter(manual_single_dm, save_path)
        written = exporter.export()

        assert len(written) == 1
        assert os.path.exists(written[0])

    def test_export_appends_csv_extension(self, manual_single_dm, tmp_path):
        save_path = str(tmp_path / "output")
        exporter = PsDataExporter(manual_single_dm, save_path)
        written = exporter.export()

        assert written[0].endswith(".csv")

    def test_export_headers_contain_label_and_units(self, manual_single_dm, tmp_path):
        save_path = str(tmp_path / "output.csv")
        exporter = PsDataExporter(manual_single_dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert len(headers) == 2
        assert "metric_1" in headers[0]
        assert "m" in headers[0]
        assert "metric_2" in headers[1]
        assert "kg" in headers[1]

    def test_export_data_values_correct(self, manual_single_dm, tmp_path):
        save_path = str(tmp_path / "results.csv")
        exporter = PsDataExporter(manual_single_dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)
            rows = list(reader)

        assert len(rows) == 3
        assert float(rows[0][0]) == pytest.approx(1.0)
        assert float(rows[2][1]) == pytest.approx(6.0)

    def test_export_with_real_h5_single_dir(self, single_dir_dm, tmp_path):
        save_path = str(tmp_path / "single_dir.csv")
        exporter = PsDataExporter(single_dir_dm, save_path)
        written = exporter.export()

        assert len(written) == 1
        assert os.path.exists(written[0])

        with open(written[0], "r") as f:
            reader = csv.reader(f)
            headers = next(reader)
            rows = list(reader)

        assert len(headers) >= 2
        assert len(rows) > 0


# ---------- multi-directory export ----------


class TestMultiDirectoryExport:
    def test_export_creates_folder_and_files(self, manual_multi_dm, tmp_path):
        save_folder = str(tmp_path / "export_folder")
        exporter = PsDataExporter(manual_multi_dm, save_folder)
        written = exporter.export()

        assert os.path.isdir(save_folder)
        assert len(written) == 2
        for path in written:
            assert os.path.exists(path)
            assert path.endswith(".csv")

    def test_export_each_file_has_correct_data(self, manual_multi_dm, tmp_path):
        save_folder = str(tmp_path / "export_folder")
        exporter = PsDataExporter(manual_multi_dm, save_folder)
        written = exporter.export()

        # Find the file for dir_a (should have 3 rows) and dir_b (should have 2 rows)
        for path in written:
            with open(path, "r") as f:
                reader = csv.reader(f)
                headers = next(reader)
                rows = list(reader)

            assert len(headers) == 2
            if "dir_a" in path:
                assert len(rows) == 3
            elif "dir_b" in path:
                assert len(rows) == 2

    def test_export_with_real_h5_multi_dir(self, multi_dir_dm, tmp_path):
        save_folder = str(tmp_path / "multi_export")
        exporter = PsDataExporter(multi_dir_dm, save_folder)
        written = exporter.export()

        assert len(written) > 0
        for path in written:
            assert os.path.exists(path)


# ---------- edge cases ----------


class TestEdgeCases:
    def test_empty_manager_returns_empty(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        save_path = str(tmp_path / "empty.csv")
        exporter = PsDataExporter(dm, save_path)
        written = exporter.export()

        assert written == []

    def test_nan_values_exported_as_empty(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "with_nan",
            PsData("with_nan", "test", [1.0, np.nan, 3.0]),
        )
        save_path = str(tmp_path / "nan_test.csv")
        exporter = PsDataExporter(dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            next(reader)  # skip header
            rows = list(reader)

        assert rows[1][0] == ""  # NaN → empty string

    def test_uneven_array_lengths_padded(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "short",
            PsData("short", "test", [1.0, 2.0]),
        )
        dm.add_data(
            "dir_a",
            "long",
            PsData("long", "test", [10.0, 20.0, 30.0, 40.0]),
        )
        save_path = str(tmp_path / "uneven.csv")
        exporter = PsDataExporter(dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            next(reader)
            rows = list(reader)

        assert len(rows) == 4
        # Row index 2 should have empty for short column
        assert rows[2][0] == ""
        assert float(rows[2][1]) == pytest.approx(30.0)

    def test_dimensionless_units_no_parentheses(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "ratio",
            PsData("ratio", "test", [0.5, 0.6]),
        )
        save_path = str(tmp_path / "dimensionless.csv")
        exporter = PsDataExporter(dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        # Dimensionless data should not have "(units)" in header
        assert "(" not in headers[0]


class TestUnitFormattingCleanup:
    def test_latex_dollar_sign_exported_as_plain_dollar(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "LCOW",
            PsData("LCOW", "test", [1.0, 2.0], import_units="USD/m**3"),
        )
        save_path = str(tmp_path / "lcow.csv")
        exporter = PsDataExporter(dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header = next(reader)[0]

        assert "LCOW" in header
        assert "$/m^3" in header
        assert "$\\$$" not in header
        assert "${" not in header

    def test_latex_cleanup_for_kusd_and_musd(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "capex_k",
            PsData("capex_k", "test", [1.0], import_units="kUSD/m**3"),
        )
        dm.add_data(
            "dir_a",
            "capex_M",
            PsData("capex_M", "test", [1.0], import_units="MUSD/m**3"),
        )
        save_path = str(tmp_path / "capex.csv")
        exporter = PsDataExporter(dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert "k$/m^3" in headers[0]
        assert "M$/m^3" in headers[1]

    def test_plain_units_passthrough_unchanged(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "metric_1",
            PsData("metric_1", "test", [1.0, 2.0, 3.0], import_units="m"),
        )
        save_path = str(tmp_path / "plain.csv")
        exporter = PsDataExporter(dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header = next(reader)[0]

        assert "metric_1 (m)" == header

    def test_cleanup_multi_row_header_for_tuple_keys(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            ("costing", "LCOW"),
            PsData("LCOW", "test", [1.0], import_units="USD/m**3"),
        )
        save_path = str(tmp_path / "multirow.csv")
        exporter = PsDataExporter(dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header_rows = [next(reader) for _ in range(2)]

        assert header_rows[0] == ["costing"]
        assert "LCOW" in header_rows[1][0]
        assert "$/m^3" in header_rows[1][0]
        assert "$\\$$" not in header_rows[1][0]


class TestSkipZeroData:
    def test_zero_column_skipped_when_enabled(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "nonzero",
            PsData("nonzero", "test", [1.0, 2.0, 3.0]),
        )
        dm.add_data(
            "dir_a",
            "all_zero",
            PsData("all_zero", "test", [0.0, 0.0, 0.0]),
        )
        save_path = str(tmp_path / "skip_zero.csv")
        exporter = PsDataExporter(dm, save_path, skip_zero_data=True)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert len(headers) == 1
        assert "nonzero" in headers[0]
        assert "all_zero" not in headers[0]

    def test_zero_column_kept_when_disabled(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "nonzero",
            PsData("nonzero", "test", [1.0, 2.0, 3.0]),
        )
        dm.add_data(
            "dir_a",
            "all_zero",
            PsData("all_zero", "test", [0.0, 0.0, 0.0]),
        )
        save_path = str(tmp_path / "keep_zero.csv")
        exporter = PsDataExporter(dm, save_path, skip_zero_data=False)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert len(headers) == 2
        assert "all_zero" in headers[1]

    def test_single_zero_value_skipped(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "scalar_zero",
            PsData("scalar_zero", "test", [0.0]),
        )
        save_path = str(tmp_path / "scalar_zero.csv")
        exporter = PsDataExporter(dm, save_path, skip_zero_data=True)
        written = exporter.export()

        assert written == []
        assert not os.path.exists(save_path)

    def test_mixed_zero_and_nonzero_keeps_nonzero(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "mixed",
            PsData("mixed", "test", [0.0, 1.0, 0.0]),
        )
        save_path = str(tmp_path / "mixed.csv")
        exporter = PsDataExporter(dm, save_path, skip_zero_data=True)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert "mixed" in headers[0]

    def test_skip_zero_data_via_manager_method(self, tmp_path):
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "nonzero",
            PsData("nonzero", "test", [1.0, 2.0]),
        )
        dm.add_data(
            "dir_a",
            "all_zero",
            PsData("all_zero", "test", [0.0, 0.0]),
        )
        save_path = str(tmp_path / "manager_skip_zero.csv")
        written = dm.export_data_to_csv(save_path, skip_zero_data=True)

        with open(written[0], "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert len(headers) == 1
        assert "nonzero" in headers[0]


# ---------- PsDataManager.export_data_to_csv convenience method ----------


class TestSaveLocationSanitization:
    def test_single_dir_without_csv_gets_extension(self, manual_single_dm, tmp_path):
        """Single-dir export: path without .csv should get .csv appended."""
        save_path = str(tmp_path / "no_extension")
        written = manual_single_dm.export_data_to_csv(save_path)

        assert len(written) == 1
        assert written[0].endswith(".csv")
        assert os.path.isfile(written[0])

    def test_single_dir_with_csv_keeps_extension(self, manual_single_dm, tmp_path):
        """Single-dir export: path already ending in .csv stays the same."""
        save_path = str(tmp_path / "with_ext.csv")
        written = manual_single_dm.export_data_to_csv(save_path)

        assert len(written) == 1
        assert written[0] == save_path
        assert os.path.isfile(written[0])

    def test_multi_dir_with_csv_strips_extension(self, manual_multi_dm, tmp_path):
        """Multi-dir export: if user passes 'output.csv', folder should be
        'output' (not 'output.csv/')."""
        save_path = str(tmp_path / "multi_output.csv")
        written = manual_multi_dm.export_data_to_csv(save_path)

        expected_folder = str(tmp_path / "multi_output")
        assert os.path.isdir(expected_folder)
        assert not os.path.exists(save_path)  # no file called multi_output.csv
        for path in written:
            assert os.path.exists(path)
            assert expected_folder in path

    def test_multi_dir_without_csv_uses_as_folder(self, manual_multi_dm, tmp_path):
        """Multi-dir export: path without .csv is used directly as folder."""
        save_folder = str(tmp_path / "plain_folder")
        written = manual_multi_dm.export_data_to_csv(save_folder)

        assert os.path.isdir(save_folder)
        assert len(written) == 2
        for path in written:
            assert save_folder in path


class TestExportDataToCsvMethod:
    def test_single_dir_via_manager(self, single_dir_dm, tmp_path):
        save_path = str(tmp_path / "from_manager.csv")
        written = single_dir_dm.export_data_to_csv(save_path)

        assert len(written) == 1
        assert os.path.exists(written[0])

        with open(written[0], "r") as f:
            reader = csv.reader(f)
            headers = next(reader)
            rows = list(reader)

        assert len(headers) >= 2
        assert len(rows) > 0

    def test_multi_dir_via_manager(self, multi_dir_dm, tmp_path):
        save_folder = str(tmp_path / "manager_export")
        written = multi_dir_dm.export_data_to_csv(save_folder)

        assert os.path.isdir(save_folder)
        assert len(written) > 1
        for path in written:
            assert os.path.exists(path)

    def test_manual_single_via_manager(self, manual_single_dm, tmp_path):
        save_path = str(tmp_path / "manual.csv")
        written = manual_single_dm.export_data_to_csv(save_path)

        assert len(written) == 1
        with open(written[0], "r") as f:
            reader = csv.reader(f)
            headers = next(reader)
            rows = list(reader)

        assert len(headers) == 2
        assert len(rows) == 3
        assert float(rows[0][0]) == pytest.approx(1.0)


class TestFirstKeyParameter:
    def test_first_key_places_column_first_single_dir(self, manual_single_dm, tmp_path):
        save_path = str(tmp_path / "first_key.csv")
        exporter = PsDataExporter(manual_single_dm, save_path, first_key="metric_2")
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert "metric_2" in headers[0]
        assert "metric_1" in headers[1]

    def test_first_key_places_column_first_multi_dir(self, manual_multi_dm, tmp_path):
        save_folder = str(tmp_path / "first_key_export")
        exporter = PsDataExporter(manual_multi_dm, save_folder, first_key="metric_2")
        written = exporter.export()

        for path in written:
            with open(path, "r") as f:
                reader = csv.reader(f)
                headers = next(reader)
            assert "metric_2" in headers[0]

    def test_first_key_not_found_logs_warning(self, manual_single_dm, tmp_path):
        save_path = str(tmp_path / "missing_key.csv")
        exporter = PsDataExporter(manual_single_dm, save_path, first_key="nonexistent")
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert len(headers) == 2
        assert "metric_1" in headers[0]

    def test_first_key_via_manager_method(self, manual_single_dm, tmp_path):
        save_path = str(tmp_path / "manager_first_key.csv")
        written = manual_single_dm.export_data_to_csv(save_path, first_key="metric_2")

        with open(written[0], "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert "metric_2" in headers[0]


class TestNestedTupleProcessing:
    def test_nested_tuple_keys_flattened_in_header(self, tmp_path):
        """Nested tuple keys are flattened for multi-row headers."""
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            ("costing", ("stage 1", "pump"), "LCOW"),
            PsData(("costing", ("stage 1", "pump"), "LCOW"), "test", [150.0]),
        )
        dm.add_data(
            "dir_a",
            "simple_key",
            PsData("Simple", "test", [50.0]),
        )

        save_path = str(tmp_path / "nested.csv")
        exporter = PsDataExporter(dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header_rows = [next(reader) for _ in range(4)]

        assert len(header_rows) == 4
        assert header_rows[0] == ["costing", ""]
        assert header_rows[1] == ["stage 1", ""]
        assert header_rows[2] == ["pump", ""]
        assert "LCOW" in header_rows[3][0] and "Simple" in header_rows[3][1]

    def test_nested_tuple_key_matching_in_export_keys(self, tmp_path):
        """export_keys matches elements within nested tuples."""
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            ("costing", ("stage 1", "pump"), "LCOW"),
            PsData("pump LCOW", "test", [150.0]),
        )
        dm.add_data(
            "dir_a",
            ("data", ("stage 2", "other"), "value"),
            PsData("other value", "test", [200.0]),
        )

        save_path = str(tmp_path / "nested_filter.csv")
        exporter = PsDataExporter(dm, save_path, export_keys=["stage 1"])
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header_rows = [next(reader) for _ in range(4)]

        assert len(header_rows[3]) == 1
        assert "LCOW" in header_rows[3][0]


class TestKeyFiltering:
    def test_export_keys_filters_by_partial_match(self, tmp_path):
        """export_keys filters keys by partial match (tuple elements)."""
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "water_recovery",
            PsData("Water recovery", "test", [0.85]),
        )
        dm.add_data(
            "dir_a",
            ("costing", "pump"),
            PsData("pump", "test", [100.0]),
        )
        dm.add_data(
            "dir_a",
            ("data_a", "data_b"),
            PsData("data_b", "test", [200.0]),
        )

        save_path = str(tmp_path / "filtered.csv")
        exporter = PsDataExporter(
            dm, save_path, export_keys=["water_recovery", "costing"]
        )
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header_rows = [next(reader) for _ in range(2)]

        assert len(header_rows[1]) == 2
        assert "Water recovery" in header_rows[1][0]
        assert "pump" in header_rows[1][1]

    def test_exact_keys_filters_by_exact_match(self, tmp_path):
        """exact_keys filters keys by exact match only."""
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "water_recovery",
            PsData("Water recovery", "test", [0.85]),
        )
        dm.add_data(
            "dir_a",
            ("costing", "pump"),
            PsData("pump", "test", [100.0]),
        )
        dm.add_data(
            "dir_a",
            ("data_a", "data_b"),
            PsData("data_b", "test", [200.0]),
        )

        save_path = str(tmp_path / "exact.csv")
        exporter = PsDataExporter(
            dm, save_path, exact_keys=["water_recovery", ("costing", "pump")]
        )
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header_rows = [next(reader) for _ in range(2)]

        assert len(header_rows[1]) == 2
        assert "Water recovery" in header_rows[1][0]
        assert "pump" in header_rows[1][1]

    def test_exact_keys_takes_precedence_over_export_keys(self, tmp_path):
        """exact_keys takes precedence over export_keys."""
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            "key_a",
            PsData("Key A", "test", [1.0]),
        )
        dm.add_data(
            "dir_a",
            ("costing", "pump"),
            PsData("pump", "test", [100.0]),
        )

        save_path = str(tmp_path / "precedence.csv")
        exporter = PsDataExporter(
            dm, save_path, export_keys=["key_a"], exact_keys=[("costing", "pump")]
        )
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header_rows = [next(reader) for _ in range(2)]

        assert len(header_rows[1]) == 1
        assert "pump" in header_rows[1][0]

    def test_no_filter_exports_all_non_internal_keys(self, manual_single_dm, tmp_path):
        """Without filter, all non-internal keys are exported."""
        save_path = str(tmp_path / "no_filter.csv")
        exporter = PsDataExporter(manual_single_dm, save_path)
        exporter.export()

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            headers = next(reader)

        assert len(headers) == 2

    def test_export_keys_via_manager_method(self, tmp_path):
        """export_data_to_csv on PsDataManager accepts export_keys parameter."""
        dm = PsDataManager()
        dm.PsDataImportInstances = []
        dm.add_data(
            "dir_a",
            ("costing", "pump"),
            PsData("pump", "test", [100.0]),
        )
        dm.add_data(
            "dir_a",
            ("data_a", "data_b"),
            PsData("data_b", "test", [200.0]),
        )

        save_path = str(tmp_path / "via_manager.csv")
        dm.export_data_to_csv(save_path, export_keys=["costing"])

        with open(save_path, "r") as f:
            reader = csv.reader(f)
            header_rows = [next(reader) for _ in range(2)]

        assert len(header_rows[1]) == 1
        assert "pump" in header_rows[1][0]


class TestRefactorPhase3Exporter:
    def test_first_key_keeps_all_matches(self, tmp_path):
        dm = PsDataManager()
        dm.add_data("d", ("cost", "LCOW"), PsData("a", "t", [1.0, 2.0]))
        dm.add_data("d", ("opex", "LCOW"), PsData("b", "t", [3.0, 4.0]))
        dm.add_data("d", "other", PsData("c", "t", [5.0, 6.0]))
        exporter = PsDataExporter(dm, str(tmp_path / "out.csv"), first_key="LCOW")
        reordered = exporter._reorder_with_first([(k[-1], v) for k, v in dm.items()])
        keys = [k for k, _ in reordered]
        assert keys[:2] == [("cost", "LCOW"), ("opex", "LCOW")]
        assert len(keys) == 3

    def test_scalar_data_exports(self, tmp_path):
        dm = PsDataManager()
        dm.add_data("d", "scalar", PsData("s", "t", 5.0))
        exporter = PsDataExporter(dm, str(tmp_path / "out.csv"))
        rows = exporter._build_rows([("scalar", dm[("d", "scalar")])])
        assert rows == [[5.0]]
