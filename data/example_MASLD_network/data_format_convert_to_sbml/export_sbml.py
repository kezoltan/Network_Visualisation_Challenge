"""
Export the directed MASLD GraphML network to SBML format with annotations for edges.
Each graph node becomes an SBML species.
Edges are stored as custom annotations so their endpoints, labels, and weights are retained.
"""

from pathlib import Path
import os
import xml.etree.ElementTree as ET

import libsbml
from load_network import load_network


def export_sbml(graph, output_path):
    """
    Convert a NetworkX directed graph into an SBML Level 3 Version 2 document.
    - One SBML species per graph node.
    - One compartment ("Network") containing all species.
    - All edges stored inside a custom XML annotation block.
    """

    # Create SBML document and model
    document = libsbml.SBMLDocument(3, 2)
    model = document.createModel()
    model.setId("MASLD_network")

    # Create a single compartment to hold all species
    compartment = model.createCompartment()
    compartment.setId("Network")
    compartment.setConstant(True)

    # Map GraphML node IDs → SBML species IDs
    species_ids = {}
    for index, (node_id, attributes) in enumerate(graph.nodes(data=True), start=1):
        species_id = f"gene_{index}"
        species_ids[node_id] = species_id

        # Create SBML species
        species = model.createSpecies()
        species.setId(species_id)
        species.setName(attributes["name"])
        species.setCompartment("Network")
        # Preserve the original node ID and all attributes
        node_annotation = ET.Element("annotation")

        node_metadata = ET.SubElement(
            node_annotation,
            "{urn:biological-network:metadata}node"
        )

        node_metadata.set("original_id", str(node_id))

        # Copy every attribute automatically
        for field, value in attributes.items():
            ET.SubElement(
                node_metadata,
                "{urn:biological-network:metadata}attribute",
                name=str(field)
            ).text = str(value)

        # Attach metadata to this SBML species
        annotation_xml = ET.tostring(
            node_annotation,
            encoding="unicode"
        )

        result = species.setAnnotation(annotation_xml)

        if result != libsbml.LIBSBML_OPERATION_SUCCESS:
            raise ValueError(
                f"Failed to annotate node {node_id}: {result}"
            )

        # Structural flags (graph has no concentrations or initial amounts)
        species.setHasOnlySubstanceUnits(False)
        species.setBoundaryCondition(True)
        species.setConstant(True)

    # Build custom XML annotation to store edges
    annotation = ET.Element("annotation")
    network = ET.SubElement(annotation, "network", xmlns="urn:masld-project:network")

    # Store each edge with its attributes
    for source_id, target_id, attributes in graph.edges(data=True):
        edge = ET.SubElement(
            network,
            "edge",
            source=species_ids[source_id],
            target=species_ids[target_id]
        )
        for field, value in attributes.items():
            ET.SubElement(edge, "attribute", name=field).text = str(value)

    # Attach annotation to SBML model
    annotation_xml = ET.tostring(annotation, encoding="unicode")
    if model.setAnnotation(annotation_xml) != libsbml.LIBSBML_OPERATION_SUCCESS:
        raise ValueError("Failed to set annotation for the model.")

    # Write SBML file
    if not libsbml.writeSBMLToFile(document, str(output_path)):
        raise OSError(f"Failed to write SBML to file: {output_path}")


if __name__ == "__main__":
    # Locate MASLD GraphML file
    folder = Path(__file__).resolve().parent.parent
    graph = load_network(os.path.join(folder, "MASLD_directed_network.graphml"))
    output_path = folder / "MASLD_network.sbml"

    # Export SBML
    export_sbml(graph, output_path)

    # ----------------------------------------------------------------------
    # FAST SBML READ-BACK WITHOUT LIBSBML
    # ----------------------------------------------------------------------
    # libSBML validation is extremely slow for large annotation-heavy files.
    # Instead, we use ElementTree to read the XML directly.
    # This is safe because we only need:
    #   - species count
    #   - edge count
    #   - annotation extraction
    # and all of these are accessible via plain XML.
    # ----------------------------------------------------------------------

    # Parse SBML XML directly
    tree = ET.parse(output_path)
    root = tree.getroot()

    # SBML species are <species> elements inside the SBML namespace
    species = root.findall(".//{http://www.sbml.org/sbml/level3/version2/core}species")

    # Custom MASLD edges inside annotation
    edges = root.findall(".//{urn:masld-project:network}edge")

    print("Saved:", output_path)
    print("Species read back:", len(species))
    print("Annotated edges read back:", len(edges))