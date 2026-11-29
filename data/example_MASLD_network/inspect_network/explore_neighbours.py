from example_MASLD_network.data_format_convert_to_sbml.load_network import find_gene_nodes, load_network


def show_neighbours(graph, gene_name):
    matching_ids = find_gene_nodes(graph, gene_name)

    if len(matching_ids) != 1:
        print(f"Expected one node for {gene_name}, found {len(matching_ids)}.")
        return

    node_id = matching_ids[0]

    print(f"\nIncoming edges for {gene_name}")
    for source_id, _, attributes in graph.in_edges(node_id, data=True):
        source_gene = graph.nodes[source_id]["name"]
        label = attributes.get("OmniPath", "NA")
        print(f"{source_gene} -> {gene_name} [{label}]")

    print(f"\nOutgoing edges for {gene_name}")
    for _, target_id, attributes in graph.out_edges(node_id, data=True):
        target_gene = graph.nodes[target_id]["name"]
        label = attributes.get("OmniPath", "NA")
        print(f"{gene_name} -> {target_gene} [{label}]")


if __name__ == "__main__":
    graph = load_network("MASLD_directed_network.graphml")
    gene_name = input("Enter a gene symbol: ").strip().upper()
    show_neighbours(graph, gene_name)