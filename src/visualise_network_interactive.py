
"""Interactive visualisation of any NetworkX graph.

This module provides a reusable visualisation function
that accepts an existing NetworkX graph.

The Streamlit demonstration can also load a network
from a user-specified file path.

No filtering is performed and the original graph
is not modified.
"""

import json
import sys
from pathlib import Path

import networkx as nx
import streamlit as st
import streamlit.components.v1 as components

from src.file_manager.retrieve_network import retrieve_network


def graph_to_elements(graph, label_attribute="name"):
    """Convert a NetworkX graph into Cytoscape.js elements.

    Parameters
    ----------
    graph : networkx.Graph
        NetworkX graph to visualise.
    label_attribute : str, optional
        Node attribute used for labels.
        Defaults to 'name'.

    Returns
    -------
    list
        Cytoscape.js node and edge dictionaries.

    Raises
    ------
    TypeError
        If graph is not a NetworkX graph.
    ValueError
        If node identifiers are not unique as strings.

    Notes
    -----
    Preserves directed edges, parallel edges and
    original attributes in the visualisation data.
    """
    if not isinstance(graph, nx.Graph):
        raise TypeError("Expected a NetworkX graph.")

    elements = []

    # Convert node IDs to strings for Cytoscape.js
    node_ids = {
        node: str(node)
        for node in graph.nodes()
    }

    if len(set(node_ids.values())) != len(node_ids):
        raise ValueError(
            "Node IDs must be unique when converted to strings."
        )

    # Add nodes
    for node_id, attributes in graph.nodes(data=True):

        label = attributes.get(
            label_attribute,
            node_id
        )

        elements.append({
            "data": {
                "id": node_ids[node_id],
                "label": str(label),
                "attributes": dict(attributes)
            }
        })

    # Handle ordinary graphs and multigraphs
    if graph.is_multigraph():

        edges = graph.edges(
            keys=True,
            data=True
        )

    else:

        edges = (
            (source, target, None, attributes)
            for source, target, attributes
            in graph.edges(data=True)
        )

    # Add every existing edge
    for index, (source, target, key, attributes) in enumerate(
        edges
    ):

        elements.append({
            "data": {
                "id": f"edge_{index}",
                "source": node_ids[source],
                "target": node_ids[target],
                "key": str(key) if key is not None else None,
                "attributes": dict(attributes)
            }
        })

    return elements


def visualise_network(
    graph,
    label_attribute="name",
    layout="cose"
):
    """Display an interactive NetworkX graph using Cytoscape.js.

    Parameters
    ----------
    graph : networkx.Graph
        NetworkX graph supplied by the caller.
    label_attribute : str, optional
        Attribute containing node labels.
        Defaults to 'name'.
    layout : str, optional
        Cytoscape.js layout.
        Defaults to 'cose' (force-directed).

    Returns
    -------
    None
        Displays the interactive network in Streamlit.

    Notes
    -----
    The function performs no filtering.
    All nodes and edges are passed to Cytoscape.js.
    No central node is selected or highlighted.
    """
    elements = graph_to_elements(
        graph,
        label_attribute=label_attribute
    )

    # Safely prepare data for embedding in HTML
    network_json = (
        json.dumps(elements, default=str)
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )

    directed_json = json.dumps(graph.is_directed())

    layout_json = json.dumps(layout)

    # -----------------------------------------
    # Cytoscape.js HTML
    # -----------------------------------------

    html_code = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">

<script src="https://unpkg.com/cytoscape@3.30.4/dist/cytoscape.min.js"></script>

<style>

html, body {
    margin: 0;
    padding: 0;
    width: 100%;
    height: 100%;
    overflow: hidden;
    background: white;
    font-family: Arial, sans-serif;
}

#cy {
    width: 100%;
    height: 100vh;
    background: white;
}

</style>
</head>

<body>

<div id="cy"></div>

<script>

const elements = __NETWORK_DATA__;
const directed = __DIRECTED__;
const selectedLayout = __LAYOUT__;

const cy = cytoscape({

    container: document.getElementById("cy"),

    elements: elements,

    style: [

        {
            selector: "node",
            style: {
                "background-color": "#93c5fd",
                "border-width": 1.5,
                "border-color": "#1e293b",

                "label": "data(label)",
                "color": "#111827",
                "font-size": 12,
                "font-weight": "bold",

                "text-valign": "center",
                "text-halign": "center",

                "width": 55,
                "height": 55
            }
        },

        {
            selector: "edge",
            style: {
                "width": 2,
                "line-color": "#475569",

                "target-arrow-color": "#475569",

                "target-arrow-shape": directed
                    ? "triangle"
                    : "none",

                "arrow-scale": 1.2,
                "curve-style": "bezier",

                "opacity": 0.85
            }
        },

        {
            selector: ":selected",
            style: {
                "border-width": 3,
                "border-color": "#ef4444",
                "opacity": 1
            }
        }

    ],

    layout: {
        name: selectedLayout,
        animate: false,
        padding: 80,
        nodeRepulsion: 500000,
        idealEdgeLength: 150
    },

    wheelSensitivity: 0.2,

    minZoom: 0.1,
    maxZoom: 5

});

cy.ready(function() {
    cy.fit(undefined, 60);
});

</script>

</body>
</html>
"""

    html_code = (
        html_code
        .replace("__NETWORK_DATA__", network_json)
        .replace("__DIRECTED__", directed_json)
        .replace("__LAYOUT__", layout_json)
    )

    components.html(
        html_code,
        height=850,
        scrolling=False
    )


def main():
    """Load a user-specified network and display it.

    The network path is supplied as a command-line
    argument rather than being hard-coded.

    Returns
    -------
    None
        Loads the graph and displays its visualisation.
    """
    st.set_page_config(
        page_title="Network Visualisation",
        layout="wide",
        initial_sidebar_state="collapsed"
    )

    # Hide Streamlit interface elements
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="stHeader"],
        [data-testid="stToolbar"],
        #MainMenu,
        footer {
            display: none !important;
        }

        [data-testid="stMainBlockContainer"] {
            padding: 0 !important;
            max-width: 100% !important;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    # Get the network path from command-line arguments
    if len(sys.argv) < 2:
        st.error(
            "No network file supplied. "
            "Run Streamlit with a network file path."
        )
        st.stop()

    network_file = Path(sys.argv[1]).expanduser()

    if not network_file.is_absolute():
        network_file = Path.cwd() / network_file

    if not network_file.is_file():
        st.error(
            f"Network file not found: {network_file}"
        )
        st.stop()

    # Optional label attribute
    label_attribute = (
        sys.argv[2]
        if len(sys.argv) > 2
        else "name"
    )

    # Load the network using the existing project reader
    graph = retrieve_network(network_file)

    # Display the graph without filtering
    visualise_network(
        graph,
        label_attribute=label_attribute
    )


if __name__ == "__main__":
    main()
