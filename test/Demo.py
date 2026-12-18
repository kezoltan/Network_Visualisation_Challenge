"""Demonstrate network retrieval and validated GraphML conversion."""

from pathlib import Path

from src.file_manager.retrieve_network import convert_to_graphml

# Locate the project directory.
project_folder = Path(__file__).resolve().parents[1]

# Define the original network file.
source = project_folder / "data" / "example_MASLD_network" / "MASLD_directed_network.graphml"

# Define the generated output file.
output = project_folder / "results" / "demo_directed.graphml"

# Convert the network and replace any previous demonstration output.
graph = convert_to_graphml(
    source,
    output,
    overwrite=True,
)

# Display the network summary.
print("\n=== NETWORK SUMMARY ===")
print("Nodes:", graph.number_of_nodes())
print("Edges:", graph.number_of_edges())
print("Directed:", graph.is_directed())
print("Multigraph:", graph.is_multigraph())

# Display example node metadata.
print("\n=== EXAMPLE NODE ===")
print(next(iter(graph.nodes(data=True))))

# Display example edge metadata.
print("\n=== EXAMPLE EDGE ===")
print(next(iter(graph.edges(data=True))))

# Retrieve the gene name associated with a node ID.
print("\n=== EXAMPLE GENE LOOKUP ===")
print(graph.nodes["n45"]["name"])
