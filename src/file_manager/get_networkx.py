
"""
After conversion to a networkx readable format, supports biological network retrieval and validation.

Supported input format: GraphML, GML, GEXF (RData (containing igraph obj) removed).

Author(s): KZ
"""


from pathlib import Path

from src.file_manager.upload_files import check_valid_file, get_file_extension


def retrieve_networkx_object(file_path, valid_extensions):
    """Create NetworkX object from supported file formats, after successful upload.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Path to the input biological network file.
    valid_extensions : dict
        Keys are the graph file type suffixes that are accepted for upload.
        Values are the corresponding networkx reader functions. 

    Returns
    -------
    networkx.Graph or networkx.DiGraph or networkx.MultiGraph or networkx.MultiDiGraph
        NetworkX representation of the input biological network.
    """
    file_path = Path(file_path)
    check_valid_file(file_path, valid_extensions)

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
