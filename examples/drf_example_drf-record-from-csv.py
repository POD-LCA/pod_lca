__author__ = ["POD/LCA Team"]
__copyright__ = "University of Washington"
__license__ = "Modified BSD License"
__email__ = "etel5501@uw.edu"
__version__ = "0.1.0"

from pathlib import Path
from math import ceil
import matplotlib.pyplot as plt
import pandas as pd

from pod_lca.dynamic_radiative_forcing import DynamicRadiativeForcingRecord
from pod_lca.impacts import Emissions
from pod_lca.impacts import ExponentDecayEmissionProfile
from pod_lca.impacts import UniformEmissionProfile
from pod_lca.impacts import NormEmissionProfile
from pod_lca.impacts import LogNormEmissionProfile
from pod_lca.impacts import LinearEmissionProfile
from pod_lca.impacts import InverseSquareRootEmissionProfile
from pod_lca.materials_screening import Master
from pod_lca.materials_screening import Model
from pod_lca.materials_screening import Project
from pod_lca.visualizer.plotters.matplotlib_plotter import MatplotlibPlotter

project = Project.new()
model = Model.in_project(project)
lca_stages = ("A1-A3", "A4","A5","B1","B4","B6","C1","C2","C3","C4","D")
for stage_records in (model.impacts, model.emissions, model.carbon_storage):
    for stage in lca_stages:
        stage_records.setdefault(stage, [])

group_by = "product"  # group_by options: "greenhouse_gas", "product", "lca_stage"

# Change plot settings below the example DLCI, then click run to generate the plot and results file. 

# Creating a DRF record from a CSV file of emissions dictionaries
# test_DLCI_file_path = "examples/drf_example_dlci.csv"
test_DLCI_file_path = "examples/building_example_DLCI_baseline.csv"
drf_record = DynamicRadiativeForcingRecord.from_csv(test_DLCI_file_path, 
                                                   start_year=2030, # 0 or 2030 depending on example
                                                   time_horizon=100, # for BioCpast, set start 1980 and th=150
                                                   time_step=1/12)

dlci_data = pd.read_csv(test_DLCI_file_path)
product_column = next(
    (column for column in ("Product", "Material", "Name") if column in dlci_data.columns),
    None,
)
assembly_column = next(
    (column for column in ("Assembly", "assembly") if column in dlci_data.columns),
    None,
)
assembly_by_product = {}
if product_column is not None and assembly_column is not None:
    assembly_rows = dlci_data.dropna(subset=[product_column, assembly_column])
    assembly_counts = assembly_rows.groupby(product_column)[assembly_column].nunique()
    if (assembly_counts > 1).any():
        raise ValueError("Each product must map to a single assembly for the Sankey plot.")
    assembly_by_product = (
        assembly_rows.drop_duplicates(subset=[product_column])
        .set_index(product_column)[assembly_column]
        .to_dict()
    )

emissions_list = drf_record.get_emissions_list()
for emission in emissions_list:
    emission_profile = emission.get_temporal_emission_profile()
    name = emission_profile.get_name()
    lca_stage = emission_profile.get_attr()
    parent = Master.new(None, name, model, lca_stage, 1, None, None)
    parent.assembly = assembly_by_product.get(name)
    emission.set_parent(parent)

'''# Create a Sankey from the emissions loaded from the input DLCI CSV.
sankey_output_file = Path("temp/emissions_sankey.html")
sankey_output_file.parent.mkdir(parents=True, exist_ok=True)
sankey_scale_by_gwp = True  # Set true to plot GWP-scaled kg CO2e instead of raw mass.
Emissions.plot_sankey(
    emissions_list,
    output_path=sankey_output_file,
    scale_by_gwp=sankey_scale_by_gwp,
)'''

# Dynamic Radiative Forcing Record evaluation and plot settings:
drf_record.set_data()

# Generate one color per plotted product using a colormap.
grouped_data = drf_record.get_grouped_data("GWP-dynamic", group_by, separate_removals=True) # options: 'emission intensity', 'atmospheric concentration', 'instantaneous radiative forcing', 'cumulative radiative forcing', 'GWP-dynamic', 'AGTP'
colormap = plt.get_cmap("RdYlGn", max(len(grouped_data), 1)) #product: PuBuGn, RdYlGn, gist_ncar, ocean_r, terrain,  BrBG; lca_stage: Blues, tab20b, tab20c, ; greenhouse_gas: Purples, Reds, YlOrBr, OrRd
colors = [colormap(i) for i in range(len(grouped_data))]

# Set a fixed axes area and legend area in inches so the canvas size stays constant.
plot_area_width = 7 # 7x7 article figures
plot_area_height = 7
plot_left_margin = 1.25
plot_bottom_margin = 0.85
plot_top_margin = 0.45
legend_area_width = 5.5
figure_right_margin = 0.2

plots = ['emission intensity', 'atmospheric concentration', 'instantaneous radiative forcing', 'cumulative radiative forcing', 'GWP-dynamic', 'AGTP']
max_x_axis_intervals = 10
plot_time_step = max(1, ceil(drf_record.get_time_horizon() / max_x_axis_intervals))

# Customize these labels for the example plots.
x_axis_label = "Year"
y_axis_labels = {
    "emission intensity": "Greenhouse gas emission intensity (kg/yr per m² floor area)",
    "atmospheric concentration": "Greenhouse gas in atmosphere (kg per m² floor area)",
    "instantaneous radiative forcing": "Instantaneous radiative forcing (W/m² per m² floor area)",
    "cumulative radiative forcing": "Cumulative radiative forcing (W·yr/m² per m² floor area)",
    "GWP-dynamic": "GWP-dynamic (kgCO2eq per m² floor area)",
    "AGTP": "AGTP (K per m² floor area)",
}

# Hover over a stack to see its product name.
# Suppress the plotter's explicit grid call only while generating these example plots.
original_set_grid = MatplotlibPlotter.set_grid
original_set_labels = MatplotlibPlotter.set_labels
original_show = MatplotlibPlotter.show


def _skip_grid(self):
    return self


def _set_example_axis_labels(self, default_x_label, default_y_label):
    return original_set_labels(
        self,
        x_axis_label,
        y_axis_labels.get(plot, default_y_label),
    )


def _show_with_fixed_plot_area(self):
    legend = self.ax.get_legend()
    if legend is not None:
        legend.set_in_layout(False)

    figure_width = (
        plot_left_margin
        + plot_area_width
        + legend_area_width
        + figure_right_margin
    )
    figure_height = plot_bottom_margin + plot_area_height + plot_top_margin
    self.fig.set_layout_engine(None)
    self.fig.set_size_inches(figure_width, figure_height, forward=True)
    self.ax.set_position(
        [
            plot_left_margin / figure_width,
            plot_bottom_margin / figure_height,
            plot_area_width / figure_width,
            plot_area_height / figure_height,
        ]
    )
    self.fig.canvas.draw()

    if legend is not None:
        renderer = self.fig.canvas.get_renderer()
        legend_bounds = legend.get_window_extent(renderer).transformed(
            self.fig.dpi_scale_trans.inverted()
        )
        if (
            legend_bounds.x1 > figure_width - figure_right_margin
            or legend_bounds.y0 < 0
            or legend_bounds.y1 > figure_height
        ):
            raise ValueError(
                "The single-column legend does not fit in the reserved figure area. "
                "Increase legend_area_width or plot_area_height."
            )

    original_show(self)


MatplotlibPlotter.set_grid = _skip_grid
MatplotlibPlotter.set_labels = _set_example_axis_labels
MatplotlibPlotter.show = _show_with_fixed_plot_area
try:
    for plot in plots:
        drf_record.plot(
            plot, # plot options: 'emission intensity', 'atmospheric concentration', 'instantaneous radiative forcing', 'cumulative radiative forcing', 'GWP-dynamic', 'AGTP'
            "stackplot", # plot types: 'lineplot', 'stackplot'
            plot_time_step=plot_time_step,
            group_by=group_by,
            colors=colors,
            legend_kwargs={"fontsize": 6, "loc": "center left", "bbox_to_anchor": (1, 0.5)}
        )
finally:
    MatplotlibPlotter.set_grid = original_set_grid
    MatplotlibPlotter.set_labels = original_set_labels
    MatplotlibPlotter.show = original_show

# Save the DRF record to a CSV file:
output_file = "temp/drf_record_temp.csv"
file_path = Path(output_file)
file_path.parent.mkdir(parents=True, exist_ok=True)
drf_record.save(output_file)

# Optionally, add columns for grouped data to output results CSV
results = pd.read_csv(output_file)

for label, series in grouped_data.items():
    results[f"{group_by}: {label} GWP-dynamic (in kgCO2e)"] = [
        value for _, value in series
    ]

results.to_csv(output_file, index=False)
