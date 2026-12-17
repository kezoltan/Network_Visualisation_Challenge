
# MASLD Biological Network Explorer
# Interactive network visualisation - Version 3
#
# Features:
# - Search and select genes
# - Explore neighbouring genes
# - Filter interactions by biological database
# - Filter by interaction type
# - Choose network layouts
# - Show or hide gene labels
# - Show only connections to selected gene
# - Click nodes and edges to inspect attributes
# - Automatically locate GraphML data files

from pathlib import Path
import json

import networkx as nx
import streamlit as st
import streamlit.components.v1 as components


# --------------------------------------------------
# 1. Application setup
# --------------------------------------------------

st.set_page_config(
    page_title="MASLD Network Explorer",
    page_icon="🧬",
    layout="wide"
)

st.title("MASLD Biological Network Explorer")

st.write(
    "Explore genes, proteins and biological interactions "
    "within the MASLD network."
)


# --------------------------------------------------
# 2. Find and load the network
# --------------------------------------------------

def find_project_folder():
    """Find the project root regardless of script location."""

    current = Path(__file__).resolve().parent

    for folder in [current, *current.parents]:

        data_folder = (
            folder
            / "data"
            / "example_MASLD_network"
        )

        if data_folder.is_dir():
            return folder

    raise FileNotFoundError(
        "Could not find the MASLD project data folder."
    )


@st.cache_resource
def load_network():
    """Load the original directed MASLD GraphML network."""

    project = find_project_folder()

    graphml_file = (
        project
        / "data"
        / "example_MASLD_network"
        / "MASLD_directed_network.graphml"
    )

    if not graphml_file.exists():
        raise FileNotFoundError(
            f"GraphML file not found: {graphml_file}"
        )

    return nx.read_graphml(graphml_file)


G = load_network()

st.sidebar.success("Network loaded")

st.sidebar.write(f"Nodes: {G.number_of_nodes():,}")
st.sidebar.write(f"Edges: {G.number_of_edges():,}")


# --------------------------------------------------
# 3. Gene selection
# --------------------------------------------------

gene_options = sorted(
    G.nodes(),
    key=lambda node: (
        str(G.nodes[node].get("name", node)),
        str(node)
    )
)


def gene_label(node):
    name = str(G.nodes[node].get("name", node))
    return f"{name} ({node})"


default_index = next(
    (
        i for i, node in enumerate(gene_options)
        if G.nodes[node].get("name") == "RPS27A"
    ),
    0
)

central_node = st.sidebar.selectbox(
    "Select a gene",
    gene_options,
    index=default_index,
    format_func=gene_label
)

selected_gene = str(
    G.nodes[central_node].get("name", central_node)
)


# --------------------------------------------------
# 4. Network settings
# --------------------------------------------------

st.sidebar.header("Network settings")

neighbour_limit = st.sidebar.slider(
    "Number of neighbouring genes",
    min_value=5,
    max_value=100,
    value=20,
    step=5
)

layout_choice = st.sidebar.selectbox(
    "Network layout",
    [
        "Concentric",
        "Circular",
        "Force-directed"
    ]
)

show_labels = st.sidebar.checkbox(
    "Show all gene labels",
    value=False
)

hub_only = st.sidebar.checkbox(
    "Show only connections to selected gene",
    value=False
)


# --------------------------------------------------
# 5. Biological interaction filters
# --------------------------------------------------

st.sidebar.header("Biological interaction filters")

databases = [
    "All databases",
    "Reactome",
    "KEGG",
    "ReconX",
    "HumanCyc",
    "OmniPath"
]

selected_database = st.sidebar.selectbox(
    "Interaction database",
    databases
)


def interaction_labels(value):
    """Split combined interaction classifications."""

    if value is None:
        return []

    return [
        label.strip()
        for label in str(value).split("&")
        if label.strip()
        and label.strip().upper() != "NA"
    ]


if selected_database == "All databases":

    interaction_options = ["All interaction types"]

else:

    types = set()

    for _, _, attributes in G.edges(data=True):

        types.update(
            interaction_labels(
                attributes.get(selected_database)
            )
        )

    interaction_options = [
        "All interaction types",
        *sorted(types)
    ]


selected_interaction = st.sidebar.selectbox(
    "Interaction type",
    interaction_options
)


def edge_matches(attributes):
    """Check whether an edge matches the filters."""

    if selected_database == "All databases":
        return True

    labels = interaction_labels(
        attributes.get(selected_database)
    )

    if selected_interaction == "All interaction types":
        return bool(labels)

    return selected_interaction in labels


# --------------------------------------------------
# 6. Create filtered subnetwork
# --------------------------------------------------

matching_edges = [
    (source, target)
    for source, target, attributes in G.edges(data=True)
    if edge_matches(attributes)
]

filtered_graph = G.edge_subgraph(
    matching_edges
).copy()

# Ensure the selected gene is always included
filtered_graph.add_node(
    central_node,
    **G.nodes[central_node]
)

# Find incoming and outgoing neighbours
neighbours = (
    set(filtered_graph.predecessors(central_node))
    | set(filtered_graph.successors(central_node))
)

degrees = dict(filtered_graph.degree())

selected_neighbours = sorted(
    neighbours,
    key=lambda node: (
        -degrees[node],
        str(node)
    )
)[:neighbour_limit]

selected_nodes = [
    central_node,
    *selected_neighbours
]

subgraph = filtered_graph.subgraph(
    selected_nodes
).copy()

# Optional: only show edges involving selected gene
if hub_only:

    edges_to_remove = [
        (source, target)
        for source, target in subgraph.edges()
        if source != central_node
        and target != central_node
    ]

    subgraph.remove_edges_from(edges_to_remove)


# --------------------------------------------------
# 7. Prepare network data for Cytoscape.js
# --------------------------------------------------

elements = []

for node, attributes in subgraph.nodes(data=True):

    elements.append({
        "data": {
            "id": str(node),
            "label": str(attributes.get("name", node)),
            "central": node == central_node,
            "attributes": dict(attributes)
        }
    })


for index, (source, target, attributes) in enumerate(
    subgraph.edges(data=True)
):

    elements.append({
        "data": {
            "id": f"edge_{index}",
            "source": str(source),
            "target": str(target),
            "attributes": dict(attributes)
        }
    })


# --------------------------------------------------
# 8. Display network statistics
# --------------------------------------------------

col1, col2, col3 = st.columns(3)

col1.metric("Selected gene", selected_gene)
col2.metric("Displayed nodes", subgraph.number_of_nodes())
col3.metric("Displayed edges", subgraph.number_of_edges())

if subgraph.number_of_edges() == 0:

    st.info(
        "No matching interactions found. "
        "Try changing the database or interaction filter."
    )


# --------------------------------------------------
# 9. Interactive network visualisation
# --------------------------------------------------

layout_mapping = {
    "Concentric": "concentric",
    "Circular": "circle",
    "Force-directed": "cose"
}

layout_name = layout_mapping[layout_choice]

# Prepare safe JSON for embedding in HTML
network_json = (
    json.dumps(elements, default=str)
    .replace("&", "\\u0026")
    .replace("<", "\\u003c")
    .replace(">", "\\u003e")
    .replace("\u2028", "\\u2028")
    .replace("\u2029", "\\u2029")
)

html_code = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">

<script src="https://unpkg.com/cytoscape@3.30.4/dist/cytoscape.min.js"></script>

<style>
body {
    margin: 0;
    font-family: Arial, sans-serif;
}

#cy {
    width: 100%;
    height: 580px;
    background: #f8fafc;
    border: 1px solid #ddd;
    border-radius: 8px;
}

#details {
    padding: 12px;
    margin-top: 8px;
    background: #ffffff;
    border: 1px solid #ddd;
    border-radius: 8px;
    font-size: 13px;
    white-space: pre-wrap;
    max-height: 180px;
    overflow: auto;
}

#help {
    font-size: 12px;
    color: #475569;
    padding: 8px 0;
}
</style>
</head>

<body>

<div id="help">
Scroll to zoom. Drag the background to pan.
Drag nodes to reposition them. Click a node or edge
to inspect its attributes.
</div>

<div id="cy"></div>

<div id="details">
Click a node or edge to inspect its attributes.
</div>

<script>
const elements = __NETWORK_DATA__;
const selectedLayout = __LAYOUT__;
const showLabels = __SHOW_LABELS__;
const centralId = __CENTRAL_ID__;

const cy = cytoscape({
    container: document.getElementById('cy'),

    elements: elements,

    style: [
        {
            selector: 'node',
            style: {
                'background-color': '#60a5fa',
                'label': showLabels ? 'data(label)' : '',
                'font-size': 10,
                'color': '#1e293b',
                'text-valign': 'bottom',
                'text-margin-y': 6,
                'width': 24,
                'height': 24,
                'text-outline-width': 2,
                'text-outline-color': '#f8fafc'
            }
        },
        {
            selector: 'node[?central]',
            style: {
                'background-color': '#f59e0b',
                'width': 42,
                'height': 42,
                'label': 'data(label)',
                'font-weight': 'bold',
                'font-size': 13
            }
        },
        {
            selector: 'node.hovered',
            style: {
                'label': 'data(label)',
                'font-size': 12,
                'font-weight': 'bold',
                'z-index': 999
            }
        },
        {
            selector: 'edge',
            style: {
                'width': 1,
                'line-color': '#94a3b8',
                'target-arrow-color': '#94a3b8',
                'target-arrow-shape': 'triangle',
                'curve-style': 'bezier',
                'opacity': 0.35
            }
        },
        {
            selector: ':selected',
            style: {
                'border-width': 3,
                'border-color': '#ef4444',
                'opacity': 1
            }
        }
    ],

    layout: {
        name: selectedLayout,
        animate: false,
        padding: 60,
        nodeDimensionsIncludeLabels: false,
        minNodeSpacing: 40,
        concentric: function(node) {
            return node.id() === centralId ? 100 : 1;
        },
        levelWidth: function() {
            return 1;
        }
    }
});

cy.on('mouseover', 'node', function(event) {
    event.target.addClass('hovered');
});

cy.on('mouseout', 'node', function(event) {
    event.target.removeClass('hovered');
});

cy.on('tap', 'node, edge', function(event) {
    const data = event.target.data();

    document.getElementById('details').textContent =
        JSON.stringify(data, null, 2);
});
</script>

</body>
</html>
"""

html_code = (
    html_code
    .replace("__NETWORK_DATA__", network_json)
    .replace("__LAYOUT__", json.dumps(layout_name))
    .replace("__SHOW_LABELS__", json.dumps(show_labels))
    .replace("__CENTRAL_ID__", json.dumps(str(central_node)))
)

components.html(
    html_code,
    height=830,
    scrolling=False
)


# --------------------------------------------------
# 10. Display selected gene attributes
# --------------------------------------------------

st.subheader("Selected gene information")

st.json(dict(G.nodes[central_node]))

st.caption(
    "Exploratory biological network visualisation. "
    "Directed interactions do not necessarily imply "
    "causal activation or inhibition."
)
