
__author__ = ["POD/LCA Team"]
__copyright__ = "University of Washington"
__license__ = "Modified BSD License"
__email__ = "kiun@uw.edu"
__version__ = "0.1.0"

from copy import copy
from math import isfinite

from ..carbon_storage.carbon_calculations import get_carbonation_uptake
from ..carbon_storage.carbon_calculations import get_carbonated_volume
from ..carbon_storage.carbon_calculations import get_carbonation_depth
from ..carbon_storage.carbon_calculations import get_corrected_carbonation_rate_factor
from ..carbon_storage.carbon_calculations import get_correction_factor_for_scm_content
from ..carbon_storage.carbon_calculations import get_degree_of_carbonation
from ..carbon_storage.carbon_calculations import get_mineral_carbonation_rate_factor
from ..impacts import Emissions
from ..impacts import Impacts
from ..impacts import InverseSquareRootEmissionProfile
from ...units import CUBIC_METER
from ...utilities import config
from ...utilities import DataImporter

class UseMixins:
    """ Methods for calculation of B1-B4 impacts
    """
    
    # ================================
    # Inventory Records Methods
    # ================================ 
    def get_replacement_impacts(self, objs=False):
        """ Get B4 impacts of the building.

        Parameters
        ----------
        objs : bool, optional
            If True, return a list of impacts objects for each material. 
            If False, return a single impacts object for the entire building. Default is False.
        
        Returns
        -------
        ~pod_lca.impacts.Impacts or list of ~pod_lca.impacts.Impacts
            B4 impacts of the building. List of impacts if objs is True.
        """
        impacts = [] if objs else Impacts.from_parent(self)

        for assembly in self.get_assemblies():
            for material in assembly.get_materials():
                replacements = material.get_replacement_materials()
                if replacements is not None:
                    for replacement in replacements:
                        if objs:
                            replacement_impact = [replacement.get_product_impacts(),
                                                  *replacement.get_transportation_impacts(objs=True),
                                                  *replacement.get_eol_impacts(objs=True),
                                                  replacement.get_construction_impacts()]
                            impacts.extend(replacement_impact)
                        else:
                            replacement_impact = (replacement.get_product_impacts() + 
                                                  replacement.get_transportation_impacts() + 
                                                  replacement.get_eol_impacts() + 
                                                  replacement.get_construction_impacts())
                            impacts += replacement_impact

        return impacts

    def get_replacement_emissions(self, objs=False):
        """ Get B4 emissions of the building.

        Parameters
        ----------
        objs : bool, optional
            If True, return a list of impacts objects for each material. 
            If False, return a single impacts object for the entire building. Default is False.
                
        Returns
        -------
        ~pod_lca.impacts.Emissions or list of ~pod_lca.impacts.Emissions
            B4 emissions of the building. List of emissions if objs is True.
        """
        emissions = [] if objs else Emissions.from_parent(self)
        temporality = config["setup"]["impacts"]["BIOMASS_GROWTH_MODEL_TEMPORALITY"]

        for assembly in self.get_assemblies():
            for material in assembly.get_materials():
                replacements = material.get_replacement_materials()
                if replacements is not None:
                    for replacement in replacements:
                        replacement_emissions = [
                            *replacement.get_product_emissions(objs=True),
                            *replacement.get_transportation_emissions(objs=True),
                            *replacement.get_eol_emissions(objs=True),
                            *replacement.get_construction_emissions(objs=True),
                        ]

                        for emission in replacement_emissions:
                            output_emission = copy(emission)
                            profile = output_emission.get_temporal_emission_profile()
                            if profile is not None:
                                profile = copy(profile)
                                start_year = replacement.get_production_year()
                                if (
                                    temporality == "Growth"
                                    and profile.get_name() == "Biomass growth"
                                ):
                                    start_year -= profile.get_duration()
                                profile.set_start(start_year)
                                output_emission.set_temporal_emission_profile(profile)

                            if objs:
                                parent = output_emission.get_parent()
                                output_parent = copy(
                                    parent if parent is not None else replacement
                                )
                                output_parent.life_cycle_stage = "B4"
                                output_emission.set_parent(output_parent)
                                emissions.append(output_emission)
                            else:
                                emissions += output_emission

        return emissions

    def get_use_emissions(self, objs=False):
        """Get B1 mineral-carbonation CO2 uptake removals (negative emissions).

        Uptake is distributed over each installation's service interval using an
        inverse-square-root profile. Replacements start a new carbonation profile.
        """
        emissions = [] if objs else Emissions.from_parent(self)
        geometry_data = DataImporter.csv_to_pandas(
            config["file_paths"]["carbon"]["MINERAL_CARBONATION_BUILDING_GEOMETRY"]
        )
        geometry_lookup = {
            (str(row["Assembly Python Class"]).strip(), str(row["omniclass"]).strip()): row
            for _, row in geometry_data.iterrows()
        }
        building_end_year = self.get_built_year() + self.get_life_span()

        for assembly in self.get_assemblies():
            assembly_type = type(assembly).__name__
            for material in assembly.get_materials():
                if not material.get_carbon_storage().get_mineral_carbonation_potential():
                    continue

                database = material.get_impact_database()
                if database is None:
                    raise ValueError(f"No building materials database is available for '{material.get_name()}'.")
                data_entry = database.get_data_entry(
                    material_name=material.get_material_database_entry(),
                    variability_level=material.get_impact_variability_level(),
                )
                cement_header = "Cement Content (kg/m3)"
                strength_header_mpa = "Compressive strength (Mpa)"
                strength_header_psi = "Compressive strength (psi)"
                cement_content = float(data_entry[cement_header]) if cement_header in data_entry else None
                compressive_strength_mpa = float(data_entry[strength_header_mpa]) if strength_header_mpa in data_entry else None
                compressive_strength_psi = float(data_entry[strength_header_psi]) if strength_header_psi in data_entry else None


                if cement_content is None and compressive_strength_mpa is None and compressive_strength_psi is None:
                    continue
                if cement_content is None:
                    raise ValueError(f"Carbonation cement content is missing for material '{material.get_name()}'.")
                if compressive_strength_mpa is None and compressive_strength_psi is None:
                    raise ValueError(f"Carbonation compressive strength is missing for material '{material.get_name()}'.")
                if compressive_strength_mpa is None:
                    conversion_factor_psi_to_mpa = 0.00689476 #TODO: consider adding pressure units to common units and units map for conversion
                    compressive_strength_mpa = compressive_strength_psi * conversion_factor_psi_to_mpa
                if compressive_strength_mpa <= 0 or cement_content < 0:
                    raise ValueError(f"Carbonation properties are invalid for material '{material.get_name()}'.")

                scm_values = {
                    "limestone": float(data_entry["Limestone addition"]) if "Limestone addition" in data_entry else None,
                    "fly_ash": float(data_entry["Fly Ash addition"]) if "Fly Ash addition" in data_entry else None,
                    "slag": float(data_entry["Slag addition"]) if "Slag addition" in data_entry else None,
                    "silica_fume": float(data_entry["Silica Fume addition"]) if "Silica Fume addition" in data_entry else None,
                }
                omniclass = "N/A"
                get_omniclass_element = getattr(material, "get_omniclass_element", None)
                if callable(get_omniclass_element):
                    omniclass = get_omniclass_element() or "N/A"

                geometry_key = (assembly_type, str(omniclass).strip())
                geometry = geometry_lookup.get(geometry_key)
                if geometry is None:
                    raise LookupError(
                        f"No carbonation geometry mapping for assembly '{assembly_type}' and "
                        f"OmniClass '{omniclass}' (material '{material.get_name()}')."
                    )

                exposure_class = str(geometry["Default Exposure class"]).strip()
                if exposure_class.lower() not in {
                    "outdoor, exposed to rain",
                    "outdoor, sheltered from rain",
                    "indoor, with cover",
                    "indoor, without cover",
                    "in ground",
                }:
                    raise ValueError(
                        f"Unrecognized carbonation exposure class '{exposure_class}' for material "
                        f"'{material.get_name()}'."
                    )
                surface_area_to_volume_ratio = geometry["SA:V ratio"] if "SA:V ratio" in geometry else None
                if surface_area_to_volume_ratio <= 0:
                    raise ValueError(f"Carbonation SA:V ratio is invalid for material '{material.get_name()}'.")

                concrete_material_type = data_entry["CLF Baselines Report Category 2"] if "CLF Baselines Report Category 2" in data_entry else None
                if concrete_material_type.lower() == "concrete masonry units":
                    surface_area_to_volume_ratio = 40

                rate_factor = get_mineral_carbonation_rate_factor(compressive_strength_mpa, exposure_class)
                scm_correction = get_correction_factor_for_scm_content(**scm_values)
                corrected_rate_factor = get_corrected_carbonation_rate_factor(rate_factor, scm_correction)
                installations = [material, *(material.get_replacement_materials() or [])]

                for installation in installations:
                    start_year = installation.get_production_year()
                    if start_year is None:
                        raise ValueError(f"Production year is missing for material '{material.get_name()}'.")
                    remaining_life = building_end_year - start_year
                    if remaining_life <= 0:
                        continue

                    service_life = installation.get_service_life()
                    if service_life is not None and service_life <= 0:
                        raise ValueError(f"Service life is invalid for material '{material.get_name()}'.")
                    duration = remaining_life if service_life is None else min(service_life, remaining_life)
                    if duration <= 0:
                        continue

                    volume = installation.get_qty(CUBIC_METER)
                    if not isfinite(volume) or volume < 0:
                        raise ValueError(f"Concrete volume is invalid for material '{material.get_name()}'.")
                    carbonation_depth = get_carbonation_depth(corrected_rate_factor, duration) / 1000
                    carbonated_volume = get_carbonated_volume(
                        carbonation_depth, surface_area_to_volume_ratio, volume
                    )
                    uptake = get_carbonation_uptake(
                        carbonated_volume,
                        cement_content,
                        get_degree_of_carbonation(exposure_class),
                    )
                    if uptake == 0:
                        continue

                    parent = copy(material)
                    parent.set_life_cycle_stage("B1")
                    emission = Emissions.from_parent(parent)
                    emission.update_qty({"CO2": -uptake})
                    emission.set_temporal_emission_profile(
                        InverseSquareRootEmissionProfile.from_range(
                            start=start_year,
                            range=duration,
                            name="Concrete carbonation",
                        )
                    )
                    if objs:
                        emissions.append(emission)
                    else:
                        emissions += emission

        return emissions

    def get_use_impacts(self, objs=False):
        """Get B1 mineral-carbonation impacts from CO2 uptake."""
        impacts = [] if objs else Impacts.from_parent(self)
        impact_category = config["setup"]["impacts"]["ALL_CARBON_STORAGE_EFFECTS_IMPACT_CATEGORY"]

        for removal in self.get_use_emissions(objs=True):
            impact = Impacts.from_parent(removal.get_parent())
            impact.update_qty({impact_category: removal.get_record("CO2")})
            if objs:
                impacts.append(impact)
            else:
                impacts += impact

        return impacts


if __name__ == '__main__':
    pass
