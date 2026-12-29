
__author__ = ["POD/LCA Team"]
__copyright__ = "Univrsity of Washington"
__license__ = "Modified BSD License"
__email__ = "kiun@uw.edu"
__version__ = "0.1.0"

from copy import copy
from math import isnan

from ..carbon_storage import CarbonStorage
from ..eol.waste import Waste
from ..impacts import Emissions
from ..impacts import Impacts
from ..impacts import NormEmissionProfile
from ..impacts import UniformEmissionProfile
from ..materials_screening import Master
from ..materials_screening import Product
from ...units import KG_CARBON_DIOXIDE
from ...units import KILOGRAM
from ...units import UNITS_MAP
from ...units import Quantity
from ...utilities import config
from ...utilities import DataImporter
from ...utilities import log


class Material(Product):
    """ Material (contextual) that makes up assemblies in the building.
    
    Attributes
    ----------
    name : str
        Name of the building material.
    material_database_entry : str
        Identifier of LCA database entry corresponding to the material.
    lca_data_flag : bool
        Flag to indicate if LCA data are set.
    sctg_code : int
        SCTG code mapped to the material.
    eol_product : str
        End-of-life product name corresponding to the material.
    waste_rate : float
        Waste rate of the material during construction of the assembly/building.
    service_life_category : str
        Service life category at assembly level.
    service_life : float
        Service life of the material in years.  
    """
    
    def __init__(self):
        super().__init__()
        self.name = None

        # LCA attributes
        self.life_cycle_stage = 'A1-A3'
        self.material_database_entry = None
        self.variability_level = 'Baseline'
        self.lca_data_flag = False  # temp test variable
        self.sctg_code = None
        self.eol_product = None
        self.bio_based = None
        self.waste_rate = None
        self.service_life_category = None
        self.service_life = None
        self.is_replacement = False

        # impact objects
        self.waste_obj = None
        self.replacement_product = None
        self.construction_waste = None

    # ================================
    # Constructors
    # ================================
    @classmethod
    def new(cls, name, qty, material_database_entry, service_life_category=None):
        """ Create new structural material.
        
        Parameters
        ----------
        parent : ~pod_lca.building.Assembly
            Assembly to whcih the material belong.
        name : str
            Name of the product.
        qty : ~pod_lca.units.Quantity
            Product quantity.      
        material_database_entry : str
            Name of the impact database entry from which to use impacts.
        waste_rate : float
            Waste rate of the material during construction of the assembly/building. Default is 0.
        product_year : int, optional
            Year of the emissions from the material. If None, uses the year of the parent assembly. Default is None. 
        """
        material = cls()

        material.set_name(name)
        material.set_qty(qty)
        material.set_material_database_entry(material_database_entry)
        if service_life_category is not None:
            material.set_service_life_category(service_life_category)

        # set inventory objects
        material.impacts = Impacts.from_parent(material)
        material.emissions = Emissions.from_parent(material)
        material.carbon_storage = CarbonStorage.from_parent(material)
        material.unit_impacts = Impacts.from_parent(material)
        material.unit_emissions = Emissions.from_parent(material)
        material.unit_carbon_storage = CarbonStorage.from_parent(material)

        return material
    
    @classmethod
    def copy(cls, other, production_year):
        """ Create a copy of the material.
        
        Parameters
        ----------
        other : ~pod_lca.building.Material
            Material to be copied.
        production_year : int
            Year of the emissions from the material.
        is_replacement : bool
            Flag to indicate if the material is a replacement material. Default is False.

        Returns
        -------
        ~pod_lca.building.Material
            Material copied.
        """
        material = cls()

        material.set_name(other.get_name())
        material.set_material_database_entry(other.get_material_database_entry())
        material.variability_level = other.get_impact_variability_level()
        material.set_qty(Quantity(other.get_qty(), other.get_unit()))
        material.set_production_year(production_year)

        material.impacts = Impacts.from_parent(material)
        material.emissions = Emissions.from_parent(material)
        material.carbon_storage = CarbonStorage.from_parent(material)
        material.unit_impacts = Impacts.from_parent(material)
        material.unit_emissions = Emissions.from_parent(material)
        material.unit_carbon_storage = CarbonStorage.from_parent(material)

        pulse = UniformEmissionProfile.unit_pulse(at=production_year) # TODO: see if elimanable
        material.emissions.set_temporal_emission_profile(pulse)

        return material
    # ================================
    # Setters
    # ================================
    def set_parent(self, parent):
        """ Set the parent building assembly of the material.
        
        Parameters
        ----------
        parent : ~pod_lca.building.Assembly
            Building componet to which the material belong.
        """
        self.parent = parent
        self.set_building()

        return self

    def set_qty(self, qty):
        if isinstance(qty, Quantity):
            super().set_qty(qty.value)
            super().set_unit(qty.unit)
        else:
            super().set_qty(qty)

        # update replacement material qty
        if self.replacement_product is None:
             return None
        else:
            if isinstance(qty, Quantity):
                self.replacement_product.set_qty(qty.value)
                self.replacement_product.set_unit(qty.unit)
            else:
                self.replacement_product.set_qty(qty)

        # update eol material qty
        waste_product = self.get_waste_product()
        if waste_product is not None:
            waste_product.set_qty(qty)

        return self

    def set_life_cycle_stage(self, stage):
        """Set life cycle stage of the product/process.

        Parameters
        ----------
        stage : {'A1-A3', 'B4'}
            Life cycle stage of the product/process.
        """
        self.life_cycle_stage = stage

        return self
    
    def set_material_database_entry(self, material_database_entry):
        """Set material database entry name.
        
        Parameters
        ----------
        material_database_entry : str
            Name of the impact database entry from which to use impacts.
        """
        self.material_database_entry = material_database_entry

        if self.get_building() is not None:
            self.set_properties_from_database()
            self.set_replacement_material()

    def set_properties_from_database(self):
        """ Set properties from databases for LCA calculations."""
        database_entry_name = self.get_material_database_entry()

        replacement_materials = [] if self.get_replacement_materials() is None else self.get_replacement_materials()

        if database_entry_name in [None, '', 'N/A']:
            self.set_impact_database_entry(None)
            self.set_waste_rate(waste_rate_category='DEFAULT')
            for replacement_product in replacement_materials:
                replacement_product.set_impact_database_entry(None)
                replacement_product.set_waste_rate(waste_rate_category='DEFAULT')
        else:
            self.set_impact_database_entry(database_entry_name)
            for replacement_product in replacement_materials:
                replacement_product.set_impact_database_entry(database_entry_name)

            database = self.get_impact_database()
            data_entry = database.get_data_entry(
                database_entry_name,
                variability_level=self.get_impact_variability_level())

            # set thickness
            if data_entry['Thickness unit'] in [None, '', 'N/A', 'Null']:
                log(f"Thickness unit not specified for {self.get_name()}. Skipping thickness setting.", level='Warn')
            else:
                thickness = data_entry['Thickness']
                if isinstance(thickness, str):
                    thickness_unit = UNITS_MAP[data_entry['Thickness unit']]
                    self.set_thickness(thickness, thickness_unit)
                    for replacement_product in replacement_materials:
                        replacement_product.set_thickness(thickness, thickness_unit)
                else:
                    ValueError(f"Thickness value/unit not recognized for {self.get_name()}.")

            # set density
            if data_entry['Density unit'] in [None, '', 'N/A', 'Null']:
                log(f"Density unit not specified for {self.get_name()}. Skipping density setting.", level='Warn')
            else:
                density = data_entry['Density']
                if isinstance(density, (str, int, float)):
                    density_unit = data_entry['Density unit']
                    if isinstance(density_unit, str):
                        density_unit = UNITS_MAP[density_unit]
                    self.set_density(density, density_unit)
                    for replacement_product in replacement_materials:
                        replacement_product.set_density(density, density_unit)
                else:
                    ValueError(f"Density value/unit not recognized for {self.get_name()}.")

            # set transportation process
            sctg_code = data_entry['sctg code']
            if isinstance(sctg_code, (int, float)) and isnan(sctg_code) or (sctg_code in [999, '999', None, '', 'N/A', 'Null']):
                log(f"SCTG code not specified for {self.get_name()}. Skipping SCTG setting.", level='Warn')
            else:
                self.set_sctg_code(int(sctg_code))
                self.set_transportation(life_cycle_stage="A4")
                for replacement_product in replacement_materials:
                    replacement_product.set_sctg_code(sctg_code)
                    replacement_product.set_transportation(life_cycle_stage="A4")

            # set eol material
            eol_material = data_entry['eol material']
            if eol_material in [None, '', 'N/A', 'Null']:
                log(f"EOL material not specified for {self.get_name()}. Skipping EOL material setting.", level='Warn')
            else:
                if isinstance(eol_material, str):
                    bio_based_tag = data_entry['bio-based'] if 'bio-based' in data_entry else None
                    self.set_eol_material(eol_material, bio_based_tag)
                    self.set_waste_product()
                    for replacement_product in replacement_materials:
                        replacement_product.set_eol_material(eol_material, bio_based_tag)
                        replacement_product.set_waste_product()
                else:
                    ValueError(f"EOL material value not recognized for {self.get_name()}.")

            # set waste rate
            waste_rate_cat = data_entry['waste_rate_category']
            if (waste_rate_cat in [None, '', 'N/A', 'null', 'Null']) :
                self.set_waste_rate(waste_rate_category='DEFAULT')
                for replacement_product in replacement_materials:
                    replacement_product.set_waste_rate(waste_rate_category='DEFAULT')
                log(f"Waste rate category not specified for {self.get_name()}. 'DEFAULT' category set.", level='Warn')
            else:
                if isinstance(waste_rate_cat, str):
                    self.set_waste_rate(waste_rate_category=waste_rate_cat)
                    for replacement_product in replacement_materials:
                        replacement_product.set_waste_rate(waste_rate_category=waste_rate_cat)
                else:
                    ValueError(f"Waste rate value not recognized for {self.get_name()}.")

            self.lca_data_flag = True

    def set_impact_variability_level(self, variability_level):
        """ Set the variability level for material impacts.

        Parameters
        ----------
        variability_level : {'Baseline', 'High-80th%', 'Low-20th%'}
            The variablity percentile level.
        """
        self.variability_level = variability_level
        self.set_impact_database_entry(self.material_database_entry) 

    def set_name(self, name):
        """ Set name of the product/process.
        
        Parameters
        ----------
        name : str
            Name of the product/process.
        """
        if self.get_parent() is None:
            self.name = name
        else:
            self.name = name + ' in ' + self.get_parent().get_name()

        return self
    
    def set_eol_material(self, eol_material, is_bio_based=None, is_composite=None):
        """ Set the end-of-life product corresponding to the material.

        Parameters
        ----------
        eol_material : str
            EOL product name.
        is_bio_based : bool
            Flag to identify if the material is bio-based.
        is_composite : bool
            Flag to identify if the material is a composite.    
        """
        self.eol_product = eol_material
        self.bio_based = is_bio_based if is_bio_based is not None else True
        self.composite = is_composite if is_composite is not None else True

        return self

    def set_waste_rate(self, waste_rate=None, waste_rate_category=None):
        """ Set the waste rate of the material.
        
        Parameters
        ----------
        waste_rate : float 
            Waste rate of material during construction. Value between 0 and 100.
        waste_rate_category : str
            Category from which to extract waste rate.   
        """
        if waste_rate is not None:
            self.waste_rate = waste_rate
        elif waste_rate_category is not None:
            building = self.get_building()
            building_standard = building.get_building_data_standard()

            data = DataImporter.csv_to_dict(config['file_paths']['building'][building_standard + '_WASTE_RATE'], 'POD|LCA Key')

            if waste_rate_category in data:
                self.waste_rate = float(data[waste_rate_category]['waste_rate'])
            else:
                self.waste_rate = float(data['DEFAULT']['waste_rate'])
        else:
            raise ValueError('Waste rate input not recognized.')

        if self.waste_rate > 100 or self.waste_rate < 0:
            raise ValueError('Waste rate to be given as a value between 0 and 100.')

        self.set_construction_waste_product()

        return self

    def set_construction_waste_product(self):
        """ Set constructions waste as a product, along with its impacts and emissions.
        """
        if self.construction_waste is None:
            self.construction_waste = Master()
            self.construction_waste.set_name("construction waste of " + self.get_name())
            self.construction_waste.set_life_cycle_stage('A5')

        impacts = (self.get_product_impacts() + self.get_transportation_impacts() + self.get_eol_impacts()) * (self.get_waste_rate()/100)
        impacts.set_parent(self.construction_waste)

        construction_emissions = self.get_construction_emissions(objs=True)
        emissions = Emissions.from_parent(self.construction_waste)
        for emission in construction_emissions:
            emissions += emission
        emissions.set_temporal_emission_profile(
            UniformEmissionProfile.unit_pulse(
                at=self.get_building().get_built_year()
            )
        )

        self.construction_waste.impacts = impacts
        self.construction_waste.emissions = emissions

        return self

    def set_service_life_category(self, service_life_category):
        """ Set the service life category.
        
        Parameters
        ----------       
        service_life_category : str
            Service life category at assembly level.
        """
        self.service_life_category = service_life_category

    def set_service_life(self, service_life=None):
        """ Set the service life of the material.
        
        Parameters
        ----------
        service_life : float
            Service life of the material in years.
        """
        if (service_life is None) and (self.get_service_life() is not None):
            return self
        if (service_life is None) and (self.get_service_life_category() is None) and (self.get_service_life() is None):
            self.service_life = self.get_parent().get_service_life()
        elif isinstance(service_life, str) or (self.get_service_life_category() is not None):
            if service_life is None:
                service_life = self.get_service_life_category()
            building_standard = self.get_building().get_building_data_standard()
            service_life_mapping = DataImporter.csv_to_dict(config['file_paths']['building'][building_standard.upper() + '_SERVICE_LIFE'], 'POD|LCA RSL Category')
            if service_life in service_life_mapping:
                if isinstance(service_life_mapping[service_life]['service_life'], (int, float)):
                    self.service_life = float(service_life_mapping[service_life]['service_life'])
                elif isinstance(service_life_mapping[service_life]['service_life'], str):
                    if service_life_mapping[service_life]['service_life'].lower() in ['life of building', 'building life span', 'building lifespan']:
                        self.service_life = self.get_building().get_life_span()
                    else:
                        try:
                            self.service_life = float(service_life_mapping[service_life]['service_life'])
                        except ValueError:
                            raise ValueError(f"Service life value '{service_life_mapping[service_life]['service_life']}' not recognized for category '{service_life}' in '{building_standard}' service life database.")
                else:
                    raise ValueError(f"Service life value type not recognized for category '{service_life}' in '{building_standard}' service life database.")
            else: 
                if self.get_parent().get_service_life() is None:
                    self.service_life = self.get_building().get_life_span()
                    log(f"Service life category '{service_life}' not found in '{building_standard}' service life database. Using building life span as default.", level='Warn')
                else:
                    self.service_life = self.get_parent().get_service_life()
                    log(f"Service life category '{service_life}' not found in '{building_standard}' service life database. Using parent assembly service life as default.", level='Warn')
            # TODO: verify default service life setting
        elif isinstance(service_life, (int, float)):
            self.service_life = service_life
        else:
            raise ValueError("Service life input is not recognized.")
        
        self.set_replacement_material()

        return self

    def set_waste_product(self):
        """ Set the end-of-life waste product of the material.
        """
        eol_mix_data = DataImporter.csv_to_pandas(config['file_paths']['eol']['EOL_DEFAULT_MIXES'])
            
        eol_material = self.get_eol_material()
        waste_qty = self.get_weight()
        if waste_qty is None:
            waste_qty = Quantity(0.0, KILOGRAM)
            log(" Cannot determine waste quantity in mass.", level='Warn')

        eol_mix_data_mat = eol_mix_data['Material']
        eol_default_mat = config['setup']['eol']['EOL_DEFAULT_KEY']
        if eol_mix_data_mat.isin([eol_material]).any():
            eol_mix = eol_mix_data[eol_mix_data_mat== eol_material].drop(labels='Material', axis=1).to_dict(orient='records')[0] 
        elif  eol_mix_data_mat.isin([eol_default_mat]).any():
            eol_mix = eol_mix_data[eol_mix_data_mat==eol_default_mat].drop(labels='Material', axis=1).to_dict(orient='records')[0]
        else:
            log("A mix doesnt exist", 0)

        if self.get_bio_based() is not None:
            waste_obj = Waste.new(self, 
                                database_item=eol_material, 
                                qty=waste_qty.value, 
                                unit=waste_qty.unit, 
                                process_mix=eol_mix, 
                                bio_based=self.get_bio_based())
        else:
            waste_obj = Waste.new(self, 
                                    database_item=eol_material, 
                                    qty=waste_qty.value, 
                                    unit=waste_qty.unit, 
                                    process_mix=eol_mix)
            
        self.waste_obj = waste_obj

        building_end_year = self.get_building().get_built_year() + self.get_building().get_life_span()
        if self.get_life_cycle_stage() == "B4":
            waste_produced_year = min(
                self.get_production_year() + self.get_service_life(),
                building_end_year,
            )
        else:
            waste_produced_year = building_end_year
        self.waste_obj.set_production_year(waste_produced_year)

        del eol_mix_data

        return self

    def set_replacement_material(self):
        """ Set replacement materials for the building based on the service life of its materials.
        """
        if self.get_service_life() is not None:
            material_end_year = self.get_production_year() + self.get_service_life()
            building_end_year = self.get_building().get_built_year() + self.get_building().get_life_span()

            if material_end_year < building_end_year:
                self.replacement_product = Material.copy(self, material_end_year)
                self.replacement_product.set_name("Replacement of " + self.get_name())
                self.replacement_product.set_life_cycle_stage('B4')
                self.replacement_product.set_parent(self.get_parent())
                self.replacement_product.set_service_life(self.get_service_life())
                self.replacement_product.set_replacement_material()
                self.is_replacement = True

    def set_building(self):
        """Set data from building level."""
        building = self.get_building()
        if building is not None:
            if self.get_production_year() is None:
                self.set_production_year(building.get_built_year())

            self.set_service_life()
            self.set_properties_from_database()
    # ================================
    # Getters
    # ================================
    def get_parent(self):
        """ Get the parent building assembly of the material.
        
        Returns
        -------
        ~pod_lca.building.Assembly
            Building assembly to which the material belong.
        """
        return self.parent  

    def get_material_database_entry(self):
        """Set material database entry name.
        
        Returns
        -------
        str
            Name of the impact database entry from which to use impacts.
        """
        return self.material_database_entry

    def get_impact_variability_level(self):
        """ Get the variability level for material impacts.

        Returns
        -------
        str
            The variablity percentile level.
        """
        return self.variability_level

    def get_data_from_database(self, database_item):
        """ Get the raw data from the database
        
        Parameters
        ----------
        database_item : str
            Database entry name assigned to the material.
        """
        return self.get_impact_database().get_data_entry(
            material_name=database_item,
            variability_level=self.get_impact_variability_level()
            ).fillna(0.0)
    
    def get_project(self):
        """ Get the project (building) of the assembly.
        
        Returns
        -------
        ~pod_lca.building.Building
            Building project to which the assembly belong.
        """
        return self.get_building()
    
    def get_eol_material(self):
        """ Get the end-of-life product corresponding to the material.

        Returns
        -------
        str
            End-of-life product name corresponding to the material.      
        """
        return self.eol_product  

    def get_waste_rate(self):
        """ Get the waste rate of the material.
        
        Returns
        -------
        float
            Waste rate of the material during construction of the assembly/building.
            Value between 0 and 100.
        """
        if self.waste_rate:
            return self.waste_rate
        else:
            return 0.0
    
    def get_service_life_category(self):
        """ Get the service life category.
        
        Returns
        -------        
        str
            Service life category at assembly level.        
        """
        return self.service_life_category
    
    def get_service_life(self):
        """ Set the service life of the material.
        
        Returns
        -------
        float
            Service life of the material in years.
        """
        return self.service_life
        
    def get_waste_product(self):
        """ Set the end-of-life waste product of the material.

        Returns
        -------
        ~pod_lca.eol.Waste
            End-of-life waste object corresponding to the material.
        """
        return self.waste_obj
    
    def get_replacement_materials(self):
        """ Get replacement materials for the building based on the service life of its materials.

        Returns
        -------
        list of ~pod_lca.building.Material
            Replacement material object if the service life of the material is less than the building life span. 
            None if no replacement is needed.
        """
        replacements = []
        if self.replacement_product is None:
             return None
        else:
            replacements.append(self.replacement_product)
            if self.replacement_product.get_replacement_materials() is not None:
                replacements.extend(self.replacement_product.get_replacement_materials())

        return replacements

    def get_bio_based(self):
        """ Get the bio-based nature of the material.
        
        Returns
        -------
        bool
            True if the material is bio-based.   
        """
        return self.bio_based

    def get_building(self):
        """ Get the building to which this building material belong.

        Returns
        -------
        ~pod_lca.building.Building
            Building to which this building material belong.       
        """
        if self.get_parent() is None:
            return None
        else:
            return self.get_parent().get_building()
    
    def get_impact_database(self):
        """ Get the impact database giving the A1-A3 impacts of the building materials.

        Returns
        -------
        ~pod_lca.impacts.ImpactsDatabase
            Impact database object.
        """
        if self.get_building() is None:
            return None
        else:
            return self.get_building().get_material_impact_database()

    def get_eol_process_impact_database(self):
        """ Get the end-of-life process impact database giving the C2-C4 impacts of the building materials.

        Returns
        -------
        ~pod_lca.impacts.ImpactsDatabase
            End-of-life process impact database object.
        """
        if self.get_building() is None:
            return None
        else:
            return self.get_building().get_eol_process_impact_database()
    
    def get_eol_demolition_database(self):
        """ Get the end-of-life demolition impact database giving the C1 impacts of the building materials.

        Returns
        -------
        ~pod_lca.impacts.ImpactsDatabase
            End-of-life demolition impact database object.
        """
        if self.get_building() is None:
            return None
        else:
            return self.get_building().get_eol_demolition_database()

    def get_transportation_manager(self):
        """ Get the transportation manager corresponding to the product.
        
        Returns
        -------
        ~pod_lca.transportation.TransportationManager
            Transportation manager
        """
        if self.get_building() is None:
            return None
        else:
            return self.get_building().get_transportation_manager()
    
    # ================================
    # Inventory Records Methods
    # ================================   
    def update_inventory_records(self):
        """Set inventory quantities, based on database item asigned to the building material and its quantity. If no database entry is asigned, impacts are not updated.

        Notes
        -----
        1. Building material data do not include separated out electricity impacts. Therefore, no setting of electricity impacts.

        Raises
        ------
        ValueError
            Mineral carbonation potential not recognized.
        """
        if self.get_impact_database_entry() is not None:
            super(Product, self).update_inventory_records() 
            
        return self
    
    def get_product_impacts(self):
        """ Get A1-A3 impacts of the material.
        
        Returns
        -------
        ~pod_lca.impacts.Impacts
            A1-A3 impacts of the material.
        """
        impacts = copy(self.get_impacts())
        carbon_storage = self.get_carbon_storage()
        total_gwp_category = config["setup"]["impacts"][
            "ALL_CARBON_STORAGE_EFFECTS_IMPACT_CATEGORY"
        ]
        biogenic_gwp_category = config["setup"]["impacts"][
            "BIOGENIC_CARBON_STORAGE_EFFECTS_IMPACT_CATEGORY"
        ]
        database_gwp = impacts.get_record(total_gwp_category)
        if carbon_storage.get_biogenic_carbon_storage_potential():
            biogenic_carbon_effect = carbon_storage.get_biogenic_carbon_storage_qty(
                KG_CARBON_DIOXIDE
            )
            impacts.update_qty(
                {
                    total_gwp_category: database_gwp - biogenic_carbon_effect,
                    "GWP_fossil": database_gwp,
                    biogenic_gwp_category: -biogenic_carbon_effect,
                }
            )
        else:
            impacts.update_qty(
                {
                    "GWP_fossil": database_gwp
                    - impacts.get_record(biogenic_gwp_category)
                    - impacts.get_record("GWP_luluc")
                }
            )

        return impacts

    def get_product_emissions(self, objs=False):
        """ Get A1-A3 emissions of the material.

        Parameters
        ----------
        objs : bool, optional
            If True, return separate emissions records. If False, return one
            emissions object with the records summed. Default is False.
        
        Returns
        -------
        ~pod_lca.impacts.Emissions or list of ~pod_lca.impacts.Emissions
            A1-A3 emissions, separate records if objs is True.
        """
        product_emissions = copy(self.get_emissions())
        emissions = [product_emissions]
        biogenic_carbon_effect = self.get_carbon_storage().get_biogenic_carbon_storage_qty(
            KG_CARBON_DIOXIDE
        )
        if biogenic_carbon_effect:
            biogenic_carbon_removal = Emissions.from_parent(self)
            biogenic_carbon_removal.update_qty(
                {"CO2": -biogenic_carbon_effect}
            )
            production_year = self.get_production_year()
            temporality = config["setup"]["impacts"][
                "BIOMASS_GROWTH_MODEL_TEMPORALITY"
            ]
            if temporality == "Pulse":
                temporal_emission_profile = UniformEmissionProfile.unit_pulse(
                    at=production_year
                )
            elif temporality in {"Growth", "Regrowth"}:
                data_entry = self.get_data_from_database(
                    self.get_material_database_entry()
                )
                growth_model_header = config["setup"]["impacts"][
                    "BIOGENIC_MATERIAL_GROWTH_MODEL_DATABASE_HEADER"
                ]
                rotation_period_header = config["setup"]["impacts"][
                    "BIOGENIC_MATERIAL_ROTATION_PERIOD_DATABASE_HEADER"
                ]
                growth_model = data_entry[growth_model_header]
                if not isinstance(growth_model, str) or growth_model.strip().lower() != "normal":
                    raise ValueError(
                        f"Biogenic growth model '{growth_model}' is not recognized "
                        f"for material '{self.get_material_database_entry()}'."
                    )

                rotation_period = data_entry[rotation_period_header]
                if not isinstance(rotation_period, (int, float)) or rotation_period <= 0:
                    raise ValueError(
                        f"Biogenic rotation period '{rotation_period}' is invalid "
                        f"for material '{self.get_material_database_entry()}'."
                    )

                profile_start = (
                    production_year - rotation_period
                    if temporality == "Growth"
                    else production_year
                )
                temporal_emission_profile = NormEmissionProfile.from_range(
                    start=profile_start,
                    range=rotation_period,
                    name="Biomass growth",
                )
            else:
                raise ValueError(
                    f"Biomass growth model temporality '{temporality}' is not recognized."
                )

            biogenic_carbon_removal.set_temporal_emission_profile(
                temporal_emission_profile
            )
            emissions.append(biogenic_carbon_removal)

        if objs:
            return emissions

        total_emissions = emissions[0]
        for emission in emissions[1:]:
            total_emissions += emission

        return total_emissions

    def get_transportation_impacts(self, objs=False):
        """ Get A4 impacts of the material.

        Parameters
        ----------
        objs : bool
            If True, returns a list of Impacts objects for each transport leg. 
            If False, returns a single Impacts object summing all transport legs. Default is False.
        
        Returns
        -------
        ~pod_lca.impacts.Impacts or list of ~pod_lca.impacts.Impacts
            A4-A5 impacts of the material. List of impacts if objs is True.
        """
        impacts = [] if objs else Impacts.from_parent(self)
        if self.get_transportation() is not None:
            for leg in self.get_transportation():
                if objs:
                    impacts.append(leg.get_impacts())
                else:
                    impacts += leg.get_impacts()

        return impacts

    def get_transportation_emissions(self, objs=False):
        """ Get A4-A5 impacts of the building.

        Parameters
        ----------
        objs : bool
            If True, returns a list of Emissions objects for each transport leg. 
            If False, returns a single Emissions object summing all transport legs. Default is False.

        Returns
        -------
        ~pod_lca.impacts.Emissions or list of ~pod_lca.impacts.Emissions
            A4-A5 emissions of the building. List of emissions if objs is True.
        """
        emissions = [] if objs else Emissions.from_parent(self)
        if self.get_transportation() is not None:
            for leg in self.get_transportation():
                if objs:
                    emissions.append(leg.get_emissions())
                else:
                    emissions += leg.get_emissions()    
        
        return emissions

    def get_eol_impacts(self, lc_stage=None, objs=False):
        """ Get C2-C4 impacts of the material.

        Parameters
        ----------
        lc_stage: {'C1', 'C2', 'C3', 'C4', None}
            Life cycle stage for which the impacts to be calculated. 
            If None, gives impacts for all the relevant life cycle stages. 
            Default is None.
        objs : bool
            If True, returns a list of Impacts objects for eol pathway, transportation, and demolition. 
            If False, returns a single Impacts object summing all eol pathways, transportations, and demolition. Default is False.

        Returns
        -------
        ~pod_lca.impacts.Impacts or list of ~pod_lca.impacts.Impacts
            C2-C4 impacts of the building. List of impacts if objs is True.
        """
        impacts = [] if objs else Impacts.from_parent(self)

        if lc_stage is None:
            if self.get_waste_product() is not None:
                for impact_lst in self.get_waste_product().get_impacts():
                    if isinstance(impact_lst, Impacts):
                        if objs:
                            impacts.append(impact_lst)
                        else:
                            impacts += impact_lst
                    else:
                        for impact in impact_lst:
                            if objs:
                                impacts.append(impact)
                            else:
                                impacts += impact
        else:
            if self.get_waste_product() is not None:
                impact_lst = self.get_waste_product().get_impacts(lc_stage)
                if isinstance(impact_lst, Impacts):
                    if objs:
                        impacts.append(impact_lst)
                    else:
                        impacts += impact_lst
                else:
                    for impact in impact_lst:
                        if objs:
                            impacts.append(impact)
                        else:
                            impacts += impact

        return impacts

    def get_eol_emissions(self, lc_stage=None, objs=False):
        """ Get C2-C4 emissions of the building.
        
        Parameters
        ----------
        lc_stage: {'C1', 'C2', 'C3', 'C4', None}
            Life cycle stage for which the emissions to be calculated. 
            If None, gives emissions for all the relevant life cycle stages. 
            Default is None.
        objs : bool
            If True, returns a list of Emissions objects for eol pathway, transportation, and demolition. 
            If False, returns a single Emissions object summing all eol pathways, transportations, and demolition. Default is False.

        Returns
        -------
        ~pod_lca.impacts.Emissions or list of ~pod_lca.impacts.Emissions
            C2-C4 emissions of the building. List of emissions if objs is True.
        """        
        emissions = [] if objs else Emissions.from_parent(self)

        if lc_stage is None:
            if self.get_waste_product() is not None:
                for emission_lst in self.get_waste_product().get_emissions().values():
                    if isinstance(emission_lst, Emissions):
                        if objs:
                            emissions.append(emission_lst)
                        else:
                            emissions += emission_lst
                    else:
                        for emission in emission_lst:
                            if objs:
                                emissions.append(emission)
                            else:
                                emissions += emission
        else:
            if self.get_waste_product() is not None:
                emission_lst = self.get_waste_product().get_emissions()[lc_stage]
                if isinstance(emission_lst, Emissions):
                    if objs:
                        emissions.append(emission_lst)
                    else:
                        emissions += emission_lst
                else:
                    for emission in emission_lst:
                        if objs:
                            emissions.append(emission)
                        else:
                            emissions += emission  

        return emissions

    def get_construction_impacts(self):
        """ Get A5 impacts of the building.

        Returns
        -------
        ~pod_lca.impacts.Impacts
            A5 impacts of the building.
        """
        self.set_construction_waste_product()
        return self.construction_waste.impacts

    def get_construction_emissions(self, objs=False):
        """ Get A5 impacts of the building.

        Parameters
        ----------
        objs : bool, optional
            If True, return separate emissions records. If False, return one
            emissions object with the records summed. Default is False.

        Returns
        -------
        ~pod_lca.impacts.Emissions or list of ~pod_lca.impacts.Emissions
            A5 emissions; separate records if objs is True.
        """
        if not objs:
            self.set_construction_waste_product()
            return self.construction_waste.emissions

        if self.construction_waste is None:
            self.construction_waste = Master()
            self.construction_waste.set_name("construction waste of " + self.get_name())
            self.construction_waste.set_life_cycle_stage('A5')

        waste_rate = self.get_waste_rate() / 100
        production_year = self.get_building().get_built_year()
        pulse = UniformEmissionProfile.unit_pulse(at=production_year)

        fossil_emissions = Emissions.from_parent(self.construction_waste)
        product_emissions = self.get_product_emissions(objs=True)
        fossil_emissions += product_emissions[0] * waste_rate
        for emission in self.get_transportation_emissions(objs=True):
            fossil_emissions += emission * waste_rate
        if self.get_waste_product() is not None:
            for emission in self.get_waste_product().get_fossil_emissions():
                fossil_emissions += emission * waste_rate
        fossil_emissions.set_temporal_emission_profile(pulse)

        construction_emissions = [fossil_emissions]

        for removal_emission in product_emissions[1:]:
            biogenic_emission = copy(removal_emission) * waste_rate
            biogenic_emission.set_parent(self.construction_waste)
            construction_emissions.append(biogenic_emission)

        if self.get_waste_product() is not None:
            for emission in self.get_waste_product().get_biogenic_emissions():
                biogenic_emission = copy(emission) * waste_rate
                profile = biogenic_emission.get_temporal_emission_profile()
                if profile is not None:
                    profile = copy(profile)
                    profile.set_start(production_year)
                    biogenic_emission.set_temporal_emission_profile(profile)
                biogenic_emission.set_parent(self.construction_waste)
                construction_emissions.append(biogenic_emission)

        return construction_emissions

    def get_replacement_impacts(self, objs=False):
        """ Get B6 impacts of the building.

        Parameters
        ----------
        objs : bool
            If True, returns a list of Impacts objects for product, transportation, and eol. 
            If False, returns a single Impacts object summing product, transportation, and eol. Default is False.
        
        Returns
        -------
        ~pod_lca.impacts.Impacts or list of ~pod_lca.impacts.Impacts
            B6 impacts of the building. List of impacts if objs is True.
        """
        replacement_materals = self.get_replacement_materials()
        if replacement_materals is None:
            return Impacts.from_parent(self)
        else:
            impacts = [] if objs else Impacts.from_parent(self)
            for replacement in replacement_materals:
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
        """ Get B6 impacts of the building.

        Parameters
        ----------
        objs : bool
            If True, returns a list of Emissions objects for product, transportation, and eol. 
            If False, returns a single Emissions object summing product, transportation, and eol. Default is False.

        Returns
        -------
        ~pod_lca.impacts.Emissions or list of ~pod_lca.impacts.Emissions
            B6 impacts of the building. List of impacts if objs is True.
        """
        replacement_materals = self.get_replacement_materials()
        if replacement_materals is None:
            return Emissions.from_parent(self)
        else:
            emissions = [] if objs else Emissions.from_parent(self)
            for replacement in replacement_materals:
                if objs:
                    replacement_emission = [replacement.get_product_emissions(),
                                            *replacement.get_transportation_emissions(objs=True),
                                            *replacement.get_eol_emissions(objs=True),
                                            replacement.get_construction_emissions()]
                    emissions.extend(replacement_emission)
                else:
                            replacement_emission = (replacement.get_product_emissions() + 
                                                    replacement.get_transportation_emissions() + 
                                                    replacement.get_eol_emissions() + 
                                                    replacement.get_construction_emissions())
                            emissions += replacement_emission
            return emissions

    # ================================
    # Cache Methods
    # ================================
    def get_cache_key(self):
        return super().get_cache_key() + (self.get_impact_variability_level(),)
