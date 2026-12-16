
# December 2026
# Author(s): CJ

# Export a NetworkX biological graph as annotation-based SBML L3V2.

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx

from .validate_sbml import CORE, NETWORK, NS, check_sbml_compliance, encode_value, validate_sbml


def _write_value(parent, tag, value):
    """Append a namespaced, typed value to an annotation element.

    Parameters
    ----------
    parent : xml.etree.ElementTree.Element
        Destination XML parent.
    tag : str
        Local name of the annotation element.
    value : object
        Supported value to encode.
    """
    ET.SubElement(parent, f"{{{NETWORK}}}{tag}").text = encode_value(value)


def _annotate_tree(tree, graph, species_ids):
    """Attach graph, node and edge metadata to a newly generated SBML tree.

    Parameters
    ----------
    tree : xml.etree.ElementTree.ElementTree
        Core SBML skeleton containing the expected species.
    graph : networkx.Graph
        Source graph to encode.
    species_ids : dict
        Original node identifier to SBML species identifier mapping.
    """
    model = tree.getroot().find("s:model", NS)
    species_by_id = {item.get("id"): item for item in model.findall("s:listOfSpecies/s:species", NS)}
    annotation = ET.Element(f"{{{CORE}}}annotation")
    # SBML annotation precedes the lists of compartments and species.
    model.insert(0, annotation)
    network = ET.SubElement(
        annotation,
        f"{{{NETWORK}}}network",
        schemaVersion="1",
        directed=str(graph.is_directed()).lower(),
        multigraph=str(graph.is_multigraph()).lower(),
    )
    _write_value(network, "attributes", graph.graph)
    for node_id, attributes in graph.nodes(data=True):
        species = species_by_id[species_ids[node_id]]
        annotation = ET.SubElement(species, f"{{{CORE}}}annotation")
        node = ET.SubElement(annotation, f"{{{NETWORK}}}node")
        _write_value(node, "identifier", node_id)
        _write_value(node, "attributes", attributes)
    edges = (
        graph.edges(keys=True, data=True)
        if graph.is_multigraph()
        else ((u, v, None, data) for u, v, data in graph.edges(data=True))
    )
    for source, target, key, attributes in edges:
        edge = ET.SubElement(network, f"{{{NETWORK}}}edge", source=species_ids[source], target=species_ids[target])
        if graph.is_multigraph():
            _write_value(edge, "key", key)
        _write_value(edge, "attributes", attributes)


def _set_checked(status, label):
    """Raise an error when a libSBML setter does not succeed.

    Parameters
    ----------
    status : int
        Return code from the libSBML setter.
    label : str
        Description of the attempted operation.

    Raises
    ------
    ValueError
        If the operation does not succeed.
    """
    import libsbml

    if status != libsbml.LIBSBML_OPERATION_SUCCESS:
        raise ValueError(f"libSBML rejected {label}: {status}")


def _write_core(graph, model_id, path):
    """Create the structural SBML model and write its core skeleton.

    Parameters
    ----------
    graph : networkx.Graph
        Source biological network.
    model_id : str
        Valid SBML model identifier.
    path : pathlib.Path
        Temporary SBML skeleton destination.

    Returns
    -------
    dict
        Mapping from original node identifiers to generated species IDs.
    """
    import libsbml

    document = libsbml.SBMLDocument(3, 2)
    model = document.createModel()
    _set_checked(model.setId(model_id), "model ID")
    compartment = model.createCompartment()
    _set_checked(compartment.setId("Network"), "compartment ID")
    _set_checked(compartment.setConstant(True), "compartment constant flag")
    species_ids = {}
    for index, (node_id, attributes) in enumerate(graph.nodes(data=True), start=1):
        species_id = f"node_{index}"
        if species_id == model_id:
            species_id = f"species_{index}"
        species_ids[node_id] = species_id
        species = model.createSpecies()
        _set_checked(species.setId(species_id), "species ID")
        label = attributes.get("name", node_id)
        # XML attribute whitespace/control characters are normalised by XML.
        # Use a safe display label; exact original values live in typed metadata.
        label = str(label)
        if any(
            not (
                ord(c) in (9, 10, 13)
                or 32 <= ord(c) <= 0xD7FF
                or 0xE000 <= ord(c) <= 0xFFFD
                or 0x10000 <= ord(c) <= 0x10FFFF
            )
            for c in label
        ):
            label = species_id
        _set_checked(species.setName(label), "species name")
        _set_checked(species.setCompartment("Network"), "species compartment")
        _set_checked(species.setHasOnlySubstanceUnits(False), "species substance flag")
        _set_checked(species.setBoundaryCondition(True), "species boundary flag")
        _set_checked(species.setConstant(True), "species constant flag")
    if not libsbml.writeSBMLToFile(document, str(path)):
        raise OSError(f"Failed to write SBML core: {path}")
    return species_ids


def export_sbml(graph, output_path, *, model_id="network_model", overwrite=False, full_validation=False, verbose=True):
    """Export and validate a biological NetworkX graph as structural SBML.

    Parameters
    ----------
    graph : networkx.Graph
        Source graph. Directed, undirected, simple and parallel-edge
        networks are supported. Values must be supported by encode_value.
    output_path : str or pathlib.Path
        Destination ending in .sbml or .xml. Parent folders are created.
    model_id : str, optional
        Valid SBML identifier. Defaults to 'network_model'.
    overwrite : bool, optional
        Permit replacement of an existing output. Defaults to False.
    full_validation : bool, optional
        Also run libSBML consistency checks on the complete annotated
        file. Defaults to False because large annotations can be slow.
    verbose : bool, optional
        Print validation summaries. Defaults to True.

    Returns
    -------
    pathlib.Path
        Path of the successfully published SBML document.

    Raises
    ------
    TypeError
        If graph or metadata types are unsupported.
    ValueError
        If the destination, model ID or validation checks are invalid.
    FileExistsError
        If the destination exists and overwrite is False.
    ImportError
        If python-libsbml is not installed.
    OSError
        If the output cannot be written.

    Notes
    -----
    Nodes become structural species; edges are annotations, not reactions.
    The unannotated core is checked by libSBML, and the final annotated file
    is independently read back as a graph before publication. Full-file
    libSBML checking is optional and explicitly reported. No concentrations,
    units, stoichiometry or kinetic laws are inferred from the source graph.
    """
    if not isinstance(graph, nx.Graph):
        raise TypeError("Expected a NetworkX graph.")
    if not isinstance(model_id, str):
        raise TypeError("model_id must be a string.")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", model_id) or model_id == "Network":
        raise ValueError("Invalid or reserved SBML model ID.")
    output_path = Path(output_path)
    if output_path.suffix.lower() not in (".sbml", ".xml"):
        raise ValueError("Output must have a .sbml or .xml extension.")
    if output_path.exists() and not overwrite:
        raise FileExistsError(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_path.parent) as temporary:
        core = Path(temporary) / "core.sbml"
        final = Path(temporary) / "annotated.sbml"
        species_ids = _write_core(graph, model_id, core)
        diagnostics = check_sbml_compliance(core)
        if verbose:
            print(
                f"Core libSBML validation: {len(diagnostics['errors'])} errors; {len(diagnostics['warnings'])} warnings"
            )
        if diagnostics["errors"]:
            raise ValueError(f"SBML core validation failed: {diagnostics['errors'][:5]}")
        tree = ET.parse(core)
        _annotate_tree(tree, graph, species_ids)
        ET.register_namespace("", CORE)
        ET.register_namespace("net", NETWORK)
        tree.write(final, encoding="utf-8", xml_declaration=True)
        checks = validate_sbml(graph, final)
        if verbose:
            print("\n=== SBML GRAPH ROUND-TRIP VALIDATION ===")
            for name, passed in checks.items():
                print(f"{name}: {passed}")
        if not all(checks.values()):
            raise ValueError(f"SBML graph validation failed: {[name for name, passed in checks.items() if not passed]}")
        if full_validation:
            diagnostics = check_sbml_compliance(final)
            if verbose:
                print(
                    f"Full-file libSBML: {len(diagnostics['errors'])} errors; {len(diagnostics['warnings'])} warnings"
                )
            if diagnostics["errors"]:
                raise ValueError(f"Full SBML validation failed: {diagnostics['errors'][:5]}")
        elif verbose:
            print("Full annotated-file libSBML check not requested; XML graph checks passed.")
        if output_path.exists() and not overwrite:
            raise FileExistsError(output_path)
        final.replace(output_path)
    if verbose:
        print(f"Saved: {output_path}")
    return output_path
