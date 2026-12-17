"""Demonstrate converting a network to GraphML and SBML."""

from src.file_manager.export_files import run_pipeline
from src.main import valid_extensions

# Define the original network file.
source = "data/example_MASLD_network/MASLD_directed_network.graphml"

# Run the conversion pipeline.
result = run_pipeline(
    source,
    valid_extensions=valid_extensions,
    graphml_path="results/demo_directed.graphml",
    sbml_path="results/demo_directed.sbml",
)

# Retrieve the NetworkX graph.
graph = result["graph"]

# Display the network summary.
print("\n=== NETWORK SUMMARY ===")
print("Nodes:", graph.number_of_nodes())
print("Edges:", graph.number_of_edges())
print("Directed:", graph.is_directed())
print("Multigraph:", graph.is_multigraph())

# Display an example node and its metadata.
print("\n=== EXAMPLE NODE ===")
print(next(iter(graph.nodes(data=True))))

# Display an example edge and its metadata.
print("\n=== EXAMPLE EDGE ===")
print(next(iter(graph.edges(data=True))))

# Retrieve the gene name associated with a node ID.
print("\n=== EXAMPLE GENE LOOKUP ===")
print(graph.nodes["n45"]["name"])
