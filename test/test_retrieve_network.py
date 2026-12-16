"""Test retrieval, GraphML export and independent MASLD equivalence."""

import sys
from collections import defaultdict
from math import isclose
from pathlib import Path
from types import SimpleNamespace

import networkx as nx
import numpy as np
import pytest

from src.file_manager.retrieve_network import (
    _graph_metadata,
    _same_attributes,
    clean_attribute,
    convert_to_graphml,
    reconstruct_network,
    retrieve_network,
    validate_graphml,
)

MASLD_MISSING_FIELDS = {"KEGG", "ReconX", "HumanCyc", "Reactome", "OmniPath"}


@pytest.fixture(params=[True, False], ids=["directed", "undirected"])
def sample_igraph(request):
    """Build a small synthetic object resembling the observed R igraph layout.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Supplies the directed or undirected test parameter.

    Returns
    -------
    list
        Ten-component igraph-like structure containing four nodes, three
        edges, two parallel interactions, one isolated node and metadata.

    Notes
    -----
    This is an in-memory fixture, not an actual serialized RData file.
    It tests reconstruction independently of the RData parser.
    """
    return [
        np.array([4.0]),
        np.array([request.param]),
        np.array([0.0, 0.0, 1.0]),
        np.array([1.0, 1.0, 2.0]),
        None,
        None,
        None,
        None,
        [
            np.array([0]),
            {"dataset": np.array(["synthetic"])},
            {
                np.str_("name"): np.array(["A", "B", "C", "D"]),
                "upstream": np.array([True, False, False, True]),
            },
            {
                "OmniPath": np.array(["complex", "directed_stimulation", None], dtype=object),
                "KEGG": np.array([None, "binding", None], dtype=object),
                "weight": np.array([0.5156666666666667, 0.9, 1.0]),
            },
        ],
        None,
    ]


def test_clean_attribute():
    """Ensure scalar types and missing values are handled without coercion.

    Raises
    ------
    AssertionError
        If scalar types, missing values or unsupported-type handling differ
        from the documented conversion policy.
    """
    for value, expected_type in [
        (np.bool_(True), bool),
        (np.int64(3), int),
        (np.float64(0.5), float),
        (np.str_("A"), str),
    ]:
        assert type(clean_attribute(value)) is expected_type
    for value in (None, np.nan, np.ma.masked):
        assert clean_attribute(value) is None
    assert clean_attribute("NA") == "NA"  # Only reference comparison normalises this marker.
    with pytest.raises(TypeError, match="Unsupported attribute type"):
        clean_attribute([1, 2])


def test_reconstruct_network(sample_igraph, tmp_path):
    """Reconstruct and round-trip a directed or undirected example.

    Parameters
    ----------
    sample_igraph : list
        Synthetic igraph-like object supplied by the fixture.
    tmp_path : pathlib.Path
        Pytest-managed temporary directory for the GraphML file.

    Raises
    ------
    AssertionError
        If any expected topology, attribute or round-trip check fails.
    """
    graph = reconstruct_network(sample_igraph, {})
    assert graph.is_directed() == bool(sample_igraph[1][0])
    assert graph.is_multigraph()
    assert graph.number_of_nodes() == 4
    assert graph.number_of_edges() == 3
    assert graph.number_of_edges("n0", "n1") == 2
    assert graph.degree("n3") == 0
    assert graph.nodes["n0"] == {"name": "A", "upstream": True}
    assert all(type(key) is str for key in graph.nodes["n0"])
    assert type(graph.nodes["n0"]["upstream"]) is bool
    assert graph.graph["dataset"] == "synthetic"
    assert graph.edges["n0", "n1", 0]["weight"] == 0.5156666666666667
    assert "KEGG" not in graph.edges["n0", "n1", 0]
    assert "OmniPath" not in graph.edges["n1", "n2", 2]
    path = tmp_path / "roundtrip.graphml"
    nx.write_graphml(graph.copy(), path)
    checks = validate_graphml(graph, path)
    assert len(checks) == 8
    assert all(checks.values()), checks


def test_invalid_endpoint(sample_igraph):
    """Reject an endpoint outside the original node index range.

    Parameters
    ----------
    sample_igraph : list
        Synthetic network to corrupt for this test.

    Raises
    ------
    Failed
        If reconstruct_network does not raise ValueError as expected.
    """
    sample_igraph[2][0] = 99
    with pytest.raises(ValueError, match="Invalid endpoints"):
        reconstruct_network(sample_igraph, {})


def test_other_file_formats(tmp_path):
    """Check basic GraphML, GML and GEXF readers and reject unsupported input.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary directory for representative network files.

    Raises
    ------
    AssertionError
        If the supported readers fail to reconstruct the expected graph.

    Notes
    -----
    Reading a format does not guarantee all its attributes can be exported
    to GraphML. A simple GraphML-to-GraphML export is also tested here.
    """
    graph = nx.DiGraph()
    graph.add_edge("A", "B", weight=1.5)
    for suffix, writer in [("graphml", nx.write_graphml), ("gml", nx.write_gml), ("gexf", nx.write_gexf)]:
        path = tmp_path / f"source.{suffix}"
        writer(graph.copy(), path)
        loaded = retrieve_network(path)
        assert loaded.is_directed()
        assert loaded.has_edge("A", "B")
        assert loaded.edges["A", "B"]["weight"] == 1.5
    converted = convert_to_graphml(tmp_path / "source.graphml", tmp_path / "out.graphml", verbose=False)
    assert converted.number_of_edges() == 1
    unsupported = tmp_path / "network.csv"
    unsupported.write_text("source,target\nA,B\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported network file format"):
        retrieve_network(unsupported)
    with pytest.raises(FileNotFoundError):
        retrieve_network(tmp_path / "missing.graphml")


def _reference_edges(graph):
    """Group biological interactions by their endpoints for reference testing.

    Parameters
    ----------
    graph : networkx.Graph
        Network loaded from the reference or converted GraphML file.

    Returns
    -------
    dict
        Node pairs mapped to lists of edge attribute dictionaries. Literal NA
        is ignored only for the five known MASLD database fields.
    """
    groups = defaultdict(list)
    for u, v, data in graph.edges(data=True):
        pair = (u, v) if graph.is_directed() else tuple(sorted((u, v)))
        groups[pair].append(
            {name: value for name, value in data.items() if not (name in MASLD_MISSING_FIELDS and value == "NA")}
        )
    return groups


def _edge_attributes_match(expected, observed):
    """Compare reference edge values with tolerance for float precision.

    Parameters
    ----------
    expected, observed : dict
        Scalar attributes from the R and Python GraphML exports.

    Returns
    -------
    bool
        True when all fields and types match and floats agree within tolerance.
    """
    if expected.keys() != observed.keys():
        return False
    for name, value in expected.items():
        other = observed[name]
        if type(value) is not type(other):
            return False
        if isinstance(value, float):
            if not isclose(value, other, rel_tol=1e-12, abs_tol=1e-15):
                return False
        elif value != other:
            return False
    return True


def _equivalent_interactions(expected, observed):
    """Check whether each reference interaction has a unique equivalent edge.

    Parameters
    ----------
    expected, observed : list of dict
        Attributes of interactions between the same node pair.

    Returns
    -------
    bool
        Whether all interactions match one-to-one, independent of edge IDs.

    Notes
    -----
    R-generated GraphML uses slightly different floating-point precision.
    Compare only edge floats with relative tolerance 1e-12 and absolute
    tolerance 1e-15. For parallel edges, NetworkX maximum matching ensures
    that two reference edges cannot both match the same converted edge.
    This algorithm is only used in independent tests, not conversion.
    """
    if len(expected) != len(observed):
        return False
    if not expected:
        return True
    if len(expected) == 1:
        return _edge_attributes_match(expected[0], observed[0])
    left = [("reference", i) for i in range(len(expected))]
    right = [("converted", j) for j in range(len(observed))]
    candidates = nx.Graph()
    candidates.add_nodes_from(left + right)
    for i, original in enumerate(expected):
        for j, converted in enumerate(observed):
            if _edge_attributes_match(original, converted):
                candidates.add_edge(left[i], right[j])
    matches = nx.algorithms.bipartite.maximum_matching(candidates, top_nodes=left)
    return all(node in matches for node in left)


def _assert_reference(reference_path, converted_path):
    """Compare independent GraphML files without relying on generated edge IDs.

    Parameters
    ----------
    reference_path, converted_path : pathlib.Path
        Original R-generated and Python-generated GraphML files.

    Notes
    -----
    Node and graph metadata are compared exactly. Edge multiplicity and
    metadata must match using the explicit missing-value and float rules.
    """
    reference = nx.read_graphml(reference_path, force_multigraph=True, edge_key_type=str)
    converted = nx.read_graphml(converted_path, force_multigraph=True, edge_key_type=str)
    assert reference.is_directed() == converted.is_directed()
    assert set(reference) == set(converted)
    assert reference.number_of_edges() == converted.number_of_edges()
    assert _same_attributes(_graph_metadata(reference), _graph_metadata(converted))
    for node, data in reference.nodes(data=True):
        assert _same_attributes(data, converted.nodes[node]), node
    expected, observed = _reference_edges(reference), _reference_edges(converted)
    assert expected.keys() == observed.keys()
    for pair in expected:
        assert _equivalent_interactions(expected[pair], observed[pair]), pair


def test_complete_conversion(sample_igraph, tmp_path, monkeypatch):
    """Check constructor registration, export and independent comparison.

    Parameters
    ----------
    sample_igraph : list
        Synthetic R igraph-like structure.
    tmp_path : pathlib.Path
        Temporary input, output and reference paths.
    monkeypatch : pytest.MonkeyPatch
        Substitute an in-memory rdata reader; no actual RData parsing here.
    """
    source = tmp_path / "example.RData"
    source.write_bytes(b"synthetic placeholder")
    fake = SimpleNamespace(
        conversion=SimpleNamespace(DEFAULT_CLASS_MAP={}),
        read_rda=lambda path, constructor_dict: {"example": constructor_dict["igraph"](sample_igraph, {})},
    )
    monkeypatch.setitem(sys.modules, "rdata", fake)
    reference = nx.MultiDiGraph() if sample_igraph[1][0] else nx.MultiGraph()
    reference.graph["dataset"] = "synthetic"
    for node, name, flag in [("n0", "A", True), ("n1", "B", False), ("n2", "C", False), ("n3", "D", True)]:
        reference.add_node(node, name=name, upstream=flag)
    reference.add_edge("n0", "n1", key="r9", OmniPath="directed_stimulation", KEGG="binding", weight=0.9)
    reference.add_edge("n0", "n1", key="r8", OmniPath="complex", KEGG="NA", weight=0.515666666666667)
    reference.add_edge("n1", "n2", key="r7", OmniPath="NA", KEGG="NA", weight=1.0)
    reference_path = tmp_path / "reference.graphml"
    nx.write_graphml(reference, reference_path)
    output = tmp_path / "result.graphml"
    graph = convert_to_graphml(source, output, object_name="example")
    assert graph.number_of_nodes() == 4
    assert graph.number_of_edges() == 3
    _assert_reference(reference_path, output)
    # A real weight change must be detected by the independent comparison.
    reference.edges["n0", "n1", "r8"]["weight"] = 0.1
    nx.write_graphml(reference, reference_path)
    with pytest.raises(AssertionError):
        _assert_reference(reference_path, output)
    previous = output.read_bytes()
    with pytest.raises(FileExistsError):
        convert_to_graphml(source, output)
    assert output.read_bytes() == previous
    assert source.read_bytes() == b"synthetic placeholder"


def test_failed_export_preserves_output(tmp_path):
    """Reject invalid metadata without replacing an existing GraphML file.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary input and destination paths.
    """
    graph = nx.DiGraph()
    graph.add_edge("A", "B", weight=1.0)
    source = tmp_path / "input.graphml"
    nx.write_graphml(graph, source)
    with pytest.raises(ValueError, match="Output must differ"):
        convert_to_graphml(source, source, overwrite=True)
    # GML can contain nested attributes that cannot be serialized as GraphML.
    graph.graph["nested"] = {"value": 1}
    gml = tmp_path / "input.gml"
    nx.write_gml(graph, gml)
    output = tmp_path / "output.graphml"
    output.write_bytes(b"previous output")
    with pytest.raises((TypeError, ValueError, nx.NetworkXError)):
        convert_to_graphml(gml, output, overwrite=True)
    assert output.read_bytes() == b"previous output"


@pytest.mark.parametrize("direction, edge_count", [("directed", 75625), ("undirected", 70398)])
def test_masld_reference(direction, edge_count, tmp_path):
    """Compare real MASLD RData conversion with the independent R reference.

    Parameters
    ----------
    direction : str
        Directed or undirected example.
    edge_count : int
        Previously established number of edges.
    tmp_path : pathlib.Path
        Temporary output folder; originals are not overwritten.
    """
    folder = Path(__file__).resolve().parents[1] / "data" / "example_MASLD_network"
    source = folder / f"MASLD_unified_{direction}_network_with_semantics.RData"
    reference = folder / f"MASLD_{direction}_network.graphml"
    assert source.is_file(), f"Missing example input: {source}"
    assert reference.is_file(), f"Missing example reference: {reference}"
    output = tmp_path / f"{direction}.graphml"
    graph = convert_to_graphml(source, output)
    assert graph.number_of_nodes() == 7234
    assert graph.number_of_edges() == edge_count
    assert graph.is_directed() == (direction == "directed")
    _assert_reference(reference, output)
