"""Validate node-name filtering on any NetworkX graph.

The validation is independent of network filenames,
biological entity types and dataset-specific values.

The graph is supplied by the caller, allowing validation
after loading through the existing project pipeline.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx

from src.file_manager.pipeline import run_pipeline
from src.file_manager.retrieve_network import retrieve_network
from src.node_filter import (
    filter_by_node_names,
    filter_node_neighbourhood,
    find_nodes_by_name,
)


def validate_name_filtering(graph, name_attribute="name"):
    """Validate name-based filtering on a supplied NetworkX graph.

    Selects an existing node name and checks node lookup,
    list filtering, neighbourhood extraction and data
    preservation against the original graph.

    Parameters
    ----------
    graph : networkx.Graph
        NetworkX graph supplied by the calling code.
    name_attribute : str, optional
        Node attribute containing names.
        Defaults to 'name'.

    Returns
    -------
    dict
        Validation results for each integrity check.

    Raises
    ------
    TypeError
        If the input is not a NetworkX graph.
    ValueError
        If no usable node names are available.
    """
    if not isinstance(graph, nx.Graph):
        raise TypeError("Expected a NetworkX graph.")

    # Find available node names
    named_nodes = [
        (node_id, attributes[name_attribute])
        for node_id, attributes in graph.nodes(data=True)
        if isinstance(attributes.get(name_attribute), str) and attributes[name_attribute].strip()
    ]

    if not named_nodes:
        raise ValueError(f"No usable node names under '{name_attribute}'.")

    # Select a name from the graph itself
    selected_name = named_nodes[0][1]

    # Independently identify matching nodes
    expected_matches = {
        node_id
        for node_id, attributes in graph.nodes(data=True)
        if isinstance(attributes.get(name_attribute), str)
        and attributes[name_attribute].casefold() == selected_name.strip().casefold()
    }

    # Check name lookup
    matches = find_nodes_by_name(graph, selected_name, name_attribute=name_attribute)

    lookup_valid = set(matches) == expected_matches

    # Check filtering by name
    selected_graph = filter_by_node_names(graph, [selected_name], name_attribute=name_attribute)

    list_valid = nx.utils.graphs_equal(selected_graph, graph.subgraph(expected_matches).copy())

    # Check neighbourhood filtering
    filtered_graph = filter_node_neighbourhood(
        graph, selected_name, radius=1, name_attribute=name_attribute, direction="both"
    )

    search_graph = graph.to_undirected(as_view=True) if graph.is_directed() else graph

    expected_nodes = set()

    for node_id in expected_matches:
        expected_nodes.update(nx.single_source_shortest_path_length(search_graph, node_id, cutoff=1))

    neighbourhood_valid = set(filtered_graph.nodes) == expected_nodes

    # Compare the complete filtered graph
    expected_graph = graph.subgraph(expected_nodes).copy()

    attributes_valid = nx.utils.graphs_equal(filtered_graph, expected_graph)

    return {
        "Node lookup correct": lookup_valid,
        "Name-list filtering correct": list_valid,
        "Neighbourhood nodes correct": neighbourhood_valid,
        "Node and edge attributes preserved": attributes_valid,
        "Graph type preserved": type(filtered_graph) is type(graph),
    }


def test_name_filter_integration():
    """Validate network conversion and node-name filtering together.

    Notes
    -----
    The original example network is converted into GraphML within a
    temporary directory.

    The converted network is retrieved and passed to the existing
    filtering validation function.

    Temporary files are automatically removed when the test finishes,
    including when an assertion fails.
    """
    project_folder = Path(__file__).resolve().parents[1]

    source = project_folder / "data" / "example_MASLD_network" / "MASLD_directed_network.graphml"

    with TemporaryDirectory() as temporary_folder:
        output = Path(temporary_folder) / "test_network.graphml"

        # Prepare and validate the network.
        run_pipeline(
            source,
            graphml_path=output,
        )

        # Retrieve the converted network.
        graph = retrieve_network(output)

        # Validate Laura's filtering functions.
        checks = validate_name_filtering(graph)

        for name, passed in checks.items():
            print(f"{name}: {'PASS' if passed else 'FAIL'}")

        assert all(checks.values()), checks
