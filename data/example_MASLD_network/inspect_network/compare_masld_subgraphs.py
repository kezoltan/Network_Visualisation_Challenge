import networkx as nx
from example_MASLD_network.data_format_convert_to_sbml.load_network import load_network


def build_membership_subgraph(graph, membership_flag):
    # Check the field exists so a typo does not produce an empty result.
    if not any(membership_flag in attributes
               for _, attributes in graph.nodes(data=True)):
        raise ValueError(f"Node attribute not found: {membership_flag}")

    # Select nodes whose membership flag is the Boolean value True.
    member_ids = []
    for node_id, attributes in graph.nodes(data=True):
        if attributes.get(membership_flag) is True:
            member_ids.append(node_id)

    # Keep the selected nodes and every global edge between them.
    return graph.subgraph(member_ids).copy()


def get_gene_names(graph):
    # Use gene symbols to compare membership across the two groups.
    return {attributes["name"] for _, attributes in graph.nodes(data=True)}

def join_subgraphs(fibrosis, nas):
    # Both subgraphs use the same node IDs because they came from one GraphML file.
    joined = nx.compose(fibrosis, nas)

    # Record which input contains each node.
    for node_id in joined.nodes():
        if node_id in fibrosis and node_id in nas:
            membership = "shared"
        elif node_id in fibrosis:
            membership = "fibrosis_only"
        else:
            membership = "nas_only"

        joined.nodes[node_id]["comparison_membership"] = membership

    # Check the stored source-to-target pair in each input graph.
    for source_id, target_id, attributes in joined.edges(data=True):
        in_fibrosis = fibrosis.has_edge(source_id, target_id)
        in_nas = nas.has_edge(source_id, target_id)

        if in_fibrosis and in_nas:
            membership = "shared"
        elif in_fibrosis:
            membership = "fibrosis_only"
        else:
            membership = "nas_only"

        attributes["comparison_membership"] = membership

    return joined

if __name__ == "__main__":
    graph = load_network("MASLD_directed_network.graphml")

    fibrosis = build_membership_subgraph(graph, "upstream_Fibrosis")
    nas = build_membership_subgraph(graph, "upstream_NAS")

    fibrosis_genes = get_gene_names(fibrosis)
    nas_genes = get_gene_names(nas)

    shared = fibrosis_genes & nas_genes
    fibrosis_only = fibrosis_genes - nas_genes
    nas_only = nas_genes - fibrosis_genes

    print(f"Upstream fibrosis: {fibrosis.number_of_nodes()} nodes, "
          f"{fibrosis.number_of_edges()} edges")
    print(f"Upstream NAS: {nas.number_of_nodes()} nodes, "
          f"{nas.number_of_edges()} edges")

    # Show counts and a few examples so the output stays readable.
    print(f"\nShared gene symbols: {len(shared)}")
    print("Examples:", sorted(shared)[:5])

    print(f"\nFibrosis-only gene symbols: {len(fibrosis_only)}")
    print("Examples:", sorted(fibrosis_only)[:5])

    print(f"\nNAS-only gene symbols: {len(nas_only)}")
    print("Examples:", sorted(nas_only)[:5])

    # Use a gene we already inspected to check the flags were applied correctly.
    print("\nIL20RA in upstream fibrosis:", "IL20RA" in fibrosis_genes)
    print("IL20RA in upstream NAS:", "IL20RA" in nas_genes)

    # Both subgraphs come from the same GraphML file, so their node IDs agree.
    # Keep (source, target) in that order to compare stored directed edges.
    fibrosis_edges = set(fibrosis.edges())
    nas_edges = set(nas.edges())

    shared_edges = fibrosis_edges & nas_edges
    fibrosis_only_edges = fibrosis_edges - nas_edges
    nas_only_edges = nas_edges - fibrosis_edges

    print(f"\nShared stored edges: {len(shared_edges):,}")
    print(f"Fibrosis-only stored edges: {len(fibrosis_only_edges):,}")
    print(f"NAS-only stored edges: {len(nas_only_edges):,}")

    joined = join_subgraphs(fibrosis, nas)

    print(f"\nJoined graph: {joined.number_of_nodes():,} nodes, "
          f"{joined.number_of_edges():,} edges")

    # Check one known fibrosis-only gene and one known shared gene.
    for gene_name in ("IL20RA", "APOA1"):
        for _, attributes in joined.nodes(data=True):
            if attributes["name"] == gene_name:
                print(f"{gene_name}: {attributes['comparison_membership']}")
                