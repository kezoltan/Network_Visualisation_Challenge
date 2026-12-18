
"""After conversion to a networkx readable format, supports biological network retrieval and validation.

Supported input format: RData (containing igraph obj), GraphML, GML, GEXF.
Round-trip validation mandatory; comparison with independent GraphML obj optional.

Author(s): CJ
"""

from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx

from src.file_manager.get_networkx import retrieve_networkx_object as retrieve_network
from src.file_manager.graphml_manager.validate_graphml import validate_graphml

# def retrieve_network(file_path):
#     """Read a GraphML, GML or GEXF file into NetworkX.

#     Parameters
#     ----------
#     file_path : str or pathlib.Path
#         Location of the original network file.

#     Returns
#     -------
#     networkx.Graph
#         Loaded network, including directed and multigraph variants.

#     Raises
#     ------
#     FileNotFoundError
#         If the input file does not exist.
#     ValueError
#         If the file format is unsupported.
#     """
#     path = Path(file_path)
#     if not path.is_file():
#         raise FileNotFoundError(path)

#     # Use the existing NetworkX reader for the supplied file type.
#     suffix = path.suffix.lower()
#     if suffix == ".graphml":
#         return nx.read_graphml(path, edge_key_type=str)
#     if suffix == ".gml":
#         return nx.read_gml(path)
#     if suffix == ".gexf":
#         return nx.read_gexf(path)
#     raise ValueError(f"Unsupported network file format: {suffix}")


def convert_to_graphml(
    file_path,
    output_path,
    valid_extensions=None,
    *,
    overwrite=False,
    verbose=True,
):
    """Read a network, export GraphML and verify the exported graph.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Original network file; never overwritten by this function.
    output_path : str or pathlib.Path
        Destination with a .graphml extension.
    valid_extensions : dict, optional
        Supported file suffixes mapped to NetworkX readers. Pass the mapping
        from ``main`` when available. Defaults to standard GraphML, GML and
        GEXF readers for direct use.
    overwrite : bool, optional
        Allow replacement of an existing destination (default False).
    verbose : bool, optional
        Print a short successful conversion summary (default True).

    Returns
    -------
    networkx.Graph
        Original retrieved graph for further analysis or SBML export.

    Raises
    ------
    ValueError
        If the output conflicts with the input, has the wrong extension,
        or GraphML validation fails.
    FileExistsError
        If the destination exists and overwrite is False.

    Notes
    -----
    Write and validate a temporary file before replacing the destination.
    Independent comparisons with reference files belong in tests.
    Formats with unsupported GraphML metadata may be read but not exported.
    """
    source, output = Path(file_path), Path(output_path)
    if output.suffix.lower() != ".graphml":
        raise ValueError("Output must have a .graphml extension.")
    if source.resolve() == output.resolve() or (source.exists() and output.exists() and source.samefile(output)):
        raise ValueError("Output must differ from input.")
    if output.exists() and not overwrite:
        raise FileExistsError(output)
    if valid_extensions is None:
        valid_extensions = {
            ".graphml": nx.read_graphml,
            ".gml": nx.read_gml,
            ".gexf": nx.read_gexf,
        }
    graph = retrieve_network(source, valid_extensions)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        temporary = Path(folder) / "network.graphml"
        nx.write_graphml(graph.copy(), temporary)
        checks = validate_graphml(graph, temporary)
        if not all(checks.values()):
            raise ValueError(f"GraphML validation failed: {[name for name, passed in checks.items() if not passed]}")
        if output.exists() and not overwrite:
            raise FileExistsError(output)
        temporary.replace(output)
    if verbose:
        print(f"Saved {output}: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges (validated).")
    return graph
