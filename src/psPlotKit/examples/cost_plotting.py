from psPlotKit.data_plotter.ps_break_down_plotter import BreakDownPlotter
from psPlotKit.data_manager.ps_data_manager import PsDataManager
from psPlotKit.data_manager.ps_costing import PsCostingGroup

if __name__ == "__main__":
    costing_data = PsDataManager("data/bgw_analysis_analysisType_bgw_analysis.h5")
    # Define which process units belong to each cost group
    ro_group = PsCostingGroup("RO")
    ro_group.add_unit(
        "ROUnits", capex_keys="capital_cost", fixed_opex_keys="fixed_operating_cost"
    )
    pump_group = PsCostingGroup("Pumps")
    for unit in ["PrimaryPumps", "BoosterPumps", "EnergyRecoveryDevices"]:
        pump_group.add_unit(
            unit,
            capex_keys="capital_cost",
            flow_keys={"electricity": "control_volume.work"},
        )
    costing_data.load_data(
        [
            {
                "filekey": "fs.water_recovery",
                "return_key": "Water recovery",
                "units": "%",
            },
            {
                "filekey": "fs.disposal.properties[0.0].conc_mass_phase_comp[Liq,NaCl]",
                "return_key": "Brine salinity",
                "units": "g/L",
            },
        ]
    )
    # WaterTAP costing package by default; validates LCOW/SEC against the file
    costing_data.get_costing([ro_group, pump_group])
    costing_data.reduce_data(
        stack_keys="number_of_stages",
        data_key=("costing", "total", "LCOW"),
        reduction_type="min",
    )
    costing_data.select_data(["stacked_data"], True)
    x_type = {
        "Water recovery": [50, 70, 80, 90],
        "Brine salinity": [
            60,
            100,
            140,
            180,
            220,
            260,
            300,
            340,
        ],
    }
    for x, xticks in x_type.items():
        wr = costing_data.get_selected_data()
        cost_plotter = BreakDownPlotter(wr)
        cost_plotter.define_area_groups({"RO": {}, "Pumps": {}})
        cost_plotter.define_hatch_groups(
            {
                "LCOW_capex": {"label": "CAPEX"},
                "LCOW_opex": {"label": "OPEX", "hatch": "//"},
            }
        )
        cost_plotter.plotbreakdown(
            xdata=x,
            ydata=["costing", "LCOW_"],
            axis_options={
                "yticks": [0, 0.5, 1.0, 1.5, 2.0],
                "xticks": xticks,
                "ylabel": r"LCOW (\$/m$^3$)",
            },
            generate_figure=False,
        )

        num_stages = costing_data[("stacked_data", "number_of_stages")].data
        x_values = costing_data[("stacked_data", x)].data
        LCOW = costing_data[("stacked_data", ("costing", "total", "LCOW"))].data

        cost_plotter.fig.plot_line(
            xdata=x_values,
            ydata=LCOW,
            marker_overlay=num_stages,
            color="black",
            markersize=5,
            marker_overlay_labels=[
                "RO",
                "1 stage LSRRO",
                "2 stage LSRRO",
                "3 stage LSRRO",
                "4 stage LSRRO",
                "5 stage LSRRO",
            ],
        )
        cost_plotter.generate_figure()
