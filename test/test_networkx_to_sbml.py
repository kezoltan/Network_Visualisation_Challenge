"""Test structural SBML export, typed annotations and graph validation."""

import xml.etree.ElementTree as ET

import networkx as nx
import pytest

from src.file_manager.sbml_manager.networkx_to_sbml import _annotate_tree, export_sbml
from src.file_manager.sbml_manager.validate_sbml import (
    CORE,
    NS,
    check_sbml_compliance,
    decode_value,
    encode_value,
    read_sbml_network,
    validate_sbml,
)


@pytest.fixture(
    params=[nx.Graph, nx.DiGraph, nx.MultiGraph, nx.MultiDiGraph],
    ids=["graph", "digraph", "multi", "multidi"],
)
def sample_graph(request):
    """Create a graph with typed metadata, an isolated node and a self-loop.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Supplies one of the four NetworkX graph classes.

    Returns
    -------
    networkx.Graph
        Synthetic graph covering directionality and edge multiplicity.
    """
    graph = request.param()
    graph.graph.update(dataset="synthetic", node_default={"active": False}, tuple_value=(1, "x"))
    graph.add_node("n0", name="A & B <gene>", active=True, count=2, weight=1.0)
    graph.add_node(7, name="C", active=False, optional=None)
    graph.add_node(("isolated", 1), description="no name attribute")
    if graph.is_multigraph():
        graph.add_edge("n0", 7, key="first", weight=0.5156666666666667, OmniPath="complex")
        graph.add_edge("n0", 7, key=5, weight=1.0, active=True)
        graph.add_edge(7, 7, key="loop", score=-0.0)
    else:
        graph.add_edge("n0", 7, weight=0.5156666666666667, OmniPath="complex")
        graph.add_edge(7, 7, score=-0.0)
    return graph


def _synthetic_core(graph):
    """Create an XML skeleton for testing annotations without libSBML.

    Parameters
    ----------
    graph : networkx.Graph
        Graph whose nodes are represented as structural species.

    Returns
    -------
    tuple
        ElementTree and original-node to species-ID dictionary.
    """
    root = ET.Element(f"{{{CORE}}}sbml", level="3", version="2")
    model = ET.SubElement(root, f"{{{CORE}}}model", id="test_model")
    compartments = ET.SubElement(model, f"{{{CORE}}}listOfCompartments")
    ET.SubElement(compartments, f"{{{CORE}}}compartment", id="Network", constant="true")
    species_list = ET.SubElement(model, f"{{{CORE}}}listOfSpecies")
    ids = {}
    for i, node in enumerate(graph, start=1):
        ids[node] = f"node_{i}"
        ET.SubElement(
            species_list,
            f"{{{CORE}}}species",
            id=ids[node],
            compartment="Network",
            constant="true",
            boundaryCondition="true",
            hasOnlySubstanceUnits="false",
        )
    return ET.ElementTree(root), ids


def test_typed_values():
    """Check precise type and value recovery, including nested metadata.

    Raises
    ------
    AssertionError
        If a value changes type or unsupported values are accepted.
    """
    values = [True, False, 1, 1.0, -0.0, "NA", "x\n<&\x00", None, (1, "x"), [True], {"a": [1, False]}]
    for value in values:
        restored = decode_value(encode_value(value))
        assert type(restored) is type(value)
        assert encode_value(restored) == encode_value(value)
    with pytest.raises(TypeError):
        encode_value({1, 2})
    with pytest.raises(ValueError):
        encode_value(float("nan"))
    with pytest.raises(ValueError):
        decode_value('["bool",1]')


def test_annotation_roundtrip(sample_graph, tmp_path):
    """Verify typed XML graph reconstruction without relying on libSBML.

    Parameters
    ----------
    sample_graph : networkx.Graph
        Synthetic graph fixture.
    tmp_path : pathlib.Path
        Temporary directory for the annotated XML file.

    Raises
    ------
    AssertionError
        If any graph fidelity check fails.
    """
    tree, ids = _synthetic_core(sample_graph)
    _annotate_tree(tree, sample_graph, ids)
    path = tmp_path / "network.sbml"
    tree.write(path, encoding="utf-8", xml_declaration=True)
    checks = validate_sbml(sample_graph, path)
    assert len(checks) == 8
    assert all(checks.values()), checks
    restored = read_sbml_network(path)
    assert restored.degree(("isolated", 1)) == 0
    assert restored.nodes["n0"]["active"] is True
    assert type(restored.nodes["n0"]["count"]) is int
    assert type(restored.nodes["n0"]["weight"]) is float


def test_corrupt_annotation(tmp_path):
    """Ensure changed metadata and unknown endpoints are detected.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary output directory.
    """
    graph = nx.MultiDiGraph()
    graph.add_edge("A", "B", key=0, weight=0.5)
    tree, ids = _synthetic_core(graph)
    _annotate_tree(tree, graph, ids)
    path = tmp_path / "network.sbml"
    edge = tree.getroot().find("s:model/s:annotation/n:network/n:edge", NS)
    edge.find("n:attributes", NS).text = encode_value({"weight": 0.6})
    tree.write(path, encoding="utf-8")
    assert not validate_sbml(graph, path)["Edge topology, keys and metadata preserved"]
    edge.set("target", "unknown")
    tree.write(path, encoding="utf-8")
    with pytest.raises(ValueError, match="unknown species"):
        read_sbml_network(path)


def test_complete_sbml_export(sample_graph, tmp_path):
    """Exercise actual libSBML export and both validation methods.

    Parameters
    ----------
    sample_graph : networkx.Graph
        Synthetic graph fixture.
    tmp_path : pathlib.Path
        Temporary directory for output and overwrite tests.

    Raises
    ------
    AssertionError
        If the exported graph or formal consistency checks fail.

    Notes
    -----
    python-libsbml must be installed. This is not a mocked integration test.
    """
    output = tmp_path / "synthetic.sbml"
    assert export_sbml(sample_graph, output, full_validation=True) == output
    assert all(validate_sbml(sample_graph, output).values())
    previous = output.read_bytes()
    with pytest.raises(FileExistsError):
        export_sbml(sample_graph, output)
    bad = sample_graph.copy()
    bad.graph["unsupported"] = {1, 2}
    with pytest.raises(TypeError):
        export_sbml(bad, output, overwrite=True, verbose=False)
    assert output.read_bytes() == previous
    assert not check_sbml_compliance(output)["errors"]
