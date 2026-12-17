
"""Unit tests for generalised NetworkX node-name filtering."""

import networkx as nx
import pytest

from src.node_filter import (
    find_nodes_by_name,
    filter_by_node_names,
    filter_node_neighbourhood,
)


@pytest.fixture
def sample_graph():
    """Create a small directed network for filtering tests.

    Returns
    -------
    networkx.DiGraph
        Synthetic network containing named nodes,
        directed connections and an isolated node.
    """
    graph = nx.DiGraph()

    graph.add_node("n0", name="EntityA", active=True)
    graph.add_node("n1", name="EntityB", active=False)
    graph.add_node("n2", name="EntityC", category="protein")
    graph.add_node("n3", name="EntityD")

    graph.add_edge("n0", "n1", weight=0.8)
    graph.add_edge("n1", "n2", weight=0.5)

    return graph


def test_find_nodes_by_name(sample_graph):
    """Check that searching returns the correct node ID.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    assert find_nodes_by_name(
        sample_graph, "EntityA"
    ) == ["n0"]

    assert find_nodes_by_name(
        sample_graph, "Unknown"
    ) == []


def test_case_insensitive_search(sample_graph):
    """Check that searching ignores capitalisation by default.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    assert find_nodes_by_name(
        sample_graph, "entitya"
    ) == ["n0"]

    assert find_nodes_by_name(
        sample_graph, "ENTITYA"
    ) == ["n0"]

    assert find_nodes_by_name(
        sample_graph, " EntityA "
    ) == ["n0"]

    assert find_nodes_by_name(
        sample_graph,
        "entitya",
        case_sensitive=True
    ) == []


def test_filter_by_node_names(sample_graph):
    """Check filtering retains selected nodes and their edges.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    filtered = filter_by_node_names(
        sample_graph,
        ["EntityA", "EntityB"]
    )

    assert set(filtered.nodes) == {"n0", "n1"}
    assert filtered.number_of_edges() == 1
    assert filtered.edges["n0", "n1"]["weight"] == 0.8


def test_node_neighbourhood(sample_graph):
    """Check extraction of immediate neighbours.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    filtered = filter_node_neighbourhood(
        sample_graph,
        "EntityB",
        radius=1
    )

    assert set(filtered.nodes) == {"n0", "n1", "n2"}
    assert filtered.number_of_edges() == 2


def test_neighbourhood_direction(sample_graph):
    """Check incoming and outgoing neighbourhoods.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    incoming = filter_node_neighbourhood(
        sample_graph,
        "EntityB",
        direction="in"
    )

    outgoing = filter_node_neighbourhood(
        sample_graph,
        "EntityB",
        direction="out"
    )

    assert set(incoming.nodes) == {"n0", "n1"}
    assert set(outgoing.nodes) == {"n1", "n2"}


def test_neighbourhood_radius(sample_graph):
    """Check that radius controls network distance.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    radius_zero = filter_node_neighbourhood(
        sample_graph,
        "EntityA",
        radius=0
    )

    radius_two = filter_node_neighbourhood(
        sample_graph,
        "EntityA",
        radius=2
    )

    assert set(radius_zero.nodes) == {"n0"}
    assert set(radius_two.nodes) == {"n0", "n1", "n2"}


def test_attributes_preserved(sample_graph):
    """Check that retained node and edge attributes match.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    filtered = filter_node_neighbourhood(
        sample_graph,
        "EntityA",
        radius=1
    )

    for node_id in filtered:
        assert filtered.nodes[node_id] == sample_graph.nodes[node_id]

    for source, target, attributes in filtered.edges(data=True):
        assert attributes == sample_graph.edges[source, target]


def test_original_graph_unchanged(sample_graph):
    """Check filtering does not alter the source network.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    original = sample_graph.copy()

    filter_by_node_names(
        sample_graph,
        ["EntityA", "EntityB"]
    )

    filter_node_neighbourhood(
        sample_graph,
        "EntityB"
    )

    assert nx.utils.graphs_equal(sample_graph, original)


def test_missing_node(sample_graph):
    """Check that neighbourhood filtering rejects missing names.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    with pytest.raises(ValueError, match="not found"):
        filter_node_neighbourhood(
            sample_graph,
            "Unknown"
        )


def test_custom_name_attribute(sample_graph):
    """Check that a different naming attribute can be used.

    Parameters
    ----------
    sample_graph : networkx.DiGraph
        Synthetic network fixture.
    """
    sample_graph.nodes["n0"]["label"] = "Protein A"

    matches = find_nodes_by_name(
        sample_graph,
        "Protein A",
        name_attribute="label"
    )

    assert matches == ["n0"]


def test_multigraph_preservation():
    """Check parallel edges remain after filtering.

    Returns
    -------
    None
        Assertions verify multigraph structure and attributes.
    """
    graph = nx.MultiDiGraph()

    graph.add_node("A", name="EntityA")
    graph.add_node("B", name="EntityB")

    graph.add_edge("A", "B", key="first", weight=0.5)
    graph.add_edge("A", "B", key="second", weight=0.8)

    filtered = filter_by_node_names(
        graph,
        ["EntityA", "EntityB"]
    )

    assert filtered.is_multigraph()
    assert filtered.number_of_edges() == 2
    assert filtered.edges["A", "B", "first"]["weight"] == 0.5
    assert filtered.edges["A", "B", "second"]["weight"] == 0.8
