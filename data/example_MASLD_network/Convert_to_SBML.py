
"""
Generic NetworkX to SBML converter.

Supports nx.Graph and nx.DiGraph.
Stores network data in a custom SBML annotation.

This is a graph data container, not a
biochemical reaction or simulation model.
"""

import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

import libsbml
import networkx as nx


NETWORK_NS = "urn:ilesla:network:1"


# 1. Helper functions

def safe_sbml_id(value):
    """Create a valid SBML identifier."""
    text = re.sub(r"[^A-Za-z0-9_]", "_", str(value))

    if not text or not re.match(r"[A-Za-z_]", text[0]):
        text = "model_" + text

    return text


def json_safe(value):
    """Convert supported attributes into JSON values."""

    if value is None or isinstance(value, (str, bool, int)):
        return value

    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite numeric attribute")
        return value

    if isinstance(value, dict):
        return {
            str(k): json_safe(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]

    raise TypeError(
        f"Unsupported attribute type: {type(value)}"
    )


# 2. Serialize NetworkX graph

def graph_to_payload(G):
    """Preserve graph structure and attributes."""

    if not isinstance(G, (nx.Graph, nx.DiGraph)):
        raise TypeError("Expected nx.Graph or nx.DiGraph")

    if G.is_multigraph():
        raise ValueError(
            "MultiGraph and MultiDiGraph are not supported."
        )

    node_ids = [str(node) for node in G.nodes()]

    if len(node_ids) != len(set(node_ids)):
        raise ValueError(
            "Node IDs are not unique after string conversion."
        )

    return {
        "format_version": 1,
        "directed": G.is_directed(),
        "graph_attributes": json_safe(dict(G.graph)),
        "nodes": [
            {
                "id": str(node),
                "attributes": json_safe(dict(attrs))
            }
            for node, attrs in G.nodes(data=True)
        ],
        "edges": [
            {
                "source": str(source),
                "target": str(target),
                "attributes": json_safe(dict(attrs))
            }
            for source, target, attrs in G.edges(data=True)
        ]
    }


# 3. Create SBML document

def create_sbml(G, model_id="network_model"):
    """Convert a NetworkX graph into an SBMLDocument."""

    payload = graph_to_payload(G)

    document = libsbml.SBMLDocument(3, 2)
    model = document.createModel()

    model.setId(safe_sbml_id(model_id))
    model.setName(str(model_id))

    compartment = model.createCompartment()
    compartment.setId("network_compartment")
    compartment.setConstant(True)
    compartment.setSize(1.0)
    compartment.setSpatialDimensions(3)

    # Represent each node as an SBML Species
    for index, node in enumerate(payload["nodes"]):
        species = model.createSpecies()

        species.setId(f"node_{index}")
        species.setName(
            str(node["attributes"].get("name", node["id"]))
        )
        species.setCompartment("network_compartment")
        species.setBoundaryCondition(False)
        species.setHasOnlySubstanceUnits(False)
        species.setConstant(True)

    # Store full graph data in custom annotation
    json_text = json.dumps(
        payload,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":")
    )

    annotation = (
        f'<net:graph xmlns:net="{NETWORK_NS}">'
        f'<net:payload encoding="json">'
        f'{escape(json_text)}'
        f'</net:payload>'
        f'</net:graph>'
    )

    status = model.appendAnnotation(annotation)

    if status != libsbml.LIBSBML_OPERATION_SUCCESS:
        raise RuntimeError(
            f"Failed to add network annotation: {status}"
        )

    return document


# 4. Save SBML file

def save_sbml(G, output_path, model_id="network_model"):
    """Save a NetworkX graph as an SBML file."""

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    document = create_sbml(G, model_id)

    success = libsbml.writeSBMLToFile(
        document,
        str(output_path)
    )

    if not success:
        raise RuntimeError("Failed to write SBML file")

    return output_path


# 5. Restore NetworkX from SBML

def read_sbml_network(file_path):
    """Restore graph from this converter's annotation."""

    document = libsbml.readSBMLFromFile(str(file_path))
    model = document.getModel()

    if model is None:
        raise ValueError("No SBML model found")

    annotation = model.getAnnotationString()

    if not annotation:
        raise ValueError("Network annotation missing")

    root = ET.fromstring(annotation)

    payload_element = root.find(
        f".//{{{NETWORK_NS}}}payload"
    )

    if payload_element is None:
        raise ValueError("Network payload not found")

    payload = json.loads(payload_element.text)

    if payload.get("format_version") != 1:
        raise ValueError("Unsupported network format version")

    G = (
        nx.DiGraph()
        if payload["directed"]
        else nx.Graph()
    )

    G.graph.update(payload["graph_attributes"])

    for node in payload["nodes"]:
        G.add_node(
            node["id"],
            **node["attributes"]
        )

    for edge in payload["edges"]:
        G.add_edge(
            edge["source"],
            edge["target"],
            **edge["attributes"]
        )

    return G


# 6. Validate round-trip conversion

def validate_round_trip(original, restored):
    """Check network structure and attributes."""

    expected = graph_to_payload(original)
    actual = graph_to_payload(restored)

    if expected["directed"] != actual["directed"]:
        raise AssertionError("Graph direction changed")

    if expected["graph_attributes"] != actual["graph_attributes"]:
        raise AssertionError("Graph attributes changed")

    expected_nodes = {
        n["id"]: n["attributes"]
        for n in expected["nodes"]
    }

    actual_nodes = {
        n["id"]: n["attributes"]
        for n in actual["nodes"]
    }

    if expected_nodes != actual_nodes:
        raise AssertionError("Node data changed")

    def edge_map(payload):
        return {
            (
                (e["source"], e["target"])
                if payload["directed"]
                else frozenset((e["source"], e["target"]))
            ): e["attributes"]
            for e in payload["edges"]
        }

    if edge_map(expected) != edge_map(actual):
        raise AssertionError("Edge data changed")

    return True
