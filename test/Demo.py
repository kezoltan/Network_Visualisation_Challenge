from src.file_manager.pipeline import run_pipeline
from pathlib import Path
folder = Path("data/example_MASLD_network")
source = folder / (
"MASLD_unified_directed_network_with_semantics.RData"
)
result = run_pipeline(
source,
graphml_path="results/demo_directed.graphml",
sbml_path="results/demo_directed.sbml",
)
print(result["graph"].number_of_nodes())
print(result["graph"].number_of_edges())


graph = result["graph"]

print("\n=== NETWORK SUMMARY ===")
print("Nodes:", graph.number_of_nodes())
print("Edges:", graph.number_of_edges())
print("Directed:", graph.is_directed())
print("Multigraph:", graph.is_multigraph())

print("\n=== EXAMPLE NODE ===")
print(next(iter(graph.nodes(data=True))))

print("\n=== EXAMPLE EDGE ===")
print(next(iter(graph.edges(data=True))))
print(graph.nodes["n45"]["name"])