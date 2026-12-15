"""Test biological network reconstruction, conversion and validation."""

import sys
from pathlib import Path
from types import SimpleNamespace

import networkx as nx
import numpy as np
import pytest

from file_manager.igraph_construct_network import (
    clean_attribute,
    reconstruct_network,
)
from file_manager.retrieve_and_validate_network import (
    compare_networks,
    convert_to_graphml,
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


def test_complete_conversion(sample_igraph, tmp_path, monkeypatch):
    """Exercise dispatch, constructor, export and both validation stages.

    Parameters
    ----------
    sample_igraph : list
        Synthetic network representation.
    tmp_path : pathlib.Path
        Temporary directory for input, reference and output files.
    monkeypatch : pytest.MonkeyPatch
        Replaces rdata with a small stand-in that calls the registered
        constructor. The real parser is not exercised by this test.

    Raises
    ------
    AssertionError
        If either validation stage, file output or safety check fails.

    Notes
    -----
    The reference is constructed separately with known expected values.
    Its missing markers, float precision and parallel edge IDs deliberately
    differ from the converted file.
    """
    source = tmp_path / "example.RData"
    source.write_bytes(b"synthetic placeholder; not serialized RData")

    # Simulate the rdata constructor interface without requiring RData bytes.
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
    graph = convert_to_graphml(
        source,
        output,
        object_name="example",
        reference_path=reference_path,
        missing_fields=MASLD_MISSING_FIELDS,
    )
    assert output.is_file()
    assert graph.number_of_nodes() == 4
    assert graph.number_of_edges() == 3
    checks = compare_networks(reference_path, output, missing_fields=MASLD_MISSING_FIELDS, verbose=False)
    assert not compare_networks(reference_path, output, verbose=False)["Edge metadata equivalent"]
    assert len(checks) == 9
    assert all(checks.values()), checks
    assert source.read_bytes().startswith(b"synthetic placeholder")
    # A second conversion must not silently overwrite a successful output.
    with pytest.raises(FileExistsError):
        convert_to_graphml(source, output, verbose=False)
    # A genuine weight change must fail validation, even with tolerance.
    reference.edges["n0", "n1", "r8"]["weight"] = 0.1
    nx.write_graphml(reference, reference_path)
    previous_bytes = output.read_bytes()
    with pytest.raises(ValueError, match="Independent validation failed"):
        convert_to_graphml(
            source,
            output,
            reference_path=reference_path,
            missing_fields=MASLD_MISSING_FIELDS,
            overwrite=True,
            verbose=False,
        )
    assert output.read_bytes() == previous_bytes
    with pytest.raises(ValueError, match="Output must differ"):
        convert_to_graphml(
            source,
            reference_path,
            reference_path=reference_path,
            missing_fields=MASLD_MISSING_FIELDS,
            overwrite=True,
            verbose=False,
        )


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


@pytest.mark.parametrize("direction", ["directed", "undirected"])
def test_masld_reference(direction, tmp_path):
    """Run real RData conversion against the existing MASLD reference.

    Parameters
    ----------
    direction : str
        Directed or undirected example selected by pytest.
    tmp_path : pathlib.Path
        Temporary output directory; original datasets remain unchanged.

    Raises
    ------
    AssertionError
        If conversion, independent validation or expected graph properties
        fail.

    Notes
    -----
    This integration test uses the actual repository example files and real
    rdata library. Missing example files or dependencies fail the test so an
    incomplete integration cannot be mistaken for a successful one.
    Directed counts were established in the original experimental run.
    Undirected counts are checked against its own independent reference.
    """
    root = Path(__file__).resolve().parents[1]
    folder = root / "data" / "example_MASLD_network"
    input_file = folder / f"MASLD_unified_{direction}_network_with_semantics.RData"
    reference_file = folder / f"MASLD_{direction}_network.graphml"
    assert input_file.is_file(), f"Missing example input: {input_file}"
    assert reference_file.is_file(), f"Missing example reference: {reference_file}"
    output_file = tmp_path / f"MASLD_{direction}_python.graphml"
    graph = convert_to_graphml(
        input_file,
        output_file,
        reference_path=reference_file,
        missing_fields=MASLD_MISSING_FIELDS,
    )
    assert output_file.is_file()
    assert graph.is_directed() == (direction == "directed")
    if direction == "directed":
        assert graph.number_of_nodes() == 7234
        assert graph.number_of_edges() == 75625
    print(f"Example node: {next(iter(graph.nodes(data=True)), None)}")
    print(f"Example edge: {next(iter(graph.edges(data=True)), None)}")
