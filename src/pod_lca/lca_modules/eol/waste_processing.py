__author__ = ["POD/LCA Team"]
__copyright__ = "University of Washington"
__license__ = "Modified BSD License"
__email__ = "kiun@uw.edu"
__version__ = "0.1.0"

from math import isnan

from ..impacts import Impacts
from ..impacts import Emissions
from ..impacts import ExponentDecayEmissionProfile
from ..impacts import UniformEmissionProfile
from ...units import KG_CARBON_DIOXIDE
from ...utilities import DataImporter
from ...utilities import config


class WasteProcess:
    """Waste process a waste object is subjected to.

    Attributes
    ----------
    parent : ~pod_lca.eol.Waste
        Waste object for which the waste processing belong.
    process_name : {'Landfill', 'Recycle', 'Compost', 'Incinerate'}
            End-of-life pathway:

            - `'Landfill'`: transporting waste to a landfill.
            - `'Recycle'`: transporting waste to a recycler.
            - `'Compost'`: transporting to a composting facility.
            - `'Incinerate'`: transporting to an incinerator.
            Default to 'Incinerate'.
    qty : float
        Quantity of the parent object subjected to this process.
    unit : ~pod_lca.units.Unit
        Unit of measurement.
    life_cycle_stage : {'C3', 'C4', 'D'}
        Life cycle stage of this process.
    unit_impacts :  ~pod_lca.impacts.Impacts
        Unit impacts of the process.
    unit_emissions :  ~pod_lca.impacts.Emissions
        Unit emissions of the process.
    unit_biogenic_emissions : ~pod_lca.impacts.Emissions
        Stored-biogenic-carbon emissions of the process.
    location : ~pod_lca.location.Location
        Location where the process occurs.
    transporation_leg : ~pod_lca.transportation.TransportationLeg
        Transportation of the waste object from parent's location to process location.
    linked_to : ~pod_lca.eol.WasteProcess
        A follow up process. e.g, Recycle processing (C3) and Reuse (D).
    linked_from : ~pod_lca.eol.WasteProcess
        A previous end-of-life process. e.g, Recycle processing (C3) and Reuse (D).
    """

    def __init__(self):
        self.name = None
        self.parent = None
        self.process_name = None
        self.qty = 0.0
        self.unit = None
        self.life_cycle_stage = None
        self.unit_impacts = Impacts.from_parent(self)
        self.unit_emissions = Emissions.from_parent(self)
        self.unit_biogenic_emissions = Emissions.from_parent(self)
        self.location = None
        self.transporation_leg = None
        self.linked_to = None
        self.linked_from = None

    def __str__(self):
        return f"Waste Process(waste product={self.get_parent().get_name()}, name={self.get_process_name()}, LC stage={self.get_life_cycle_stage()}, qty={self.get_qty()} {self.get_unit().get_standard_notation()})"

    # ================================
    # Constructors
    # ================================
    @classmethod
    def new(cls, parent, process_name, qty, unit, life_cycle_stage, linked_process=None):
        """Create new waste process.

        Parameters
        ----------
        parent : ~pod_lca.eol.Waste
            Waste object for which the waste processing belong.
        process_name : {'Landfill', 'Recycle', 'Compost', 'Incinerate'}
                End-of-life pathway:

                - `'Landfill'`: transporting waste to a landfill.
                - `'Recycle'`: transporting waste to a recycler.
                - `'Compost'`: transporting to a composting facility.
                - `'Incinerate'`: transporting to an incinerator.
                Default to 'Incinerate'.
        qty : float
            Quantity of the parent object subjected to this process.
        unit : ~pod_lca.units.Unit
            Unit of measurement.
        life_cycle_stage : {'C3', 'C4', 'D'}
            Life cycle stage of this process.
        linked_process : {None, 'C4', 'D'}
            Linked waste process.

        Returns
        -------
        ~pod_lca.eol.WasteProcess
            Waste process object.
        """
        waste_process = cls()

        waste_process.set_name(parent.get_name() + "-" + process_name)
        waste_process.set_parent(parent)
        waste_process.set_life_cycle_stage(life_cycle_stage)
        waste_process.set_process_name(process_name)

        parent.get_waste_processes().append(waste_process)

        if linked_process is not None:
            for process in linked_process:
                linked_waste_process = WasteProcess.new(parent, process_name, qty, unit, process)

                waste_process.set_linked_process(linked_waste_process)
                parent.waste_processes.append(linked_waste_process)

        return waste_process

    # ================================
    # Setters
    # ================================
    def set_name(self, name):
        """Set name of the waste process.

        Parameters
        ----------
        name : str
            Name of the waste process.
        """
        self.name = name

        return self
    
    def set_parent(self, parent):
        """Set parent Waste object of the Waste Processing.

        Parameters
        ----------
        parent : ~pod_lca.eol.Waste
            Waste object for which the waste processing belong.
        """
        self.parent = parent

        return self

    def set_process_name(self, name):
        """Set the process name.

        Parameters
        ----------
        name : {'Landfill', 'Recycle', 'Compost', 'Incinerate'}
                End-of-life pathway:

                - `'Landfill'`: transporting waste to a landfill.
                - `'Recycle'`: transporting waste to a recycler.
                - `'Compost'`: transporting to a composting facility.
                - `'Incinerate'`: transporting to an incinerator.
        """
        self.process_name = name

        return self

    def set_life_cycle_stage(self, life_cycle_stage):
        """Set life cycle stage of the product/process.

        Parameters
        ----------
        life_cycle_stage : {'C3', 'C4', 'D'}
            Life cycle stage of the product/process.
        """
        if self.get_life_cycle_stage() is None:
            self.life_cycle_stage = life_cycle_stage
        else:
            previous_stage = self.get_life_cycle_stage()
            self.life_cycle_stage = life_cycle_stage

            impact_obj = self.get_impacts()
            parent_impacts_list = self.get_parent().get_impacts()[previous_stage]
            for impact in parent_impacts_list:
                if impact == impact_obj:
                    parent_impacts_list.remove(impact_obj)
                    break

            self.get_parent().get_impacts()[life_cycle_stage].append(impact_obj)

        return self

    def set_location(self, location):
        """Set location of the waste process facility.

        Parameters
        ----------
        location : ~pod_lca.location.Location
            Location of the waster process facility.
        """
        self.location = location
        self.get_transportation_leg().set_shipping_destination(location)

        return self

    def set_linked_process(self, process):
        """Set a linked process to the current process.

        Parameters
        ----------
        process : ~pod_lca.eol.WasteProcess
            Secondary process following the current process.
        """
        self.linked_to = process
        process.linked_from = self

        return self

    # ================================
    # Getters
    # ================================
    def get_name(self):
        """Get name of the waste process.

        Returns
        -------
        str
            Name of the waste process.
        """
        return self.name
    
    def get_parent(self):
        """Get parent Waste object of the Waste Processing.

        Returns
        -------
        ~pod_lca.eol.Waste
            Waste object for which the waste processing belong.
        """
        return self.parent

    def get_process_name(self):
        """Get the process name.

        Returns
        -------
        str
            Name of the process: e.g., 'Landfill', 'Recycle', 'Compost'
        """
        return self.process_name

    def get_qty(self):
        """Get quantity of the parent subjected to this waste process.

        Returns
        -------
        float
            Quantity of the parent object subjected to this process.
        """
        total_waste_quantity = self.get_parent().get_qty()
        percentage_in_process = self.get_parent().get_process_mix()[self.get_process_name()]

        return total_waste_quantity * percentage_in_process

    def get_unit(self):
        """Get unit of measurement for the waste amount processed.

        Returns
        -------
        ~pod_lca.units.Unit
            Unit of measurement.
        """
        return self.get_parent().get_unit()

    def get_weight(self):
        """Get weight of the parent subjected to this waste process.

        Returns
        -------
        float
            Quantity of the parent object subjected to this process.
        """
        total_waste_quantity = self.get_parent().get_weight()
        percentage_in_process = self.get_parent().get_process_mix()[self.get_process_name()]

        return total_waste_quantity * percentage_in_process

    def get_weight_unit(self):
        """Get unit of measurement for the weight of waste processed.

        Returns
        -------
        ~pod_lca.units.Unit
            Unit of measurement.
        """
        return self.get_parent().get_weight().unit

    def get_life_cycle_stage(self):
        """Retrieve the life cycle stage corresponding to the waste process.

        Returns
        -------
        str
            Corresponding life cycle stage.
        """
        return self.life_cycle_stage

    def get_unit_impacts(self):
        """Get unit impacts of the waste process.

        Returns
        -------
        ~pod_lca.impacts.Impacts
            Unit impacts of the process.
        """
        self.update_unit_inventories()
        return self.unit_impacts

    def get_unit_emissions(self):
        """Get unit emissions of the waste process.

        Returns
        -------
        ~pod_lca.impacts.Emissions
            Unit emissions of the process.
        """
        self.update_unit_inventories()
        return self.unit_emissions

    def get_unit_biogenic_emissions(self):
        """Get stored-biogenic-carbon emissions of the waste process.

        Returns
        -------
        ~pod_lca.impacts.Emissions
            Unit emissions attributable to stored biogenic carbon.
        """
        self.update_unit_inventories()
        return self.unit_biogenic_emissions

    def get_linked_process(self, to=True):
        """Get the linked process to the current process.

        Parameters
        ----------
        to : bool
            If True, return the process linked to, else linked from.

        Returns
        -------
        ~pod_lca.eol.WasteProcess
            Secondary process following the current process.
        """
        if to:
            return self.linked_to
        else:
            return self.linked_from

    def get_transportation_leg(self):
        """Get the transportation leg corresponding to the end-of-life pathway.

        Returns
        -------
        ~pod_lca.transportation.TransportationLeg
            Secondary process following the current process.
        """
        return self.transporation_leg

    # ================================
    # Methods
    # ================================
    def update_unit_inventories(self):
        """Set unit impacts of the waste process."""
        material = self.get_parent().get_impact_database_entry()
        process = self.get_process_name()
        life_cycle_stage = self.get_life_cycle_stage()
        unit = self.get_unit()
        database = self.get_parent().get_eol_process_impact_database()

        database_entry = database.get_data_entry(material, process, life_cycle_stage)

        declared_unit = database_entry[database.get_unit_key()]
        conversion_factor = declared_unit.convert_to(unit)

        impacts = {key: database_entry[key] * conversion_factor for key in self.unit_impacts.record_attr_dict}
        emissions = {key: database_entry[key] * conversion_factor for key in self.unit_emissions.record_attr_dict}

        biogenic_emissions = {"CO2": 0.0, "CH4": 0.0}
        if life_cycle_stage in ["C3", "C4"]:
            waste = self.get_parent()
            material = waste.get_parent()
            waste_qty = waste.get_qty()
            stored_biogenic_co2 = material.get_carbon_storage().get_biogenic_carbon_storage_qty(
                KG_CARBON_DIOXIDE
            )

            if waste_qty:
                co2_emission_percentage = database_entry[
                    "% stored bioC emitted as CO2"
                ]
                ch4_emission_percentage = database_entry[
                    "% stored bioC emitted as CH4"
                ]
                co2_fraction = (
                    0.0
                    if co2_emission_percentage == "---"
                    else float(co2_emission_percentage.rstrip("%")) / 100
                )
                ch4_fraction = (
                    0.0
                    if ch4_emission_percentage == "---"
                    else float(ch4_emission_percentage.rstrip("%")) / 100
                )
                molecular_weights = DataImporter.json_to_dict(
                    config["file_paths"]["drf"]["MOLECULER_WEIGHT"]
                )
                biogenic_emissions["CO2"] = stored_biogenic_co2 * co2_fraction / waste_qty
                biogenic_emissions["CH4"] = (
                    stored_biogenic_co2
                    * ch4_fraction
                    * molecular_weights["CH4"]
                    / molecular_weights["CO2"]
                    / waste_qty
                )

            ipcc_report_version = config["setup"]["drf"]["IPCC_REPORT_VERSION"]
            ch4_gwp_characterization_factors = config["setup"]["drf"][
                "BIOGENIC_CH4_GWP_CHARACTERIZATION_FACTORS"
            ]
            try:
                ch4_gwp_characterization_factor = (
                    ch4_gwp_characterization_factors[ipcc_report_version]
                )
            except KeyError as error:
                raise ValueError(
                    f"IPCC report version '{ipcc_report_version}' is not recognized."
                ) from error

            biogenic_gwp = (
                biogenic_emissions["CO2"] * 1.0
                + biogenic_emissions["CH4"] * ch4_gwp_characterization_factor
            )
            base_gwp = impacts["GWP"]
            if isnan(base_gwp):
                base_gwp = sum(
                    0.0 if isnan(impacts[category]) else impacts[category]
                    for category in ("GWP_fossil", "GWP_biogenic", "GWP_luluc")
                )
            impacts["GWP"] = base_gwp + biogenic_gwp
            impacts["GWP_biogenic"] = (
                0.0 if isnan(impacts["GWP_biogenic"]) else impacts["GWP_biogenic"]
            ) + biogenic_gwp

        self.unit_impacts.update_qty(impacts)
        self.unit_emissions.update_qty(emissions)
        self.unit_biogenic_emissions.clear_qty()
        self.unit_biogenic_emissions.update_qty(biogenic_emissions)
        if any(biogenic_emissions.values()):
            profile_name = database_entry["Biogenic C temporal emission profile"]
            emission_start_year = self.get_parent().get_production_year()
            if profile_name == "Pulse":
                profile = UniformEmissionProfile.unit_pulse(at=emission_start_year)
            elif profile_name == "Exponential decay":
                profile = ExponentDecayEmissionProfile.from_decay_rate(
                    start=emission_start_year,
                    decay_rate=config["setup"]["drf"][
                        "DEFAULT_BIOGENIC_CARBON_LANDFILL_DECAY_RATE"
                    ],
                )
            else:
                raise ValueError(
                    f"Biogenic carbon temporal emission profile '{profile_name}' "
                    f"is not recognized for {process}, {material}, {life_cycle_stage}."
                )
            self.unit_biogenic_emissions.set_temporal_emission_profile(profile)


if __name__ == "__main__":
    pass
