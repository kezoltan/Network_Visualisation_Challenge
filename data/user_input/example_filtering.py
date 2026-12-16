"""Run from the repository root. Inspect actual GraphML before choosing filters."""
from network_filters import (
    INPUT_RELATIVE, load_network, inspect_node_attributes,
    inspect_edge_attributes, filter_nodes_by_degree, filter_nodes_by_attribute,
    filter_edges_by_attribute, print_summary, export_network,
)


def main():
    graph = load_network(INPUT_RELATIVE)
    print(f'Loaded {graph.number_of_nodes():,} nodes and {graph.number_of_edges():,} edges; directed={graph.is_directed()}')
    for label, inspection in [('Node', inspect_node_attributes(graph)),
                              ('Edge', inspect_edge_attributes(graph))]:
        print(f'\n{label} attributes:')
        for name, counts in inspection.items():
            examples = [(repr(value), type(value).__name__, count)
                        for value, count in counts.most_common(5)]
            print(f'{name}: {sum(counts.values()):,} present (including defaults), '
                  f'{len(counts):,} distinct; examples (value, type, count): {examples}')
    # Illustrative criteria, not biological recommendations.
    filtered = filter_nodes_by_degree(graph, min_degree=2, max_degree=20)
    criteria = ['total degree 2-20 inclusive']
    filtered = filter_nodes_by_attribute(filtered, 'upstream_Fibrosis', True)
    criteria.append('upstream_Fibrosis = True')
    # Only after checking the printed edge metadata, optionally add e.g.:
    # filtered = filter_edges_by_attribute(filtered, 'KEGG', True, keep_isolates=False)
    # criteria.append('KEGG = True; remove isolates')
    print_summary(graph, filtered, criteria)
    # Optional; refuses to overwrite existing files:
    # export_network(filtered, input_path=INPUT_RELATIVE)
    return filtered


if __name__ == '__main__':
    main()
