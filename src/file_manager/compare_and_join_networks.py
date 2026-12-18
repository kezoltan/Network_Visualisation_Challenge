from pathlib import Path

import networkx as nx


def compare_and_join_networks(
    network_a: nx.Graph,
    network_b: nx.Graph,
) -> tuple[nx.Graph, set, set]:
    """Compare two networks, join them, and mark their shared elements.

    Nodes are matched by node ID. Edges are matched by their endpoints; for
    undirected networks, endpoint order does not matter. The merged graph uses
    a directed graph if either input is directed.

    Parameters
    ----------
    network_a : networkx.Graph
        The first network to compare and join.
    network_b : networkx.Graph
        The second network to compare and join.

    Returns
    -------
    tuple
        A tuple containing:
        - merged_network (networkx.Graph): The joined network. Each node and
          edge has ``overlap`` and ``source_networks`` attributes.
        - overlapping_nodes (set): Node IDs present in both input networks.
        - overlapping_edges (set): Edges present in both input networks,
          represented as ``(source, target)`` pairs.
    """
    if not isinstance(network_a, (nx.Graph, nx.DiGraph)):
        raise TypeError("network_a must be a NetworkX Graph or DiGraph.")
    if not isinstance(network_b, (nx.Graph, nx.DiGraph)):
        raise TypeError("network_b must be a NetworkX Graph or DiGraph.")

    is_directed = network_a.is_directed() or network_b.is_directed()
    merged_network = nx.DiGraph() if is_directed else nx.Graph()

    # Record each input graph's node and edge data.
    node_sources = {}
    edge_sources = {}

    for source_name, network in (("A", network_a), ("B", network_b)):
        for node, attributes in network.nodes(data=True):
            node_sources.setdefault(node, []).append((source_name, attributes))

        for source, target, attributes in network.edges(data=True):
            edge_key = _edge_key(source, target, is_directed)
            edge_sources.setdefault(edge_key, []).append(
                (source_name, source, target, attributes)
            )

    # Add nodes, combining attributes where possible and preserving provenance.
    for node, entries in node_sources.items():
        combined_attributes = {}
        for _, attributes in entries:
            combined_attributes.update(attributes)

        combined_attributes["overlap"] = len(entries) > 1
        combined_attributes["source_networks"] = ",".join(
            source_name for source_name, _ in entries
        )
        merged_network.add_node(node, **combined_attributes)

    # Add edges, combining attributes and recording their provenance.
    for entries in edge_sources.values():
        _, source, target, _ = entries[0]
        combined_attributes = {}
        for _, _, _, attributes in entries:
            combined_attributes.update(attributes)

        combined_attributes["overlap"] = len(entries) > 1
        combined_attributes["source_networks"] = ",".join(
            source_name for source_name, _, _, _ in entries
        )
        merged_network.add_edge(source, target, **combined_attributes)

    overlapping_nodes = {
        node for node, entries in node_sources.items() if len(entries) > 1
    }
    overlapping_edges = {
        key for key, entries in edge_sources.items() if len(entries) > 1
    }

    return merged_network, overlapping_nodes, overlapping_edges


def _edge_key(source, target, is_directed):
    """Return a consistent key for comparing an edge's endpoints.

    Parameters
    ----------
    source : object
        The source node ID.
    target : object
        The target node ID.
    is_directed : bool
        Whether edge direction must be preserved.

    Returns
    -------
    tuple
        An endpoint pair used as the edge comparison key.
    """
    if is_directed:
        return source, target

    # Node IDs in NetworkX graphs are expected to be hashable. Sorting by repr
    # avoids requiring different node ID types to be directly comparable.
    return tuple(sorted((source, target), key=repr))

def compare_user_input_networks():
    """Load and compare two GraphML networks from the user input directory.

    Returns
    -------
    tuple
        The merged network, overlapping node IDs, and overlapping edge pairs.
    """
    project_root = Path(__file__).resolve().parents[2]
    input_directory = (
        project_root / "data" / "user_input" / "networks_to_be_compared"
    )

    network_files = sorted(input_directory.glob("*.graphml"))

    if len(network_files) != 2:
        raise ValueError(
            f"Expected exactly two .graphml files in {input_directory}, "
            f"but found {len(network_files)}."
        )

    network_a = nx.read_graphml(network_files[0])
    network_b = nx.read_graphml(network_files[1])

    merged_network, overlapping_nodes, overlapping_edges = (
        compare_and_join_networks(network_a, network_b)
    )

    output_directory = project_root / "results" / "merged_network"
    output_directory.mkdir(parents=True, exist_ok=True)

    output_path = output_directory / "merged_network.graphml"
    nx.write_graphml(merged_network, output_path)

    print(f"Compared {len(network_files)} networks.")
    print(
        f"Merged network: {merged_network.number_of_nodes()} nodes, "
        f"{merged_network.number_of_edges()} edges."
    )
    print(
        f"Overlapping nodes: {len(overlapping_nodes)}; "
        f"overlapping edges: {len(overlapping_edges)}."
    )
    print(f"Saved merged network to: {output_path}")

    return merged_network, overlapping_nodes, overlapping_edges


if __name__ == "__main__":
    compare_user_input_networks()