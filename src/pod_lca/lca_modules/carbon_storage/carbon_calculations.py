__author__ = ["POD/LCA Team"]
__copyright__ = "University of Washington"
__license__ = "Modified BSD License"
__email__ = "kiun@uw.edu"
__version__ = "0.1.0"

from ...units import KILOGRAM
from ...units import Quantity as Q
from ...utilities import config
from ...utilities import DataImporter
from ...utilities import log


def get_dry_mass(wet_mass, moisture_content):
    """Get the dry mass given wet mass and moisture content.

    Parameters
    ----------
    wet_mass : ~pod_lca.units.Quantity
        Wet mass.
    moisture_content : float
        Moisture content at wet condition.

    Returns
    -------
    float
        Mass at 0.00 moisture content.
    """
    return wet_mass / (1 + moisture_content)

def get_biogenic_carbon_content(**kwargs):
    """Determine biogenic carbon content.

    Other Parameters
    ----------------
    carbon_composition : float
        Carbon content as a percentage of dry mass.
    wet_mass : ~pod_lca.units.Quantity
        Wet mass of the product.
    dry mass : ~pod_lca.units.Quantity
        Dry mass of the product.
    dry_density : ~pod_lca.units.Quantity
        Dry density of the product.
    moisture_content : float
        Moisture content of the wet product.
    volume : ~pod_lca.units.Quantity
        Volume of the product.
    area : ~pod_lca.units.Quantity
        Area of the product.
    thickness : ~pod_lca.units.Quantity
        Thickness of the product.

    Returns
    -------
    ~pod_lca.units.Quantity
        Biogenic carbon content of the product.
    """
    carbon_percentage_dry = kwargs.get("carbon_composition", 0.0)

    dry_mass = kwargs.get("dry_mass", None)
    wet_mass = kwargs.get("wet_mass", None)
    moisture_content = kwargs.get("moisture_content", None)
    if (dry_mass is None) and (wet_mass is not None) and (moisture_content is not None):
        dry_mass = get_dry_mass(wet_mass, moisture_content)

    if dry_mass is not None:
        return dry_mass * carbon_percentage_dry

    volume = kwargs.get("volume", None)
    dry_density = kwargs.get("dry_density", None)

    if (volume is not None) and (dry_density is not None):
        return volume * dry_density * carbon_percentage_dry

    area = kwargs.get("area", None)
    thickness = kwargs.get("thickness", None)

    if (area is not None) and (thickness is not None) and (dry_density is not None):
        return area * thickness * dry_density * carbon_percentage_dry

    log("Data insuficient to determine carbon content.", "Warn")

    return Q(0, KILOGRAM)

def get_biogenic_carbon_dioxide_content(biogenic_carbon_content):
    """Get the biigenic carbon dioxide content from the biogenic carbon content.

    Parameters
    ----------
    biogenic_carbon_content : float
        Biogenic carbon content.

    Returns
    -------
    float
        Biogenic CO2 content.
    """
    molecular_weight_dict = DataImporter.json_to_dict(config["file_paths"]["drf"]["MOLECULER_WEIGHT"])

    return biogenic_carbon_content * molecular_weight_dict["CO2"] / molecular_weight_dict["C"]


def get_mineral_carbonation_rate_factor(compressive_strength, exposure_class):
    """Get the carbonation rate factor based on compressive strength and exposure class.

    Parameters
    ----------
    compressive_strength : float
        Compressive strength of the concrete in MPa.
    exposure_class : str
        Exposure class of the concrete.

    Returns
    -------
    float
        Carbonation rate factor in mm/year^0.5.
    """
    if exposure_class.lower() == "outdoor, exposed to rain":
        if compressive_strength < 16:
            return 5.5
        elif 16 <= compressive_strength <= 25:
            return 2.7
        elif 25 < compressive_strength <= 35:
            return 1.6
        elif compressive_strength > 35:
            return 1.1
        else:
            log(f"Compressive strength {compressive_strength} not found in carbonation rate factor data.", "Warn")
            return 0.0  # Default factor if compressive strength is not found

    elif exposure_class.lower() == "outdoor, sheltered from rain":
        if compressive_strength < 16:
            return 11
        elif 16 <= compressive_strength <= 25:
            return 6.6
        elif 25 < compressive_strength <= 35:
            return 4.4
        elif compressive_strength > 35:
            return 2.7
        else:
            log(f"Compressive strength {compressive_strength} not found in carbonation rate factor data.", "Warn")
            return 0.0  # Default factor if compressive strength is not found

    elif exposure_class.lower() == "indoor, with cover":
        if compressive_strength < 16:
            return 11.6
        elif 16 <= compressive_strength <= 25:
            return 6.9
        elif 25 < compressive_strength <= 35:
            return 4.6
        elif compressive_strength > 35:
            return 2.7
        else:
            log(f"Compressive strength {compressive_strength} not found in carbonation rate factor data.", "Warn")
            return 0.0  # Default factor if compressive strength is not found
        
    elif exposure_class.lower() == "indoor, without cover":
        if compressive_strength < 16:
            return 16.5
        elif 16 <= compressive_strength <= 25:
            return 9.9
        elif 25 < compressive_strength <= 35:
            return 6.6
        elif compressive_strength > 35:
            return 3.8
        else:
            log(f"Compressive strength {compressive_strength} not found in carbonation rate factor data.", "Warn")
            return 0.0  # Default factor if compressive strength is not found

    elif exposure_class.lower() == "in ground":
        if compressive_strength < 25:
            return 1.1
        elif 25 <= compressive_strength <= 35:
            return 0.8
        elif compressive_strength > 35:
            return 0.5
        else:
            log(f"Compressive strength {compressive_strength} not found in carbonation rate factor data.", "Warn")
            return 0.0  # Default factor if compressive strength is not found
    
    else:
        log(f"Exposure class {exposure_class} not found in carbonation rate factor data.", "Warn")
        return 0.0  # Default factor if exposure class is not found

def get_correction_factor_for_scm_content(limestone=0.0, fly_ash=0.0, slag=0.0, silica_fume=0.0,):
    """Get the correction factor for SCM content.

    Parameters
    ----------
    limestone : float
        Limestone addition as a mass percentage of cement.
    fly_ash : float
        Fly ash addition as a mass percentage of cement.
    slag : float
        Slag addition as a mass percentage of cement.
    silica_fume : float
        Silica fume addition as a mass percentage of cement.

    Returns
    -------
    float
        Correction factor for SCM content.
    """
    # Correction factors based on EN16757 values

    limestone_factor = 1.0
    fly_ash_factor = 1.0
    slag_factor = 1.0
    silica_fume_factor = 1.0

    if 0.0 <= limestone <= 0.1:
        limestone_factor = 1.0
    elif 0.1 < limestone < 0.2:
        limestone_factor = 1.05
    elif 0.2 <= limestone < 0.3:
        limestone_factor = 1.10
    else:
        log(f"Limestone content {limestone} not found in correction factor data. Default factor of 1.0 used.", "Warn")
        limestone_factor = 1.0

    if 0.0 <= fly_ash <= 0.1:
        fly_ash_factor = 1.0
    elif 0.1 < fly_ash < 0.2:
        fly_ash_factor = 1.05
    elif 0.2 <= fly_ash < 0.3:
        fly_ash_factor = 1.075
    elif 0.3 <= fly_ash < 0.4:
        fly_ash_factor = 1.1
    else:
        log(f"Fly ash content {fly_ash} not found in correction factor data. Default factor of 1.0 used.", "Warn")
        fly_ash_factor = 1.0

    if slag == 0.0:
        slag_factor = 1.0
    elif 0.0 < slag <= 0.1:
        slag_factor = 1.05
    elif 0.1 < slag < 0.2:
        slag_factor = 1.1
    elif 0.2 <= slag < 0.3:
        slag_factor = 1.15
    elif 0.3 <= slag < 0.4:
        slag_factor = 1.2
    elif 0.4 <= slag < 0.6:
        slag_factor = 1.25
    elif 0.6 <= slag < 0.8:
        slag_factor = 1.3
    else:
        log(f"Slag content {slag} not found in correction factor data. Default factor of 1.0 used.", "Warn")
        slag_factor = 1.0

    if silica_fume == 0.0:
        silica_fume_factor = 1.0
    elif 0.0 < silica_fume <= 0.1:
        silica_fume_factor = 1.05
    elif 0.1 < silica_fume < 0.2:
        silica_fume_factor = 1.1
    else:
        log(f"Silica fume content {silica_fume} not found in correction factor data. Default factor of 1.0 used.", "Warn")
        silica_fume_factor = 1.0


    # Combine the factors multiplicatively
    correction_factor = limestone_factor * fly_ash_factor * slag_factor * silica_fume_factor

    return correction_factor

def get_corrected_carbonation_rate_factor(k, correction_factor):
    """Get the corrected carbonation rate factor based on the correction factor for SCM content.

    Parameters
    ----------
    k : float
        Carbonation rate factor in mm/year^0.5.
    correction_factor : float
        Correction factor for supplementary cementitious material (SCM) content(s).

    Returns
    -------
    float
        Corrected carbonation rate factor in mm/year^0.5.
    """
    return k * correction_factor

def get_degree_of_carbonation(exposure_class):
    """Get the degree of carbonation based on exposure class.

    Parameters
    ----------
    exposure_class : str
        Exposure class of the concrete.

    Returns
    -------
    float
        Degree of carbonation (between 0 and 1).
    """
    if exposure_class.lower() == "outdoor, exposed to rain":
        return 0.85
    elif exposure_class.lower() == "outdoor, sheltered from rain":
        return 0.75
    elif exposure_class.lower() == "indoor, with cover":
        return 0.4
    elif exposure_class.lower() == "indoor, without cover":
        return 0.4
    elif exposure_class.lower() == "in ground":
        return 0.85
    else:
        log(f"Exposure class {exposure_class} not found in degree of carbonation data.", "Warn")
        return 0.0  # Default degree if exposure class is not found


def get_carbonation_depth(k, t):
    """Get the carbonation depth based on carbonation rate factor and time.

    Parameters
    ----------
    k : float
        Carbonation rate factor in mm/year^0.5.
    t : float
        Time in years.

    Returns
    -------
    float
        Carbonation depth in mm.
    """
    return k * (t ** 0.5)


def get_carbonated_volume(carbonation_depth, exposed_surface_area_to_volume_ratio, volume):
    """Get the carbonated volume based on carbonation depth, exposed surface area to volume ratio, and total volume of concrete.

    Parameters
    ----------
    carbonation_depth : float
        Carbonation depth in m.
    exposed_surface_area_to_volume_ratio : float
        Exposed surface area to volume ratio in 1/m.
    volume : ~pod_lca.units.Quantity
        Volume of the concrete product in m^3.

    Returns
    -------
    float
        Carbonated concrete volume in m^3.
    """
    carbonated_volume = carbonation_depth * exposed_surface_area_to_volume_ratio * volume
    
    if carbonated_volume > volume: # carbonated volume cannot exceed total volume
        carbonated_volume = volume
        
    return carbonated_volume

def get_carbonation_uptake(carbonated_volume, cement_content, degree_of_carbonation, max_theor_uptake=0.49):
    """Get the carbonation uptake based on carbonated volume, cement content, maximum theoretical uptake, and degree of carbonation.

    Parameters
    ----------
    carbonated_volume : float
        Carbonated concrete volume in m^3.
    cement_content : float
        Cement content in kg/m^3.
    max_theor_uptake : float
        Maximum theoretical carbonation uptake in kg CO2/kg cement. The default value is 0.49 for Type I Portland cement.
    degree_of_carbonation : float
        Degree of carbonation (between 0 and 1).

    Returns
    -------
    float
        Carbonation uptake in kg CO2.
    """
    return carbonated_volume * cement_content * max_theor_uptake * degree_of_carbonation

if __name__ == "__main__":
    pass
