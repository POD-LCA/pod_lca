
__author__ = ["POD/LCA Team"]
__copyright__ = "University of Washington"
__license__ = "Modified BSD License"
__email__ = "kiun@uw.edu"
__version__ = "0.1.0"

from pathlib import Path

from ..impacts import Emissions
from ..impacts import Impacts
from ..impacts import BuildingMaterialImpactsDatabase
from ...utilities import config


class ProductScopeMixins:
    """ Methods for calculation of A1-A3 impacts
    """

    # ================================
    # Database Methods
    # ================================
    def set_material_database(self, file_path=None):
        """ Set the impact database for materials (A1-A3). If file path is not provided, the default database will be used.
        
        Parameters
        ----------
        file_path : str
            Filepath to the csv file containing impact data. The csv file must contain headers 'sctg code' and 'eol material' in addition to the 
        """
        if file_path is None:
            file_path = config['file_paths']['building']['DEFAULT_IMPACT_DATABASE']
        if isinstance(file_path, (str, Path)):
            impact_database = BuildingMaterialImpactsDatabase.new("impact database")
            impact_database.set_primary_key('Product')
            impact_database.set_qty_key('Declared qty')
            impact_database.set_unit_key('Declared unit')
            impact_database.set_variability_key('Value')
            impact_database.set_geography_key('Geography')
            impact_database.set_data(file_path,
                                     impact_headers_map={
                                         'GWP-fossil (AR5) [kg CO2 eq/declared unit]': 'GWP_fossil',
                                         'GWP-biogenic (AR5) [kg CO2 eq/declared unit]': 'GWP_biogenic',
                                         'GWP-luluc (AR5) [kg CO2 eq/declared unit]': 'GWP_luluc',
                                     },
                                     density_headers = [
                                         'Density',
                                         'Density unit'
                                     ],
                                     additional_headers={
                                         'CLF Baselines Report Category 1': str,
                                         'CLF Baselines Report Category 2': str,
                                         config["setup"]["impacts"]["BIOGENIC_CARBON_STORAGE_POTENTIAL_DATABASE_HEADER"]: str,
                                         config["setup"]["impacts"]["BIOGENIC_CARBON_STORAGE_PERCENTAGE_DATABASE_HEADER"]: float,
                                         config["setup"]["impacts"]["BIOGENIC_MATERIAL_MOISTURE_CONTENT_DATABASE_HEADER"]: float,
                                         config["setup"]["impacts"]["BIOGENIC_MATERIAL_GROWTH_MODEL_DATABASE_HEADER"]: str,
                                         config["setup"]["impacts"]["BIOGENIC_MATERIAL_ROTATION_PERIOD_DATABASE_HEADER"]: float,
                                         config["setup"]["impacts"]["ACCELERATED_CARBONATION_POTENTIAL_DATABASE_HEADER"]: str,
                                         'Compressive strength (Mpa)': float,
                                         'Compressive strength (psi)': float,
                                         'Cement Content (kg/m3)': float,
                                         'Fly Ash addition': float,
                                         'Slag addition': float,
                                         'Silica Fume addition': float,
                                         'Limestone addition': float,
                                         'sctg code': 'category',
                                         'eol material': 'category',
                                         'waste_rate_category':'category',
                                         'bio-based': 'boolean',
                                         'DRF Category': 'category',
                                         'Thickness': object, # FIXME: this should be float---potential issue in data
                                         'Thickness unit': 'category',
                                         'Roughness': 'category',
                                         'Thermal conductivity': float,
                                         'RSI /inch (m2C/W)': float, 
                                         'Specific Heat J/kg-K': float,
                                         'Thermal Absorptance': float,
                                         'Solar Absorptance': float,
                                         'Visible Absorptance': float,
                                         'Solar Transmittance at Normal Incidence': float,
                                         'Front Side Visible Reflectance at Normal Incidence': float,
                                         'Back Side Solar Reflectance at Normal Incidence': float,
                                         'Visible Transmittance at Normal Incidence': float,
                                         'Front Side Visible Reflectance at Normal Incidence': float,
                                         'Back Side Visible Reflectance at Normal Incidence': float,
                                         'Infrared Transmittance at Normal Incidence': float,
                                         'Front Side Infrared Hemispherical Emissivity': float,
                                         'Back Side Infrared Hemispherical Emissivity': float
                                         })
            self.material_impact_database = impact_database
        else:
            raise TypeError("Database input not recognized")
        
    def get_material_impact_database(self):
        """ Get the impact database for materials (A1-A3).
        
        Returns
        -------
        ~pod_lca.impacts.ImpactsDatabase
            Impact database object.
        """
        return self.material_impact_database

    # ================================
    # Inventory Records Methods
    # ================================        
    def get_product_impacts(self, objs=False):
        """ Get A1-A3 impacts of the building.

        Parameters
        ----------
        objs : bool, optional
            If True, return a list of impacts objects for each material. 
            If False, return a single impacts object for the entire building. Default is False.

        Returns
        -------
        ~pod_lca.impacts.Impacts or list of ~pod_lca.impacts.Impacts
            A1-A3 impacts of the building. List of impacts if Objs is True.
        """
        impacts = [] if objs else Impacts.from_parent(self)
        assemblies = self.get_assemblies()
        for assembly in assemblies:
            materials = assembly.get_materials()
            for material in materials:
                if objs:
                    impacts.append(material.get_product_impacts())
                else:
                    impacts += material.get_product_impacts()

        return impacts

    def get_product_emissions(self, objs=False):
        """ Get A1-A3 emissions of the building.

        Parameters
        ----------
        objs : bool, optional
            If True, return a list of emissions objects for each material. 
            If False, return a single emissions object for the entire building. Default is False.
        
        Returns
        -------
        ~pod_lca.impacts.Emissions, list of ~pod_lca.impacts.Emissions
            A1-A3 emissions of the building. List of emissions if Objs is True.
        """        
        emissions = [] if objs else Emissions.from_parent(self)
        for assembly in self.get_assemblies():
            for material in assembly.get_materials():
                material_emissions = material.get_product_emissions(objs=True)
                if objs:
                    emissions.extend(material_emissions)
                else:
                    for emission in material_emissions:
                        emissions += emission

        return emissions


if __name__ == '__main__':
    pass
