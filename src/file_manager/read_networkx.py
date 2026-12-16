
# December 2026
# Author(s): CJ, KZ

# After conversion to a networkx readable format, supports biological network retrieval and validation 
# Supported input format: RData (containing igraph obj), GraphML, GML, GEXF

# Round-trip validation mandatory; comparison with independent GraphML obj optional 

from collections import Counter, defaultdict
from math import isclose, isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx

from src.file_manager.upload_files import check_valid_file, get_file_extension
from src.fixed_parameters import valid_extensions


# Default numerical comparison rules. Missing-value marker fields are
# supplied explicitly by the caller for each dataset.

RELATIVE_TOLERANCE = 1e-12
ABSOLUTE_TOLERANCE = 1e-15

# ============================================================
# GENERAL NETWORK RETRIEVAL
# ============================================================

def retrieve_networkx_object(file_path):
    """Create NetworkX object from supported file formats, after successful upload.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Path to the input biological network file.

    Returns
    -------
    networkx.Graph or networkx.DiGraph or networkx.MultiGraph or networkx.MultiDiGraph
        NetworkX representation of the input biological network.
    """
    file_path = Path(file_path)
    check_valid_file(file_path)

    extn = get_file_extension(file_path)
    networkx_reader = valid_extensions.get(extn)

    if callable(networkx_reader): # Check values of valid_extensions 
        return networkx_reader(file_path)
    
    elif networkx_reader is None: 
        raise KeyError(f"Extension key {extn} does not exist in valid_extensions."
                       f"See src/fixed_paramters.")
    else:
        raise ValueError(f"Value for extension key {extn} in valid_extensions is not callable."
                        f"See src/fixed_paramters.")