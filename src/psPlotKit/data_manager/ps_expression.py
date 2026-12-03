"""Expression tree for building and evaluating arithmetic on PsData keys.

Users build expressions using Python operators on :class:`ExpressionNode`
objects obtained from :class:`ExpressionKeys`.  The resulting tree is
passed to ``PsDataManager.register_expression`` and evaluated once the
data is loaded.

Example::

    dm = PsDataManager("results.h5")
    dm.register_data_key("fs.costing.LCOW", "LCOW")
    dm.register_data_key("fs.water_recovery", "recovery")

    ek = dm.get_expression_keys()
    dm.register_expression(100 * (ek.LCOW + ek.LCOW) ** 2 / ek.recovery,
                           return_key="custom_metric")
    dm.load_data()
"""

import re
import numpy as np
import quantities as qs
from collections import defaultdict
from psPlotKit.util.logger import define_logger

__author__ = "Alexander V. Dudchenko "

_logger = define_logger(__name__, "PsExpression", level="INFO")


def _sanitize_key_to_attr(key):
    """Convert any key (str or tuple) into a valid Python identifier.

    Tuple keys are joined with ``_`` before sanitisation.  Characters
    that are not alphanumeric or underscore are replaced with ``_``.
    Runs of underscores are collapsed, leading/trailing underscores
    stripped, and a leading digit is prefixed with ``_``.
    """
    if isinstance(key, (tuple, list)):
        raw = "_".join(str(part) for part in key)
    else:
        raw = str(key)
    safe = re.sub(r"[^a-zA-Z0-9_]", "_", raw)
    safe = re.sub(r"_+", "_", safe)
    safe = safe.strip("_")
    if safe and safe[0].isdigit():
        safe = "_" + safe
    if not safe:
        safe = "_key"
    return safe


class ExpressionNode:
    """A node in an arithmetic expression tree.

    Leaf nodes hold either a data-key reference (``key``) or a numeric
    constant (``value``).  Binary internal nodes store an ``op`` string and
    ``left`` / ``right`` children.  Reduction nodes (``min`` / ``max``)
    store their operands in ``args``.

    All standard arithmetic operators are overloaded so that combining
    nodes (or a node with a number) produces a new tree.  Element-wise
    minimum / maximum across several expressions is built with
    :meth:`ExpressionNode.min` / :meth:`ExpressionNode.max` (also
    available as ``ek.min`` / ``ek.max`` on :class:`ExpressionKeys`).
    """

    _REDUCTION_OPS = {"min": np.fmin, "max": np.fmax}

    # ------------------------------------------------------------------
    # construction helpers
    # ------------------------------------------------------------------

    def __init__(
        self, *, key=None, value=None, op=None, left=None, right=None, args=None
    ):
        self.key = key  # str – a return_key reference (leaf)
        self.value = value  # numeric constant (leaf)
        self.op = op  # str – one of +, -, *, /, **, min, max
        self.left = left  # ExpressionNode
        self.right = right  # ExpressionNode
        self.args = args  # list[ExpressionNode] – operands of min / max

    @classmethod
    def _key_node(cls, key):
        """Create a leaf that references a data key."""
        return cls(key=key)

    @classmethod
    def _const_node(cls, value):
        """Create a leaf that holds a numeric constant."""
        return cls(value=value)

    @classmethod
    def _op_node(cls, op, left, right):
        """Create an internal operation node."""
        return cls(op=op, left=left, right=right)

    @classmethod
    def _reduction_node(cls, op, operands):
        """Create a min / max node over an arbitrary number of operands."""
        if len(operands) == 1 and isinstance(operands[0], (list, tuple)):
            operands = operands[0]
        if len(operands) == 0:
            raise ValueError("{}() requires at least one expression".format(op))
        return cls(op=op, args=[cls._as_node(o) for o in operands])

    @classmethod
    def min(cls, *operands):
        """Element-wise minimum across several expressions.

        Accepts either a single list or multiple positional arguments::

            ExpressionNode.min([ek.LCOW_a, ek.LCOW_b, ek.LCOW_c])
            ExpressionNode.min(ek.LCOW_a, ek.LCOW_b + 0.1)

        Operands may be expressions or numeric constants.  All
        ``Quantity`` operands are converted to the units of the first
        ``Quantity`` operand.  NaN values (e.g. infeasible points) are
        ignored unless every operand is NaN at that point.
        """
        return cls._reduction_node("min", operands)

    @classmethod
    def max(cls, *operands):
        """Element-wise maximum across several expressions.

        See :meth:`min` for accepted arguments and unit / NaN handling.
        """
        return cls._reduction_node("max", operands)

    # ------------------------------------------------------------------
    # coerce plain numbers into constant nodes
    # ------------------------------------------------------------------

    @staticmethod
    def _as_node(other):
        if isinstance(other, ExpressionNode):
            return other
        if isinstance(other, (int, float, np.integer, np.floating, qs.Quantity)):
            return ExpressionNode._const_node(other)
        raise TypeError(
            "Cannot combine ExpressionNode with type {}".format(type(other))
        )

    # ------------------------------------------------------------------
    # operators — return new ExpressionNode trees
    # ------------------------------------------------------------------

    def __add__(self, other):
        return ExpressionNode._op_node("+", self, self._as_node(other))

    def __radd__(self, other):
        return ExpressionNode._op_node("+", self._as_node(other), self)

    def __sub__(self, other):
        return ExpressionNode._op_node("-", self, self._as_node(other))

    def __rsub__(self, other):
        return ExpressionNode._op_node("-", self._as_node(other), self)

    def __mul__(self, other):
        return ExpressionNode._op_node("*", self, self._as_node(other))

    def __rmul__(self, other):
        return ExpressionNode._op_node("*", self._as_node(other), self)

    def __truediv__(self, other):
        return ExpressionNode._op_node("/", self, self._as_node(other))

    def __rtruediv__(self, other):
        return ExpressionNode._op_node("/", self._as_node(other), self)

    def __pow__(self, other):
        return ExpressionNode._op_node("**", self, self._as_node(other))

    def __rpow__(self, other):
        return ExpressionNode._op_node("**", self._as_node(other), self)

    def __neg__(self):
        return ExpressionNode._op_node("*", self._const_node(-1), self)

    # ------------------------------------------------------------------
    # ordering comparisons — unsupported; point users at min / max.
    # Python's built-in min()/max() rely on these and can only return one
    # of their inputs, so they cannot build an element-wise reduction.
    # ------------------------------------------------------------------

    def _no_ordering(self, other):
        raise TypeError(
            "ExpressionNode objects cannot be ordered.  For element-wise "
            "min / max use ek.min([...]) / ek.max([...]) (or "
            "ExpressionNode.min / ExpressionNode.max) instead of Python's "
            "built-in min() / max()."
        )

    __lt__ = __le__ = __gt__ = __ge__ = _no_ordering

    # ------------------------------------------------------------------
    # introspection
    # ------------------------------------------------------------------

    @property
    def required_keys(self):
        """Return the set of data-key names referenced by this tree."""
        keys = set()
        self._collect_keys(keys)
        return keys

    def _collect_keys(self, accum):
        if self.key is not None:
            accum.add(self.key)
        if self.left is not None:
            self.left._collect_keys(accum)
        if self.right is not None:
            self.right._collect_keys(accum)
        if self.args is not None:
            for arg in self.args:
                arg._collect_keys(accum)

    # ------------------------------------------------------------------
    # evaluation
    # ------------------------------------------------------------------

    def evaluate(self, data_dict):
        """Evaluate the expression tree given a mapping of key → PsData.

        Performs arithmetic on the ``data_with_units`` quantities objects
        so that unit compatibility and propagation is handled by the
        ``quantities`` library.

        Args:
            data_dict: ``{return_key: PsData}`` for every key in
                       :attr:`required_keys`.

        Returns:
            A ``quantities.Quantity`` array (or scalar) with the result.
        """
        # --- leaf: data-key reference ---
        if self.key is not None:
            value = data_dict[self.key].data_with_units
            if (
                isinstance(value, qs.Quantity)
                and value.dimensionality == qs.dimensionless.dimensionality
            ):
                return value.magnitude.copy()
            return value

        # --- leaf: numeric constant ---
        if self.value is not None:
            return self.value

        # --- internal: min / max reduction ---
        if self.op in self._REDUCTION_OPS:
            return self._evaluate_reduction(data_dict)

        # --- internal: operation ---
        left_val = self.left.evaluate(data_dict)
        right_val = self.right.evaluate(data_dict)

        # When one operand is a Quantity and the other is a plain
        # number/array (from dimensionless data or a constant), the
        # ``quantities`` library would raise a unit-conversion error on
        # addition / subtraction.  For those ops we temporarily strip
        # units, perform the arithmetic, then re-wrap the result so
        # downstream calculations retain proper units.  Multiplication,
        # division and power already work with mixed Quantity / plain
        # operands and propagate units automatically.
        left_is_qty = isinstance(left_val, qs.Quantity)
        right_is_qty = isinstance(right_val, qs.Quantity)

        if self.op in ("+", "-") and (left_is_qty != right_is_qty):
            # Identify the Quantity so we can restore its units afterwards
            units = left_val.units if left_is_qty else right_val.units
            left_mag = left_val.magnitude if left_is_qty else np.asarray(left_val)
            right_mag = right_val.magnitude if right_is_qty else np.asarray(right_val)
            if self.op == "+":
                result = left_mag + right_mag
            else:
                result = left_mag - right_mag
            return qs.Quantity(result, units)

        if self.op in ("+", "-"):
            try:
                if self.op == "+":
                    return left_val + right_val
                else:
                    return left_val - right_val
            except (ValueError, AssertionError):
                # When both operands are Quantities with incompatible units
                # but one is entirely zeros (e.g. from a const(0) proxy for
                # a missing cost type), the zero side is negligible — adopt
                # the non-zero operand's units.
                if left_is_qty and right_is_qty:
                    left_mag = np.asarray(left_val.magnitude)
                    right_mag = np.asarray(right_val.magnitude)
                    left_is_zero = np.all(np.isnan(left_mag) | (left_mag == 0))
                    right_is_zero = np.all(np.isnan(right_mag) | (right_mag == 0))
                    if left_is_zero:
                        if self.op == "+":
                            return right_val.copy()
                        else:
                            return qs.Quantity(-right_mag, right_val.units)
                    if right_is_zero:
                        return left_val.copy()
                raise

        if self.op == "*":
            return left_val * right_val
        elif self.op == "/":
            return left_val / right_val
        elif self.op == "**":
            return left_val**right_val
        else:
            raise ValueError("Unknown operator '{}'".format(self.op))

    def _evaluate_reduction(self, data_dict):
        """Evaluate a min / max node element-wise across its operands.

        Quantity operands are rescaled to the units of the first Quantity
        operand; plain numbers / arrays are assumed to already be in those
        units (mirroring the mixed-operand handling of ``+`` / ``-``).
        NaNs are ignored via ``np.fmin`` / ``np.fmax``.
        """
        values = [arg.evaluate(data_dict) for arg in self.args]
        units = next((v.units for v in values if isinstance(v, qs.Quantity)), None)

        magnitudes = []
        for arg, val in zip(self.args, values):
            if isinstance(val, qs.Quantity):
                try:
                    val = val.rescale(units)
                except ValueError as err:
                    raise ValueError(
                        "{}(): cannot convert {!r} from {} to {}".format(
                            self.op,
                            arg,
                            val.dimensionality.string,
                            units.dimensionality.string,
                        )
                    ) from err
                magnitudes.append(np.asarray(val.magnitude, dtype=float))
            else:
                magnitudes.append(np.asarray(val, dtype=float))

        reduce_func = self._REDUCTION_OPS[self.op]
        result = magnitudes[0]
        for mag in magnitudes[1:]:
            result = reduce_func(result, mag)
        if units is not None:
            return qs.Quantity(result, units)
        return result

    # ------------------------------------------------------------------
    # readable representation
    # ------------------------------------------------------------------

    def __repr__(self):
        if self.key is not None:
            return self.key if isinstance(self.key, str) else str(self.key)
        if self.value is not None:
            return str(self.value)
        if self.args is not None:
            return "{}({})".format(self.op, ", ".join(repr(a) for a in self.args))
        return "({} {} {})".format(repr(self.left), self.op, repr(self.right))


class ExpressionKeys:
    """Container that exposes registered return_keys as :class:`ExpressionNode` leaves.

    Attribute access returns an ``ExpressionNode`` referencing that key,
    which can then be combined with arithmetic operators to build an
    expression tree.

    Keys that are tuples or contain characters invalid in Python
    identifiers are automatically sanitised into safe attribute names.
    The original key is always preserved inside the :class:`ExpressionNode`
    so that downstream look-ups (e.g. in ``PsDataManager.evaluate_expressions``)
    resolve correctly.

    Access styles::

        # simple string key
        ek = ExpressionKeys(["LCOW", "recovery"])
        ek.LCOW                      # attribute access

        # tuple key
        ek = ExpressionKeys([("kay_a", "a")])
        ek.kay_a_a                   # sanitised attribute access
        ek["kay_a", "a"]             # item access with original key

        # key with special characters
        ek = ExpressionKeys(["Ca_2+", "LCOW (m**3)"])
        ek.Ca_2_                     # sanitised — see logged warnings
        ek["Ca_2+"]                  # item access with original key
    """

    def __init__(self, key_names=None, warn_on_sanitize=False):
        """
        Args:
            key_names: iterable of return_key values (strings or tuples).
                If *None*, an empty container is created.
            warn_on_sanitize: if *True*, log an info message for every key
                whose safe attribute name differs from its original
                representation.  Defaults to *False*.
        """
        self._warn_on_sanitize = warn_on_sanitize
        self._keys = set()
        self._safe_to_original = {}  # safe_attr  → original key
        self._original_to_safe = {}  # original key → safe_attr

        if key_names is not None:
            for key in key_names:
                self.add_key(key)

    # ------------------------------------------------------------------
    # dynamic key registration
    # ------------------------------------------------------------------

    def add_key(self, key):
        """Register a new return_key, updating the safe-name mappings.

        If the key is already registered this is a no-op.

        Args:
            key: a return_key value (string or tuple).
        """
        if key in self._keys:
            return

        self._keys.add(key)
        base = _sanitize_key_to_attr(key)

        # Check if the base name is already taken
        if base in self._safe_to_original:
            existing_key = self._safe_to_original[base]
            # The existing key had no suffix — now we have a collision.
            # Remove the old mapping and re-add both with numeric suffixes.
            del self._safe_to_original[base]
            del self._original_to_safe[existing_key]
            colliders = sorted([existing_key, key], key=lambda k: str(k))
            for i, k in enumerate(colliders, 1):
                safe = "{}_{}".format(base, i)
                self._safe_to_original[safe] = k
                self._original_to_safe[k] = safe
        elif any(
            self._original_to_safe.get(k, "").startswith(base + "_")
            for k in self._keys
            if k != key
        ):
            # There are already disambiguated entries for this base.
            # Find the next available numeric suffix.
            idx = 1
            while "{}_{}".format(base, idx) in self._safe_to_original:
                idx += 1
            safe = "{}_{}".format(base, idx)
            self._safe_to_original[safe] = key
            self._original_to_safe[key] = safe
        else:
            self._safe_to_original[base] = key
            self._original_to_safe[key] = base

        # --- optionally warn ---
        if self._warn_on_sanitize:
            safe = self._original_to_safe[key]
            if not (isinstance(key, str) and safe == key):
                _logger.info(
                    "Key {} is accessible as attribute '{}'".format(repr(key), safe)
                )

    # ------------------------------------------------------------------
    # attribute access  (ek.LCOW, ek.kay_a_a)
    # ------------------------------------------------------------------

    def __getattr__(self, name):
        # Avoid infinite recursion for dunder / private lookups
        if name.startswith("_"):
            raise AttributeError(name)
        if name in self._safe_to_original:
            return ExpressionNode._key_node(self._safe_to_original[name])
        raise AttributeError(
            "'{}' is not a registered return_key.  "
            "Available attributes: {}".format(name, sorted(self._safe_to_original))
        )

    # ------------------------------------------------------------------
    # item access  (ek["Ca_2+"], ek["kay_a", "a"])
    # ------------------------------------------------------------------

    def __getitem__(self, key):
        """Look up by original key (string or tuple).

        Usage::

            ek["Ca_2+"]       # string key with special chars
            ek["kay_a", "a"]  # tuple key  (Python auto-packs the tuple)
        """
        if key not in self._keys:
            raise KeyError(
                "{!r} is not a registered return_key.  "
                "Available keys: {}".format(key, sorted(self._keys, key=str))
            )
        return ExpressionNode._key_node(key)

    # ------------------------------------------------------------------
    # min / max helpers  (ek.min([ek.a, ek.b]), ek.max(ek.a, ek.b))
    # ------------------------------------------------------------------

    def min(self, *operands):
        """Element-wise minimum across expressions — see :meth:`ExpressionNode.min`.

        A registered key literally named ``"min"`` remains accessible as
        ``ek["min"]``.
        """
        return ExpressionNode.min(*operands)

    def max(self, *operands):
        """Element-wise maximum across expressions — see :meth:`ExpressionNode.max`.

        A registered key literally named ``"max"`` remains accessible as
        ``ek["max"]``.
        """
        return ExpressionNode.max(*operands)

    # ------------------------------------------------------------------
    # iteration / length
    # ------------------------------------------------------------------

    def __iter__(self):
        """Iterate over the stored (original) key names."""
        return iter(self._keys)

    def __len__(self):
        """Return the number of stored key names."""
        return len(self._keys)

    # ------------------------------------------------------------------
    # mapping display
    # ------------------------------------------------------------------

    def print_mapping(self):
        """Log the mapping of original keys to safe attribute names.

        Uses the psPlotKit logger at INFO level.
        """
        _logger.info("ExpressionKeys mapping ({} keys):".format(len(self._keys)))
        for key in sorted(self._keys, key=str):
            safe = self._original_to_safe[key]
            if isinstance(key, str) and safe == key:
                _logger.info("  {} -> .{}".format(repr(key), safe))
            else:
                _logger.info(
                    "  {} -> .{}  (or ek[{}])".format(repr(key), safe, repr(key))
                )

    # ------------------------------------------------------------------
    # introspection
    # ------------------------------------------------------------------

    def __dir__(self):
        """Enable tab-completion with safe attribute names."""
        return sorted(self._safe_to_original) + list(super().__dir__())

    def __repr__(self):
        return "ExpressionKeys({})".format(sorted(self._keys, key=str))
