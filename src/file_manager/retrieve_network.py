"""Read biological networks and export validated GraphML files.

RData support is limited to the ten-component igraph representation used
by the supplied example networks. Other formats use NetworkX readers.
"""

from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx
import numpy as np


def clean_attribute(value):
    """Convert an attribute into a GraphML-compatible Python value.

    Parameters
    ----------
    value : object
        Original attribute value extracted from the network.

    Returns
    -------
    str or bool or int or float or None
        GraphML-compatible Python value. Missing values are
        returned as None.

    Raises
    ------
    TypeError
        If the attribute cannot be represented using a supported
        GraphML data type.

    Notes
    -----
    NumPy scalar values are converted into native Python types.
    Missing values, including None, masked values and NaN,
    are omitted from the reconstructed network.
    """
    # Identify missing values
    if value is None or np.ma.is_masked(value):
        return None

    # Convert NumPy scalars into native Python types
    if isinstance(value, np.generic):
        value = value.item()

    # Identify missing numerical values
    if isinstance(value, float) and np.isnan(value):
        return None

    # Return GraphML-compatible values
    if isinstance(value, (str, bool, int, float)):
        return value

    # Prevent unsupported attributes from being silently lost
    raise TypeError(f"Unsupported attribute type: {type(value).__name__}")


def reconstruct_network(network, attrs):
    """Convert a deserialized R igraph object to a NetworkX multigraph.

    Parameters
    ----------
    network : list
        Ten-component igraph object returned by rdata. Entries 0 and 1
        contain the node count and direction flag; entries 2 and 3 contain
        zero-based endpoints; entry 8 contains graph, node and edge metadata.
    attrs : dict
        R class attributes supplied by the rdata constructor; not used here.

    Returns
    -------
    networkx.MultiGraph or networkx.MultiDiGraph
        Network with all nodes, parallel edges and supported metadata.
        Node identifiers are n0, n1, etc.; edge keys are source edge indices.

    Raises
    ------
    ValueError
        If the igraph layout, counts, attribute lengths or endpoints are invalid.
    TypeError
        If metadata or the direction flag has an unsupported type.

    Notes
    -----
    Missing attribute values are omitted, not replaced with zero or text.
    Creating nodes first preserves isolated nodes. A multigraph preserves
    multiple biological interactions between the same pair of nodes.
    """
    if not isinstance(network, list) or len(network) != 10:
        raise ValueError("Unsupported R igraph structure.")
    if np.shape(network[0]) != (1,) or np.shape(network[1]) != (1,):
        raise ValueError("Invalid igraph node count or directionality.")
    count = network[0][0]
    if not isfinite(count) or count < 0 or count != int(count):
        raise ValueError("Invalid igraph node count.")
    count = int(count)
    directed = network[1][0]
    if not isinstance(directed, (bool, np.bool_)):
        raise TypeError("Invalid igraph directionality flag.")
    sources, targets = network[2], network[3]
    if np.ndim(sources) != 1 or np.ndim(targets) != 1 or len(sources) != len(targets):
        raise ValueError("Invalid edge endpoint arrays.")

    metadata = network[8]
    if not isinstance(metadata, list) or len(metadata) < 4:
        raise ValueError("Unsupported igraph metadata structure.")
    graph_attrs, node_attrs, edge_attrs = metadata[1:4]
    # Empty attribute collections may be stored as R NULL or empty lists.
    graph_attrs = _attribute_dict(graph_attrs)
    node_attrs = _attribute_dict(node_attrs)
    edge_attrs = _attribute_dict(edge_attrs)
    for values in node_attrs.values():
        if len(values) != count:
            raise ValueError("Invalid node attribute length.")
    for values in edge_attrs.values():
        if len(values) != len(sources):
            raise ValueError("Invalid edge attribute length.")

    graph = nx.MultiDiGraph() if directed else nx.MultiGraph()
    for field, value in graph_attrs.items():
        if isinstance(value, np.ndarray) and value.size == 1:
            value = value.reshape(-1)[0]
        value = clean_attribute(value)
        if value is not None:
            graph.graph[str(field)] = value

    for index in range(count):
        graph.add_node(f"n{index}")
        graph.nodes[f"n{index}"].update(_indexed_attributes(node_attrs, index))

    for index, (source, target) in enumerate(zip(sources, targets, strict=True)):
        if not (0 <= source < count and 0 <= target < count and source == int(source) and target == int(target)):
            raise ValueError(f"Invalid endpoints for edge {index}.")
        u, v = f"n{int(source)}", f"n{int(target)}"
        graph.add_edge(u, v, key=index)
        graph.edges[u, v, index].update(_indexed_attributes(edge_attrs, index))
    return graph


def _attribute_dict(attributes):
    """Normalise an empty R metadata collection to a dictionary.

    Parameters
    ----------
    attributes : dict or list or None
        Metadata collection from rdata.

    Returns
    -------
    dict
        Original dictionary or an empty dictionary.

    Raises
    ------
    TypeError
        If the collection is neither a dictionary nor an empty list or None.
    """
    if attributes is None or (isinstance(attributes, list) and not attributes):
        return {}
    if not isinstance(attributes, dict):
        raise TypeError("Unsupported metadata structure.")
    return attributes


def _indexed_attributes(attributes, index):
    """Extract the metadata belonging to one node or edge.

    Parameters
    ----------
    attributes : dict
        Attribute names mapped to arrays of values.
    index : int
        Position of the node or edge in those arrays.

    Returns
    -------
    dict
        Named, non-missing scalar attributes for that position.
    """
    result = {}
    for field, values in attributes.items():
        value = clean_attribute(values[index])
        if value is not None:
            result[str(field)] = value
    return result


def load_rdata_network(file_path, object_name=None):
    """Load an RData file using the custom igraph constructor.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Input RData file.
    object_name : str, optional
        Network object name; required only when selection is ambiguous.

    Returns
    -------
    networkx.MultiGraph or networkx.MultiDiGraph
        Reconstructed network.

    Raises
    ------
    ValueError
        If the requested network is absent or automatic selection is ambiguous.
    ImportError
        If rdata is not installed.
    """
    import rdata

    constructors = {**rdata.conversion.DEFAULT_CLASS_MAP, "igraph": reconstruct_network}
    data = rdata.read_rda(Path(file_path), constructor_dict=constructors)
    networks = {name: obj for name, obj in data.items() if isinstance(obj, nx.Graph)}
    if object_name is not None:
        if object_name not in networks:
            raise ValueError(f"Network object not found: {object_name}")
        return networks[object_name]
    if len(networks) != 1:
        raise ValueError(f"Expected one compatible network. Found: {list(networks)}")
    return next(iter(networks.values()))


def retrieve_network(file_path, object_name=None):
    """Read a supported network into NetworkX.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Trusted RData, GraphML, GML or GEXF input file.
    object_name : str, optional
        Name of an RData network; not applicable to other formats.

    Returns
    -------
    networkx.Graph
        NetworkX graph, including directed and multigraph subclasses.

    Raises
    ------
    FileNotFoundError
        If the input does not exist.
    ValueError
        If the format or object selection is unsupported.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix in (".rdata", ".rda"):
        return load_rdata_network(path, object_name)
    if object_name is not None:
        raise ValueError("object_name is only supported for RData files.")
    if suffix == ".graphml":
        return nx.read_graphml(path, edge_key_type=str)
    if suffix == ".gml":
        return nx.read_gml(path)
    if suffix == ".gexf":
        return nx.read_gexf(path)
    raise ValueError(f"Unsupported network file format: {suffix}")


def _same_attributes(reference, converted):
    """Compare attribute dictionaries without changing values or types.

    Parameters
    ----------
    reference, converted : dict
        Original and read-back metadata, including GraphML defaults.

    Returns
    -------
    bool
        True when keys, values and their Python types match exactly.

    Notes
    -----
    Python considers True and 1 equal, but their biological meanings may
    differ. Check types explicitly before comparing values.
    """
    if reference.keys() != converted.keys():
        return False
    for field, value in reference.items():
        other = converted[field]
        if type(value) is not type(other):
            return False
        if isinstance(value, dict):
            if not _same_attributes(value, other):
                return False
        elif value != other:
            return False
    return True


def _graph_metadata(graph):
    """Return graph attributes excluding empty GraphML default dictionaries.

    Parameters
    ----------
    graph : networkx.Graph
        Graph to inspect.

    Returns
    -------
    dict
        Graph metadata, including non-empty default dictionaries.
    """
    return {
        key: value
        for key, value in graph.graph.items()
        if not (key in ("node_default", "edge_default") and value == {})
    }


def validate_graphml(graph, file_path):
    """Check that GraphML preserves the source graph and its attributes.

    Parameters
    ----------
    graph : networkx.Graph
        Original graph with string node identifiers.
    file_path : str or pathlib.Path
        Exported GraphML file.

    Returns
    -------
    dict of str to bool
        Eight checks of counts, graph type, identifiers, metadata and edges.

    Notes
    -----
    GraphML stores edge keys as strings. Read-back is forced to the source
    multigraph type, since GraphML does not distinguish a multigraph with
    no parallel edges from a simple graph. The comparison is exact, except
    for key conversion to text and empty default metadata dictionaries.
    """
    converted = nx.read_graphml(file_path, force_multigraph=graph.is_multigraph(), edge_key_type=str)
    nodes_match = set(graph) == set(converted)
    same_direction = graph.is_directed() == converted.is_directed()
    same_multigraph = graph.is_multigraph() == converted.is_multigraph()
    same_count = graph.number_of_edges() == converted.number_of_edges()
    edges_match = same_direction and same_multigraph and same_count
    if edges_match and graph.is_multigraph():
        # Distinct Python keys such as 1 and "1" must not collapse in XML.
        keys = set()
        for u, v, key, data in graph.edges(keys=True, data=True):
            pair = (u, v) if graph.is_directed() else frozenset((u, v))
            identity = (pair, str(key))
            if identity in keys or not converted.has_edge(u, v, str(key)):
                edges_match = False
                break
            keys.add(identity)
            if not _same_attributes(data, converted.edges[u, v, str(key)]):
                edges_match = False
                break
    elif edges_match:
        edges_match = all(
            converted.has_edge(u, v) and _same_attributes(data, converted.edges[u, v])
            for u, v, data in graph.edges(data=True)
        )
    return {
        "Node count preserved": graph.number_of_nodes() == converted.number_of_nodes(),
        "Edge count preserved": same_count,
        "Directionality preserved": same_direction,
        "Multigraph structure preserved": same_multigraph,
        "Node identifiers preserved": nodes_match,
        "Node metadata preserved": nodes_match
        and all(_same_attributes(data, converted.nodes[node]) for node, data in graph.nodes(data=True)),
        "Graph metadata preserved": _same_attributes(_graph_metadata(graph), _graph_metadata(converted)),
        "Edge topology and metadata preserved": edges_match,
    }


def convert_to_graphml(file_path, output_path, object_name=None, *, overwrite=False, verbose=True):
    """Read a network, export GraphML and verify the exported graph.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Original network file; never overwritten by this function.
    output_path : str or pathlib.Path
        Destination with a .graphml extension.
    object_name : str, optional
        RData object name when selection is required.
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
    Independent comparison with R-generated references belongs in tests.
    Formats with unsupported GraphML metadata may be read but not exported.
    """
    source, output = Path(file_path), Path(output_path)
    if output.suffix.lower() != ".graphml":
        raise ValueError("Output must have a .graphml extension.")
    if source.resolve() == output.resolve() or (source.exists() and output.exists() and source.samefile(output)):
        raise ValueError("Output must differ from input.")
    if output.exists() and not overwrite:
        raise FileExistsError(output)
    graph = retrieve_network(source, object_name)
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
