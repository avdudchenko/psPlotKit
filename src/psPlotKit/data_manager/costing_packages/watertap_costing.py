from psPlotKit.data_manager.ps_costing import PsCostingPackage


class WaterTapCostingPackage(PsCostingPackage):
    """Costing package reproducing the WaterTAP costing package formulae.

    Global parameters are looked up under both current and older WaterTAP
    names (e.g. ``total_investment_factor`` / ``factor_total_investment``)
    so files written by different WaterTAP versions can be costed.

    Call :meth:`register_product_flow` (volumetric product, LCOW) or
    :meth:`register_product_mass_flow` (mass product, LCOP) before building.
    These register the levelized-cost formulae, the cost fractions and the
    validation checks against the values stored in the file.

    Args:
        costing_block: Path of the flowsheet costing block.
        validation_key: h5 key(s) holding the reference LCOW.
        sec_validation_key: h5 key(s) holding the reference SEC; the older
            ``specific_energy_consumption`` name is tried as a fallback.
    """

    def __init__(
        self,
        costing_block="fs.costing",
        validation_key="fs.costing.LCOW",
        sec_validation_key="fs.costing.SEC",
    ):
        super().__init__(costing_block=costing_block)
        self.costing_package_name = "watertap"
        self.validation_key = validation_key
        self.sec_validation_key = sec_validation_key

        self.add_parameter("utilization_factor")
        self.add_parameter(
            "total_investment_factor", alternate_names=["factor_total_investment"]
        )
        # Older WaterTAP files carry both names, but only
        # factor_capital_annualization holds the annualization factor with
        # units of 1/year, so it takes precedence when present.
        self.add_parameter(
            "capital_recovery_factor",
            file_key=[
                "{}.factor_capital_annualization".format(costing_block),
                "{}.capital_recovery_factor".format(costing_block),
            ],
        )
        self.add_parameter(
            "maintenance_labor_chemical_factor",
            alternate_names=["factor_maintenance_labor_chemical"],
        )
        # Not used by the formulae; imported when present for reference and
        # backwards compatibility, skipped for files that do not have them.
        self.add_parameter("wacc", optional=True)
        self.add_parameter("plant_lifetime", optional=True)
        self.add_flow_cost(
            "electricity",
            "electricity_cost",
            parameter_units="USD/kWh",
            aggregate_units="USD/yr",
        )
        self.add_formula(
            "total_capital_cost",
            lambda ek: ek.aggregate_capital_cost * ek.total_investment_factor,
        )
        self.add_formula(
            "maintenance_labor_chemical_operating_cost",
            lambda ek: ek.aggregate_capital_cost * ek.maintenance_labor_chemical_factor,
        )
        self.add_formula(
            "total_fixed_operating_cost",
            lambda ek: ek.aggregate_fixed_operating_cost
            + ek.maintenance_labor_chemical_operating_cost,
        )
        self.add_formula(
            "total_operating_cost",
            lambda ek: ek.total_fixed_operating_cost
            + ek.aggregate_flow_cost * ek.utilization_factor,
        )
        self.add_formula(
            "total_annualized_cost",
            lambda ek: ek.total_capital_cost * ek.capital_recovery_factor
            + ek.total_operating_cost,
        )

    def _sec_candidates(self):
        candidates = list(
            [self.sec_validation_key]
            if isinstance(self.sec_validation_key, str)
            else self.sec_validation_key
        )
        legacy = "{}.specific_energy_consumption".format(self.costing_block)
        if legacy not in candidates:
            candidates.append(legacy)
        return candidates

    def register_product_flow(
        self,
        file_key="fs.product.properties[0.0].flow_vol_phase[Liq]",
    ):
        """Register a volumetric product flow and the LCOW formulae.

        Adds ``SEC``, ``LCOW``, ``LCOW_opex`` and ``LCOW_capex`` formulae,
        LCOW/SEC validations and per-group LCOW fractions.
        """
        self.add_parameter("product_flow", file_key=file_key)
        self.add_formula(
            "SEC",
            lambda ek: (ek.aggregate_electricity_flow) / (ek.product_flow),
            units="kWh/m**3",
        )
        self.add_formula(
            "LCOW",
            lambda ek: (ek.total_annualized_cost)
            / (ek.product_flow * ek.utilization_factor),
            units="USD/m**3",
        )
        self.add_formula(
            "LCOW_opex",
            lambda ek: (ek.total_operating_cost)
            / (ek.product_flow * ek.utilization_factor),
            units="USD/m**3",
        )
        self.add_formula(
            "LCOW_capex",
            lambda ek: (ek.total_capital_cost * ek.capital_recovery_factor)
            / (ek.product_flow * ek.utilization_factor),
            units="USD/m**3",
        )
        self.add_validation("LCOW", file_key=self.validation_key, rtol=1e-4)
        self.add_validation("SEC", file_key=self._sec_candidates(), rtol=1e-4)
        self.register_fraction("LCOW")
        self.register_fraction("LCOW_opex", "LCOW")
        self.register_fraction("LCOW_capex", "LCOW")

    def register_product_mass_flow(
        self,
        file_key="fs.product.properties[0.0].flow_mass_phase_comp[Liq,H2O]",
        mass_basis="kg",
        validation_key=None,
    ):
        """Register a mass product flow and the LCOP formulae.

        Adds ``SEC`` (per unit mass), ``LCOP``, ``LCOP_opex`` and
        ``LCOP_capex`` formulae and per-group LCOP fractions.

        Args:
            file_key: h5 key of the product mass flow.
            mass_basis: Mass unit for the levelized results.
            validation_key: Optional h5 key(s) holding a reference LCOP to
                validate against.
        """
        self.add_parameter("product_flow", file_key=file_key)
        self.add_formula(
            "SEC",
            lambda ek: (ek.aggregate_electricity_flow) / (ek.product_flow),
            units=f"kWh/{mass_basis}",
        )
        self.add_formula(
            "LCOP",
            lambda ek: (ek.total_annualized_cost)
            / (ek.product_flow * ek.utilization_factor),
            units=f"USD/{mass_basis}",
        )
        self.add_formula(
            "LCOP_opex",
            lambda ek: (ek.total_operating_cost)
            / (ek.product_flow * ek.utilization_factor),
            units=f"USD/{mass_basis}",
        )
        self.add_formula(
            "LCOP_capex",
            lambda ek: (ek.total_capital_cost * ek.capital_recovery_factor)
            / (ek.product_flow * ek.utilization_factor),
            units=f"USD/{mass_basis}",
        )
        if validation_key is not None:
            self.add_validation("LCOP", file_key=validation_key, rtol=1e-4)
        self.register_fraction("LCOP")
        self.register_fraction("LCOP_opex", "LCOP")
        self.register_fraction("LCOP_capex", "LCOP")
