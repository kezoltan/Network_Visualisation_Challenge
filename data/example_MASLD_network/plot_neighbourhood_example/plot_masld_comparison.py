import matplotlib.pyplot as plt
import networkx as nx
from math import hypot
from pathlib import Path
from matplotlib.patches import Patch
from data.example_MASLD_network.inspect_network.detect_masld_communities import build_community_lookup, detect_communities
from data.example_MASLD_network.inspect_network.compare_masld_subgraphs import build_membership_subgraph, join_subgraphs
from example_MASLD_network.data_format_convert_to_sbml.load_network import find_gene_nodes, load_network


def count_distinct_neighbours(graph, node_id):
    # Count a neighbour once even if the graph stores edges in both directions.
    neighbours = set(graph.predecessors(node_id))
    neighbours.update(graph.successors(node_id))
    neighbours.discard(node_id)
    return len(neighbours)

# Build the same two subgraphs used in the comparison.
global_graph = load_network("MASLD_directed_network.graphml")
fibrosis = build_membership_subgraph(global_graph, "upstream_Fibrosis")
nas = build_membership_subgraph(global_graph, "upstream_NAS")

# Use the joined graph for the neighbourhood search and plot.
graph = join_subgraphs(fibrosis, nas)
gene_name = input("Enter a gene symbol: ").strip().upper()
matches = find_gene_nodes(graph, gene_name)

if len(matches) != 1:
    raise SystemExit(f"Expected one node for {gene_name}, found {len(matches)}.")

node_id = matches[0]

# Detect communities on the full joined graph before applying the display filter.
communities = detect_communities(graph)
community_by_node = build_community_lookup(communities)
selected_community = community_by_node[node_id]

# Collect only the edges that touch the selected gene.
# Use an exact OmniPath label to filter the displayed edges.
# Set this to None to show all immediate connections.
# Press Enter without typing a label to show all immediate connections.
wanted_label = input("OmniPath label (Enter for all): ").strip()
if wanted_label == "":
    wanted_label = None

degree_input = input("Minimum neighbour degree (Enter for 0): ").strip()

if degree_input and not (degree_input.isascii() and degree_input.isdecimal()):
    raise SystemExit("Enter a whole number of 0 or more.")

minimum_degree = int(degree_input) if degree_input else 0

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
    if wanted_label is not None and attributes.get("OmniPath") != wanted_label:
        continue

    # Apply the threshold to the other endpoint, keeping the selected gene visible.
    neighbour_id = target if source == node_id else source
    if neighbour_id != node_id:
        if count_distinct_neighbours(graph, neighbour_id) < minimum_degree:
            continue

    incident_edges.append((source, target))
neighbourhood = graph.edge_subgraph(incident_edges).copy()
neighbourhood.add_node(node_id, **graph.nodes[node_id])

# Keep a separate list of arrows and set of plain lines for each membership group.
edge_groups = ("shared", "fibrosis_only", "nas_only")
arrows = {group: [] for group in edge_groups}
plain_lines = {group: set() for group in edge_groups}

for source, target, attributes in neighbourhood.edges(data=True):
    group = attributes["comparison_membership"]
    label = attributes.get("OmniPath")

    if label in ("directed_stimulation", "directed"):
        arrows[group].append((source, target))
    else:
        # Draw reciprocal records with the same membership as one plain line.
        plain_lines[group].add(tuple(sorted((source, target))))

labels = {node: data["name"] for node, data in neighbourhood.nodes(data=True)}

# Colour each displayed node by its membership in the two subgraphs.
membership_colours = {
    "shared": "#9b7ec8",
    "fibrosis_only": "#f4b942",
    "nas_only": "#9fc5e8",
}

colours = [
    membership_colours[neighbourhood.nodes[node]["comparison_membership"]]
    for node in neighbourhood
]

node_size = 1000
fig = plt.figure(figsize=(8, 8))

# Use the outline for community membership and the fill for fibrosis/NAS membership.
# Generate outlines in the same node order as the fill colours.
outline_colours = [
    "#202020" if community_by_node[node] == selected_community else "none"
    for node in neighbourhood
]

nx.draw_networkx_nodes(
    neighbourhood,
    positions,
    node_color=colours,
    node_size=node_size,
    edgecolors=outline_colours,
    linewidths=1.8,)

label_artists = nx.draw_networkx_labels(
    neighbourhood, positions, labels=labels, font_size=12)

# Use the same membership colours for nodes and edges.
for group, colour in membership_colours.items():
    nx.draw_networkx_edges(
        neighbourhood, positions, edgelist=arrows[group],
        edge_color=colour, arrows=True, arrowsize=20,
        node_size=node_size, width=2,)
    nx.draw_networkx_edges(
        neighbourhood, positions, edgelist=sorted(plain_lines[group]),
        edge_color=colour, arrows=False, width=2,)

# Include the active filter in the title so screenshots are easy to compare.
filter_label = wanted_label if wanted_label is not None else "all relationships"
plt.title(
    f"Immediate neighbourhood of {gene_name}\n"
    f"OmniPath: {filter_label}\n"
    f"Dark outline: community {selected_community}"
    f"\nMinimum neighbour degree: {minimum_degree}")

# Keep the same viewing area for every filter and leave space around the nodes.
plt.xlim(-1.25, 1.25)
plt.ylim(-1.25, 1.25)
plt.gca().set_aspect("equal")
plt.axis("off")
plt.figlegend(
    handles=[
        Patch(facecolor=membership_colours["shared"], label="Shared"),
        Patch(facecolor=membership_colours["fibrosis_only"], label="Fibrosis only"),
        Patch(facecolor=membership_colours["nas_only"], label="NAS only"),
    ],
    title="Subgraph membership",
    loc="lower center",
    bbox_to_anchor=(0.5, 0.02),
    ncol=3,
)
plt.subplots_adjust(bottom=0.18)

# Draw once so Matplotlib can measure each label in pixels.
fig.canvas.draw()
renderer = fig.canvas.get_renderer()

# Convert the circle diameter from points to pixels and leave a margin.
diameter_pixels = node_size ** 0.5 * fig.dpi / 72
usable_diameter = diameter_pixels * 0.85

for label_artist in label_artists.values():
    bounds = label_artist.get_window_extent(renderer=renderer)

    # Use the text box diagonal so its corners also fit inside the circle.
    text_diagonal = hypot(bounds.width, bounds.height)

    if text_diagonal > usable_diameter:
        scale = usable_diameter / text_diagonal
        label_artist.set_fontsize(label_artist.get_fontsize() * scale)

# Find the project's results folder from the script's location.
project_folder = Path(__file__).resolve().parents[2]
output_folder = project_folder / "results"
output_folder.mkdir(exist_ok=True)

# Keep only filename-safe characters from the filter label.
safe_filter = "".join(
    character if character.isalnum() or character in "_-" else "_"
    for character in filter_label
)

output_path = output_folder / (
    f"MASLD_comparison_{gene_name}_{safe_filter}_degree{minimum_degree}.png")
plt.savefig(output_path, dpi=300, bbox_inches="tight")
print(f"Saved plot to: {output_path}")
plt.show()