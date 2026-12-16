
# December 2026
# Author(s): CJ

# Validation functions for GraphML export

import networkx as nx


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
