
__author__ = ["POD/LCA Team"]
__copyright__ = "Univrsity of Washington"
__license__ = "Modified BSD License"
__email__ = "kiun@uw.edu"
__version__ = "0.1.0"

from ..building import Material


class StructuralMaterial(Material):
    """ Structural material (contextual) that makes up assemblies in the building.

    Attributes
    ----------
    omniclass_element : str
        OmniClass element category from the statistical structure dataset.
    """
    def __init__(self):
        super().__init__()
        self.omniclass_element = None

    def set_omniclass_element(self, omniclass_element):
        """Set the source OmniClass element category."""
        self.omniclass_element = omniclass_element
        return self

    def get_omniclass_element(self):
        """Get the source OmniClass element category."""
        return self.omniclass_element

    
if __name__ == '__main__':
    pass
