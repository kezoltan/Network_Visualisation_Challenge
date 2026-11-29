from example_MASLD_network.data_format_convert_to_sbml.load_network import find_gene_nodes, load_network


def get_neighbour_names(graph, gene_name):
    # Find the selected gene's internal node ID in this particular file.
    matches = find_gene_nodes(graph, gene_name)
    if len(matches) != 1:
        raise ValueError(f"Expected one node for {gene_name}, found {len(matches)}.")

    node_id = matches[0]

    # In a directed graph, neighbours() gives the outgoing neighbours.
    # Include predecessors too so incoming connections are counted.
    neighbour_ids = set(graph.neighbors(node_id))
    if graph.is_directed():
        neighbour_ids.update(graph.predecessors(node_id))

    # Exclude the selected gene if it has an edge to itself.
    neighbour_ids.discard(node_id)

    # Compare gene names across files because internal node IDs can differ.
    return {graph.nodes[neighbour_id]["name"] for neighbour_id in neighbour_ids}

def get_pair_labels(graph, gene_name, neighbour_name):
    # Find the IDs in this file because the same genes can have different IDs in another file.
    gene_id, = find_gene_nodes(graph, gene_name)
    neighbour_id, = find_gene_nodes(graph, neighbour_name)

    # Check both stored orientations in the directed export.
    pairs = [(gene_id, neighbour_id)]
    if graph.is_directed():
        pairs.append((neighbour_id, gene_id))

    labels = set()
    for source_id, target_id in pairs:
        attributes = graph.get_edge_data(source_id, target_id)
        if attributes is not None:
            labels.add(attributes.get("OmniPath", "NA"))

    return labels


if __name__ == "__main__":
    file_a = "MASLD_directed_network.graphml"
    file_b = "MASLD_example_sbml.graphml"

    graph_a = load_network(file_a)
    graph_b = load_network(file_b)

    gene_name = input("Enter a gene symbol: ").strip().upper()

    try:
        neighbours_a = get_neighbour_names(graph_a, gene_name)
        neighbours_b = get_neighbour_names(graph_b, gene_name)
    except ValueError as error:
        raise SystemExit(str(error))

    # Sort the names so the printed results are easy to compare between runs.
    print("Network A:", file_a)
    print("Network B:", file_b)
    print("Shared neighbours:", sorted(neighbours_a & neighbours_b))
    print("Only in A:", sorted(neighbours_a - neighbours_b))
    print("Only in B:", sorted(neighbours_b - neighbours_a))
    # Compare the OmniPath labels for each shared neighbour.
    print("\nOmniPath labels for shared neighbours:")
    for neighbour_name in sorted(neighbours_a & neighbours_b):
        labels_a = get_pair_labels(graph_a, gene_name, neighbour_name)
        labels_b = get_pair_labels(graph_b, gene_name, neighbour_name)
        print(f"{neighbour_name}: A = {sorted(labels_a)} | B = {sorted(labels_b)}")