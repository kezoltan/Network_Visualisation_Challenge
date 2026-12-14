"""
filter_nodes.py
===============

Filter an existing biological network (GraphML) by node type, using NetworkX.

Workflow
--------
GraphML file -> NetworkX graph -> identify available node types ->
user selects node types -> filter -> filtered NetworkX graph -> export GraphML

Nothing is inferred or added: the filtered graph only contains the selected
nodes and the edges that already existed between them.

INPUT   data/example_MASLD_network/MASLD_directed_network.graphml
        (relative to the repository root, Network_Visualisation_Challenge)
OUTPUT  filtered_network.graphml in the repository root
        (the input file is never modified or overwritten)

The script may live in the repository root or in the data/ folder. It finds the
repository root by walking up from its own location (and from the current
working directory) until it finds the input file.

Requirements:  pip install networkx

Usage
-----
    python filter_nodes.py                        # interactive
    python filter_nodes.py --inspect              # only show node attributes, then exit
    python filter_nodes.py --types "A,B"          # non-interactive selection
    python filter_nodes.py --attribute NAME       # force the node type attribute

Using it from another module:
    from filter_nodes import filter_graph_by_node_type
    filtered = filter_graph_by_node_type(graph, ["some type"], "attribute_name")

How the node type attribute is found: nothing is hardcoded. The script reads
every node attribute from the file and looks for categorical ones (a few
distinct values shared by many nodes). If exactly one qualifies it is used; if
several qualify, an attribute whose name suggests a type (type, class,
category, ...) is preferred; otherwise you are asked to choose.
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

import networkx as nx

# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------
REPO_NAME = "Network_Visualisation_Challenge"
INPUT_RELATIVE = Path("data") / "example_MASLD_network" / "MASLD_directed_network.graphml"
OUTPUT_NAME = "filtered_network.graphml"

# Substrings that make an attribute NAME look like a type. Only used to break
# ties between attributes whose VALUES already look categorical.
TYPE_NAME_HINTS = ("type", "kind", "class", "categor", "group", "role")

# Label for nodes that do not have the type attribute at all.
MISSING_LABEL = "(no value)"


# ==========================================================================
# Paths
# ==========================================================================
def find_repo_root():
    """Locate the repository root, wherever the script is located or run from."""
    script_dir = Path(__file__).resolve().parent
    starts = [script_dir, Path.cwd().resolve()]

    # 1) The first folder (going upwards) that contains the input file.
    for start in starts:
        for folder in (start, *start.parents):
            if (folder / INPUT_RELATIVE).is_file():
                return folder
    # 2) A folder named like the repository.
    for start in starts:
        for folder in (start, *start.parents):
            if folder.name == REPO_NAME:
                return folder
    # 3) Best guess: if the script sits in data/, the root is one level up.
    return script_dir.parent if script_dir.name.lower() == "data" else script_dir


# ==========================================================================
# Core logic (no printing, no prompts, no file writing)
# ==========================================================================
def load_graph(path):
    """Load an existing GraphML file into a NetworkX graph."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")
    try:
        return nx.read_graphml(path)
    except Exception as exc:  # malformed XML, unsupported GraphML, ...
        raise ValueError(f"Could not read '{path.name}' as GraphML: {exc}") from exc


def inspect_node_attributes(graph):
    """Return {attribute name: Counter(value as text -> number of nodes)}."""
    attribute_values = {}
    for _, node_data in graph.nodes(data=True):
        for name, value in node_data.items():
            attribute_values.setdefault(name, Counter())[str(value)] += 1
    return attribute_values


def find_type_attribute_candidates(graph, attribute_values=None):
    """List node attributes that look like a node type, best candidates first.

    An attribute qualifies if it has a small number of distinct values that are
    shared by several nodes (so IDs, labels and numeric scores are excluded), or
    if its name contains a type-like word.
    """
    if attribute_values is None:
        attribute_values = inspect_node_attributes(graph)
    node_count = graph.number_of_nodes()
    max_distinct = min(50, max(2, node_count // 2))

    candidates = []
    for name, value_counts in attribute_values.items():
        name_looks_like_type = any(hint in name.lower() for hint in TYPE_NAME_HINTS)
        looks_categorical = 2 <= len(value_counts) <= max_distinct
        if looks_categorical or name_looks_like_type:
            candidates.append((name, name_looks_like_type, looks_categorical))

    # Categorical AND type-like name first, then type-like name, then the rest.
    candidates.sort(key=lambda c: (not (c[1] and c[2]), not c[1]))
    return [name for name, _, _ in candidates]


def resolve_type_attribute(graph, forced_attribute=None, choose_among=None):
    """Decide which node attribute holds the node type.

    forced_attribute: use this attribute (must exist on at least one node).
    choose_among:     optional callback(list_of_candidates) -> name, used only
                      when several candidates remain. Without it, ambiguity
                      raises ValueError.
    """
    attribute_values = inspect_node_attributes(graph)

    if forced_attribute is not None:
        if forced_attribute not in attribute_values:
            raise ValueError(
                f"Attribute '{forced_attribute}' does not exist on any node. "
                f"Available attributes: {', '.join(attribute_values) or '(none)'}"
            )
        return forced_attribute

    if not attribute_values:
        raise ValueError("The nodes in this network have no attributes, so there is "
                         "no node type information to filter on.")

    candidates = find_type_attribute_candidates(graph, attribute_values)
    if not candidates:
        raise ValueError(
            "No node attribute looks like a node type. "
            f"Available attributes: {', '.join(attribute_values)}. "
            "Re-run with --attribute NAME to choose one."
        )
    if len(candidates) == 1:
        return candidates[0]

    # Several candidates: if only one has a type-like name AND categorical values,
    # it is the clear winner; otherwise ask.
    top = [c for c in candidates
           if any(h in c.lower() for h in TYPE_NAME_HINTS)
           and 2 <= len(attribute_values[c]) <= min(50, max(2, graph.number_of_nodes() // 2))]
    if len(top) == 1:
        return top[0]
    if choose_among is not None:
        return choose_among(candidates)
    raise ValueError("Several attributes could hold the node type: "
                     f"{', '.join(candidates)}. Specify one with --attribute NAME.")


def node_type_of(node_data, type_attribute):
    """Node type of one node, as text (MISSING_LABEL if the attribute is absent)."""
    return str(node_data[type_attribute]) if type_attribute in node_data else MISSING_LABEL


def count_node_types(graph, type_attribute):
    """Return a Counter: node type -> number of nodes of that type."""
    return Counter(node_type_of(data, type_attribute) for _, data in graph.nodes(data=True))


def filter_graph_by_node_type(graph, selected_types, type_attribute=None):
    """Return a NEW graph containing only nodes of the selected types.

    graph:          the NetworkX graph (left unchanged).
    selected_types: iterable of node type values to keep.
    type_attribute: node attribute holding the type. If None it is detected
                    automatically (ValueError if it cannot be decided).

    Edges are kept only when both endpoints are kept; edge direction, edge
    attributes and node attributes are preserved. No edges are added.
    """
    if type_attribute is None:
        type_attribute = resolve_type_attribute(graph)

    selected = {str(t) for t in selected_types}
    available = set(count_node_types(graph, type_attribute))
    unknown = selected - available
    if unknown:
        raise ValueError(f"Unknown node type(s): {', '.join(sorted(unknown))}. "
                         f"Available: {', '.join(sorted(available))}")

    nodes_to_keep = [node for node, data in graph.nodes(data=True)
                     if node_type_of(data, type_attribute) in selected]
    # subgraph() drops edges with a removed endpoint; copy() makes it independent
    # of the original graph while keeping node/edge attributes and direction.
    return graph.subgraph(nodes_to_keep).copy()


def export_graph(graph, output_path, input_path=None):
    """Write a graph to GraphML, refusing to overwrite the input file."""
    output_path = Path(output_path)
    if input_path is not None and output_path.resolve() == Path(input_path).resolve():
        raise ValueError("The output path is the same as the input file; refusing to overwrite it.")
    try:
        nx.write_graphml(graph, output_path)
    except (nx.NetworkXError, OSError) as exc:
        raise OSError(f"Could not write '{output_path.name}': {exc}") from exc


# ==========================================================================
# User interaction (terminal)
# ==========================================================================
def print_attribute_overview(graph, attribute_values):
    """Show every node attribute found in the file."""
    print(f"\nNode attributes found ({graph.number_of_nodes()} nodes):")
    if not attribute_values:
        print("  (none)")
    for name, value_counts in attribute_values.items():
        examples = ", ".join(value for value, _ in value_counts.most_common(3))
        if len(value_counts) > 3:
            examples += ", ..."
        print(f"  - {name}: on {sum(value_counts.values())} nodes, "
              f"{len(value_counts)} distinct value(s), e.g. {examples}")


def ask_for_attribute(candidates):
    """Ask the user which candidate attribute is the node type."""
    print("\nSeveral attributes could hold the node type:")
    for number, name in enumerate(candidates, start=1):
        print(f"  {number}. {name}")
    answer = input("Which one is the node type? (number or name) ").strip()
    if answer.isdigit() and 1 <= int(answer) <= len(candidates):
        return candidates[int(answer) - 1]
    for name in candidates:
        if name.lower() == answer.lower():
            return name
    raise ValueError(f"'{answer}' is not one of: {', '.join(candidates)}")


def parse_selection(text, available_types):
    """Turn '1,3', 'name1, name2' or 'all' into a list of node types."""
    text = text.strip()
    if not text:
        raise ValueError("No selection entered.")
    if text.lower() == "all":
        return list(available_types)

    by_lowercase = {t.lower(): t for t in available_types}
    if text.lower() in by_lowercase:  # one name, which may itself contain commas
        return [by_lowercase[text.lower()]]

    chosen, invalid = [], []
    for token in (part.strip() for part in text.split(",")):
        if not token:
            continue
        if token.isdigit() and 1 <= int(token) <= len(available_types):
            value = available_types[int(token) - 1]
        elif token.lower() in by_lowercase:
            value = by_lowercase[token.lower()]
        else:
            invalid.append(token)
            continue
        if value not in chosen:
            chosen.append(value)
    if invalid:
        raise ValueError(f"Not a valid node type: {', '.join(invalid)}.")
    if not chosen:
        raise ValueError("No selection entered.")
    return chosen


def get_user_selection(type_counts, preset=None):
    """Display the node types with counts and return the ones to keep.

    preset: comma-separated text from --types; if given there is no prompt and
            an invalid value raises ValueError.
    """
    available_types = sorted(type_counts, key=lambda t: (-type_counts[t], t))
    print("\nAvailable node types:")
    for number, node_type in enumerate(available_types, start=1):
        print(f"  {number}. {node_type}  ({type_counts[node_type]} nodes)")

    if preset is not None:
        return parse_selection(preset, available_types)

    print("\nChoose the types to KEEP: numbers or names separated by commas, "
          "or 'all'. Type 'q' to quit.")
    while True:
        answer = input("Node types to keep: ")
        if answer.strip().lower() in ("q", "quit", "exit"):
            raise KeyboardInterrupt
        try:
            return parse_selection(answer, available_types)
        except ValueError as exc:
            print(f"  {exc} Please try again.")


def print_summary(original, filtered, type_attribute, selected_types):
    """Print node and edge counts before and after filtering."""
    kind = "directed" if original.is_directed() else "undirected"
    if original.is_multigraph():
        kind += " multigraph"
    print(f"\nSummary ({kind} network, node type attribute: '{type_attribute}')")
    print(f"  Selected types: {', '.join(selected_types)}")
    print(f"  {'':8}{'nodes':>10}{'edges':>10}")
    print(f"  {'before':8}{original.number_of_nodes():>10}{original.number_of_edges():>10}")
    print(f"  {'after':8}{filtered.number_of_nodes():>10}{filtered.number_of_edges():>10}")
    print(f"  removed {original.number_of_nodes() - filtered.number_of_nodes()} nodes and "
          f"{original.number_of_edges() - filtered.number_of_edges()} edges")
    if filtered.number_of_nodes() == 0:
        print("  Warning: no nodes remain after filtering.")
    elif filtered.number_of_edges() == 0:
        print("  Note: no edges remain (no existing edges connect the selected nodes).")


# ==========================================================================
# Entry point
# ==========================================================================
def parse_arguments():
    parser = argparse.ArgumentParser(description="Filter a GraphML network by node type.")
    parser.add_argument("--attribute", help="node attribute holding the node type "
                                            "(detected automatically if omitted)")
    parser.add_argument("--types", help="comma-separated node types to keep "
                                        "(skips the interactive prompt)")
    parser.add_argument("--inspect", action="store_true",
                        help="only list node attributes and node types, then exit")
    return parser.parse_args()


def main():
    args = parse_arguments()
    repo_root = find_repo_root()
    input_path = repo_root / INPUT_RELATIVE
    output_path = repo_root / OUTPUT_NAME

    try:
        print(f"Repository root: {repo_root}")
        print(f"Reading: {input_path}")
        graph = load_graph(input_path)
        print(f"Loaded {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")

        attribute_values = inspect_node_attributes(graph)
        print_attribute_overview(graph, attribute_values)

        type_attribute = resolve_type_attribute(graph, args.attribute, ask_for_attribute)
        print(f"\nUsing '{type_attribute}' as the node type attribute.")
        type_counts = count_node_types(graph, type_attribute)

        if args.inspect:
            print("\nNode types:")
            for node_type, count in type_counts.most_common():
                print(f"  {node_type}: {count} nodes")
            return

        selected_types = get_user_selection(type_counts, args.types)
        print(f"\nYou selected: {', '.join(selected_types)}")

        filtered_graph = filter_graph_by_node_type(graph, selected_types, type_attribute)
        print_summary(graph, filtered_graph, type_attribute, selected_types)

        export_graph(filtered_graph, output_path, input_path)
        print(f"\nSaved filtered network to: {output_path}")

    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
