
# Biological Network Visualisation Challenge
# Validate NetworkX to SBML data preservation
#
# Compares original NetworkX nodes and edges
# against the custom annotations in exported SBML.
#
# This validates attribute names and string values.
# It does not validate SBML biological semantics.

from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
import sys


# --------------------------------------------------
# 1. Locate project and import network loader
# --------------------------------------------------

# This script is located inside the test folder
project_folder = Path(__file__).resolve().parent.parent

data_folder = (
    project_folder
    / "data"
    / "example_MASLD_network"
)

loader_folder = (
    data_folder
    / "data_format_convert_to_sbml"
)

loader_file = loader_folder / "load_network.py"

print("Looking for NetworkX loader:", loader_file)
print("Loader exists:", loader_file.is_file())

if not loader_file.is_file():
    raise FileNotFoundError(
        f"Cannot find load_network.py: {loader_file}"
    )

# Make the loader importable
sys.path.insert(0, str(loader_folder))

from load_network import load_network


# --------------------------------------------------
# 2. Locate GraphML and SBML files
# --------------------------------------------------

graphml_file = (
    data_folder / "MASLD_directed_network.graphml"
)

sbml_file = (
    data_folder / "MASLD_network.sbml"
)

for file_path in (graphml_file, sbml_file):
    if not file_path.is_file():
        raise FileNotFoundError(
            f"Required file not found: {file_path}"
        )

print("\nGraphML:", graphml_file)
print("SBML:", sbml_file)


# --------------------------------------------------
# 3. Define XML namespaces
# --------------------------------------------------

SBML_NS = "http://www.sbml.org/sbml/level3/version2/core"
NODE_NS = "urn:biological-network:metadata"
EDGE_NS = "urn:masld-project:network"


def tag(namespace, name):
    return f"{{{namespace}}}{name}"


# --------------------------------------------------
# 4. Load original NetworkX graph
# --------------------------------------------------

print("\nLoading original NetworkX graph...")

graph = load_network(graphml_file)

print("Original nodes:", graph.number_of_nodes())
print("Original edges:", graph.number_of_edges())
print("Directed:", graph.is_directed())


# --------------------------------------------------
# 5. Read exported SBML XML
# --------------------------------------------------

print("\nReading exported SBML...")

tree = ET.parse(sbml_file)
root = tree.getroot()

species_elements = root.findall(
    f".//{tag(SBML_NS, 'species')}"
)

edge_elements = root.findall(
    f".//{tag(EDGE_NS, 'edge')}"
)

print("SBML species:", len(species_elements))
print("Annotated edges:", len(edge_elements))


# --------------------------------------------------
# 6. Recover original node IDs and attributes
# --------------------------------------------------

print("\nRecovering node annotations...")

species_to_original = {}
exported_nodes = {}
node_errors = []

for species in species_elements:

    species_id = species.get("id")

    metadata = species.find(
        f".//{tag(NODE_NS, 'node')}"
    )

    if metadata is None:
        node_errors.append(
            f"Missing node annotation: {species_id}"
        )
        continue

    original_id = metadata.get("original_id")

    if original_id is None:
        node_errors.append(
            f"Missing original node ID: {species_id}"
        )
        continue

    if original_id in exported_nodes:
        node_errors.append(
            f"Duplicate original node ID: {original_id}"
        )

    species_to_original[species_id] = original_id

    attributes = {}

    for attribute in metadata.findall(
        tag(NODE_NS, "attribute")
    ):

        name = attribute.get("name")
        value = attribute.text or ""

        if name in attributes:
            node_errors.append(
                f"Duplicate attribute {name} "
                f"on node {original_id}"
            )

        attributes[name] = value

    exported_nodes[original_id] = attributes


# --------------------------------------------------
# 7. Validate nodes and node attributes
# --------------------------------------------------

print("\nValidating nodes...")

if len(species_elements) != graph.number_of_nodes():
    node_errors.append(
        "Species count does not match original node count"
    )

if len(exported_nodes) != graph.number_of_nodes():
    node_errors.append(
        "Annotated node count does not match"
    )

for node_id, original_attributes in graph.nodes(data=True):

    original_id = str(node_id)

    if original_id not in exported_nodes:
        node_errors.append(
            f"Missing node: {original_id}"
        )
        continue

    saved_attributes = exported_nodes[original_id]

    original_keys = set(original_attributes)
    saved_keys = set(saved_attributes)

    if original_keys != saved_keys:
        node_errors.append(
            f"Attribute names differ for node {original_id}: "
            f"missing={original_keys - saved_keys}, "
            f"extra={saved_keys - original_keys}"
        )

    for name, original_value in original_attributes.items():

        saved_value = saved_attributes.get(name)

        if saved_value != str(original_value):
            node_errors.append(
                f"Node {original_id}: {name} mismatch "
                f"(original={original_value!r}, "
                f"SBML={saved_value!r})"
            )


# --------------------------------------------------
# 8. Validate edges and edge attributes
# --------------------------------------------------

print("Validating edges...")

edge_errors = []

if len(edge_elements) != graph.number_of_edges():
    edge_errors.append(
        "Annotated edge count does not match"
    )

# Store original edges including all attributes
original_edges = Counter()

for source, target, attributes in graph.edges(data=True):

    key = (
        str(source),
        str(target),
        tuple(
            sorted(
                (str(name), str(value))
                for name, value in attributes.items()
            )
        )
    )

    original_edges[key] += 1


# Recover exported edges
exported_edges = Counter()

for edge in edge_elements:

    source_species = edge.get("source")
    target_species = edge.get("target")

    source = species_to_original.get(source_species)
    target = species_to_original.get(target_species)

    if source is None or target is None:
        edge_errors.append(
            f"Unmapped edge endpoint: "
            f"{source_species} -> {target_species}"
        )
        continue

    attributes = {}

    for attribute in edge.findall(
        tag(EDGE_NS, "attribute")
    ):

        name = attribute.get("name")
        value = attribute.text or ""

        if name in attributes:
            edge_errors.append(
                f"Duplicate edge attribute: {name}"
            )

        attributes[name] = value

    key = (
        source,
        target,
        tuple(sorted(attributes.items()))
    )

    exported_edges[key] += 1


# --------------------------------------------------
# 9. Compare original and exported edges
# --------------------------------------------------

missing_edges = original_edges - exported_edges
extra_edges = exported_edges - original_edges

if missing_edges:
    edge_errors.append(
        f"Missing or changed edges: "
        f"{sum(missing_edges.values())}"
    )

if extra_edges:
    edge_errors.append(
        f"Extra or changed edges: "
        f"{sum(extra_edges.values())}"
    )


# --------------------------------------------------
# 10. Print validation summary
# --------------------------------------------------

print("\nDATA PRESERVATION VALIDATION")
print("----------------------------------")

print("Original nodes:", graph.number_of_nodes())
print("SBML species:", len(species_elements))

print("Original edges:", graph.number_of_edges())
print("Annotated edges:", len(edge_elements))

print("\nNode errors:", len(node_errors))
print("Edge errors:", len(edge_errors))


if node_errors:
    print("\nFirst node errors:")
    for error in node_errors[:10]:
        print(" -", error)


if edge_errors:
    print("\nFirst edge errors:")
    for error in edge_errors[:10]:
        print(" -", error)

    if missing_edges:
        print("\nExample missing/changed edge:")
        print(next(iter(missing_edges)))

    if extra_edges:
        print("\nExample extra/changed edge:")
        print(next(iter(extra_edges)))


# --------------------------------------------------
# 11. Final result
# --------------------------------------------------

if not node_errors and not edge_errors:

    print("\nPASS: All node and edge records match!")
    print("All attribute names and string values match.")

else:

    print(
        "\nFAIL: Differences found between "
        "NetworkX and exported SBML."
    )

    raise SystemExit(1)
