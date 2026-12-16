
# December 2026
# Author(s): CJ

# Validate and reconstruct annotation-based biological SBML networks.

# The exporter imports the namespace constants and the encoding and validation
#functions below. Keep the version-1 annotation layout compatible with it.
# These files represent graphs, not kinetic simulation models.


import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import networkx as nx

CORE = "http://www.sbml.org/sbml/level3/version2/core"
NETWORK = "urn:biological-network-visualisation:network:1"
NS = {"s": CORE, "n": NETWORK}


def encode_value(value):
    """Encode a supported Python value as lossless, typed JSON.

    Parameters
    ----------
    value : object
        Native scalar, list, tuple or dictionary with string keys.
        Floating-point values must be finite.

    Returns
    -------
    str
        ASCII JSON containing explicit type tags.

    Raises
    ------
    TypeError
        If the value or a dictionary key has an unsupported type.
    ValueError
        If a floating-point value is not finite.
    """

    def pack(item):
        """Recursively encode an item with its exact type.

        Parameters
        ----------
        item : object
            Value or nested collection to encode.

        Returns
        -------
        list
            Type label and encoded payload.
        """
        if item is None:
            return ["none", None]
        if type(item) is bool:
            return ["bool", item]
        if type(item) is int:
            return ["int", item]
        if type(item) is float:
            if not math.isfinite(item):
                raise ValueError("Non-finite floating-point values are unsupported.")
            return ["float", item]
        if type(item) is str:
            return ["str", item]
        if type(item) in (list, tuple):
            return [type(item).__name__, [pack(entry) for entry in item]]
        if type(item) is dict:
            if not all(type(key) is str for key in item):
                raise TypeError("Metadata dictionary keys must be native strings.")
            return ["dict", {key: pack(entry) for key, entry in sorted(item.items())}]
        raise TypeError(f"Unsupported metadata or identifier type: {type(item).__name__}")

    return json.dumps(pack(value), ensure_ascii=True, allow_nan=False, separators=(",", ":"), sort_keys=True)


def decode_value(text):
    """Decode a typed JSON value from a network annotation.

    Parameters
    ----------
    text : str
        Encoded value produced by encode_value.

    Returns
    -------
    object
        Reconstructed Python value, retaining its type.

    Raises
    ------
    ValueError
        If the JSON or its declared type is invalid.
    """

    def unpack(item):
        """Recursively decode and verify a tagged item.

        Parameters
        ----------
        item : list
            Type label and encoded payload from JSON.

        Returns
        -------
        object
            Restored value with its original type.
        """
        if not isinstance(item, list) or len(item) != 2:
            raise ValueError("Invalid typed annotation value.")
        kind, value = item
        scalar_types = {"none": type(None), "bool": bool, "int": int, "float": float, "str": str}
        if isinstance(kind, str) and kind in scalar_types and type(value) is scalar_types[kind]:
            if kind == "float" and not math.isfinite(value):
                raise ValueError("Non-finite annotation value.")
            return value
        if kind in ("list", "tuple") and isinstance(value, list):
            result = [unpack(entry) for entry in value]
            return tuple(result) if kind == "tuple" else result
        if kind == "dict" and isinstance(value, dict):
            return {key: unpack(entry) for key, entry in value.items()}
        raise ValueError("Invalid annotation type or value.")

    if text is None:
        raise ValueError("Missing typed annotation value.")
    return unpack(json.loads(text))


def _one(element, path):
    """Return exactly one XML element or reject an invalid structure.

    Parameters
    ----------
    element : xml.etree.ElementTree.Element
        XML parent in which to search.
    path : str
        Namespace-qualified relative ElementTree path.

    Returns
    -------
    xml.etree.ElementTree.Element
        Unique matching element.

    Raises
    ------
    ValueError
        If the element is absent or duplicated.
    """
    matches = element.findall(path, NS)
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one XML element: {path}")
    return matches[0]


def _attributes(element):
    """Read a required typed metadata dictionary.

    Parameters
    ----------
    element : xml.etree.ElementTree.Element
        Annotation containing the metadata element.

    Returns
    -------
    dict
        Decoded graph, node or edge metadata.
    """
    result = decode_value(_one(element, "n:attributes").text)
    if not isinstance(result, dict):
        raise TypeError("Expected an annotation metadata dictionary.")
    return result


def read_sbml_network(file_path):
    """Reconstruct a NetworkX graph from this project's SBML annotations.

    Parameters
    ----------
    file_path : str or pathlib.Path
        Trusted SBML file using this module's custom vocabulary.

    Returns
    -------
    networkx.Graph or networkx.DiGraph or networkx.MultiGraph or networkx.MultiDiGraph
        Graph reconstructed with original identifiers, keys and metadata.

    Raises
    ------
    FileNotFoundError
        If the file does not exist.
    ValueError
        If required structures, identifiers or endpoints are invalid.
    TypeError
        If metadata or identifier types are unsupported.
    xml.etree.ElementTree.ParseError
        If the XML cannot be parsed.

    Notes
    -----
    Only the custom version-1 network vocabulary is supported. This is
    not a general-purpose SBML reader or a substitute for libSBML.
    """
    root = ET.parse(file_path).getroot()
    if root.tag != f"{{{CORE}}}sbml" or root.get("level") != "3" or root.get("version") != "2":
        raise ValueError("Expected SBML Level 3 Version 2 Core.")
    model = _one(root, "s:model")
    compartment = _one(model, "s:listOfCompartments/s:compartment")
    if compartment.get("id") != "Network" or compartment.get("constant") not in ("true", "1"):
        raise ValueError("Expected the constant Network compartment.")
    if model.findall("s:listOfReactions/s:reaction", NS):
        raise ValueError("Unexpected SBML reactions in annotation-only network.")
    network = _one(model, "s:annotation/n:network")
    if network.get("schemaVersion") != "1":
        raise ValueError("Unsupported network annotation schema version.")
    directed = network.get("directed")
    multigraph = network.get("multigraph")
    if directed not in ("true", "false") or multigraph not in ("true", "false"):
        raise ValueError("Invalid graph directionality or multigraph flag.")
    # Choose the graph class from the two flags stored by the exporter.
    if multigraph == "true":
        graph = nx.MultiDiGraph() if directed == "true" else nx.MultiGraph()
    else:
        graph = nx.DiGraph() if directed == "true" else nx.Graph()
    graph.graph.update(_attributes(network))
    # Species IDs are generated by the exporter; annotations store original node IDs.
    species_to_node = {}
    for species in model.findall("s:listOfSpecies/s:species", NS):
        species_id = species.get("id")
        if not species_id or species_id in species_to_node:
            raise ValueError("Missing or duplicate species identifier.")
        if (
            species.get("compartment") != "Network"
            or species.get("constant") not in ("true", "1")
            or species.get("boundaryCondition") not in ("true", "1")
            or species.get("hasOnlySubstanceUnits") not in ("false", "0")
        ):
            raise ValueError(f"Invalid structural species flags: {species_id}")
        node = _one(species, "s:annotation/n:node")
        node_id = decode_value(_one(node, "n:identifier").text)
        if node_id is None or node_id in graph:
            raise ValueError("Missing or duplicate original node identifier.")
        graph.add_node(node_id)
        graph.nodes[node_id].update(_attributes(node))
        species_to_node[species_id] = node_id
    # Resolve annotated endpoints back to original NetworkX identifiers.
    for edge in network.findall("n:edge", NS):
        source, target = edge.get("source"), edge.get("target")
        if source not in species_to_node or target not in species_to_node:
            raise ValueError("Annotated edge references an unknown species.")
        u, v = species_to_node[source], species_to_node[target]
        if graph.is_multigraph():
            key = decode_value(_one(edge, "n:key").text)
            if key is None or graph.has_edge(u, v, key):
                raise ValueError("Missing or duplicate multigraph edge key.")
            graph.add_edge(u, v, key=key)
            graph.edges[u, v, key].update(_attributes(edge))
        else:
            if edge.findall("n:key", NS) or graph.has_edge(u, v):
                raise ValueError("Unexpected edge key or duplicate simple edge.")
            graph.add_edge(u, v)
            graph.edges[u, v].update(_attributes(edge))
    return graph


def _edge_records(graph):
    """Return typed edge identities and metadata for exact comparisons.

    Parameters
    ----------
    graph : networkx.Graph
        Graph to inspect.

    Returns
    -------
    dict
        Encoded endpoint/key tuples mapped to encoded metadata.
    """
    # Encoded IDs keep types distinct; sort endpoints only for undirected graphs.
    records = {}
    edges = (
        graph.edges(keys=True, data=True)
        if graph.is_multigraph()
        else ((u, v, None, data) for u, v, data in graph.edges(data=True))
    )
    for u, v, key, data in edges:
        source, target = encode_value(u), encode_value(v)
        if not graph.is_directed():
            source, target = sorted((source, target))
        records[source, target, encode_value(key)] = encode_value(data)
    return records


def validate_sbml(graph, file_path):
    """Compare an SBML network file with its original NetworkX graph.

    Parameters
    ----------
    graph : networkx.Graph
        Original source graph, including directed and multigraph variants.
    file_path : str or pathlib.Path
        Generated annotation-based SBML document.

    Returns
    -------
    dict of str to bool
        Eight exact round-trip integrity checks.

    Notes
    -----
    Typed JSON comparison distinguishes strings, integers, Booleans and
    floats. Undirected edge orientation is ignored. No numerical tolerance
    is applied because JSON retains Python float precision. XML parsing
    alone does not establish formal SBML compliance.
    """
    converted = read_sbml_network(file_path)
    source_nodes = {encode_value(node): encode_value(data) for node, data in graph.nodes(data=True)}
    target_nodes = {encode_value(node): encode_value(data) for node, data in converted.nodes(data=True)}
    return {
        "Node count preserved": graph.number_of_nodes() == converted.number_of_nodes(),
        "Edge count preserved": graph.number_of_edges() == converted.number_of_edges(),
        "Directionality preserved": graph.is_directed() == converted.is_directed(),
        "Multigraph structure preserved": graph.is_multigraph() == converted.is_multigraph(),
        "Node identifiers preserved": source_nodes.keys() == target_nodes.keys(),
        "Node metadata preserved": source_nodes == target_nodes,
        "Graph metadata preserved": encode_value(graph.graph) == encode_value(converted.graph),
        "Edge topology, keys and metadata preserved": _edge_records(graph) == _edge_records(converted),
    }


def _libsbml_diagnostics(document):
    """Collect libSBML diagnostics and distinguish errors from warnings.

    Parameters
    ----------
    document : libsbml.SBMLDocument
        Parsed or validated document.

    Returns
    -------
    dict of str to list of str
        Diagnostics grouped by error or lower severity.
    """
    import libsbml

    errors, warnings = [], []
    for index in range(document.getNumErrors()):
        item = document.getError(index)
        message = f"{item.getErrorId()}: {item.getMessage().strip()}"
        if item.getSeverity() >= libsbml.LIBSBML_SEV_ERROR:
            errors.append(message)
        else:
            warnings.append(message)
    return {"errors": errors, "warnings": warnings}


def check_sbml_compliance(file_path):
    """Perform formal libSBML reading and consistency checking.

    Parameters
    ----------
    file_path : str or pathlib.Path
        SBML file to read and check, including custom annotations.

    Returns
    -------
    dict of str to list of str
        Errors and warnings reported by libSBML.

    Raises
    ------
    FileNotFoundError
        If the file is absent.
    ImportError
        If python-libsbml is not installed.

    Notes
    -----
    The complete annotated file may be slow to read. Warnings concerning
    missing units or initial values are not suppressed. A zero-error
    result is not evidence of biological or simulation validity.
    """
    import libsbml

    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    document = libsbml.readSBMLFromFile(str(path))
    if document.getModel() is not None:
        document.checkConsistency()
    result = _libsbml_diagnostics(document)
    if document.getModel() is None:
        result["errors"].append("No SBML model was read.")
    return result
