from pathlib import Path
import networkx as nx
from example_MASLD_network.data_format_convert_to_sbml.load_network import load_network

graph = load_network("MASLD_directed_network.graphml")

## a pair is the stored source ID and target ID of ONE edge

example_edges = [
    ("n4", "n5700"),  # VCAM1 -> ITGAD
    ("n4", "n2979"),  # VCAM1 -> MSN
    ("n1", "n0"),]     # IL20RA and IL20RB shared complex

example_graph = graph.edge_subgraph(example_edges).copy()

print("Example nodes:", example_graph.number_of_nodes())
print("Example edges:", example_graph.number_of_edges())

for source_id, target_id, attributes in example_graph.edges(data=True):
    source_gene = example_graph.nodes[source_id]["name"]
    target_gene = example_graph.nodes[target_id]["name"]
    print(source_gene, target_gene, "Attributes:", attributes["OmniPath"])

output_path = Path(__file__).resolve().parent / "MASLD_example_sbml.graphml"
nx.write_graphml(example_graph, output_path)
print("Saved:", output_path)