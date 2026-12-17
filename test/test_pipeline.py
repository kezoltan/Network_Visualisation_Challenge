"""Test supported network readers and validated GraphML conversion."""

from pathlib import Path

import networkx as nx
import pytest

from src.file_manager.get_networkx import retrieve_networkx_object as retrieve_network
from src.file_manager.graphml_manager.to_graphml import convert_to_graphml
from src.file_manager.graphml_manager.validate_graphml import validate_graphml
from src.main import valid_extensions as VALID_EXTENSIONS


@pytest.mark.parametrize(
    "suffix, writer", [("graphml", nx.write_graphml), ("gml", nx.write_gml), ("gexf", nx.write_gexf)]
)
def test_supported_readers(tmp_path, suffix, writer):
    """Read a representative network in each supported file format.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary input directory.
    suffix : str
        Supported file extension.
    writer : callable
        NetworkX writer used to create the input.
    """
    graph = nx.DiGraph()
    graph.add_node("A", name="IL20RA")
    graph.add_edge("A", "B", weight=1.5)
    graph.add_node("C")
    source = tmp_path / f"input.{suffix}"
    writer(graph, source)
    loaded = retrieve_network(source, VALID_EXTENSIONS)
    assert loaded.is_directed()
    assert set(loaded) == {"A", "B", "C"}
    assert loaded.nodes["A"]["name"] == "IL20RA"
    assert loaded.edges["A", "B"]["weight"] == 1.5
    assert loaded.number_of_edges() == 1


@pytest.mark.parametrize("graph_type", [nx.Graph, nx.DiGraph, nx.MultiGraph, nx.MultiDiGraph])
def test_graphml_conversion(tmp_path, graph_type):
    """Preserve direction, parallel edges, isolated nodes and metadata.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary input and output directory.
    graph_type : type
        NetworkX graph class to test.
    """
    graph = graph_type(dataset="synthetic")
    graph.add_node("A", name="IL20RA", active=True)
    graph.add_node("B", name="IL20RB", active=False)
    graph.add_node("C", name="Isolated")
    if graph.is_multigraph():
        graph.add_edge("A", "B", key="first", weight=0.5, OmniPath="complex")
        graph.add_edge("A", "B", key="second", weight=0.8, OmniPath="NA")
    else:
        graph.add_edge("A", "B", weight=0.5, OmniPath="complex")
    source, output = tmp_path / "input.graphml", tmp_path / "output.graphml"
    nx.write_graphml(graph, source)
    original = source.read_bytes()
    loaded = convert_to_graphml(source, output, verbose=False)
    assert type(loaded) is graph_type
    assert loaded.number_of_nodes() == 3
    assert loaded.number_of_edges() == graph.number_of_edges()
    assert all(validate_graphml(graph, output).values())
    assert source.read_bytes() == original


def test_invalid_inputs(tmp_path):
    """Reject missing and unsupported input files.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary input directory.
    """
    with pytest.raises(FileNotFoundError):
        retrieve_network(tmp_path / "missing.graphml", VALID_EXTENSIONS)
    source = tmp_path / "input.csv"
    source.touch()
    with pytest.raises(ValueError, match="not valid"):
        retrieve_network(source, VALID_EXTENSIONS)

    source = tmp_path / "input.RData"
    source.touch()
    with pytest.raises(NotImplementedError, match="iGraph object"):
        retrieve_network(source, VALID_EXTENSIONS)


def test_output_protection(tmp_path):
    """Protect the source and existing output unless replacement is requested.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary input and output directory.
    """
    graph = nx.DiGraph()
    graph.add_edge("A", "B", weight=1.0)
    source, output = tmp_path / "input.graphml", tmp_path / "output.graphml"
    nx.write_graphml(graph, source)
    original = source.read_bytes()
    output.write_bytes(b"previous output")
    with pytest.raises(ValueError, match="Output must differ"):
        convert_to_graphml(source, source, overwrite=True)
    with pytest.raises(ValueError, match="Output must have"):
        convert_to_graphml(source, tmp_path / "output.csv")
    with pytest.raises(FileExistsError):
        convert_to_graphml(source, output)
    assert output.read_bytes() == b"previous output"
    assert source.read_bytes() == original
    convert_to_graphml(source, output, overwrite=True, verbose=False)
    assert all(validate_graphml(graph, output).values())
    assert source.read_bytes() == original


def test_failed_export_preserves_output(tmp_path):
    """Keep an existing output if conversion cannot preserve metadata.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary input and output directory.
    """
    graph = nx.DiGraph(nested={"value": 1})
    graph.add_edge("A", "B", weight=1.0)
    source, output = tmp_path / "input.gml", tmp_path / "output.graphml"
    nx.write_gml(graph, source)
    output.write_bytes(b"previous output")
    with pytest.raises((TypeError, ValueError, nx.NetworkXError)):
        convert_to_graphml(source, output, overwrite=True)
    assert output.read_bytes() == b"previous output"


def test_validation_detects_changes(tmp_path):
    """Detect metadata changes even when node and edge counts match.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary output directory.
    """
    graph = nx.DiGraph(dataset="original")
    graph.add_node("A", active=True)
    graph.add_edge("A", "B", weight=1.0)
    altered = graph.copy()
    altered.graph["dataset"] = "changed"
    altered.nodes["A"]["active"] = 1
    altered.edges["A", "B"]["weight"] = 2.0
    output = tmp_path / "altered.graphml"
    nx.write_graphml(altered, output)
    checks = validate_graphml(graph, output)
    assert checks["Node count preserved"]
    assert checks["Edge count preserved"]
    assert not checks["Node metadata preserved"]
    assert not checks["Graph metadata preserved"]
    assert not checks["Edge topology and metadata preserved"]


@pytest.mark.parametrize("direction, edge_count", [("directed", 75625), ("undirected", 70398)])
def test_masld_graphml(direction, edge_count, tmp_path):
    """Validate GraphML round-trip preservation on the real example files.

    Parameters
    ----------
    direction : str
        Directed or undirected example.
    edge_count : int
        Previously established edge count.
    tmp_path : pathlib.Path
        Temporary output directory.
    """
    folder = Path(__file__).resolve().parents[1] / "data" / "example_MASLD_network"
    source = folder / f"MASLD_{direction}_network.graphml"
    assert source.is_file(), f"Missing example dataset: {source}"
    output = tmp_path / f"{direction}.graphml"
    graph = convert_to_graphml(source, output, verbose=False)
    assert graph.number_of_nodes() == 7234
    assert graph.number_of_edges() == edge_count
    assert graph.is_directed() == (direction == "directed")
    assert all(validate_graphml(nx.read_graphml(source, edge_key_type=str), output).values())
