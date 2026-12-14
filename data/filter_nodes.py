"""
filter_nodes.py
===============

Load an SBML network, convert it to a NetworkX graph, and keep only the node
types you choose (species, reactions, or both).

INPUT FILE REQUIREMENTS
-----------------------
* The input file MUST be named:  MASLD_network.sbml
* It MUST be placed in the folder:  data/user_input/
  (relative to the repository root), i.e. the full relative path is:

      data/user_input/MASLD_network.sbml

* This script is expected to live in the repository root, next to the `data/`
  folder. Paths are resolved relative to the script's location, so it works
  no matter which directory you launch it from.

OUTPUT
------
* filtered_network.graphml  (written to the repository root)

REQUIREMENTS
------------
    pip install python-libsbml networkx

USAGE
-----
    python filter_nodes.py

Node types are purely structural:
    species  -> SBML <species> elements
    reaction -> SBML <reaction> elements
No biological types (protein, metabolite, ...) are assumed.

Edges (directed):
    reactant -> reaction
    reaction -> product
    modifier -> reaction
"""

import sys
from pathlib import Path

import libsbml
import networkx as nx

# --------------------------------------------------------------------------
# Paths (relative to the repository root, i.e. the folder containing this file)
# --------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent
INPUT_FILE = REPO_ROOT / "data" / "user_input" / "MASLD_network.sbml"
OUTPUT_FILE = REPO_ROOT / "filtered_network.graphml"

# The structural node types this script knows about.
NODE_TYPES = ("species", "reaction")


# --------------------------------------------------------------------------
# 1. Load the SBML file
# --------------------------------------------------------------------------
def load_sbml(path):
    """Read an SBML file with libsbml and return the Model object.

    Raises FileNotFoundError if the file is missing, and ValueError if the
    file cannot be parsed as valid SBML.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Input file not found: {path}\n"
            "Make sure the file is named 'MASLD_network.sbml' and is placed in "
            "'data/user_input/' relative to the repository root."
        )

    document = libsbml.SBMLReader().readSBML(str(path))

    # Collect serious problems (errors and fatal errors, not mere warnings).
    problems = []
    for i in range(document.getNumErrors()):
        err = document.getError(i)
        if err.getSeverity() >= libsbml.LIBSBML_SEV_ERROR:
            problems.append(f"  line {err.getLine()}: {err.getMessage().strip()}")

    model = document.getModel()
    if model is None or problems:
        details = "\n".join(problems[:10]) if problems else "  (no model found in file)"
        raise ValueError(f"Could not read '{path.name}' as a valid SBML file:\n{details}")

    return model


# --------------------------------------------------------------------------
# 2. Convert the SBML model to a NetworkX graph
# --------------------------------------------------------------------------
def _add_edge(graph, source, target, role):
    """Add a directed edge, merging roles if the same edge already exists
    (e.g. a species that is both a reactant and a modifier of a reaction)."""
    if graph.has_edge(source, target):
        existing = graph[source][target]["role"].split(",")
        if role not in existing:
            existing.append(role)
            graph[source][target]["role"] = ",".join(existing)
    else:
        graph.add_edge(source, target, role=role)


def sbml_to_graph(model):
    """Build a directed NetworkX graph from an SBML model.

    Species and reactions both become nodes (SBML ids are unique across the
    model, so there are no id clashes). Every node gets a `node_type`
    attribute: 'species' or 'reaction'.
    """
    graph = nx.DiGraph()

    # --- Species nodes ---
    for species in model.getListOfSpecies():
        graph.add_node(
            species.getId(),
            node_type="species",
            label=species.getName() or species.getId(),
            compartment=species.getCompartment() or "",
        )

    # --- Reaction nodes and their edges ---
    for reaction in model.getListOfReactions():
        rid = reaction.getId()
        graph.add_node(
            rid,
            node_type="reaction",
            label=reaction.getName() or rid,
            reversible=bool(reaction.getReversible()),
        )

        # reactant -> reaction
        for ref in reaction.getListOfReactants():
            _add_edge(graph, ref.getSpecies(), rid, "reactant")
        # reaction -> product
        for ref in reaction.getListOfProducts():
            _add_edge(graph, rid, ref.getSpecies(), "product")
        # modifier -> reaction
        for ref in reaction.getListOfModifiers():
            _add_edge(graph, ref.getSpecies(), rid, "modifier")

    return graph


# --------------------------------------------------------------------------
# 3. Ask the user which node types to keep
# --------------------------------------------------------------------------
def get_user_selection(available_types):
    """Prompt in the terminal and return a set of chosen node types.

    Accepts: 'species', 'reaction', or 'both' (also 'species,reaction').
    Raises ValueError for anything else.
    """
    print("\nAvailable node types: " + ", ".join(available_types))
    print("Enter 'species', 'reaction', or 'both'.")
    answer = input("Which node types do you want to keep? ").strip().lower()

    tokens = [t for t in answer.replace(",", " ").split() if t]
    if not tokens:
        raise ValueError("No selection entered. Please type 'species', 'reaction', or 'both'.")

    if tokens in (["both"], ["all"]):
        return set(available_types)

    selection = set(tokens)
    invalid = selection - set(available_types)
    if invalid:
        raise ValueError(
            f"Invalid selection: {', '.join(sorted(invalid))}. "
            f"Choose from: {', '.join(available_types)}, or 'both'."
        )
    return selection


# --------------------------------------------------------------------------
# 4. Filter the graph
# --------------------------------------------------------------------------
def filter_graph(graph, keep_types):
    """Return a new graph containing only nodes whose node_type is in keep_types.

    Edges are kept only if BOTH endpoints survive the filter.
    """
    keep_nodes = [n for n, d in graph.nodes(data=True) if d.get("node_type") in keep_types]
    # subgraph() drops every edge that has a removed endpoint; copy() makes it independent.
    return graph.subgraph(keep_nodes).copy()


# --------------------------------------------------------------------------
# 5. Run the whole workflow
# --------------------------------------------------------------------------
def _count_by_type(graph):
    counts = {t: 0 for t in NODE_TYPES}
    for _, data in graph.nodes(data=True):
        counts[data.get("node_type")] = counts.get(data.get("node_type"), 0) + 1
    return counts


def main():
    try:
        print(f"Reading SBML file: {INPUT_FILE}")
        model = load_sbml(INPUT_FILE)
        graph = sbml_to_graph(model)

        if graph.number_of_nodes() == 0:
            print(
                "Warning: the model contains no species or reactions. If this file "
                "uses the SBML 'qual' extension, its transitions are not converted "
                "by this script."
            )

        counts = _count_by_type(graph)
        available = [t for t in NODE_TYPES if counts.get(t, 0) > 0] or list(NODE_TYPES)

        print(f"\nBefore filtering: {graph.number_of_nodes()} nodes, "
              f"{graph.number_of_edges()} edges")
        for node_type, n in counts.items():
            print(f"  {node_type}: {n} nodes")

        keep_types = get_user_selection(available)
        print(f"\nYou selected: {', '.join(sorted(keep_types))}")

        filtered = filter_graph(graph, keep_types)
        print(f"After filtering:  {filtered.number_of_nodes()} nodes, "
              f"{filtered.number_of_edges()} edges")

        nx.write_graphml(filtered, OUTPUT_FILE)
        print(f"\nSaved filtered network to: {OUTPUT_FILE}")

    except FileNotFoundError as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        sys.exit(1)
    except ValueError as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        sys.exit(1)
    except OSError as exc:
        print(f"\nError: could not write '{OUTPUT_FILE.name}': {exc}", file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
