import numpy as np
import quantities as qs
from psPlotKit.util import logger
import re
import datetime

__author__ = "Alexander V. Dudchenko "

_logger = logger.define_logger(__name__, "PsData", level="INFO")

# Absolute temperature scales as (scale, offset) such that
# kelvin = value * scale + offset.  quantities treats degC/degF as pure
# scale factors (temperature differences), so absolute conversions between
# these units are handled explicitly.
_TEMPERATURE_SCALES = {
    "K": (1.0, 0.0),
    "degC": (1.0, 273.15),
    "degF": (5.0 / 9.0, 273.15 - 32.0 * 5.0 / 9.0),
}


class CustomUnits:
    def __init__(self):
        self.USD = qs.UnitQuantity("USD")
        self.kUSD = qs.UnitQuantity("kUSD", 1000 * self.USD, symbol="kUSD")
        self.MUSD = qs.UnitQuantity("MUSD", 1e6 * self.USD, symbol="MUSD")
        self.PPM = qs.UnitQuantity("PPM", qs.g / qs.m**3, symbol="PPM")
        self.custom_units = {
            "USD": self.USD,
            "kUSD": self.kUSD,
            "MUSD": self.MUSD,
            "PPM": self.PPM,
        }

    def get_units_dict(self):
        return self.custom_units


class PsData:
    def __init__(
        self,
        data_key,
        data_type,
        data_array,
        import_units="dimensionless",
        feasible_indexes=None,
        units=None,
        assign_units=None,
        conversion_factor=1,
        data_label=None,
        custom_units=None,
        data_directory=None,
        **kwargs,
    ):
        """
        This defines base ps data class and will store raw data and data with units
        conversions will be performed on raw and unit specific data if requested
        access data as follows

        PsData.data - return raw numpy array
        PsData.data_with_units - return np array with units
        PsData.data_feasible - returns only feasible data
        PsData.raw_data_with_units - returns raw data with units

        to convert units
        PsData.convert_units('new_unit')
        to assigne any unit
        PsData.assign_units(new_unit,manual_conversion_factor)
        """
        self._define_custom_units(custom_units)
        self.data_key = data_key
        self.data_type = data_type
        self._convert_iso_to_epoch = False
        self.data_directory = data_directory
        if data_label == None:
            self.data_label = data_key
        else:
            self.data_label = data_label
        # Accept quantities objects directly — extract magnitude and units
        if isinstance(data_array, qs.Quantity):
            import_units = str(data_array.dimensionality)
            data_array = data_array.magnitude
        self.sunits = self._convert_string_unit(import_units)
        self.data_is_numbers = True
        self._original_data = np.array(data_array).copy()
        self._raw_data = self._original_data.copy()
        if self._convert_iso_to_epoch:
            data_array = np.array(self._iso_to_epoch(data_array))
        if isinstance(data_array, list):
            try:
                data_array = np.array(data_array, dtype=float)
            except (ValueError, TypeError):
                data_array = np.array(data_array, dtype=str)
                self.data_is_numbers = False
        elif not isinstance(data_array, np.ndarray):
            # scalars and other array-likes
            data_array = np.asarray(data_array)
        self.raw_data = data_array.copy()
        self.data = data_array.copy()
        self.feasible_indexes = feasible_indexes
        self._assign_units()
        self.key_index = None
        self.key_index_str = None
        if assign_units != None:
            self.assign_units(assign_units, conversion_factor)
        if units != None:
            self.to_units(units)

    def get_data(self, exclude_nan_values=False):
        if exclude_nan_values:
            return self.data[~np.isnan(self.data)]
        else:
            return self.data

    def get_raw_data(self, exclude_nan_values=False):
        if exclude_nan_values:
            return self.raw_data[~np.isnan(self.raw_data)]
        else:
            return self.raw_data

    def get_feasible_data(self):
        if self.feasible_indexes is not None:
            return self.data[self.feasible_indexes]
        else:
            return self.data

    def mask_data(self, user_filter=None, feasible_only=False):
        """will reduce data with provided filter
        user_filter must have a data object, filter_type object, and data_shape object
        e.g.
        user_filter.data - return indexes to use for filter
        user_filter.filter_type - defines type of filtering
        user_filter.data_shape - defines excat shape of input data

        if filter type is not supported or found, skipes filtering without warnings enable debug log to see
        errors"""
        if feasible_only and self.feasible_indexes is not None:
            if self.raw_data.shape == np.shape(self.feasible_indexes):
                self.data = self.raw_data.copy()[self.feasible_indexes]
                self._raw_data = self._original_data.copy()[self.feasible_indexes]
                self._assign_units()
        if user_filter is not None:
            if user_filter.filter_type == "2D":
                self.data = self.raw_data.copy()
                try:
                    self.data = self._take_along(self.data, user_filter.data)
                except (IndexError, ValueError, TypeError) as exc:
                    _logger.debug(
                        "2D filter not applied to {}: {}".format(self.data_key, exc)
                    )

                self._raw_data = self._original_data.copy()
                try:
                    self._raw_data = self._take_along(self._raw_data, user_filter.data)
                except (IndexError, ValueError, TypeError) as exc:
                    _logger.debug(
                        "2D filter not applied to raw {}: {}".format(self.data_key, exc)
                    )
                self._assign_units()
            elif user_filter.filter_type == "1D":
                self.data = self.raw_data.copy()[user_filter.data]
                self._raw_data = self._original_data.copy()[user_filter.data]
                self._assign_units()
            else:
                _logger.debug(
                    "User filter not found type:{} data shape {}".format(
                        user_filter.filter_type,
                        getattr(user_filter, "data_shape", None),
                    )
                )

    def _take_along(self, data, idxs):
        reduced_data = []
        for i, fidx in enumerate(idxs):
            if fidx == fidx:

                dt = data[:, i]
                reduced_data.append(dt[int(fidx)])
            else:
                reduced_data.append(np.nan)
        return np.array(reduced_data)

    def _define_custom_units(self, custom_units=None):
        if custom_units is None:
            custom_units = CustomUnits()
        self.custom_units = custom_units.get_units_dict()

    def _raise_unit_error(self, error, operation, requested_units=None, other=None):
        """Build and raise an enhanced unit error preserving the original type.

        The raised exception keeps the same Python type as *error* so existing
        ``except ValueError`` / ``except LookupError`` blocks continue to work,
        but the message now includes the data_key and data_type so users can
        identify which data triggered the incompatible unit problem.
        """
        msg = "Unit error for data_key={!r}, data_type={!r}. Operation: {}. ".format(
            self.data_key, self.data_type, operation
        )
        if requested_units is not None:
            msg += "Requested units: {!r}. ".format(requested_units)
        if other is not None:
            if isinstance(other, PsData):
                msg += "Other operand: data_key={!r}, data_type={!r}. ".format(
                    other.data_key, other.data_type
                )
            else:
                msg += "Other operand: {!r}. ".format(other)
        msg += "Original error: {}: {}".format(type(error).__name__, error)
        _logger.error(msg)
        raise type(error)(msg) from error

    def _assign_units(self, manual_conversion=1):
        if self.data_is_numbers and manual_conversion != 1:
            # scale raw data too, so masking (which rebuilds data from
            # raw_data) keeps the conversion
            self.data = self.data * manual_conversion
            self.raw_data = self.raw_data * manual_conversion
        qsunits = self._get_qs_unit()
        try:
            self.data_with_units = qs.Quantity(self.data.copy(), qsunits)
            self.raw_data_with_units = qs.Quantity(self.raw_data.copy(), qsunits)
            self.data = self.data_with_units.magnitude
        except (ValueError, LookupError) as e:
            self._raise_unit_error(e, "assign units", requested_units=self.sunits)
        self.set_label()

    def set_label(self, label=None):
        if label != None:
            self.data_label = label
        if "dimensionless" in self.sunits:
            self.mpl_units = "-"
            return
        currency = {"USD": r"$\$$", "kUSD": r"k$\$$", "MUSD": r"M$\$$"}
        uf = self.sunits.split("/")
        for i, u in enumerate(uf):
            if u in currency:
                uf[i] = currency[u]
            elif "**" in u:
                uf[i] = "${}$".format(u.replace("**", "^"))
        self.mpl_units = "/".join(uf)

    def _get_qs_unit(self):
        """Return the custom unit object for custom units, else the unit string.

        Unknown unit strings are resolved (and rejected) by quantities when
        the Quantity is created.
        """
        return self.custom_units.get(self.sunits, self.sunits)

    def _convert_string_unit(self, units):
        if units is None or units == "-":
            return "dimensionless"
        if "isotime" in units:
            _logger.info("Imported ISO time - converted to epoch time in min")
            self._convert_iso_to_epoch = True
            return "min"

        # Regex-based token replacements.  Each pattern uses look-behind
        # and look-ahead so that only *whole* unit tokens are matched —
        # the token must be bounded by start/end of string or by one of
        # the unit-separator characters: /  *  **
        #
        # (?<![A-Za-z0-9_]) — not preceded by an alphanumeric or _
        # (?![A-Za-z0-9_])  — not followed  by an alphanumeric or _
        _LB = r"(?<![A-Za-z0-9_])"  # look-behind boundary
        _LA = r"(?![A-Za-z0-9_])"  # look-ahead  boundary

        # USD_XXXX variants → USD  (e.g. USD_2018, USD_2020)
        units = re.sub(_LB + r"USD(?:_\w+)?" + _LA, "USD", units)

        # "a" meaning year — only when it stands alone as a unit token
        units = re.sub(_LB + r"a" + _LA, "year", units)

        # PSI → psi
        units = re.sub(_LB + r"PSI" + _LA, "psi", units)

        # gpm → US_liquid_gallon/min  (before gal, since gpm contains "gal")
        units = re.sub(_LB + r"gpm" + _LA, "US_liquid_gallon/min", units)

        # gal → US_liquid_gallon (whole-token only, won't match "gallon")
        units = re.sub(_LB + r"gal" + _LA, "US_liquid_gallon", units)

        # °C → *degC
        units = units.replace(" °C", "*degC").replace("°C", "degC")

        # liter → L (whole-token)
        units = re.sub(_LB + r"liter" + _LA, "L", units)

        # sec → s (whole-token only, won't match "second")
        units = re.sub(_LB + r"sec" + _LA, "s", units)
        return units

    def set_data(self, data):
        self.data = data
        self.raw_data = data

    def to_units(self, new_units):
        """Convert data to *new_units* (in place) and return self.

        Conversions between absolute temperature units (K, degC/°C, degF)
        apply the scale offset; quantities alone would treat them as
        temperature differences.
        """
        converted_units = self._convert_string_unit(new_units)
        old_sunits = self.sunits
        self.sunits = converted_units
        qsunits = self._get_qs_unit()
        source_temp = str(self.data_with_units.dimensionality)
        try:
            if (
                source_temp in _TEMPERATURE_SCALES
                and converted_units in _TEMPERATURE_SCALES
            ):
                self.data_with_units = self._convert_temperature(
                    self.data_with_units, source_temp, converted_units
                )
                self.raw_data_with_units = self._convert_temperature(
                    self.raw_data_with_units, source_temp, converted_units
                )
            else:
                self.data_with_units = self.data_with_units.rescale(qsunits)
                self.raw_data_with_units = self.raw_data_with_units.rescale(qsunits)
        except (ValueError, LookupError) as e:
            self.sunits = old_sunits
            self._raise_unit_error(e, "convert units", requested_units=new_units)
        self.data = self.data_with_units.magnitude[:]
        self.raw_data = self.raw_data_with_units.magnitude
        self.set_label()
        return self

    @staticmethod
    def _convert_temperature(quantity, source, target):
        """Convert an absolute temperature Quantity between K/degC/degF."""
        s_scale, s_offset = _TEMPERATURE_SCALES[source]
        t_scale, t_offset = _TEMPERATURE_SCALES[target]
        kelvin = np.asarray(quantity.magnitude) * s_scale + s_offset
        return qs.Quantity((kelvin - t_offset) / t_scale, target)

    def assign_units(self, assigned_units, manual_conversion_factor=1):
        self.sunits = self._convert_string_unit(assigned_units)
        self._assign_units(manual_conversion=manual_conversion_factor)

    def display(self):
        _logger.info("Data: {}, units {}".format(self.data, self.sunits))

    def display_raw_data(self):
        _logger.info(
            "Raw data: {}, units {}".format(self.raw_data_with_units, self.sunits)
        )

    def _iso_to_epoch(self, data):
        # data_time = map(data, datetime.time.fromisoformat)
        epoch_time = [
            datetime.datetime.fromisoformat(dt).timestamp() / 60 for dt in data
        ]
        return epoch_time

    def get_json_dict(self, raw=False):
        data_dict = {}
        data_dict["units"] = self.sunits
        if raw:
            data_dict["units"] = "raw data"
            data_dict["values"] = self._raw_data.tolist()
        else:
            data_dict["units"] = self.sunits
            data_dict["values"] = self.data.tolist()
        return data_dict

    # ---------- arithmetic operations ----------

    def _arithmetic_op(self, other, op, symbol):
        """Perform an arithmetic operation between a PsData and another operand.

        Uses data_with_units so the quantities library handles unit
        compatibility and propagation.  Returns a new PsData whose
        data_key describes the operation performed.

        Args:
            other: another PsData instance or a numeric scalar (int/float).
            op: callable that takes two operands (quantities arrays or scalars).
            symbol: string like '+', '-', '*', '/', '**' used in the result data_key.
        """
        if isinstance(other, PsData):
            other_val = other.data_with_units
            other_label = other.data_key
        elif isinstance(other, (int, float, np.integer, np.floating)):
            other_val = other
            other_label = str(other)
        else:
            raise TypeError(
                "Arithmetic operations require a PsData object or numeric "
                "scalar, got {}".format(type(other))
            )
        try:
            result_quantity = op(self.data_with_units, other_val)
        except (ValueError, LookupError) as e:
            self._raise_unit_error(e, "arithmetic '{}'".format(symbol), other=other)
        result_key = "({} {} {})".format(self.data_key, symbol, other_label)
        return PsData(
            data_key=result_key,
            data_type="arithmetic_result",
            data_array=result_quantity,
        )

    def _r_arithmetic_op(self, other, op, symbol):
        """Reflected arithmetic: *other* ``<op>`` *self*.

        Called when the left operand does not know how to handle PsData
        (e.g. ``2 * ps_data``).
        """
        if isinstance(other, (int, float, np.integer, np.floating)):
            other_val = other
            other_label = str(other)
        else:
            raise TypeError(
                "Arithmetic operations require a PsData object or numeric "
                "scalar, got {}".format(type(other))
            )
        try:
            result_quantity = op(other_val, self.data_with_units)
        except (ValueError, LookupError) as e:
            self._raise_unit_error(
                e, "reflected arithmetic '{}'".format(symbol), other=other
            )
        result_key = "({} {} {})".format(other_label, symbol, self.data_key)
        return PsData(
            data_key=result_key,
            data_type="arithmetic_result",
            data_array=result_quantity,
        )

    def __add__(self, other):
        return self._arithmetic_op(other, lambda a, b: a + b, "+")

    def __radd__(self, other):
        return self._r_arithmetic_op(other, lambda a, b: a + b, "+")

    def __sub__(self, other):
        return self._arithmetic_op(other, lambda a, b: a - b, "-")

    def __rsub__(self, other):
        return self._r_arithmetic_op(other, lambda a, b: a - b, "-")

    def __mul__(self, other):
        return self._arithmetic_op(other, lambda a, b: a * b, "*")

    def __rmul__(self, other):
        return self._r_arithmetic_op(other, lambda a, b: a * b, "*")

    def __truediv__(self, other):
        return self._arithmetic_op(other, lambda a, b: a / b, "/")

    def __rtruediv__(self, other):
        return self._r_arithmetic_op(other, lambda a, b: a / b, "/")

    def __pow__(self, other):
        return self._arithmetic_op(other, lambda a, b: a**b, "**")

    def __rpow__(self, other):
        """Reflected power: ``other ** self``.

        Uses raw magnitudes because the ``quantities`` library cannot raise
        to an array of non-uniform exponents.
        """
        if isinstance(other, (int, float, np.integer, np.floating)):
            result_data = other**self.data
            result_key = "({} ** {})".format(other, self.data_key)
            return PsData(
                data_key=result_key,
                data_type="arithmetic_result",
                data_array=result_data,
            )
        raise TypeError(
            "Arithmetic operations require a PsData object or numeric "
            "scalar, got {}".format(type(other))
        )

    def __neg__(self):
        try:
            result_quantity = -1 * self.data_with_units
        except (ValueError, LookupError) as e:
            self._raise_unit_error(e, "negation")
        result_key = "(-{})".format(self.data_key)
        return PsData(
            data_key=result_key,
            data_type="arithmetic_result",
            data_array=result_quantity,
        )
