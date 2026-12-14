
"""
Visualise a gene neighbourhood from an existing SBML file.

This script does not modify or regenerate SBML files.
"""

from pathlib import Path

import networkx as nx
import matplotlib.pyplot as plt

from Convert_to_SBML import read_sbml_network


# 1. File paths

DATA_DIR = Path(__file__).resolve().parent

SBML_FILE = DATA_DIR / "MASLD_directed.sbml"

OUTPUT_FILE = DATA_DIR / "IL20RA_network_preview.png"


# 2. Load existing SBML network

G = read_sbml_network(SBML_FILE)

print("Network loaded successfully!")
print("Nodes:", G.number_of_nodes())
print("Edges:", G.number_of_edges())


# 3. Find the target gene

gene_name = "IL20RA"

name_to_id = {
    attrs.get("name"): node
    for node, attrs in G.nodes(data=True)
}

if gene_name not in name_to_id:
    raise ValueError(f"Gene not found: {gene_name}")

gene_id = name_to_id[gene_name]


# 4. Find neighbouring nodes

if G.is_directed():
    incoming = set(G.predecessors(gene_id))
    outgoing = set(G.successors(gene_id))
    neighbours = incoming | outgoing
else:
    neighbours = set(G.neighbors(gene_id))

# Select up to 10 neighbours
selected = {gene_id} | set(sorted(neighbours, key=str)[:10])

H = G.subgraph(selected).copy()


# 5. Prepare labels and layout

labels = {
    node: G.nodes[node].get("name", str(node))
    for node in H.nodes()
}

pos = nx.spring_layout(H, seed=42)

node_colors = [
    "orange" if node == gene_id else "cornflowerblue"
    for node in H.nodes()
]


# 6. Draw the network

plt.figure(figsize=(10, 7))

nx.draw_networkx(
    H,
    pos,
    labels=labels,
    node_color=node_colors,
    node_size=1000,
    font_size=9,
    edge_color="lightgray",
    arrows=G.is_directed(),
    arrowsize=18
)

plt.title(f"{gene_name} Network Neighbourhood")
plt.axis("off")
plt.tight_layout()


# 7. Save image

plt.savefig(
    OUTPUT_FILE,
    dpi=200,
    bbox_inches="tight"
)

plt.close()

print("Network preview saved:", OUTPUT_FILE)
