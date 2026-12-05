__author__ = ["POD/LCA Team"]
__copyright__ = "University of Washington"
__license__ = "Modified BSD License"
__email__ = "kiun@uw.edu"
__version__ = "0.1.0"


import re

import pandas as pd

from .abstract_plotter import AbstractPlotter
from ...utilities import config


class PlotlyPlotter(AbstractPlotter):
    """Plotly-backed plot helpers."""

    @classmethod
    def plot_sankey(
        cls,
        emissions,
        output_path=None,
        show=True,
        scale_by_gwp=False,
        gwp_time_horizon=100,
        record_attr_dict=None,
    ):
        """Create a product-to-assembly-to-stage-to-gas Sankey from emissions records.

        Parameters
        ----------
        emissions : iterable of Emissions
            Emissions records; each parent may provide an ``assembly`` attribute.
        output_path : str or path-like, optional
            If provided, save the interactive plot as an HTML file.
        show : bool
            If true, open the plot using Plotly's configured renderer.
        scale_by_gwp : bool
            If true, scale CH4 and N2O by the configured IPCC GWP factors.
        gwp_time_horizon : int
            GWP time horizon in years, used only when ``scale_by_gwp`` is true.
        record_attr_dict : dict, optional
            Emission gas names and units. Defaults to the configured emission
            inventory; primarily useful for custom Emissions subclasses.

        Returns
        -------
        plotly.graph_objects.Figure
            The Sankey figure.
        """
        from ...lca_modules.impacts.emission_inventories import Emissions

        rows = []
        for emission in emissions:
            if not isinstance(emission, Emissions):
                raise TypeError("All items must be Emissions records.")

            parent = emission.get_parent()
            name = getattr(parent, "name", None)
            if name is None:
                name = getattr(parent, "process_name", None)
            if name is None:
                get_name = getattr(parent, "get_name", None)
                name = get_name() if callable(get_name) else None

            stage = getattr(parent, "life_cycle_stage", None)
            if stage is None:
                get_stage = getattr(parent, "get_life_cycle_stage", None)
                stage = get_stage() if callable(get_stage) else None

            assembly = getattr(parent, "assembly", None)
            if assembly is None:
                get_assembly = getattr(parent, "get_assembly", None)
                assembly = get_assembly() if callable(get_assembly) else None
            if assembly is not None and not isinstance(assembly, str):
                get_assembly_name = getattr(assembly, "get_name", None)
                assembly = (
                    getattr(assembly, "name", None)
                    or (get_assembly_name() if callable(get_assembly_name) else None)
                    or str(assembly)
                )

            rows.append(
                {
                    **emission.get_record_dict(),
                    "parent.name": name,
                    "parent.life_cycle_stage": stage,
                    "assembly": assembly,
                }
            )

        return cls._plot_sankey_dataframe(
            pd.DataFrame(rows),
            output_path=output_path,
            show=show,
            scale_by_gwp=scale_by_gwp,
            gwp_time_horizon=gwp_time_horizon,
            record_attr_dict=record_attr_dict,
        )

    @classmethod
    def plot_sankey_from_csv(
        cls,
        file_path,
        output_path=None,
        show=True,
        scale_by_gwp=False,
        gwp_time_horizon=100,
        record_attr_dict=None,
    ):
        """Create a Sankey from an ``all_emissions.csv``-style file.

        CSV data must contain ``parent.name``, ``parent.life_cycle_stage``, and
        configured gas inventory columns. An assembly column is optional.
        """
        return cls._plot_sankey_dataframe(
            pd.read_csv(file_path),
            output_path=output_path,
            show=show,
            scale_by_gwp=scale_by_gwp,
            gwp_time_horizon=gwp_time_horizon,
            record_attr_dict=record_attr_dict,
        )

    @classmethod
    def _plot_sankey_dataframe(
        cls,
        emission_data,
        output_path=None,
        show=True,
        scale_by_gwp=False,
        gwp_time_horizon=100,
        record_attr_dict=None,
    ):
        if record_attr_dict is None:
            record_attr_dict = config["setup"]["INVENTORY_ITEMS"]["EMISSION_INVENTORIES"]
        required_columns = ["parent.name", "parent.life_cycle_stage"]
        missing_columns = [column for column in required_columns if column not in emission_data.columns]
        if missing_columns:
            raise ValueError(f"Emissions data is missing required columns: {missing_columns}")

        assembly_column = next(
            (
                column
                for column in ("assembly", "Assembly", "parent.assembly")
                if column in emission_data.columns
            ),
            None,
        )
        gas_columns = [gas for gas in record_attr_dict if gas in emission_data.columns]
        if not gas_columns:
            raise ValueError("Emissions data does not contain any configured gas inventory columns.")

        selected_columns = required_columns + gas_columns
        if assembly_column is not None:
            selected_columns.append(assembly_column)
        inventory = emission_data[selected_columns].copy()
        inventory = inventory.rename(
            columns={
                "parent.name": "product",
                "parent.life_cycle_stage": "stage",
                assembly_column: "assembly",
            }
        )
        if assembly_column is None:
            inventory["assembly"] = "Unassigned"
        inventory["product"] = inventory["product"].fillna("Unassigned").astype(str)
        inventory["assembly"] = inventory["assembly"].fillna("Unassigned").astype(str)
        inventory["stage"] = inventory["stage"].fillna("Unassigned").astype(str)
        for gas in gas_columns:
            inventory[gas] = pd.to_numeric(inventory[gas], errors="raise").fillna(0)

        if scale_by_gwp:
            if not isinstance(gwp_time_horizon, int) or isinstance(gwp_time_horizon, bool) or gwp_time_horizon <= 0:
                raise ValueError("gwp_time_horizon must be a positive integer.")
            unsupported_gases = set(gas_columns) - {"CO2", "CH4", "N2O"}
            if unsupported_gases:
                raise ValueError(
                    f"GWP scaling is not configured for gases: {sorted(unsupported_gases)}"
                )

            from ...lca_modules.dynamic_radiative_forcing import DynamicRadiativeForcing

            calculator = DynamicRadiativeForcing(config["setup"]["drf"]["IPCC_REPORT_VERSION"])
            for gas in gas_columns:
                if gas != "CO2":
                    inventory[gas] *= calculator.get_GWP(gas, gwp_time_horizon)

        inventory = inventory.melt(
            id_vars=["product", "assembly", "stage"],
            value_vars=gas_columns,
            var_name="gas",
            value_name="amount",
        )
        removal_rows = inventory["amount"] < 0
        inventory["gas_group"] = inventory["gas"]
        inventory.loc[removal_rows, "gas_group"] = (
            inventory.loc[removal_rows, "gas"] + " (removal)"
        )
        inventory["amount"] = inventory["amount"].abs()
        inventory = inventory[inventory["amount"] > 0]
        if inventory.empty:
            raise ValueError("Emissions data contains no positive gas inventory values to plot.")

        product_totals = inventory.groupby("product")["amount"].sum()
        products = sorted(
            product_totals.index,
            key=lambda product: (-product_totals[product], product),
        )
        assembly_totals = inventory.groupby("assembly")["amount"].sum()
        assemblies = sorted(
            assembly_totals.index,
            key=lambda assembly: (-assembly_totals[assembly], assembly),
        )

        def stage_sort_key(stage):
            match = re.match(r"^([A-Z])(\d+)", stage.strip().upper())
            if match:
                return (0, ord(match.group(1)), int(match.group(2)), stage.upper())
            return (1, 0, 0, stage.upper())

        stages = sorted(inventory["stage"].unique(), key=stage_sort_key)
        present_gas_groups = set(inventory["gas_group"])
        gases = [
            group
            for gas in gas_columns
            for group in (gas, f"{gas} (removal)")
            if group in present_gas_groups
        ]
        node_keys = (
            [("product", product) for product in products]
            + [("assembly", assembly) for assembly in assemblies]
            + [("stage", stage) for stage in stages]
            + [("gas", gas) for gas in gases]
        )
        node_index = {key: index for index, key in enumerate(node_keys)}
        node_labels = [f"{kind.title()}: {name}" for kind, name in node_keys]

        stage_gas = inventory.groupby(["stage", "gas_group"], as_index=False)["amount"].sum()
        assembly_stage_gas = inventory.groupby(
            ["assembly", "stage", "gas_group"], as_index=False
        )["amount"].sum()
        product_assembly_gas = inventory.groupby(
            ["product", "assembly", "gas_group"], as_index=False
        )["amount"].sum()
        links = [
            (
                node_index[("product", row.product)],
                node_index[("assembly", row.assembly)],
                row.amount,
                row.gas_group,
            )
            for row in product_assembly_gas.itertuples(index=False)
        ]
        links.extend(
            (
                node_index[("assembly", row.assembly)],
                node_index[("stage", row.stage)],
                row.amount,
                row.gas_group,
            )
            for row in assembly_stage_gas.itertuples(index=False)
        )
        links.extend(
            (
                node_index[("stage", row.stage)],
                node_index[("gas", row.gas_group)],
                row.amount,
                row.gas_group,
            )
            for row in stage_gas.itertuples(index=False)
        )

        try:
            import plotly.graph_objects as go
            from plotly.colors import convert_colors_to_same_type, qualitative, unlabel_rgb
        except ImportError as error:
            raise ImportError(
                "Sankey plotting requires Plotly. Install it with `pip install pod_lca[sankey]`."
            ) from error

        if scale_by_gwp:
            unit_label = "kg CO2e"
            quantity_label = (
                f"IPCC {config['setup']['drf']['IPCC_REPORT_VERSION']} "
                f"GWP{gwp_time_horizon} (kg CO2e)"
            )
        else:
            units = {
                record_attr_dict[gas.removesuffix(" (removal)")]
                for gas in gases
            }
            unit_label = units.pop() if len(units) == 1 else "inventory units"
            quantity_label = f"raw mass, {unit_label}"

        connection_palette = qualitative.Bold  # Change this palette to customize Sankey connections.
        gas_colors = {
            gas: connection_palette[index % len(connection_palette)]
            for index, gas in enumerate(gases)
        }
        connection_opacity = 0.35

        def connection_color(color):
            rgb_color = convert_colors_to_same_type([color], colortype="rgb")[0][0]
            red, green, blue = (int(value) for value in unlabel_rgb(rgb_color))
            return f"rgba({red}, {green}, {blue}, {connection_opacity})"

        def evenly_spaced_positions(count):
            if count == 1:
                return [0.5]
            return [0.02 + 0.96 * index / (count - 1) for index in range(count)]

        node_x = (
            [0.01] * len(products)
            + [0.33] * len(assemblies)
            + [0.66] * len(stages)
            + [0.99] * len(gases)
        )
        node_y = (
            evenly_spaced_positions(len(products))
            + evenly_spaced_positions(len(assemblies))
            + evenly_spaced_positions(len(stages))
            + evenly_spaced_positions(len(gases))
        )

        figure = go.Figure(
            go.Sankey(
                arrangement="snap",
                textfont=dict(color="#111111", size=12),
                node=dict(
                    pad=12,
                    thickness=14,
                    label=node_labels,
                    x=node_x,
                    y=node_y,
                    color=(
                        ["#4C78A8"] * len(products)
                        + ["#72B7B2"] * len(assemblies)
                        + ["#F2CF5B"] * len(stages)
                        + [gas_colors.get(gas, "#808080") for gas in gases]
                    ),
                ),
                link=dict(
                    source=[link[0] for link in links],
                    target=[link[1] for link in links],
                    value=[link[2] for link in links],
                    color=[
                        connection_color(gas_colors.get(link[3], "#808080"))
                        for link in links
                    ],
                    hovertemplate=(
                        "%{source.label} -> %{target.label}<br>"
                        f"%{{value:.3g}} {unit_label}<extra></extra>"
                    ),
                ),
            )
        )
        figure.update_layout(
            title_text=(
                "Emissions inventory by product, assembly, life-cycle stage, and gas "
                f"({quantity_label})"
            ),
            height=900,
            width=1600,
        )

        if output_path is not None:
            figure.write_html(output_path)
        if show:
            figure.show()

        return figure


if __name__ == "__main__":
    pass
