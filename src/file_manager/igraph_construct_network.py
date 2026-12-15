
# December 2026
# Author(s): CJ

# Functions to construct NetworkX compatible object from RData format data
# Requires that RData file contains an iGraph object

# Note (KZ): this should not be implemented yet -- reserve for future versions

from math import isfinite
from pathlib import Path

import networkx as nx
import numpy as np

# ============================================================
# FUNCTION 1 - ATTRIBUTE CLEANING
# ============================================================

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


# ============================================================
# FUNCTION 2 - RECONSTRUCT R IGRAPH NETWORK
# ============================================================


def reconstruct_network(network, attrs):
    """Reconstruct an R igraph object as a NetworkX graph.

    Parameters
    ----------
    network : list
        Deserialized R igraph object containing the network
        topology and biological metadata.

    attrs : dict
        R object attributes supplied automatically by the
        rdata custom constructor interface. Retained for interface
        compatibility; not used to reconstruct this representation.

    Returns
    -------
    networkx.MultiDiGraph or networkx.MultiGraph
        Reconstructed network containing nodes, edges,
        directionality and supported biological attributes.

    Raises
    ------
    ValueError
        If the igraph structure is unsupported, attribute
        lengths are inconsistent or edge endpoints are invalid.

    TypeError
        If an attribute has an unsupported data type.

    Notes
    -----
    The supported R igraph representation contains ten
    internal components.

    Component 0 contains the number of nodes.
    Component 1 contains network directionality.
    Component 2 contains source node identifiers.
    Component 3 contains target node identifiers.
    Component 8 contains biological metadata.

    Multigraphs are used to prevent the loss of parallel edges.
    All nodes are created before edges are added, preserving
    isolated nodes.
    """
    # Validate the internal igraph structure
    if not isinstance(network, list) or len(network) != 10:
        raise ValueError("Unsupported R igraph structure.")

    # Extract fundamental network properties
    if np.shape(network[0]) != (1,) or np.shape(network[1]) != (1,):
        raise ValueError("Invalid igraph node count or directionality.")

    raw_count = network[0][0]
    if not isfinite(raw_count) or raw_count < 0 or raw_count != int(raw_count):
        raise ValueError("Invalid igraph node count.")

    number_of_nodes = int(raw_count)
    if not isinstance(network[1][0], (bool, np.bool_)):
        raise TypeError("Invalid igraph directionality flag.")
    directed = bool(network[1][0])

    source_nodes = network[2]
    target_nodes = network[3]

    if np.ndim(source_nodes) != 1 or np.ndim(target_nodes) != 1:
        raise ValueError("Edge endpoint arrays must be one-dimensional.")

    # Check that source and target arrays have equal lengths
    if len(source_nodes) != len(target_nodes):
        raise ValueError("Source and target arrays have different lengths.")

    number_of_edges = len(source_nodes)

    # Extract graph, node and edge metadata
    metadata = network[8]
    if not isinstance(metadata, list) or len(metadata) < 4:
        raise ValueError("Unsupported igraph metadata structure.")

    graph_attributes = metadata[1]
    node_attributes = metadata[2]
    edge_attributes = metadata[3]

    # R may represent empty attribute collections as lists
    if node_attributes is None or (isinstance(node_attributes, list) and not node_attributes):
        node_attributes = {}

    if edge_attributes is None or (isinstance(edge_attributes, list) and not edge_attributes):
        edge_attributes = {}

    if not isinstance(node_attributes, dict):
        raise TypeError("Unsupported node metadata structure.")

    if not isinstance(edge_attributes, dict):
        raise TypeError("Unsupported edge metadata structure.")

    # Create the appropriate NetworkX graph type
    if directed:
        graph = nx.MultiDiGraph()
    else:
        graph = nx.MultiGraph()

    # --------------------------------------------------------
    # GRAPH-LEVEL METADATA
    # --------------------------------------------------------

    if isinstance(graph_attributes, dict):
        for field, value in graph_attributes.items():
            # Extract scalar values from single-element arrays
            if isinstance(value, np.ndarray) and value.size == 1:
                value = value.reshape(-1)[0]

            value = clean_attribute(value)

            if value is not None:
                graph.graph[str(field)] = value

    elif not (graph_attributes is None or (isinstance(graph_attributes, list) and not graph_attributes)):
        raise ValueError("Unsupported graph metadata structure.")

    # --------------------------------------------------------
    # NODE METADATA VALIDATION
    # --------------------------------------------------------

    for field, values in node_attributes.items():
        if len(values) != number_of_nodes:
            raise ValueError(f"Invalid node attribute length: {field}")

    # --------------------------------------------------------
    # NODE RECONSTRUCTION
    # --------------------------------------------------------

    for node_id in range(number_of_nodes):
        attributes = {}

        # Retrieve metadata belonging to the current node
        for field, values in node_attributes.items():
            value = clean_attribute(values[node_id])

            if value is not None:
                attributes[str(field)] = value

        # Create the node and attach its biological metadata
        node_name = f"n{node_id}"

        graph.add_node(node_name)
        graph.nodes[node_name].update(attributes)

    # --------------------------------------------------------
    # EDGE METADATA VALIDATION
    # --------------------------------------------------------

    for field, values in edge_attributes.items():
        if len(values) != number_of_edges:
            raise ValueError(f"Invalid edge attribute length: {field}")

    # --------------------------------------------------------
    # EDGE RECONSTRUCTION
    # --------------------------------------------------------

    for index, (source, target) in enumerate(zip(source_nodes, target_nodes, strict=True)):
        # Validate source and target node identifiers
        if not (
            0 <= source < number_of_nodes
            and 0 <= target < number_of_nodes
            and source == int(source)
            and target == int(target)
        ):
            raise ValueError(f"Invalid endpoints for edge {index}.")

        attributes = {}

        # Retrieve metadata belonging to the current edge
        for field, values in edge_attributes.items():
            value = clean_attribute(values[index])

            if value is not None:
                attributes[str(field)] = value

        # Convert node identifiers into GraphML-compatible IDs
        source_id = f"n{int(source)}"
        target_id = f"n{int(target)}"

        # Create the edge with a unique identifier
        graph.add_edge(source_id, target_id, key=index)

        # Attach biological edge metadata
        graph.edges[source_id, target_id, index].update(attributes)

    # --------------------------------------------------------
    # RECONSTRUCTION INTEGRITY CHECKS
    # --------------------------------------------------------

    if graph.number_of_nodes() != number_of_nodes:
        raise ValueError("Node count changed during reconstruction.")

    if graph.number_of_edges() != number_of_edges:
        raise ValueError("Edge count changed during reconstruction.")

    if graph.is_directed() != directed:
        raise ValueError("Directionality changed during reconstruction.")

    return graph


# ============================================================
# FUNCTION 3 - LOAD RDATA NETWORK
# ============================================================


def load_rdata_network(file_path, object_name=None):
    """Load an RData file containing an R igraph network.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Path to the input RData file.

    object_name : str, optional
        Name of the R igraph object to retrieve. If None,
        the function automatically selects the network when
        exactly one compatible network is present.

    Returns
    -------
    networkx.MultiDiGraph or networkx.MultiGraph
        Reconstructed biological network.

    Raises
    ------
    FileNotFoundError
        If the supplied RData file does not exist.

    ImportError
        If rdata is not installed.
    ValueError
        If no compatible network is found, multiple networks
        are present without an object name, or the specified
        object cannot be retrieved.

    Notes
    -----
    A custom rdata constructor is registered for the R igraph
    class. This enables network reconstruction entirely within
    Python without requiring R or RStudio.
    """
    file_path = Path(file_path)

    # Check that the input file exists
    if not file_path.is_file():
        raise FileNotFoundError(f"RData file not found: {file_path}")

    # Import only when an RData file is requested.
    import rdata

    # Register the custom igraph constructor
    constructors = {**rdata.conversion.DEFAULT_CLASS_MAP, "igraph": reconstruct_network}

    # Read and reconstruct the RData objects
    data = rdata.read_rda(file_path, constructor_dict=constructors)

    # Identify reconstructed NetworkX graph objects
    networks = {name: obj for name, obj in data.items() if isinstance(obj, nx.Graph)}

    # Retrieve a specifically requested network
    if object_name is not None:
        if object_name not in networks:
            raise ValueError(f"Network object not found: {object_name}")

        return networks[object_name]

    # Require exactly one network for automatic selection
    if len(networks) != 1:
        raise ValueError(f"Expected one compatible network. Found: {list(networks)}")

    return next(iter(networks.values()))
