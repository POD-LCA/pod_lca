
__author__ = ["POD/LCA Team"]
__copyright__ = "University of Washington"
__license__ = "Modified BSD License"
__email__ = "kiun@uw.edu"
__version__ = "0.1.0"

from math import sqrt
from pandas import concat

from . import Assembly
from . import BuildingFloor
from . import ConstructionMixins
from . import DataMixins
from . import EndOfLifeMixins
from . import EnvelopeMixins
from . import Material
from . import OperationalMixins
from . import ProductScopeMixins
from . import Scenario
from . import TemplateModels
from . import TransportationMixins
from . import UseMixins
from ..dynamic_radiative_forcing import DynamicRadiativeForcingRecord
from ...units import MEGA
from ...units import Quantity as Q
from ...units import WATT_HOUR
from ...units import UNITS_MAP
from ...utilities import DataImporter
from ...utilities import ArrayMethods
from ...utilities import config


class Building (TemplateModels, DataMixins, EndOfLifeMixins, OperationalMixins, UseMixins, ConstructionMixins, TransportationMixins, ProductScopeMixins, EnvelopeMixins):
    """ Building object to keep track of the building materials flow (i.e., embodied energy assembly).

    Attributes
    ----------
    name : str
        Name of the building.
    structure_type : {'Concrete', 'Steel', 'CLT'}
        Major vertical gravity system of the structure.
    built_year: int
        Built year of the building.
    life_span : int
        Useful life of the building.
    location : ~pod_lca.location.Location
        Location of the building site.
    structure : ~pod_lca.building_structure.BuildingStructure
        Structural assemblies of the building.
    building_envelope : ~pod_lca.building_envelope.BuildingEnvelope
        Envelope assemblies of the building
    operational_object : ~pod_lca.operational.OperationalEnergyObject
        Operational energy object to handle operational energy simulations
    assemblies : list of ~pod_lca.building.Assembly 
        Structural and Fascade elements that make up the building.
    material_impact_database: ~pod_lca.impacts.ImpactsDatabase
        Buildin material impact database.
    transport_impact_database : ~pod_lca.impacts.TranportationModeImpactsDatabase
        Impact database of transportation modes.
    eol_impact_database : ImpactsDatabase Obj.
        Impacts related to end of life processes.
    eol_transport_dataset: ~pod_lca.transportation.TransportDataset
        End-of-life transportation dataset.
    transportation_manager: ~pod_lca.transportation.TransportationManager
        Manager of inward transportation of material for the construction of the building.
    building_data_standard: {'RICS', 'ASHRAE'}
        building strnadard used for 
    construction_energy_product : ~pod_lca.electricity.Electricity
        Electricity consumption during the building construction.
    operational_electricity_product : ~pod_lca.building.OperationalElectricityProduct
        Electricity consumption during the building operations.
    operational_energy_method : {'eplus', 'EUIs'}
        method fro computing operational energy.
    weather_file_path : str
        File path to the weather file to be used in operational energy simulations.
    idf_file_path : str
        File path to save the intemediary idf file from Python library to Eplus.
    eplus_folder_path: str
        Folder path to Eplus executable file.
    eplus_out_folder : str
        Folder path to save the raw Eplus results.
    energy_plus_results : dict
        Energy plus results output from the operational energy simulations.
    energy_plus_units : dict
        Units of the energy plus results.
    """     

    def __init__(self):
        self.name = None
        self.structure_type = None
        self.built_year = None
        self.life_span = None
        self.location = None

        self.floors = {} # FIXME: used in operational and plotters...
        self.floor_obj = None
        self.no_floors = None

        self.structure = None
        self.building_envelope = None
        self.operational_object = None
        self.assemblies = []

        self.material_impact_database = None
        self.transport_impact_database = None
        self.eol_impact_database = None
        self.eol_transport_dataset = None
        self.transportation_manager = None
        self.building_data_standard = None

        self.construction_energy_product = None
        self.operational_electricity_product = None

        self.operational_energy_method = 'eplus'
        self.weather_file_path = None
        self.idf_file_path = None
        self.eplus_folder_path = None
        self.eplus_out_folder = None
        self.energy_plus_results = None
        self.energy_plus_units = None

        self.scenarios = {}

    # ================================
    # Constructors
    # ================================
    @classmethod
    def new(cls, name, location, built_year, life_span):
        """ Build a building.
        
        Parameters
        ----------
        name : str
            Name of the building.
        type : {'Commercial', 'Residential'}
            Type of building.
        location : ~pod_lca.location.Location
            Location of the building site.
        built_year: int
            Built year of the building.
        life_span: int
            Life span of the building in years.

        Returns
        -------
        ~pod_lca.buildings.Building
            Building built.
        """    
        building = cls()

        building.set_name(name)
        building.set_location(location)
        building.set_built_year(built_year)
        building.set_life_span(life_span)

        return building
    
    @classmethod
    def from_assemblies(cls, name, location, built_year, life_span, structure, building_envelope=None, **kwargs):
        """ Build a building.
        
        Parameters
        ----------
        name : str
            Name of the building.
        location : ~pod_lca.location.Location
            Location of the building site.
        built_year: int
            Built year of the building.
        life_span: int
            Life span of the building in years.
        structure : ~pod_lca.building_structure.BuildingStructure
            Structure of the building.
        building_envelope : ~pod_lca.building_envelope.BuildingEnvelope
            Envelope of the building.

        Other Parameters
        ----------------
        logistic_type : {'local', 'global'}
            Transportation scope of the building material in construction.
        construction_energy_use: float
            Construction energy use for the building.
        construction_energy_use_unit: str
            Unit for construction energy use. E.g., 'MWh', 'kWh', etc


        Returns
        -------
        ~pod_lca.buildings.Building
            Building built.
        """    
        building = cls.new(name, location, built_year, life_span)
        building.set_databases(kwargs.get('building_standard', 'ASHRAE'))
        building.set_building_level_products(logistic_type=kwargs.get('logistic_type', 'local'),
                                             construction_electricity_consumption=kwargs.get('construction_energy_use', 0.0),
                                             electricity_unit=kwargs.get('construction_energy_use_unit', MEGA * WATT_HOUR))
        
        building.set_structure(structure)
        if building_envelope:
            building.set_building_envelope(building_envelope)
            building.operational_energy_method = 'eplus'
        else:
            building.operational_energy_method = 'EUIs'

        return building
     
    @classmethod
    def from_csv(cls, name, location, built_year, life_span, csv_path, **kwargs):
        """ Build a building from a csv file.
        
        Parameters
        ----------
        name : str
            Name of the building.
        location : ~pod_lca.location.Location
            Location of the building site.
        built_year: int
            Built year of the building.
        life_span: int
            Life span of the building in years.
        csv_path : str
            File path to the csv file containing the building data.

        Other Parameters
        ----------------
        building_type: {'residential', 'commercial'}
            Type of building.
        building_standard: {'RICS', 'ASHRAE'}
            Standard used for service lives and waste rates.
        no_floors: int
            Number of floors in the building.
        floor_plan: list of tuple of float
            List of (x, y) coordinates defining the floor plan of the building
        floor_area: float
            Total floor area of the building. If floor_plan is not provided, a square floor plan will be created based on the provided floor_area.
        f2f_height: float
            Floor to floor height of each story in the building.
        geometry_units: {'m', 'ft'}
            Units used for building geometry.
        construction_energy_use: float
            Construction energy use for the building.
        construction_energy_use_unit: str
            Unit for construction energy use. E.g., 'MWh', 'kWh', etc
        building_standard : {'RICS', 'ASHRAE'}
            Standard used for service lives and waste rates. Default is 'ASHRAE'.
        logistic_type: {'Local', 'Global'}
            Logistic type for building material transportation. 
        
        Returns
        -------
        ~pod_lca.buildings.Building
            Building built.
        """    
        building = cls.new(name,
                           location=location, 
                           built_year=built_year, 
                           life_span=life_span)
        building.set_databases(kwargs.get('building_standard', 'ASHRAE'))

        # set default geometry
        no_floors = kwargs.get('no_floors', 1)
        if 'floor_plan' in kwargs:
            floor_plan = kwargs['floor_plan']
        else:
            if 'floor_area' in kwargs:
                side_length = sqrt(kwargs['floor_area'] / no_floors)
                floor_plan = [(0.0 , 0.0), (0.0, side_length), (side_length, side_length), (side_length, 0.0)]
            else:
                raise ValueError('Either floor plan or floor area must be provided to define the floor geometry.')
        geometry_units = kwargs.get('geometry_units', 'm')

        # set floors
        f2f_height = kwargs.get('f2f_height', 3.0 if geometry_units == 'm' else 10.0)
        floor_plan_poly = [(Q(coords[0], UNITS_MAP[geometry_units]),
                            Q(coords[1], UNITS_MAP[geometry_units])) for coords in floor_plan]
        floor = BuildingFloor.from_floor_plan(floor_plan=floor_plan_poly,
                                              floor_height=Q(f2f_height, UNITS_MAP[geometry_units]),
                                              usage=kwargs['building_type'])
        building.floor_obj = floor
        
        building.operational_energy_method = 'EUIs' 

        # set building level products
        construction_energy_use = kwargs["construction_energy_use"] if "construction_energy_use" in kwargs else 0.0
        energy_units = UNITS_MAP[kwargs["construction_energy_use_unit"]] if "construction_energy_use" in kwargs else MEGA * WATT_HOUR
        building.set_building_level_products(
            logistic_type=kwargs.get('logistic_type', 'local'), 
            construction_electricity_consumption=construction_energy_use, 
            electricity_unit=energy_units)
        
        # set BOM
        bill_of_materials = DataImporter.csv_to_pandas(csv_path)
        bill_of_materials['impact_database_entry'] = bill_of_materials['impact_database_entry'].astype(object).where(bill_of_materials['impact_database_entry'].notnull(), None)

        assemblies = {}
        for item in bill_of_materials.itertuples():
            building_assembly = item.assembly.lower().replace(" ", "_")

            if building_assembly not in assemblies:
                assembly_obj = Assembly.from_materials(building_assembly)
                building.add_assembly(assembly_obj)
                assembly_obj.set_parent(building)

                assemblies[building_assembly] = assembly_obj
            else:
                assembly_obj = assemblies[building_assembly]

            building_material = Material.new(
                name=item.material + '_in_' + building_assembly, 
                qty=Q(float(item.qty), UNITS_MAP[item.unit]),
                material_database_entry=item.impact_database_entry,
            )
            building_material.set_service_life_category(item.PODLCA_RSL_category)
            building_material.set_building()

            assembly_obj.add_material(building_material)

        return building

    # ================================
    # Setters
    # ================================     
    def set_name(self, name):
        """ Set name of the building.
        
        Parameters
        ----------
        name : str
            Name of the building.
        """
        self.name =  name

        return self

    def set_structure_type(self, structure_type):
        """ Set the major vertical gravity system of the structure
        
        Parameters
        ----------
        structure_type : {'Concrete', 'Steel', 'CLT'}
            Major vertical gravity system of the structure.
        """
        self.structure_type = structure_type

        if self.get_operational_electricity_product():
            self.get_operational_electricity_product()._inventories_uptodate = False

        return self
        
    def set_built_year(self, year):
        """ Set built year of the building.
        
        Parameters
        ----------
        year: int
            Built year of the building.
        """
        self.built_year = year

        if self.get_operational_electricity_product():
            self.get_operational_electricity_product()._inventories_uptodate = False

        return self
    
    def set_life_span(self, life_span):
        """ Set life span of the building.
        
        Parameters
        ----------
        life_span: int
            Life span of the building in years.
        """
        self.life_span = life_span

        if self.get_operational_electricity_product():
            self.get_operational_electricity_product()._inventories_uptodate = False

        return self

    def set_location(self, location):
        """ Set location of the building site.
        
        Parameters
        ----------
        location : Location Obj.
            Location of the building site.
        """
        self.location = location

        if self.get_operational_electricity_product():
            self.get_operational_electricity_product()._inventories_uptodate = False

        return self
    
    def set_building_data_standard(self, standard):
        """ Set standard used for service lives and waste rates.
        
        Parameters
        ----------
        standard: {'RICS', 'ASHRAE'}
            building strnadard used for 
        """
        self.building_data_standard = standard

        if self.get_operational_electricity_product():
            self.get_operational_electricity_product()._inventories_uptodate = False

        return self
    
    def set_scenario(self, name):
        """ Create new scenario for the building.
        
        Parameters
        ----------
        name : str
            Name of the building scenario.
        """
        scenario = Scenario.new(self)

        self.scenarios[name] = scenario

        return scenario

    def set_databases(self, building_standard):
        """ Set databases and datasets to be used in the LCA computations.

        Parameters
        ----------
        building_standard: {'RICS', 'ASHRAE'}
            Standard used for service lives and waste rates.
        """
        self.set_material_database()
        self.set_transportation_mode_impact_database()
        self.set_eol_process_impact_database()
        self.set_eol_demolition_impact_database()
        self.set_eol_transport_dataset()
        self.set_building_data_standard(building_standard)

        return self
    
    def set_building_level_products(self, logistic_type, construction_electricity_consumption, electricity_unit):
        """ Set building level products used for LCA calculations.
        
        Parameters
        ----------
        logistic_type : {'domestic', 'global'}
            Type of logistic management used for A4 transportation.
        construction_electricity_consumption : float
            Amount of electricity consumed in construction activities.
        electricity_unit : ~pod_lca.units.Unit
            Unit of measurement used for electricity consumption.
        """
        self.set_transportation_manager(logistic_type)
        self.set_operational_electricity_product(electricity_unit)
        self.set_construction_energy_product(construction_electricity_consumption, electricity_unit)

        return self
    
    def set_structure(self, structure):
        """ Set the building structure object.
        
        Parameters
        ----------
        structure : ~pod_lca.building_structure.BuildingStructure
            Structural assemblies of the building.
        """
        self.structure = structure
        structure.set_building(self)

    def set_building_envelope(self, building_envelope):
        """ Set the building envelope object.
        
        Parameters
        ----------
        building_envelope : ~pod_lca.building_envelope.BuildingEnvelope
            Envelope assemblies of the building
        """
        self.building_envelope = building_envelope
        building_envelope.set_building(self)

        for envelope in self.building_envelope.envelopes.values():
            envelope.set_materials_in_components()

    def set_operational_energy_object(self, operational_energy_object):
        """ Set the operational energy object used in energy plus simulations.
        
        Parameters
        ----------
        operational_object : ~pod_lca.operational.OperationalEnergyObject
            Operational energy object to handle operational energy simulations
        """
        self.operational_object = operational_energy_object
        operational_energy_object.set_building(self)

    # ================================
    # Getters
    # ================================
    def get_name(self):
        """ Get name of the building.
        
        Returns
        -------
        str
            Name of the building.
        """
        return self.name

    def get_structure_type(self):
        """ Get the major vertical gravity system of the structure
        
        Returns
        -------
        str
            Major vertical gravity system of the structure.
        """
        return self.structure_type
    
    def get_location(self):
        """ Get location of the building site.
        
        Returns
        -------
        ~pod_lca.location.Location
            Location of the building site.
        """
        return self.location
    
    def get_built_year(self):
        """ Get built year of the building.
        
        Returns
        -------
        int
            Built year of the building.

        """
        return self.built_year

    def get_life_span(self):
        """ Get life span of the building.
        
        Returns
        -------
        int
            Life span of the building in years.
        """
        return self.life_span

    def get_building_data_standard(self):
        """ Get standard used for service lives and waste rates.
        
        Returns
        -------
        str
            building strnadard used for 
        """
        return self.building_data_standard

    def get_structure(self):
        """ Get the building structure object.
        
        Returns
        -------
        ~pod_lca.building_structure.BuildingStructure
            Structural assemblies of the building.
        """
        return self.structure
    
    def get_envelope(self):
        """ Get the building envelope object.
        
        Returns
        -------
        ~pod_lca.building_envelope.BuildingEnvelope
            Envelope assemblies of the building
        """
        return self.envelope

    def get_operational_energy_object(self):
        """ Get the operational energy object used in energy plus simulations.
        
        Returns
        -------
        ~pod_lca.operational.OperationalEnergyObject
            Operational energy object to handle operational energy simulations
        """
        return self.operational_object
    
    def get_assemblies(self):
        """ Get a list of building assemblies.

        Returns
        -------
        list of ~pod_lca.building.Assembly
            Structural and Fascade elements that make up the building.
        """
        assemblies = []
        if self.structure:
            assemblies.extend(self.structure.get_structural_elements())
        if self.building_envelope:
            assemblies.extend(self.building_envelope.get_all_constructions())

        return assemblies

    def get_scenario(self, name):
        """ Retrieve a building scenario.
        
        Parameters
        ----------
        name : str
            Name of the building scenario.
        """
        return self.scenarios[name]
    
    # ================================
    # Assembly Methods
    # ================================ 
    def add_assembly(self, assembly):
        """ Add a assembly to the building.
        
        Parameters
        ----------
        assembly : ~pod_lca.building.Assembly
            Structural or envelope element to be added to the building.
        """
        self.get_assemblies().append(assembly)

        return self
    
    def remove_assembly(self, assembly):
        """ Remove assembly from a building.

        Parameters
        ----------
        assembly : ~pod_lca.building.Assembly
            Structural or envelope element to be removed from the building."""
        self.get_assemblies().remove(assembly)

    def find_assembly(self, assembly_name):
        """ Find assembly in a building.

        Parameters
        ----------
        assembly_name : str
            Name of the assembly to be found.

        Returns
        -------
        ~pod_lca.building.Assembly
            Assembly found.
        """
        assemblies = self.get_assemblies()

        return ArrayMethods.find(assemblies, 'get_name', assembly_name)

    # ================================
    # Model Customization Methods
    # ================================ 
    def update_material_efficiency(self, variability, material_name=None, assembly_name=None):
        """ Set the variability level for the material impacts.

        Parameters
        ----------
        variability : {'Baseline', 'High-80th%', 'Low-20th%'}
            Level of variability.
        material_name : str
            Materials for which the variability is applied. If None, applied to all materials.
        assembly_name: str
            Assembly for which the variability is applied. If None, applied to all materials.
        """
        for assembly in self.get_assemblies():
            if (assembly_name is None) or (assembly.get_name() == assembly_name):
                for material in assembly.get_materials():
                    if (material_name is None) or (material.get_name() == material_name):
                        material.set_impact_variability_level(variability)

        return self

    # ================================
    # LCA Methods
    # ================================ 
    def get_bom(self):
        return concat([self.structure.get_bom(as_df=True), self.building_envelope.get_bom(as_df=True)], axis=0)

    def get_impacts(self, scope='all', lc_stage=None, objs=False):
        """ Get impacts.
         
        Parameters
        ----------
        scope : {'all', 'product', 'transportation', 'construction', 'use', 'replacement', 'operational energy', 'end of life'}
            Scope of impacts
            - 'all': from A-C
            - 'product': from A1-A3
            - 'transportation': A4
            - 'construction': A5
            - 'use': B1 mineral carbonation
            - 'end of life': C1-C4
        lc_stage: {'C1', 'C2', 'C3', 'C4', None}
            Life cycle stage for which the impacts to be calculated. 
            If None, gives impacts for all the relevant life cycle stages. 
            Default is None.

        Returns
        -------
        ~pod_lca.impacts.Impact
            LCA Impacts.
        """
        # TODO: use cache with each part to avoid redoing calculations ---  same for emissions
        if scope == 'all':
            return (self.get_product_impacts(objs) + self.get_transportation_impacts(objs)
                    + self.get_construction_impacts(objs) + self.get_use_impacts(objs)
                    + self.get_replacement_impacts(objs)
                    + self.get_operational_impacts('total', objs) + self.get_eol_impacts(lc_stage, objs))
        elif scope == 'product':
            return self.get_product_impacts(objs)
        elif scope == 'transportation':
            return self.get_transportation_impacts(objs)
        elif scope == 'construction':
            return self.get_construction_impacts(objs)
        elif scope == 'use':
            return self.get_use_impacts(objs)
        elif scope == 'replacement':
            return self.get_replacement_impacts(objs)
        elif scope == 'operational energy':
            return self.get_operational_impacts('total', objs)
        elif scope in ['end of life', 'end-of-life']:
            return self.get_eol_impacts(lc_stage, objs)
        else:
            raise ValueError('LCA scope not recognized')

    def get_emissions(self, scope='all', lc_stage=None, objs=False):
        """ Get emissions.
         
        Parameters
        ----------
        scope : {'all', 'product', 'transportation', 'construction', 'use', 'replacement', 'operational energy', 'end of life'}
            Scope of impacts
            - 'all': from A-C
            - 'product': from A1-A3
            - 'transportation: A4
            - 'construction': A5
            - 'use': B1 mineral carbonation
            - 'end of life': C1-C4
        lc_stage: {'C1', 'C2', 'C3', 'C4', None}
            Life cycle stage for which the impacts to be calculated. 
            If None, gives impacts for all the relevant life cycle stages. 
            Default is None.

        Returns
        -------
        ~pod_lca.impacts.Emissions
            LCA emissions.
        """
        if scope == 'all':
            return (self.get_product_emissions(objs) + self.get_transportation_emissions(objs)
                    + self.get_construction_emissions(objs) + self.get_use_emissions(objs)
                    + self.get_replacement_emissions(objs)
                    + self.get_operational_emissions('total', objs) + self.get_eol_emissions(lc_stage, objs))
        elif scope == 'product':
            return self.get_product_emissions(objs)
        elif scope == 'transportation':
            return self.get_transportation_emissions(objs)
        elif scope == 'construction':
            return self.get_construction_emissions(objs)
        elif scope == 'use':
            return self.get_use_emissions(objs)
        elif scope == 'replacement':
            return self.get_replacement_emissions(objs)
        elif scope == 'operational energy':
            return self.get_operational_emissions('total', objs)
        elif scope == 'end of life':
            return self.get_eol_emissions(lc_stage, objs)
        else:
            raise ValueError('LCA scope not recognized')

    def get_drf_record(self, time_horizon=100, time_step=1/12):
        """ Get the dynamic radiative forcing record for all the products and procesess in the model.
        
        Parameters
        ----------
        time_horizon : int
            Time horizon in years after the building's built year.
        time_step : int or float
            Time step of the record. The same time step is used for both for integration and for reporting.

        Returns
        -------
        ~pod_lca.drf.DynamicRadiativeForcingRecord
            Dynamic Radiative Forcing Record
        """
        all_emissions = self.get_product_emissions(objs=True) + \
                        self.get_transportation_emissions(objs=True) + \
                        self.get_construction_emissions(objs=True) + \
                        self.get_eol_emissions(lc_stage=None, objs=True) + \
                        self.get_use_emissions(objs=True) + \
                        self.get_replacement_emissions(objs=True) + \
                        self.get_operational_emissions(objs=True) 

        record_start_year = self.get_built_year()
        record_end_year = record_start_year + time_horizon
        if config["setup"]["impacts"]["BIOMASS_GROWTH_MODEL_TEMPORALITY"] == "Growth":
            profile_starts = []
            for emission in all_emissions:
                temporal_profile = emission.get_temporal_emission_profile()
                if temporal_profile is not None and temporal_profile.get_start() is not None:
                    profile_starts.append(temporal_profile.get_start())
            if profile_starts:
                record_start_year = min(record_start_year, min(profile_starts))

        return DynamicRadiativeForcingRecord.from_emissions(all_emissions, 
                                                           record_start_year,
                                                           record_end_year - record_start_year,
                                                           time_step)


if __name__ == '__main__':
    pass
