"""Test network filtering and GraphML export using a small example network.

The example network is made for testing. Its gene names, node types and
edge weights are illustrative and are not intended to be biological findings.
Using a small graph means we know exactly which nodes and edges should remain.

Pytest runs each function beginning with test_. An assert checks that the
actual result matches the expected result. If it does not, the test fails.
"""

import networkx as nx
import pytest

from src.network_filtering.network_filters import (
    export_network,
    filter_edges_by_attribute,
    filter_nodes_by_attribute,
    filter_nodes_by_type,
)


@pytest.fixture
def sample_graph():
    """Create a small directed network to use in the tests.

    Returns
    -------
    networkx.DiGraph
        Example graph containing four nodes, three edges and their attributes.

    Notes
    -----
    The fixture creates a fresh example network for each test, so one
    test cannot affect the starting network used by another test.
    Node n3 deliberately has no gene name or edges to test missing data.
    """
    # Create the graph and give it an identifying attribute.
    graph = nx.DiGraph(dataset="synthetic")

    # Add four nodes. The node ID is separate from its gene name.
    graph.add_node("n0", name="IL20RB", kind="receptor")
    graph.add_node("n1", name="IL22RA1", kind="receptor")
    graph.add_node("n2", name="GENE_C", kind="enzyme")
    graph.add_node("n3", kind="other")

    # Add directed edges with example interaction labels and weights.
    graph.add_edge("n0", "n1", OmniPath="complex", weight=0.8)
    graph.add_edge("n1", "n2", OmniPath="directed_stimulation", weight=0.3)
    graph.add_edge("n2", "n0", OmniPath="complex", weight=0.5)
    return graph


def test_filter_by_gene_names(sample_graph):
    """Check that filtering by gene name keeps the correct nodes and edges.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Example network supplied by the sample_graph fixture.

    Returns
    -------
    None
    """
    # Select two genes using their name attribute, rather than their node IDs.
    filtered = filter_nodes_by_attribute(sample_graph, "name", values=["IL20RB", "IL22RA1"])

    # Only the two selected nodes and the edge between them should remain.
    assert set(filtered.nodes) == {"n0", "n1"}
    assert set(filtered.edges) == {("n0", "n1")}

    # Check that the information attached to the nodes, edge and graph is kept.
    assert filtered.nodes["n0"] == sample_graph.nodes["n0"]
    assert filtered.nodes["n1"] == sample_graph.nodes["n1"]
    assert filtered.edges["n0", "n1"] == sample_graph.edges["n0", "n1"]
    assert filtered.graph == sample_graph.graph


def test_original_graph_unchanged(sample_graph):
    """Check that filtering does not change the original network.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Original example network before filtering.

    Returns
    -------
    None
    """
    # Keep a copy of the original graph to compare against later.
    original = sample_graph.copy()
    filtered = filter_nodes_by_attribute(sample_graph, "name", values=["IL20RB", "IL22RA1"])

    # Change some information in the filtered graph only.
    filtered.nodes["n0"]["name"] = "edited"
    filtered.edges["n0", "n1"]["weight"] = 0.1

    # The nodes, edges and attributes in the input should still be the same.
    assert dict(sample_graph.nodes(data=True)) == dict(original.nodes(data=True))
    assert list(sample_graph.edges(data=True)) == list(original.edges(data=True))
    assert sample_graph.graph == original.graph


# Run the same test for each of the four NetworkX graph types.
@pytest.mark.parametrize("graph_type", [nx.Graph, nx.DiGraph, nx.MultiGraph, nx.MultiDiGraph])
def test_graph_type_preserved(graph_type):
    """Check that filtering preserves the original graph type.

    Parameters
    ----------
    graph_type : type
        NetworkX graph class supplied by pytest. A graph can be directed or
        undirected, and a multigraph can hold multiple edges between nodes.

    Returns
    -------
    None
    """
    graph = graph_type()
    graph.add_node("n0", name="GENE_A")
    graph.add_node("n1", name="GENE_B")
    graph.add_node("n2", name="GENE_C")
    graph.add_edge("n0", "n1", weight=0.8)

    # Add a second edge between the same nodes if the graph supports it.
    expected_edges = 1
    if graph.is_multigraph():
        graph.add_edge("n0", "n1", weight=0.4)
        expected_edges = 2
    graph.add_edge("n1", "n2", weight=0.5)

    # Keep the first two genes only.
    filtered = filter_nodes_by_attribute(graph, "name", values=["GENE_A", "GENE_B"])

    assert type(filtered) is graph_type
    assert filtered.is_directed() == graph.is_directed()
    assert filtered.is_multigraph() == graph.is_multigraph()
    assert set(filtered.nodes) == {"n0", "n1"}
    assert filtered.number_of_edges() == expected_edges
    assert filtered.get_edge_data("n0", "n1") == graph.get_edge_data("n0", "n1")


def test_filter_by_node_type(sample_graph):
    """Check that only nodes of the requested type are kept.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Example network with a kind attribute describing the node type.

    Returns
    -------
    None
    """
    # In the example data, n0 and n1 both have the type receptor.
    filtered = filter_nodes_by_type(sample_graph, ["receptor"], "kind")

    assert set(filtered.nodes) == {"n0", "n1"}
    assert set(filtered.edges) == {("n0", "n1")}


def test_missing_node_names(sample_graph):
    """Check that nodes with missing name attributes can be selected.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Example network containing one node without a name attribute.

    Returns
    -------
    None
    """
    # Only n3 has no name in the example data.
    filtered = filter_nodes_by_attribute(sample_graph, "name", missing="only")

    assert set(filtered.nodes) == {"n3"}
    assert filtered.number_of_edges() == 0


# Test what happens when isolated nodes are either kept or removed.
@pytest.mark.parametrize("keep_isolates", [True, False])
def test_filter_by_edge_label(sample_graph, keep_isolates):
    """Check that edge filtering retains the correct interaction labels.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Example network containing different OmniPath interaction labels.
    keep_isolates : bool
        Whether to keep nodes that have no remaining edges after filtering.

    Returns
    -------
    None
    """
    filtered = filter_edges_by_attribute(sample_graph, "OmniPath", values="complex", keep_isolates=keep_isolates)

    # The two edges labelled complex should remain.
    assert set(filtered.edges) == {("n0", "n1"), ("n2", "n0")}

    # n3 is isolated and should only remain if keep_isolates is True.
    expected_nodes = {"n0", "n1", "n2"}
    if keep_isolates:
        expected_nodes.add("n3")
    assert set(filtered.nodes) == expected_nodes

    # Compare the attributes for each edge that remains after filtering.
    for source, target in filtered.edges:
        assert filtered.edges[source, target] == sample_graph.edges[source, target]


def test_filter_by_edge_weight(sample_graph):
    """Check that filtering by weight includes the minimum and maximum values.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Example network with numerical edge weights of 0.3, 0.5 and 0.8.

    Returns
    -------
    None
    """
    filtered = filter_edges_by_attribute(sample_graph, "weight", min_value=0.5, max_value=0.8)

    # The edges with weights 0.5 and 0.8 should remain; 0.3 is below the range.
    assert set(filtered.edges) == {("n0", "n1"), ("n2", "n0")}


def test_filter_parallel_edges():
    """Check that parallel edges can be filtered independently.

    Returns
    -------
    None
    """
    # A MultiDiGraph supports more than one directed edge between two nodes.
    graph = nx.MultiDiGraph()
    graph.add_edge("n0", "n1", key="complex", OmniPath="complex", weight=0.8)
    graph.add_edge("n0", "n1", key="other", OmniPath="directed_stimulation", weight=0.3)

    filtered = filter_edges_by_attribute(graph, "OmniPath", values=["complex"])

    # Only the matching edge and its attributes should remain in the result.
    # The edge key identifies which of the parallel edges is being checked.
    assert filtered.is_multigraph()
    assert set(filtered.edges(keys=True)) == {("n0", "n1", "complex")}
    assert filtered.edges["n0", "n1", "complex"] == graph.edges["n0", "n1", "complex"]
    assert graph.number_of_edges() == 2


def test_filtered_graph_round_trip(sample_graph, tmp_path):
    """Check that a filtered graph can be saved and read back correctly.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Example network to export and filter.
    tmp_path : pathlib.Path
        Temporary directory provided by pytest for this test.

    Returns
    -------
    None

    Notes
    -----
    A round-trip means writing a file and reading it back into NetworkX.
    Using tmp_path keeps generated files outside the project's results folder
    and means the demonstration does not need to be run before the test.
    """
    # Create the original GraphML and choose a separate output file.
    source = tmp_path / "original.graphml"
    output = tmp_path / "filtered.graphml"
    nx.write_graphml(sample_graph, source)

    # Read the original network, filter it, then export and read the result.
    original = nx.read_graphml(source)
    filtered = filter_nodes_by_attribute(original, "name", values=["IL20RB", "IL22RA1"])
    saved_path = export_network(filtered, output, input_path=source)
    reloaded = nx.read_graphml(saved_path)

    # Compare the reloaded network against the expected filtered network.
    assert saved_path == output
    assert reloaded.is_directed()
    assert not reloaded.is_multigraph()
    assert set(reloaded.nodes) == {"n0", "n1"}
    assert set(reloaded.edges) == {("n0", "n1")}
    assert dict(reloaded.nodes(data=True)) == dict(filtered.nodes(data=True))
    assert reloaded.edges["n0", "n1"] == filtered.edges["n0", "n1"]
    assert reloaded.graph["dataset"] == "synthetic"


def test_export_refuses_source_overwrite(sample_graph, tmp_path):
    """Check that the original GraphML file cannot be overwritten.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Example network to export.
    tmp_path : pathlib.Path
        Temporary directory for the example GraphML file.

    Returns
    -------
    None
    """
    # Save the file and keep its contents for comparison.
    source = tmp_path / "original.graphml"
    nx.write_graphml(sample_graph, source)
    original_bytes = source.read_bytes()

    # The export should raise a ValueError if the input and output match.
    with pytest.raises(ValueError, match="Output path must not be the original input file"):
        export_network(sample_graph, source, input_path=source)

    # Compare the saved file contents to check that nothing was changed.
    assert source.read_bytes() == original_bytes


def test_export_refuses_existing_output(sample_graph, tmp_path):
    """Check that an existing output file cannot be overwritten.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Example network to export.
    tmp_path : pathlib.Path
        Temporary directory for the input and output GraphML files.

    Returns
    -------
    None
    """
    # Create an original file and an existing output file.
    source = tmp_path / "original.graphml"
    output = tmp_path / "filtered.graphml"
    nx.write_graphml(sample_graph, source)
    export_network(sample_graph, output, input_path=source)
    original_bytes = output.read_bytes()

    # Trying to use the same output path again should raise an error.
    with pytest.raises(FileExistsError):
        export_network(sample_graph, output, input_path=source)

    # The existing file should remain unchanged after the failed export.
    assert output.read_bytes() == original_bytes
