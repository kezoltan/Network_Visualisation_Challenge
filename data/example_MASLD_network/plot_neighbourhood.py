import matplotlib.pyplot as plt
import networkx as nx

from load_network import find_gene_nodes, load_network


graph = load_network("MASLD_directed_network.graphml")
gene_name = input("Enter a gene symbol: ").strip().upper()
matches = find_gene_nodes(graph, gene_name)

if len(matches) != 1:
    raise SystemExit(f"Expected one node for {gene_name}, found {len(matches)}.")

node_id = matches[0]

# Collect only the edges that touch the selected gene.
incident_edges = list(graph.in_edges(node_id)) + list(graph.out_edges(node_id))
neighbourhood = graph.edge_subgraph(incident_edges).copy()
neighbourhood.add_node(node_id, **graph.nodes[node_id])

# Split the edges into arrows and plain lines for display.
arrows = []
plain_lines = set()

for source, target, attributes in neighbourhood.edges(data=True):
    label = attributes.get("OmniPath")
    if label in ("directed_stimulation", "directed"):
        arrows.append((source, target))
    else:
        # Sorting gives both orientations of a pair the same order.
        plain_lines.add(tuple(sorted((source, target))))

positions = nx.spring_layout(neighbourhood, seed=42)
labels = {node: data["name"] for node, data in neighbourhood.nodes(data=True)}
colours = ["#f4b942" if node == node_id else "#9fc5e8" for node in neighbourhood]

plt.figure(figsize=(8, 6))
nx.draw_networkx_nodes(neighbourhood, positions, node_color=colours, node_size=1600)
nx.draw_networkx_labels(neighbourhood, positions, labels=labels)
nx.draw_networkx_edges(
    neighbourhood, positions, edgelist=arrows, arrows=True,
    arrowsize=20, node_size=1600,
)
nx.draw_networkx_edges(
    neighbourhood, positions, edgelist=list(plain_lines), arrows=False,
)
plt.title(f"Immediate neighbourhood of {gene_name}")
plt.axis("off")
plt.tight_layout()
plt.show()