
"""
Generic network filtering using NetworkX.

Supports:
- Directed and undirected graphs
- Multigraphs and directed multigraphs
- Node degree filtering
- Node attribute and type filtering
- Edge attribute and type filtering
- Numerical ranges
- Missing metadata
- Sequential filtering
- Optional GraphML export
"""

import argparse
import math
from collections import Counter
from copy import deepcopy
from pathlib import Path

import networkx as nx


# ==========================================================
# SETTINGS
# ==========================================================

REPO_NAME = "Network_Visualisation_Challenge"

INPUT_RELATIVE = Path(
    "data/user_input/example_MASLD_network/"
    "MASLD_directed_network.graphml"
)

OUTPUT_NAME = "filtered_network.graphml"

_MISSING = object()


# ==========================================================
# FILE HANDLING
# ==========================================================

def find_repo_root():
    """Locate the repository root."""

    for start in (
        Path(__file__).resolve().parent,
        Path.cwd()
    ):
        for folder in (start, *start.parents):

            if (
                folder.name == REPO_NAME
                or (folder / INPUT_RELATIVE).is_file()
            ):
                return folder

    return Path.cwd()


def load_network(path):
    """Load any compatible GraphML network."""

    return nx.read_graphml(Path(path))


# ==========================================================
# INTERNAL HELPER FUNCTIONS
# ==========================================================

def _records(graph, kind):
    """Return node or edge records, including attributes."""

    if kind == "node":
        return graph.nodes(data=True)

    if graph.is_multigraph():
        return graph.edges(keys=True, data=True)

    return graph.edges(data=True)


def _defaults(graph, kind):
    """Retrieve default GraphML attribute values."""

    return graph.graph.get(f"{kind}_default", {})


def _key(value):
    """Preserve the distinction between different data types."""

    return type(value), value


def _missing(value):
    """Identify missing attribute values."""

    return (
        value is _MISSING
        or value is None
        or (
            isinstance(value, float)
            and math.isnan(value)
        )
    )


def _numeric(value):
    """Identify numerical values, excluding Booleans."""

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
    )


def _copy_graph(view):
    """Create an independent graph structure."""

    result = view.copy()

    # Copy nested graph-level metadata independently.
    result.graph.update(deepcopy(view.graph))

    return result


# ==========================================================
# ATTRIBUTE INSPECTION
# ==========================================================

def _inspect(graph, kind):
    """
    Identify available attributes, data types, values,
    numerical ranges and missing information.
    """

    defaults = _defaults(graph, kind)

    if kind == "node":
        total = graph.number_of_nodes()
    else:
        total = graph.number_of_edges()

    counts = {
        name: Counter()
        for name in defaults
    }

    explicit = Counter()

    for *_, data in _records(graph, kind):

        explicit.update(data.keys())

        # Explicit values override GraphML defaults.
        attributes = {**defaults, **data}

        for name, value in attributes.items():

            counts.setdefault(name, Counter())

            if not _missing(value):
                counts[name][_key(value)] += 1

    result = {}

    for name, frequencies in counts.items():

        types = {
            value_type.__name__
            for value_type, _ in frequencies
        }

        numbers = [
            value
            for _, value in frequencies
            if _numeric(value)
        ]

        present = sum(frequencies.values())

        if not types:
            category = "missing"

        elif types == {"bool"}:
            category = "boolean"

        elif types <= {"int", "float"}:
            category = "numeric"

        elif types == {"str"}:
            category = "categorical"

        else:
            category = "mixed"

        result[name] = {
            "kind": category,
            "types": sorted(types),
            "values": frequencies,
            "present": present,
            "missing": total - present,
            "explicit": explicit[name],
            "minimum": min(numbers, default=None),
            "maximum": max(numbers, default=None)
        }

    return result


def inspect_node_attributes(graph):
    """Inspect all available node attributes."""

    return _inspect(graph, "node")


def inspect_edge_attributes(graph):
    """Inspect all available edge attributes."""

    return _inspect(graph, "edge")


# ==========================================================
# NODE DEGREE FILTERING
# ==========================================================

def filter_nodes_by_degree(
    graph,
    min_degree=None,
    max_degree=None,
    degree_type="total"
):
    """
    Filter nodes using their degree in the supplied graph.

    Degree thresholds are inclusive.
    Degree is calculated before removing nodes.
    """

    # Validate degree thresholds.
    for bound in (min_degree, max_degree):

        if bound is not None and (
            type(bound) is not int or bound < 0
        ):
            raise ValueError(
                "Degree bounds must be non-negative integers."
            )

    if (
        min_degree is not None
        and max_degree is not None
        and min_degree > max_degree
    ):
        raise ValueError(
            "Minimum degree cannot exceed maximum degree."
        )

    # Select the appropriate degree calculation.
    if degree_type == "total":
        degrees = graph.degree

    elif graph.is_directed() and degree_type in ("in", "out"):

        if degree_type == "in":
            degrees = graph.in_degree
        else:
            degrees = graph.out_degree

    else:
        raise ValueError(
            "Use total degree, or in/out for directed graphs."
        )

    # Identify nodes satisfying the degree criteria.
    nodes_to_keep = [
        node
        for node, degree in degrees
        if (
            min_degree is None
            or degree >= min_degree
        )
        and (
            max_degree is None
            or degree <= max_degree
        )
    ]

    return _copy_graph(
        graph.subgraph(nodes_to_keep)
    )


# ==========================================================
# GENERIC ATTRIBUTE MATCHING
# ==========================================================

def _matcher(
    graph,
    kind,
    attribute,
    values=None,
    *,
    min_value=None,
    max_value=None,
    missing="exclude",
    missing_values=(),
    separator=None
):
    """
    Create a matching function for node or edge attributes.

    Supports:
    - Exact values
    - Multiple selected values
    - Boolean values
    - Numerical ranges
    - Missing values
    - Combined text classifications
    """

    defaults = _defaults(graph, kind)

    # Discover available attributes dynamically.
    available = set(defaults)

    for *_, data in _records(graph, kind):
        available.update(data)

    if attribute not in available:

        raise ValueError(
            f"Unavailable {kind} attribute: {attribute!r}. "
            f"Available attributes: {sorted(available)}"
        )

    # Validate missing-value policy.
    if missing not in ("exclude", "include", "only"):

        raise ValueError(
            "Missing policy must be exclude, include or only."
        )

    # Validate optional separator.
    if separator is not None and (
        not isinstance(separator, str)
        or not separator
    ):
        raise ValueError(
            "Separator must be a nonempty string."
        )

    def as_keys(items):

        if items is None:
            return set()

        if isinstance(items, (str, int, float, bool)):
            items = [items]

        return {
            _key(value)
            for value in items
        }

    selected = as_keys(values)
    absent = as_keys(missing_values)

    ranged = (
        min_value is not None
        or max_value is not None
    )

    if values is not None and not selected:

        raise ValueError(
            "Select at least one value."
        )

    if ranged and values is not None:

        raise ValueError(
            "Choose exact values or a numerical range, not both."
        )

    if separator is not None and (
        ranged
        or any(t is not str for t, _ in selected)
    ):
        raise ValueError(
            "A separator is only for text value matching."
        )

    # Validate numerical bounds.
    for bound in (min_value, max_value):

        if bound is not None and (
            not _numeric(bound)
            or _missing(bound)
        ):
            raise ValueError(
                "Range bounds must be valid numerical values."
            )

    if (
        min_value is not None
        and max_value is not None
        and min_value > max_value
    ):
        raise ValueError(
            "Minimum value cannot exceed maximum value."
        )

    if not selected and not ranged and missing != "only":

        raise ValueError(
            "Supply values, a range or missing='only'."
        )

    def matches(data):

        value = data.get(
            attribute,
            defaults.get(attribute, _MISSING)
        )

        # Handle missing information explicitly.
        if _missing(value) or _key(value) in absent:

            return missing in ("include", "only")

        if missing == "only":
            return False

        # Numerical range matching.
        if ranged:

            return (
                _numeric(value)
                and (
                    min_value is None
                    or value >= min_value
                )
                and (
                    max_value is None
                    or value <= max_value
                )
            )

        # Optional matching of combined classifications.
        if separator is not None and isinstance(value, str):

            return any(
                _key(part.strip()) in selected
                for part in value.split(separator)
            )

        # Exact, type-aware value matching.
        return _key(value) in selected

    return matches


# ==========================================================
# NODE ATTRIBUTE FILTERING
# ==========================================================

def filter_nodes_by_attribute(
    graph,
    attribute,
    values=None,
    *,
    min_value=None,
    max_value=None,
    missing="exclude",
    missing_values=()
):
    """Retain nodes satisfying the selected attribute criteria."""

    matches = _matcher(
        graph,
        "node",
        attribute,
        values,
        min_value=min_value,
        max_value=max_value,
        missing=missing,
        missing_values=missing_values
    )

    nodes_to_keep = [
        node
        for node, data in graph.nodes(data=True)
        if matches(data)
    ]

    return _copy_graph(
        graph.subgraph(nodes_to_keep)
    )


# ==========================================================
# NODE TYPE FILTERING
# ==========================================================

def filter_nodes_by_type(
    graph,
    selected_types,
    type_attribute,
    **kwargs
):
    """
    Filter nodes using an explicitly selected type attribute.

    No biological classifications are inferred automatically.
    """

    return filter_nodes_by_attribute(
        graph,
        type_attribute,
        selected_types,
        **kwargs
    )


# ==========================================================
# EDGE ATTRIBUTE FILTERING
# ==========================================================

def filter_edges_by_attribute(
    graph,
    attribute,
    values=None,
    *,
    min_value=None,
    max_value=None,
    missing="exclude",
    missing_values=(),
    keep_isolates=True,
    separator=None
):
    """
    Retain edges satisfying the selected attribute criteria.

    Supports ordinary graphs and multigraphs.
    """

    matches = _matcher(
        graph,
        "edge",
        attribute,
        values,
        min_value=min_value,
        max_value=max_value,
        missing=missing,
        missing_values=missing_values,
        separator=separator
    )

    edges_to_keep = [
        tuple(record[:-1])
        for record in _records(graph, "edge")
        if matches(record[-1])
    ]

    filtered_graph = _copy_graph(
        graph.edge_subgraph(edges_to_keep)
    )

    # Restore isolated nodes if requested.
    if keep_isolates:

        filtered_graph.add_nodes_from(
            graph.nodes(data=True)
        )

    return filtered_graph


# ==========================================================
# EDGE TYPE FILTERING
# ==========================================================

def filter_edges_by_type(
    graph,
    selected_types,
    type_attribute,
    **kwargs
):
    """
    Filter edges using an explicitly selected type attribute.

    No interaction classifications are inferred automatically.
    """

    return filter_edges_by_attribute(
        graph,
        type_attribute,
        selected_types,
        **kwargs
    )


# ==========================================================
# GRAPHML EXPORT
# ==========================================================

def export_network(
    graph,
    output_path=OUTPUT_NAME,
    *,
    input_path
):
    """Export a filtered graph without overwriting existing files."""

    output = Path(output_path)

    if output.resolve() == Path(input_path).resolve():

        raise ValueError(
            "Output path must not be the original input file."
        )

    # Exclusive creation prevents accidental overwriting.
    with output.open("xb") as stream:

        try:
            nx.write_graphml(graph, stream)

        except Exception:

            # Remove an incomplete export if writing fails.
            stream.close()
            output.unlink()
            raise

    return output


# ==========================================================
# DISPLAY RESULTS
# ==========================================================

def print_summary(original, filtered, criteria):
    """Display original, retained and removed network counts."""

    print("\n--- FILTERING RESULTS ---")

    print("Criteria:", criteria)

    print(f'{"":10}{"Nodes":>10}{"Edges":>10}')

    before = (
        original.number_of_nodes(),
        original.number_of_edges()
    )

    after = (
        filtered.number_of_nodes(),
        filtered.number_of_edges()
    )

    removed = (
        before[0] - after[0],
        before[1] - after[1]
    )

    for label, counts in [
        ("Original", before),
        ("Retained", after),
        ("Removed", removed)
    ]:

        print(
            f"{label:10}"
            f"{counts[0]:10,}"
            f"{counts[1]:10,}"
        )


def print_attributes(attributes):
    """Display detected attribute information."""

    if not attributes:
        print("No available attributes.")

    for name, info in attributes.items():

        examples = [
            (value, count)
            for (_, value), count
            in info["values"].most_common(5)
        ]

        print(f"\nAttribute: {name}")
        print("  Category:", info["kind"])
        print("  Data types:", info["types"])
        print("  Present:", info["present"])
        print("  Missing:", info["missing"])
        print("  Distinct values:", len(info["values"]))
        print("  Example values:", examples)

        if info["minimum"] is not None:

            print(
                "  Numerical range:",
                info["minimum"],
                "to",
                info["maximum"]
            )


# ==========================================================
# USER INTERACTION
# ==========================================================

def _bound(prompt, convert):
    """Read an optional numerical bound."""

    text = input(prompt).strip()

    return convert(text) if text else None



def _choose_attribute(graph, kind):
    """
    Allow users to select an available node or edge attribute
    and specify filtering criteria.

    Attribute names and values are detected dynamically.
    """

    attributes = _inspect(graph, kind)

    if not attributes:
        raise ValueError(
            f"No {kind} attributes are available."
        )

    # Display available attributes as numbered options.
    attribute_names = sorted(attributes)

    print(f"\n--- AVAILABLE {kind.upper()} ATTRIBUTES ---")

    for number, name in enumerate(attribute_names, start=1):

        info = attributes[name]

        print(
            f"{number}. {name} "
            f"({info['kind']}, "
            f"{len(info['values'])} distinct values, "
            f"{info['missing']} missing)"
        )

    print("0. Return to main menu")

    # Select an attribute by number.
    choice = int(input("\nSelect attribute number: "))

    if choice == 0:
        return graph, None

    if not 1 <= choice <= len(attribute_names):
        raise ValueError("Invalid attribute number.")

    name = attribute_names[choice - 1]
    info = attributes[name]

    print(f"\nSelected attribute: {name}")
    print("Attribute category:", info["kind"])
    print("Data types:", ", ".join(info["types"]))
    print("Present values:", info["present"])
    print("Missing values:", info["missing"])

    # Display numerical range when available.
    if info["minimum"] is not None:

        print(
            "Available numerical range:",
            info["minimum"],
            "to",
            info["maximum"]
        )

    # Handle missing metadata.
    missing = input(
        "\nMissing values [exclude/include/only] "
        "(exclude): "
    ).strip().lower() or "exclude"

    if missing not in ("exclude", "include", "only"):
        raise ValueError("Invalid missing-value policy.")

    kwargs = {"missing": missing}

    # Allow custom missing-value markers.
    sentinel = input(
        "Text value to treat as missing "
        "(blank = none): "
    )

    if sentinel:
        kwargs["missing_values"] = [sentinel]

    # Select filtering criteria.
    if missing != "only":

        if info["kind"] in ("numeric", "mixed"):

            mode = input(
                "Filter by [values/range] (values): "
            ).strip().lower() or "values"

        else:
            mode = "values"

        # Numerical range filtering.
        if mode == "range":

            kwargs["min_value"] = _bound(
                "Minimum value (blank = none): ",
                float
            )

            kwargs["max_value"] = _bound(
                "Maximum value (blank = none): ",
                float
            )

        # Categorical, Boolean or exact numerical filtering.
        elif mode == "values":

            choices = [
                (value_type, value)
                for value_type, value in info["values"]
                if not (
                    sentinel
                    and value_type is str
                    and value == sentinel
                )
            ]

            # Support combined edge classifications.
            if kind == "edge" and any(
                value_type is str
                for value_type, _ in choices
            ):

                separator = input(
                    "Separator for combined text values "
                    "(blank = exact matching): "
                ).strip()

                if separator:

                    choices = list(
                        dict.fromkeys(
                            _key(part.strip())
                            for value_type, value in choices
                            if value_type is str
                            for part in value.split(separator)
                            if part.strip()
                            and part.strip() != sentinel
                        )
                    )

                    kwargs["separator"] = separator

            if not choices:
                raise ValueError(
                    "No selectable values are available. "
                    "Consider filtering for missing values only."
                )

            print("\n--- AVAILABLE VALUES ---")

            # Display values in pages.
            for start in range(0, len(choices), 30):

                for number, (value_type, value) in enumerate(
                    choices[start:start + 30],
                    start + 1
                ):

                    print(
                        f"{number}. {value!r} "
                        f"({value_type.__name__})"
                    )

                if start + 30 < len(choices):

                    more = input(
                        "Show more values? [y/N]: "
                    ).strip().lower()

                    if more != "y":
                        break

            # Allow one or multiple selected values.
            selection = input(
                "\nSelect value numbers, separated by commas "
                "(or 'all'): "
            ).strip()

            if selection.lower() == "all":

                kwargs["values"] = [
                    value
                    for _, value in choices
                ]

            else:

                indices = [
                    int(number.strip())
                    for number in selection.split(",")
                ]

                if not indices or any(
                    number < 1 or number > len(choices)
                    for number in indices
                ):
                    raise ValueError("Invalid value selection.")

                kwargs["values"] = [
                    choices[number - 1][1]
                    for number in indices
                ]

        else:
            raise ValueError("Choose values or range.")

    # Apply the appropriate filtering function.
    if kind == "node":

        filtered_graph = filter_nodes_by_attribute(
            graph,
            name,
            **kwargs
        )

    else:

        kwargs["keep_isolates"] = (
            input(
                "Keep isolated nodes? [Y/n]: "
            ).strip().lower() != "n"
        )

        filtered_graph = filter_edges_by_attribute(
            graph,
            name,
            **kwargs
        )

    description = f"{kind} attribute {name!r}: {kwargs}"

    return filtered_graph, description

# ==========================================================
# MAIN PROGRAM
# ==========================================================


def main():
    """Run the interactive network filtering program."""

    root = find_repo_root()

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        help="Any compatible GraphML file path"
    )

    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Inspect attributes without applying filters"
    )

    args = parser.parse_args()

    path = args.path

    # Use the existing example path unless another is supplied.
    if path is None:

        default_path = root / INPUT_RELATIVE

        if args.inspect:
            path = default_path

        else:

            entered_path = input(
                f"GraphML file path [{default_path}]: "
            ).strip()

            path = Path(
                entered_path.strip('"') or default_path
            )

    # Load the original network.
    original = load_network(path)

    current = original
    history = []

    print("\n--- ORIGINAL NETWORK ---")
    print("Input file:", path)
    print("Number of nodes:", original.number_of_nodes())
    print("Number of edges:", original.number_of_edges())
    print("Directed:", original.is_directed())
    print("Multigraph:", original.is_multigraph())

    # Inspection-only mode.
    if args.inspect:

        print("\n--- NODE ATTRIBUTES ---")

        print_attributes(
            inspect_node_attributes(original)
        )

        print("\n--- EDGE ATTRIBUTES ---")

        print_attributes(
            inspect_edge_attributes(original)
        )

        return original

    # Interactive filtering menu.
    while True:

        print("\n--- NETWORK FILTERING MENU ---")

        print("1. Filter nodes by degree")
        print("2. Filter nodes by type or attribute")
        print("3. Filter edges by type or attribute")
        print("4. Reset to original network")
        print("5. Export filtered network")
        print("6. Inspect network attributes")
        print("0. Exit")

        try:

            choice = input(
                "\nChoose an option: "
            ).strip()

            # Exit the program.
            if choice == "0":

                print_summary(
                    original,
                    current,
                    history or "No filters applied"
                )

                print("\nFiltering complete.")

                break

            # ------------------------------------------
            # OPTION 1: NODE DEGREE FILTERING
            # ------------------------------------------

            elif choice == "1":

                if current.is_directed():

                    print("\nAvailable degree types:")
                    print("1. Total degree")
                    print("2. In-degree")
                    print("3. Out-degree")

                    degree_options = {
                        "1": "total",
                        "2": "in",
                        "3": "out"
                    }

                    selected = input(
                        "Select degree type (1): "
                    ).strip() or "1"

                    if selected not in degree_options:
                        raise ValueError(
                            "Invalid degree type."
                        )

                    degree_type = degree_options[selected]

                else:

                    degree_type = "total"

                    print(
                        "Undirected network: "
                        "using total degree."
                    )

                minimum = _bound(
                    "Minimum degree (blank = none): ",
                    int
                )

                maximum = _bound(
                    "Maximum degree (blank = none): ",
                    int
                )

                if minimum is None and maximum is None:

                    print("No degree thresholds supplied.")

                    continue

                current = filter_nodes_by_degree(
                    current,
                    min_degree=minimum,
                    max_degree=maximum,
                    degree_type=degree_type
                )

                history.append(
                    f"{degree_type} degree: "
                    f"min={minimum}, max={maximum}"
                )

            # ------------------------------------------
            # OPTION 2: NODE TYPE OR ATTRIBUTE FILTERING
            # ------------------------------------------

            elif choice == "2":

                print(
                    "\nSelect any available node attribute."
                )

                print(
                    "For biological node type filtering, "
                    "select an attribute known to contain "
                    "biological type information."
                )

                filtered, description = _choose_attribute(
                    current,
                    "node"
                )

                if description is None:
                    continue

                current = filtered
                history.append(description)

            # ------------------------------------------
            # OPTION 3: EDGE TYPE OR ATTRIBUTE FILTERING
            # ------------------------------------------

            elif choice == "3":

                print(
                    "\nSelect any available edge attribute."
                )

                print(
                    "For interaction type filtering, "
                    "select an attribute known to contain "
                    "interaction classifications."
                )

                filtered, description = _choose_attribute(
                    current,
                    "edge"
                )

                if description is None:
                    continue

                current = filtered
                history.append(description)

            # ------------------------------------------
            # OPTION 4: RESET FILTERS
            # ------------------------------------------

            elif choice == "4":

                current = original
                history = []

                print("\nOriginal network restored.")

            # ------------------------------------------
            # OPTION 5: EXPORT NETWORK
            # ------------------------------------------

            elif choice == "5":

                # Create the results folder in the repository root.
                results_dir = root / "results"
                results_dir.mkdir(parents=True, exist_ok=True)

                # Set the default output filename.
                output_path = results_dir / OUTPUT_NAME

                # Generate a unique filename to avoid overwriting.
                counter = 1

                while output_path.exists():

                    output_path = results_dir / (
                        f"{Path(OUTPUT_NAME).stem}_{counter}.graphml"
                    )

                    counter += 1

                # Export the current filtered network.
                saved_path = export_network(
                    current,
                    output_path,
                    input_path=path
                )

                print("\nNetwork successfully exported to:")
                print(saved_path)

            # ------------------------------------------
            # OPTION 6: INSPECT ATTRIBUTES
            # ------------------------------------------

            elif choice == "6":

                print("\n--- CURRENT NODE ATTRIBUTES ---")

                print_attributes(
                    inspect_node_attributes(current)
                )

                print("\n--- CURRENT EDGE ATTRIBUTES ---")

                print_attributes(
                    inspect_edge_attributes(current)
                )

            else:

                raise ValueError(
                    "Unknown menu option."
                )

            # Display cumulative filtering results.
            print_summary(
                original,
                current,
                history or "No filters applied"
            )

        except (
            ValueError,
            OSError,
            TypeError,
            nx.NetworkXException
        ) as exc:

            print("\nError:", exc)

    return current


# ==========================================================
# ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    try:

        main()

    except (EOFError, KeyboardInterrupt):

        print("\nCancelled.")

    except (
        OSError,
        ValueError,
        nx.NetworkXException
    ) as exc:

        print("Error:", exc)
