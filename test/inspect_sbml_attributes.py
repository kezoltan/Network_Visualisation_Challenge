
# Biological Network Visualisation Challenge
# Inspect attributes saved in an SBML file
#
# Works with the custom annotations used by
# the current SBML Core exporter.

from pathlib import Path
import xml.etree.ElementTree as ET
from collections import Counter


# --------------------------------------------------
# 1. Locate the exported SBML file
# --------------------------------------------------

# Find the main project folder
project_folder = Path(__file__).resolve().parent.parent

# Find the folder containing the MASLD network
data_folder = (
    project_folder
    / "data"
    / "example_MASLD_network"
)

# Locate the exported SBML file
sbml_file = data_folder / "MASLD_network.sbml"

# Check that the file exists
if not sbml_file.exists():
    raise FileNotFoundError(
        f"SBML file not found: {sbml_file}"
    )

print("SBML file found:", sbml_file)

# --------------------------------------------------
# 2. Read the SBML XML
# --------------------------------------------------

print("Reading SBML file...")

tree = ET.parse(sbml_file)
root = tree.getroot()


# --------------------------------------------------
# 3. Define XML namespaces
# --------------------------------------------------

namespaces = {
    "sbml": "http://www.sbml.org/sbml/level3/version2/core",
    "network": "urn:masld-project:network",
    "node": "urn:biological-network:metadata"
}


# --------------------------------------------------
# 4. Find SBML species
# --------------------------------------------------

species = root.findall(
    ".//sbml:species",
    namespaces
)

print("\nSBML SPECIES")
print("------------------------------")
print("Number of species:", len(species))

if species:
    print("\nExample species:")
    print("ID:", species[0].get("id"))
    print("Name:", species[0].get("name"))


# --------------------------------------------------
# 5. Find node annotations
# --------------------------------------------------

nodes = root.findall(
    ".//node:node",
    namespaces
)

print("\nNODE ANNOTATIONS")
print("------------------------------")
print("Annotated nodes:", len(nodes))

node_attribute_counts = Counter()

for node in nodes:
    for attribute in node.findall(
        "node:attribute",
        namespaces
    ):
        name = attribute.get("name")
        node_attribute_counts[name] += 1

print("\nNode attribute names:")

for name, count in sorted(
    node_attribute_counts.items()
):
    print(f"{name}: {count}")


if nodes:
    print("\nExample node annotation:")
    print(
        ET.tostring(
            nodes[0],
            encoding="unicode"
        )[:1500]
    )


# --------------------------------------------------
# 6. Find edge annotations
# --------------------------------------------------

edges = root.findall(
    ".//network:edge",
    namespaces
)

print("\nEDGE ANNOTATIONS")
print("------------------------------")
print("Annotated edges:", len(edges))

edge_attribute_counts = Counter()

for edge in edges:
    for attribute in edge.findall(
        "network:attribute",
        namespaces
    ):
        name = attribute.get("name")
        edge_attribute_counts[name] += 1

print("\nEdge attribute names:")

for name, count in sorted(
    edge_attribute_counts.items()
):
    print(f"{name}: {count}")


if edges:
    print("\nExample edge annotation:")
    print(
        ET.tostring(
            edges[0],
            encoding="unicode"
        )[:1500]
    )


# --------------------------------------------------
# 7. Summary
# --------------------------------------------------

print("\nVALIDATION SUMMARY")
print("------------------------------")

print("Species:", len(species))
print("Node annotations:", len(nodes))
print("Edge annotations:", len(edges))

print(
    "Unique node attribute names:",
    len(node_attribute_counts)
)

print(
    "Unique edge attribute names:",
    len(edge_attribute_counts)
)

if len(nodes) != len(species):
    print(
        "\nWARNING: Not every species has "
        "a recognised node annotation."
    )

print("\nInspection complete!")
