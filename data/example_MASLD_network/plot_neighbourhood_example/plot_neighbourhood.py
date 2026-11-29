import matplotlib.pyplot as plt
import networkx as nx

from example_MASLD_network.data_format_convert_to_sbml.load_network import find_gene_nodes, load_network


graph = load_network("MASLD_directed_network.graphml")
gene_name = input("Enter a gene symbol: ").strip().upper()
matches = find_gene_nodes(graph, gene_name)

if len(matches) != 1:
    raise SystemExit(f"Expected one node for {gene_name}, found {len(matches)}.")

node_id = matches[0]

# Collect only the edges that touch the selected gene.
# Use an exact OmniPath label to filter the displayed edges.
# Set this to None to show all immediate connections.
# Press Enter without typing a label to show all immediate connections.
wanted_label = input("OmniPath label (Enter for all): ").strip()
if wanted_label == "":
    wanted_label = None

# Collect incoming and outgoing edges with their attributes.
edges_with_data = (
    list(graph.in_edges(node_id, data=True))
    + list(graph.out_edges(node_id, data=True))
)

# Find every neighbour before applying the filter.
neighbour_ids = set()

for source, target, _ in edges_with_data:
    neighbour_ids.add(source)
    neighbour_ids.add(target)

# The selected gene goes in the centre, so remove it from the outer ring.
neighbour_ids.discard(node_id)

# Sort the IDs so the neighbours appear in the same order on each run.
positions = nx.circular_layout(sorted(neighbour_ids))
positions[node_id] = (0, 0)


# Keep the endpoint pair for each edge that matches the filter.
incident_edges = []
for source, target, attributes in edges_with_data:
    if wanted_label is None or attributes.get("OmniPath") == wanted_label:
        incident_edges.append((source, target))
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
# Include the active filter in the title so screenshots are easy to compare.
filter_label = wanted_label if wanted_label is not None else "all relationships"
plt.title(f"Immediate neighbourhood of {gene_name}\nOmniPath: {filter_label}")
# Keep the same viewing area for every filter and leave space around the nodes.
plt.xlim(-1.25, 1.25)
plt.ylim(-1.25, 1.25)
plt.gca().set_aspect("equal")
plt.axis("off")
plt.tight_layout()
plt.show()