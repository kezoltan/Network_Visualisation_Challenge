"""Reusable GraphML filtering; no prompts or implicit exports."""
from collections import Counter
from pathlib import Path
import networkx as nx

INPUT_RELATIVE = Path('data/user_input/example_MASLD_network/MASLD_directed_network.graphml')
_MISSING = object()


def load_network(path):
    return nx.read_graphml(Path(path))


def _records(graph, kind):
    if kind == 'node':
        return graph.nodes(data=True)
    return (graph.edges(keys=True, data=True) if graph.is_multigraph()
            else graph.edges(data=True))


def _inspect(graph, kind):
    defaults = graph.graph.get(f'{kind}_default', {})
    result = {name: Counter() for name in defaults}
    for *_, data in _records(graph, kind):
        for name, value in {**defaults, **data}.items():
            result.setdefault(name, Counter())[value] += 1
    return result


def inspect_node_attributes(graph):
    """Map attribute names to counts of native, effective values."""
    return _inspect(graph, 'node')


def inspect_edge_attributes(graph):
    return _inspect(graph, 'edge')


def filter_nodes_by_degree(graph, min_degree=None, max_degree=None, degree_type='total'):
    """Inclusive bounds on unweighted degree in the supplied graph (one pass)."""
    for bound in (min_degree, max_degree):
        if bound is not None and (type(bound) is not int or bound < 0):
            raise ValueError('Degree bounds must be non-negative integers or None.')
    if min_degree is not None and max_degree is not None and min_degree > max_degree:
        raise ValueError('Minimum degree cannot exceed maximum degree.')
    if degree_type == 'total':
        degrees = graph.degree
    elif degree_type in ('in', 'out') and graph.is_directed():
        degrees = graph.in_degree if degree_type == 'in' else graph.out_degree
    else:
        raise ValueError('Use total, or in/out for a directed graph.')
    keep = [n for n, d in degrees if (min_degree is None or d >= min_degree)
            and (max_degree is None or d <= max_degree)]
    return graph.subgraph(keep).copy()


def _matcher(graph, kind, attribute, values):
    defaults = graph.graph.get(f'{kind}_default', {})
    # A scalar or a collection of allowed scalar values; strings stay intact.
    if not isinstance(values, (list, tuple, set, frozenset)):
        values = [values]
    # Include type in equality so True does not accidentally match 1.
    selected = {(type(v), v) for v in values}
    if not selected:
        raise ValueError('Supply at least one allowed value.')
    available = set(defaults)
    for *_, data in _records(graph, kind):
        available.update(data)
    if attribute not in available:
        raise ValueError(f'Unavailable {kind} attribute {attribute!r}. Available: {sorted(available)}')
    def matches(data):
        value = data.get(attribute, defaults.get(attribute, _MISSING))
        return value is not _MISSING and (type(value), value) in selected
    return matches


def filter_nodes_by_attribute(graph, attribute, values):
    matches = _matcher(graph, 'node', attribute, values)
    return graph.subgraph([n for n, data in graph.nodes(data=True) if matches(data)]).copy()


def filter_nodes_by_type(graph, selected_types, type_attribute):
    """Caller must identify a documented biological type field; no inference."""
    return filter_nodes_by_attribute(graph, type_attribute, selected_types)


def filter_edges_by_attribute(graph, attribute, values, *, keep_isolates=True):
    matches = _matcher(graph, 'edge', attribute, values)
    # Edge tuples include keys for multigraphs, preserving parallel edges.
    keep = [tuple(record[:-1]) for record in _records(graph, 'edge') if matches(record[-1])]
    result = graph.edge_subgraph(keep).copy()
    if keep_isolates:
        result.add_nodes_from(graph.nodes(data=True))
    return result


def filter_edges_by_type(graph, selected_types, type_attribute, *, keep_isolates=True):
    """Caller must identify a documented interaction type field."""
    return filter_edges_by_attribute(graph, type_attribute, selected_types,
                                     keep_isolates=keep_isolates)


def export_network(graph, output_path='filtered_network.graphml', *, input_path):
    """Refuse to overwrite any existing file, including the source."""
    output = Path(output_path)
    if output.resolve() == Path(input_path).resolve():
        raise ValueError('Output must not be the input file.')
    # Exclusive creation also protects existing hard links and other outputs.
    with output.open('xb') as stream:
        nx.write_graphml(graph, stream)
    return output


def print_summary(original, filtered, criteria):
    print(f'Criteria: {criteria}')
    print(f'{"":10}{"Nodes":>10}{"Edges":>10}')
    before = original.number_of_nodes(), original.number_of_edges()
    after = filtered.number_of_nodes(), filtered.number_of_edges()
    for label, counts in [('Original', before), ('Retained', after),
                          ('Removed', tuple(a-b for a,b in zip(before, after)))]:
        print(f'{label:10}{counts[0]:10,}{counts[1]:10,}')
