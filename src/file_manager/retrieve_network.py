"""Biological network retrieval, reconstruction and GraphML conversion.

This module retrieves biological networks from supported file formats,
reconstructs them as NetworkX graph objects and exports them to GraphML.

Notes
-----
Supported input formats:
- RData (.rdata, .rda) containing an igraph object
- GraphML (.graphml)
- Graph Modelling Language (.gml)
- Graph Exchange XML Format (.gexf)

The resulting NetworkX graph can subsequently be used for SBML
conversion, network analysis and visualisation. Round-trip validation
is mandatory; comparison with an independent GraphML reference is optional.
"""

from collections import Counter, defaultdict
from math import isclose, isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx
import numpy as np

# Default numerical comparison rules. Missing-value marker fields are
# supplied explicitly by the caller for each dataset.
RELATIVE_TOLERANCE = 1e-12
ABSOLUTE_TOLERANCE = 1e-15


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


# ============================================================
# FUNCTION 4 - GENERAL NETWORK RETRIEVAL
# ============================================================


def retrieve_network(file_path, object_name=None):
    """Retrieve a biological network from a supported file format.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Path to the input biological network file.

    object_name : str, optional
        Name of the igraph object when loading an RData file.
        Must be None for other file formats.

    Returns
    -------
    networkx.Graph or networkx.DiGraph or networkx.MultiGraph or networkx.MultiDiGraph
        NetworkX representation of the input biological network.

    Raises
    ------
    FileNotFoundError
        If the supplied network file does not exist.

    ValueError
        If the supplied file format is unsupported or object_name is
        supplied for a non-RData file.

    Notes
    -----
    Reader errors propagate to the caller. Not every graph read from
    GML or GEXF has GraphML-compatible metadata. Use trusted input files.
    The input file extension determines which network reader
    is used. Additional file formats can be incorporated by
    extending the conditional statements in this function.
    """
    file_path = Path(file_path)

    # Check that the input file exists
    if not file_path.is_file():
        raise FileNotFoundError(f"Network file not found: {file_path}")

    # Identify the file extension
    file_type = file_path.suffix.lower()
    if object_name is not None and file_type not in (".rdata", ".rda"):
        raise ValueError("object_name is only supported for RData files.")

    # Select the appropriate network reader
    if file_type in (".rdata", ".rda"):
        return load_rdata_network(file_path, object_name=object_name)

    elif file_type == ".graphml":
        return nx.read_graphml(file_path, edge_key_type=str)

    elif file_type == ".gml":
        return nx.read_gml(file_path)

    elif file_type == ".gexf":
        return nx.read_gexf(file_path)

    else:
        raise ValueError(f"Unsupported network file format: {file_type}")


# Shared validation helpers


def _same_attributes(reference, converted, rel_tol=0.0, abs_tol=0.0):
    """Compare dictionaries, including value types and optional float tolerance.

    Parameters
    ----------
    reference : dict
        Expected attributes.
    converted : dict
        Observed attributes.
    rel_tol : float, optional
        Relative floating-point tolerance (default zero).
    abs_tol : float, optional
        Absolute floating-point tolerance (default zero).

    Returns
    -------
    bool
        Whether all keys, value types and values match.
    """
    if reference.keys() != converted.keys():
        return False
    for field, value in reference.items():
        other = converted[field]
        if type(value) is not type(other):
            return False
        if isinstance(value, dict):
            if not _same_attributes(value, other, rel_tol, abs_tol):
                return False
        elif isinstance(value, float):
            if not isclose(value, other, rel_tol=rel_tol, abs_tol=abs_tol):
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


def _nodes_match(reference, converted):
    """Compare node identifiers and typed node attributes.

    Parameters
    ----------
    reference : networkx.Graph
        Expected network.
    converted : networkx.Graph
        Observed network.

    Returns
    -------
    bool
        Whether every node and its attributes match exactly.
    """
    return set(reference) == set(converted) and all(
        _same_attributes(data, converted.nodes[node]) for node, data in reference.nodes(data=True)
    )


# ============================================================
# FUNCTION 5 - GRAPHML ROUND-TRIP VALIDATION
# ============================================================


def validate_graphml(graph, file_path):
    """Validate a GraphML file against its source NetworkX graph.

    Parameters
    ----------
    graph : networkx.Graph
        Original graph used to generate the GraphML file.
    file_path : str or pathlib.Path
        Path to the generated GraphML file.

    Returns
    -------
    dict of str to bool
        Eight integrity checks, each True on success.

    Notes
    -----
    Values and types are compared exactly, with no missing-value
    normalisation or rounding. Multigraph edge keys are compared as strings
    because GraphML stores identifiers as text. Empty GraphML default
    dictionaries introduced by NetworkX are ignored. Node IDs must already
    be strings for a successful round trip. This checks the export, not
    independent equivalence to the original R graph.
    """
    converted = nx.read_graphml(file_path, force_multigraph=graph.is_multigraph(), edge_key_type=str)
    checks = {
        "Node count preserved": graph.number_of_nodes() == converted.number_of_nodes(),
        "Edge count preserved": graph.number_of_edges() == converted.number_of_edges(),
        "Directionality preserved": graph.is_directed() == converted.is_directed(),
        "Multigraph structure preserved": graph.is_multigraph() == converted.is_multigraph(),
        "Node identifiers preserved": set(graph) == set(converted),
        "Node metadata preserved": _nodes_match(graph, converted),
        "Graph metadata preserved": _same_attributes(_graph_metadata(graph), _graph_metadata(converted)),
    }
    # Compare individual edges; a changed graph type must not cause indexing errors.
    edges_match = False
    if checks["Multigraph structure preserved"] and checks["Directionality preserved"]:
        if graph.is_multigraph():

            def edge_identity(u, v, key):
                """Build an edge identifier for the round-trip comparison.

                Parameters
                ----------
                u : str
                    Source node identifier.
                v : str
                    Target node identifier.
                key : object
                    NetworkX edge key.

                Returns
                -------
                tuple
                    Canonical node pair and text edge key.
                """
                pair = (u, v) if graph.is_directed() else tuple(sorted((u, v)))
                return (*pair, str(key))

            original_keys = {edge_identity(u, v, key) for u, v, key in graph.edges(keys=True)}
            converted_keys = {edge_identity(u, v, key) for u, v, key in converted.edges(keys=True)}
            edges_match = (
                len(original_keys) == graph.number_of_edges()
                and original_keys == converted_keys
                and all(
                    converted.has_edge(u, v, str(key)) and _same_attributes(data, converted.edges[u, v, str(key)])
                    for u, v, key, data in graph.edges(keys=True, data=True)
                )
            )
        else:
            edges_match = all(
                converted.has_edge(u, v) and _same_attributes(data, converted.edges[u, v])
                for u, v, data in graph.edges(data=True)
            )
    checks["Edge topology and metadata preserved"] = edges_match and checks["Edge count preserved"]
    return checks


# ============================================================
# INDEPENDENT REFERENCE VALIDATION
# ============================================================


def normalise_attributes(attributes, missing_fields=()):
    """Normalise missing edge annotations for independent comparison only.

    Parameters
    ----------
    attributes : dict
        Edge attributes read from GraphML.
    missing_fields : collection of str, optional
        Fields where the literal string ``NA`` means missing data.
        Defaults to an empty collection (no literal strings are treated as missing).

    Returns
    -------
    dict
        Copy without None or designated NA markers. Numeric values remain
        unchanged.
    """
    return {
        field: value
        for field, value in attributes.items()
        if value is not None and not (field in missing_fields and value == "NA")
    }


def group_edges(graph, missing_fields=()):
    """Group normalised edge attributes by node pair.

    Parameters
    ----------
    graph : networkx.Graph
        Network with string node identifiers.
    missing_fields : collection of str, optional
        Edge fields where NA denotes missing data (default empty).

    Returns
    -------
    dict of tuple to list
        Node pairs mapped to lists of attribute dictionaries. Parallel edges
        remain separate; undirected endpoint order is ignored.
    """
    groups = defaultdict(list)
    for source, target, data in graph.edges(data=True):
        pair = (source, target) if graph.is_directed() else tuple(sorted((source, target)))
        groups[pair].append(normalise_attributes(data, missing_fields))
    return dict(groups)


def compare_edge_groups(reference_edges, converted_edges, rel_tol=RELATIVE_TOLERANCE, abs_tol=ABSOLUTE_TOLERANCE):
    """Match parallel edges uniquely without relying on their IDs or order.

    Parameters
    ----------
    reference_edges : list of dict
        Reference interactions for a single node pair.
    converted_edges : list of dict
        Converted interactions for the same node pair.
    rel_tol : float, optional
        Relative tolerance for float values (default 1e-12).
    abs_tol : float, optional
        Absolute tolerance for float values (default 1e-15).

    Returns
    -------
    bool
        True if every interaction has a unique equivalent counterpart.

    Notes
    -----
    Bipartite maximum matching prevents the same parallel edge from being
    matched more than once. A single edge needs only a direct comparison.
    """
    if len(reference_edges) != len(converted_edges):
        return False
    if not reference_edges:
        return True
    if len(reference_edges) == 1:
        return _same_attributes(reference_edges[0], converted_edges[0], rel_tol, abs_tol)
    left = [("reference", i) for i in range(len(reference_edges))]
    right = [("converted", j) for j in range(len(converted_edges))]
    matching = nx.Graph()
    matching.add_nodes_from(left, bipartite=0)
    matching.add_nodes_from(right, bipartite=1)
    for i, reference in enumerate(reference_edges):
        for j, converted in enumerate(converted_edges):
            if _same_attributes(reference, converted, rel_tol, abs_tol):
                matching.add_edge(left[i], right[j])
    matches = nx.algorithms.bipartite.maximum_matching(matching, top_nodes=left)
    return all(node in matches for node in left)


def compare_networks(
    reference_path,
    converted_path,
    *,
    missing_fields=(),
    rel_tol=RELATIVE_TOLERANCE,
    abs_tol=ABSOLUTE_TOLERANCE,
    verbose=True,
):
    """Compare a converted GraphML network with an independent reference.

    Parameters
    ----------
    reference_path : str or pathlib.Path
        Path to a separately generated reference GraphML file.
    converted_path : str or pathlib.Path
        Path to the Python-generated GraphML file.
    missing_fields : collection of str, optional
        Edge fields where NA means missing. Defaults to an empty collection,
        so literal NA strings are retained unless explicitly designated.
    rel_tol : float, optional
        Relative edge float tolerance (default 1e-12).
    abs_tol : float, optional
        Absolute edge float tolerance (default 1e-15).
    verbose : bool, optional
        Print checks, attribute coverage and up to five mismatched groups.

    Returns
    -------
    dict of str to bool
        Nine checks covering counts, direction, node IDs, node and graph
        metadata, connectivity, edge metadata and annotation coverage.

    Raises
    ------
    FileNotFoundError
        If a GraphML file does not exist.
    ValueError
        If paths refer to the same file or tolerances are invalid.

    Notes
    -----
    Both graphs are loaded as multigraphs. Generated edge IDs and ordering
    are not compared, but edge multiplicity is. Node and graph attributes
    are compared exactly; only edge floats use tolerance. This comparison
    establishes equivalence under the supplied rules, not byte identity.
    """
    reference_path, converted_path = Path(reference_path), Path(converted_path)
    for path in (reference_path, converted_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    if reference_path.samefile(converted_path):
        raise ValueError("Reference and converted files must be distinct.")
    if not (isfinite(rel_tol) and isfinite(abs_tol) and rel_tol >= 0 and abs_tol >= 0):
        raise ValueError("Numerical tolerances must be finite and non-negative.")
    missing_fields = frozenset(missing_fields)
    reference = nx.read_graphml(reference_path, force_multigraph=True, edge_key_type=str)
    converted = nx.read_graphml(converted_path, force_multigraph=True, edge_key_type=str)
    checks = {
        "Node count identical": reference.number_of_nodes() == converted.number_of_nodes(),
        "Edge count identical": reference.number_of_edges() == converted.number_of_edges(),
        "Directionality identical": reference.is_directed() == converted.is_directed(),
        "Node identifiers identical": set(reference) == set(converted),
        "Node metadata identical": _nodes_match(reference, converted),
        "Graph metadata identical": _same_attributes(_graph_metadata(reference), _graph_metadata(converted)),
    }
    ref_groups = group_edges(reference, missing_fields)
    new_groups = group_edges(converted, missing_fields)
    checks["Edge connectivity identical"] = {pair: len(data) for pair, data in ref_groups.items()} == {
        pair: len(data) for pair, data in new_groups.items()
    } and checks["Directionality identical"]
    mismatches = [
        pair
        for pair in ref_groups.keys() | new_groups.keys()
        if not compare_edge_groups(ref_groups.get(pair, []), new_groups.get(pair, []), rel_tol, abs_tol)
    ]
    checks["Edge metadata equivalent"] = not mismatches and checks["Edge connectivity identical"]
    ref_counts = Counter(field for group in ref_groups.values() for attrs in group for field in attrs)
    new_counts = Counter(field for group in new_groups.values() for attrs in group for field in attrs)
    checks["Non-missing attribute coverage identical"] = ref_counts == new_counts
    if verbose:
        print("\n=== NON-MISSING ATTRIBUTE COVERAGE ===")
        for field in sorted(ref_counts.keys() | new_counts.keys()):
            print(f"{field}: Reference={ref_counts[field]}, Converted={new_counts[field]}")
        print("\n=== INDEPENDENT NETWORK VALIDATION ===")
        for check, result in checks.items():
            print(f"{check}: {result}")
        print(f"Relative tolerance: {rel_tol}; absolute tolerance: {abs_tol}")
        print(f"Mismatched node-pair groups: {len(mismatches)}")
        for pair in sorted(mismatches)[:5]:
            print(f"{pair}: reference={ref_groups.get(pair)}, converted={new_groups.get(pair)}")
        print(f"Checks passed: {sum(checks.values())}/{len(checks)}")
        if all(checks.values()):
            print("All independent validation checks passed.")
        else:
            print("Independent validation failed; review the differences.")
    return checks


# ============================================================
# FUNCTION 6 - GRAPHML CONVERSION AND VALIDATION
# ============================================================


def convert_to_graphml(
    file_path,
    output_path,
    object_name=None,
    *,
    reference_path=None,
    missing_fields=(),
    rel_tol=RELATIVE_TOLERANCE,
    abs_tol=ABSOLUTE_TOLERANCE,
    overwrite=False,
    verbose=True,
):
    """Convert a supported network to GraphML and validate the result.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Original supported network file.
    output_path : str or pathlib.Path
        Destination ending in .graphml. Parent directories are created.
    object_name : str, optional
        Name of an igraph object in an RData file, if selection is required.
    reference_path : str or pathlib.Path, optional
        Independently generated GraphML file. If supplied, all nine
        independent checks must pass in addition to the round-trip checks.
    missing_fields : collection of str, optional
        Edge fields where NA represents missing values for reference
        comparison only. Defaults to an empty collection; supply fields explicitly.
    rel_tol : float, optional
        Relative tolerance for independent edge float comparisons (1e-12).
    abs_tol : float, optional
        Absolute tolerance for independent edge float comparisons (1e-15).
    overwrite : bool, optional
        Replace an existing output only after validation succeeds. Default
        False protects existing files.
    verbose : bool, optional
        Print validation checks and output information (default True).

    Returns
    -------
    networkx.Graph
        Reconstructed source graph (including directed and multigraph
        subclasses), suitable for subsequent SBML conversion.

    Raises
    ------
    FileNotFoundError
        If the input or requested reference does not exist.
    FileExistsError
        If the output exists and overwrite is False.
    ValueError
        If paths conflict, output extension is incorrect, input format is
        unsupported, or a validation check fails.
    TypeError
        If a graph attribute cannot be represented in GraphML.
    OSError
        If a file cannot be read or written.

    Notes
    -----
    Write to a temporary location beside the output. Publish the file only
    after strict round-trip and optional independent validation pass. The
    original input and reference are never intentionally overwritten.
    The reference is optional; its absence is reported rather than treated
    as a successful independent check. Other reader exceptions propagate.

    Examples
    --------
    >>> graph = convert_to_graphml("network.RData", "results/network.graphml")  # doctest: +SKIP
    >>> graph.number_of_nodes()  # doctest: +SKIP
    """
    file_path, output_path = Path(file_path), Path(output_path)
    if not file_path.is_file():
        raise FileNotFoundError(file_path)
    if output_path.suffix.lower() != ".graphml":
        raise ValueError("Output file must have a .graphml extension.")
    protected = [file_path]
    if reference_path is not None:
        reference_path = Path(reference_path)
        if not reference_path.is_file():
            raise FileNotFoundError(reference_path)
        if file_path.samefile(reference_path):
            raise ValueError("The reference must be independent of the input file.")
        protected.append(reference_path)
    for path in protected:
        if output_path.resolve() == path.resolve() or (output_path.exists() and output_path.samefile(path)):
            raise ValueError("Output must differ from input and reference files.")
    if output_path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {output_path}")

    graph = retrieve_network(file_path, object_name=object_name)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_path.parent) as temp_dir:
        temporary_output = Path(temp_dir) / "validated.graphml"
        # NetworkX may consume graph-level id metadata when writing.
        # Serialize a copy so validation always uses the unchanged source.
        nx.write_graphml(graph.copy(), temporary_output, encoding="utf-8")
        checks = validate_graphml(graph, temporary_output)
        if verbose:
            print("\n=== GRAPHML ROUND-TRIP VALIDATION ===")
            for check, result in checks.items():
                print(f"{check}: {result}")
        if not all(checks.values()):
            raise ValueError(f"GraphML round-trip validation failed: {[k for k, v in checks.items() if not v]}")
        if verbose:
            print("All GraphML round-trip validation checks passed.")
        if reference_path is not None:
            checks = compare_networks(
                reference_path,
                temporary_output,
                missing_fields=missing_fields,
                rel_tol=rel_tol,
                abs_tol=abs_tol,
                verbose=verbose,
            )
            if not all(checks.values()):
                raise ValueError(f"Independent validation failed: {[k for k, v in checks.items() if not v]}")
        elif verbose:
            print("Independent reference validation not requested.")
        if output_path.exists() and not overwrite:
            raise FileExistsError(f"Output already exists: {output_path}")
        temporary_output.replace(output_path)
    if verbose:
        print(f"\nSaved: {output_path}")
        print(f"Nodes: {graph.number_of_nodes()}; edges: {graph.number_of_edges()}; directed: {graph.is_directed()}")
    return graph
