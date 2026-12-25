"""Module A: reading files. `extract` never writes anything and never touches the network."""
from .api import extract
from .model import Alignment, Extraction, ImportRefused, Layer, Mark

__all__ = ["Alignment", "Extraction", "ImportRefused", "Layer", "Mark", "extract"]
