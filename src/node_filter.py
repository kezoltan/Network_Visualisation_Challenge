
"""
Biological Network Visualisation Challenge
Node Name Filtering Functions

This module provides reusable functions for filtering
NetworkX biological networks using node names.

Nodes may represent genes, proteins, metabolites or
other biological entities.

The functions preserve retained node and edge attributes
and do not modify the original NetworkX graph.
"""

import networkx as nx


def find_nodes_by_name(
    graph,
    node_name,
    name_attribute="name",
    case_sensitive=False
):
    """Find node identifiers matching a specified node name.

    Searches the selected node attribute for a matching
    name. Supports case-sensitive and case-insensitive
    searching and returns all matching node identifiers.

    Parameters
    ----------
    graph : networkx.Graph
        Input NetworkX graph containing biological entities.
    node_name : str
        Name of the node to search for.
    name_attribute : str, optional
        Node attribute containing the name.
        Defaults to 'name'.
    case_sensitive : bool, optional
        Whether capitalisation must match exactly.
        Defaults to False.

    Returns
    -------
    list
        Internal NetworkX node identifiers matching the
        requested name. Returns an empty list if no
        matching nodes are found.

    Raises
    ------
    TypeError
        If graph is not a NetworkX graph or node_name
        is not a string.
    ValueError
        If the specified name attribute is not present
        in the network.
    """
    if not isinstance(graph, nx.Graph):
        raise TypeError("Expected a NetworkX graph.")

    if not isinstance(node_name, str):
        raise TypeError("node_name must be a string.")

    if not any(
        name_attribute in attributes
        for _, attributes in graph.nodes(data=True)
    ):
        raise ValueError(
            f"Node attribute '{name_attribute}' not found."
        )

    node_name = node_name.strip()

    if not case_sensitive:
        node_name = node_name.casefold()

    matching_nodes = []

    for node_id, attributes in graph.nodes(data=True):

        stored_name = attributes.get(name_attribute)

        if not isinstance(stored_name, str):
            continue

        if not case_sensitive:
            stored_name = stored_name.casefold()

        if stored_name == node_name:
            matching_nodes.append(node_id)

    return matching_nodes


def filter_by_node_names(
    graph,
    node_names,
    name_attribute="name"
):
    """Create a subgraph containing selected named nodes.

    Searches for all requested node names and creates
    a smaller NetworkX graph containing the matching
    nodes and any existing edges between them.

    Parameters
    ----------
    graph : networkx.Graph
        Original biological network.
    node_names : list of str
        Names of the nodes to retain.
    name_attribute : str, optional
        Attribute containing node names.
        Defaults to 'name'.

    Returns
    -------
    networkx.Graph
        Independent subgraph containing the selected
        nodes and all existing edges between them.
        Retained attributes and graph type are preserved.

    Raises
    ------
    ValueError
        If none of the requested names are found.
    """
    selected_nodes = set()

    for node_name in node_names:
        selected_nodes.update(
            find_nodes_by_name(
                graph,
                node_name,
                name_attribute=name_attribute
            )
        )

    if not selected_nodes:
        raise ValueError(
            "None of the requested node names were found."
        )

    return graph.subgraph(selected_nodes).copy()


def filter_node_neighbourhood(
    graph,
    node_name,
    radius=1,
    name_attribute="name",
    direction="both"
):
    """Extract a named node and its network neighbourhood.

    Finds nodes matching the requested name and extracts
    all nodes reachable within the specified radius.
    Supports directed and undirected NetworkX graphs.

    Parameters
    ----------
    graph : networkx.Graph
        Original biological network.
    node_name : str
        Name of the node to explore.
    radius : int, optional
        Maximum number of edges separating nodes
        from the selected node. Defaults to 1.
    name_attribute : str, optional
        Attribute containing node names.
        Defaults to 'name'.
    direction : str, optional
        Traversal direction for directed graphs.
        Options are 'in', 'out' or 'both'.
        Defaults to 'both'.

    Returns
    -------
    networkx.Graph
        Independent subgraph containing matching nodes
        and nodes within the selected radius.
        All existing edges between retained nodes
        and their attributes are preserved.

    Raises
    ------
    ValueError
        If the node name is not found, radius is invalid
        or direction is unsupported.
    """
    if type(radius) is not int or radius < 0:
        raise ValueError(
            "radius must be a non-negative integer."
        )

    if direction not in ("in", "out", "both"):
        raise ValueError(
            "direction must be 'in', 'out', or 'both'."
        )

    matching_nodes = find_nodes_by_name(
        graph,
        node_name,
        name_attribute=name_attribute
    )

    if not matching_nodes:
        raise ValueError(
            f"Node '{node_name}' not found."
        )

    # Select traversal direction
    if graph.is_directed():

        if direction == "in":
            search_graph = graph.reverse(copy=False)

        elif direction == "out":
            search_graph = graph

        else:
            search_graph = graph.to_undirected(as_view=True)

    else:
        search_graph = graph

    # Collect nodes within the selected radius
    selected_nodes = set()

    for node_id in matching_nodes:

        distances = nx.single_source_shortest_path_length(
            search_graph,
            node_id,
            cutoff=radius
        )

        selected_nodes.update(distances)

    # Return a new graph containing selected nodes
    return graph.subgraph(selected_nodes).copy()
