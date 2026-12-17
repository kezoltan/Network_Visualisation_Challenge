
"""Demonstrate node-name filtering on a prepared NetworkX graph.

Users can search for a node, filter a list of node names,
or extract a neighbourhood using radius and direction.
"""

from pathlib import Path
import networkx as nx

from src.file_manager.retrieve_network import retrieve_network
from src.node_filter import (
    find_nodes_by_name,
    filter_by_node_names,
    filter_node_neighbourhood,
)


def save_filtered_graph(graph, output_file):
    """Save a filtered network as a GraphML file.

    Parameters
    ----------
    graph : networkx.Graph
        Filtered NetworkX graph.
    output_file : str or pathlib.Path
        Destination for the GraphML file.

    Returns
    -------
    pathlib.Path
        Location of the saved network.
    """
    output_file = Path(output_file)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    nx.write_graphml(graph, output_file)

    print("\nNETWORK SAVED")
    print("Output file:", output_file)

    return output_file


def main():
    """Run the interactive node-name filtering demonstration.

    Loads a prepared GraphML network and allows the user
    to select one of three name-based filtering options.

    Returns
    -------
    None
        Prints search or filtering results and saves
        filtered GraphML files where applicable.
    """
    project_folder = Path(__file__).resolve().parent.parent
    results_folder = project_folder / "results"

    # GraphML output from the existing conversion pipeline
    network_file = results_folder / "demo_directed.graphml"

    if not network_file.is_file():
        raise FileNotFoundError(
            f"Network file not found: {network_file}\n"
            "Run the conversion demo first."
        )

    graph = retrieve_network(network_file)

    print("\n=== NETWORK LOADED ===")
    print("Nodes:", graph.number_of_nodes())
    print("Edges:", graph.number_of_edges())
    print("Directed:", graph.is_directed())

    print("\n=== NODE NAME FILTERING ===")
    print("1. Find a node by name")
    print("2. Filter by a list of node names")
    print("3. Filter by node neighbourhood")

    choice = input(
        "\nChoose option (1, 2 or 3): "
    ).strip()

    # OPTION 1 - Find node IDs
    if choice == "1":
        node_name = input(
            "Enter a node name: "
        ).strip()

        matches = find_nodes_by_name(graph, node_name)

        print("\nNODE SEARCH RESULTS")
        print("Name:", node_name)
        print("Matching node IDs:", matches)

        if not matches:
            print("No matching nodes found.")

    # OPTION 2 - Filter multiple node names
    elif choice == "2":
        user_input = input(
            "Enter node names separated by commas: "
        )

        node_names = [
            name.strip()
            for name in user_input.split(",")
            if name.strip()
        ]

        # Remove duplicates without changing order
        unique_names = []
        seen = set()

        for name in node_names:
            key = name.casefold()
            if key not in seen:
                seen.add(key)
                unique_names.append(name)

        if not unique_names:
            print("No node names entered.")
            return

        found_names = []
        missing_names = []

        for name in unique_names:
            if find_nodes_by_name(graph, name):
                found_names.append(name)
            else:
                missing_names.append(name)

        print("\nNODE SEARCH RESULTS")
        print("Requested:", len(unique_names))
        print("Found:", len(found_names))
        print("Missing:", len(missing_names))

        if missing_names:
            print("Names not found:", missing_names)

        if not found_names:
            print("No matching nodes found.")
            return

        filtered_graph = filter_by_node_names(
            graph,
            found_names
        )

        print("\nFILTERED NETWORK")
        print("Nodes:", filtered_graph.number_of_nodes())
        print("Edges:", filtered_graph.number_of_edges())

        print("\nCONNECTIONS BETWEEN SELECTED NODES")

        if filtered_graph.number_of_edges() == 0:
            print("No direct connections found.")

        for source, target in filtered_graph.edges():
            source_name = filtered_graph.nodes[source].get(
                "name", source
            )
            target_name = filtered_graph.nodes[target].get(
                "name", target
            )

            arrow = (
                "->" if filtered_graph.is_directed()
                else "--"
            )

            print(f"{source_name} {arrow} {target_name}")

        output_file = (
            results_folder / "node_list_filtered.graphml"
        )

        save_filtered_graph(filtered_graph, output_file)

    # OPTION 3 - Filter a node neighbourhood
    elif choice == "3":
        node_name = input(
            "Enter a node name: "
        ).strip()

        if not node_name:
            print("No node name entered.")
            return

        try:
            radius = int(
                input("Enter radius (0, 1, 2, 3...): ")
            )
            if radius < 0:
                print("Radius must be zero or greater.")
                return
        except ValueError:
            print("Radius must be a whole number.")
            return

        direction = input(
            "Enter direction (in/out/both): "
        ).strip().lower()

        if direction not in ("in", "out", "both"):
            print("Invalid direction.")
            return

        try:
            filtered_graph = filter_node_neighbourhood(
                graph,
                node_name=node_name,
                radius=radius,
                direction=direction
            )
        except ValueError as error:
            print("Filtering failed:", error)
            return

        print("\nFILTERED NETWORK")
        print("Selected name:", node_name)
        print("Radius:", radius)
        print("Direction:", direction)
        print("Nodes:", filtered_graph.number_of_nodes())
        print("Edges:", filtered_graph.number_of_edges())

        print("\nNODES IN FILTERED NETWORK")

        for node_id, attributes in filtered_graph.nodes(data=True):
            print(
                f"{node_id}: "
                f"{attributes.get('name', node_id)}"
            )

        safe_name = "".join(
            char if char.isascii() and (
                char.isalnum() or char in "-_"
            ) else "_"
            for char in node_name
        )

        output_file = (
            results_folder
            / f"node_neighbourhood_{safe_name}_radius_{radius}_{direction}.graphml"
        )

        save_filtered_graph(filtered_graph, output_file)

    else:
        print("Invalid option. Choose 1, 2 or 3.")


if __name__ == "__main__":
    main()
