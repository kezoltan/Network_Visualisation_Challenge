import networkx as nx

from data.example_MASLD_network.inspect_network.compare_masld_subgraphs import build_membership_subgraph, join_subgraphs
from example_MASLD_network.data_format_convert_to_sbml.load_network import find_gene_nodes, load_network


def detect_communities(graph):
    # Group nodes using connectivity. This first run ignores edge direction and weights.
    undirected_graph = graph.to_undirected()
    return list(nx.community.greedy_modularity_communities(
        undirected_graph, weight=None
    ))

def build_community_lookup(communities):
    # Number communities from largest to smallest.
    # Use the first node ID alphabetically to break ties between equal-sized groups.
    ordered_communities = sorted(
        communities, key=lambda members: (-len(members), min(members))
    )

    # Give each node ID a community number that another script can look up.
    community_by_node = {}
    for community_id, members in enumerate(ordered_communities, start=1):
        for node_id in members:
            community_by_node[node_id] = community_id

    return community_by_node

if __name__ == "__main__":
    graph = load_network("MASLD_directed_network.graphml")
    fibrosis = build_membership_subgraph(graph, "upstream_Fibrosis")
    nas = build_membership_subgraph(graph, "upstream_NAS")
    joined = join_subgraphs(fibrosis, nas)

    communities = detect_communities(joined)

    # Check that every node was assigned and that none was counted twice.
    assigned_nodes = set().union(*communities)
    total_assignments = sum(len(community) for community in communities)

    print("Communities detected:", len(communities))
    print("Largest community sizes:", sorted(
        (len(community) for community in communities), reverse=True
    )[:5])
    print("Nodes assigned:", len(assigned_nodes))
    print("Every node assigned exactly once:",
          assigned_nodes == set(joined) and total_assignments == len(joined))

    community_by_node = build_community_lookup(communities)

    # Find each gene by symbol, then look up its community using its node ID.
    for gene_name in ("AKT1", "APOA1"):
        matches = find_gene_nodes(joined, gene_name)
        if len(matches) == 1:
            node_id = matches[0]
            print(f"{gene_name}: community {community_by_node[node_id]}")
        else:
            print(f"{gene_name}: expected one matching node, found {len(matches)}")