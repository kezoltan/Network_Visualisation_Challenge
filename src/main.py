"""Run network analysis on the saved MASLD demo subgraph."""

import sys
from pathlib import Path

import networkx as nx

# Add the repository root before importing the local ``src`` package. This
# supports both ``python src/main.py`` and ``python -m src.main``.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.file_manager.get_networkx import retrieve_networkx_object
from src.file_manager.upload_files import create_results_folder, file_upload
from src.network_analysis.community_algorithms import communities
from src.network_analysis.compute_metrics import centrality, clustering
from src.network_analysis.shortest_paths import shortest_paths
from src.network_analysis.visualise import (
    plot_centrality_comparison,
    plot_community_methods,
    plot_multiple_paths,
    plot_node_metric_panels,
)
from src.network_filtering.network_filters import main as run_network_filtering

INPUT_FILE = REPO_ROOT / "data/example_MASLD_network/MASLD_directed_network.graphml"
UPLOAD_PARENT = REPO_ROOT / "data/user_input"
valid_extensions = {".graphml": nx.read_graphml, ".gml": nx.read_gml, ".gexf": nx.read_gexf,}

if __name__ == "__main__":
    session_dir = file_upload(file_path_list=[INPUT_FILE], parent_loc=UPLOAD_PARENT, valid_extensions=valid_extensions)
    print(f"New session started, file uploaded... Directory: {session_dir}")
    results_dir = create_results_folder(session_dir)

    graph_file = next(path for path in session_dir.iterdir() if path.is_file())
    graph = retrieve_networkx_object(graph_file, valid_extensions)

    print("Be aware that visualisation for networks with 100 nodes or more is likely to look poor.")

    # Melina's Code
    filtered_graph = run_network_filtering(
        graph=graph,
        graph_file=graph_file,
        results_dir=results_dir)

    # (For now) update the graph -- one loop only

    graph = filtered_graph
    print("Beginning analysis and visualisation of filtered network...")

    #Katie's code

    pagerank = centrality(graph, metric="pagerank", alpha=0.85)
    centrality_results = {"Total degree centrality (in + out)": centrality(graph, metric="degree"), "Betweenness centrality": centrality(graph, metric="betweenness", weight="weight"), "PageRank": pagerank}
    undirected_graph = graph.to_undirected()
    clustering_results = {"Local clustering coefficient": clustering(undirected_graph, metric="local"),
                    "Weighted clustering coefficient": clustering(undirected_graph, metric="weighted", weight="weight"),
                    "Square clustering coefficient": clustering(undirected_graph, metric="square")}

    community_results = {"Louvain resolution 0.5": communities(graph, method="louvain", weight="weight", resolution=0.5, seed=7),
        "Louvain resolution 3.0": communities(graph, method="louvain", weight="weight", resolution=3.0, seed=7),
        "Greedy modularity": communities(graph, method="greedy", weight="weight")}

    # Find two directed shortest paths whose endpoint pairs do not overlap.
    pairs = []
    used_nodes = set()
    for source in graph:
        for target in graph:
            pair = (source, target)
            if source != target and not used_nodes.intersection(pair) and nx.has_path(graph, source, target):
                pairs.append(pair)
                used_nodes.update(pair)
                break
        if len(pairs) == 2:
            break
    if len(pairs) != 2:
        raise ValueError("Could not find two endpoint-disjoint directed paths in the input graph")
    paths = {}
    for source, target in pairs:
        result = shortest_paths(graph, pairs=[(source, target)], weight="weight")[(source, target)]
        label = f"{graph.nodes[source].get('name', source)} → {graph.nodes[target].get('name', target)}"
        paths[label] = result["paths"][0]["nodes"]

    plot_community_methods(graph, community_results, results_dir / "community_comparison.png", labels=True)
    plot_centrality_comparison(graph, centrality_results, results_dir / "centrality_comparison.png", labels=True)
    plot_node_metric_panels(undirected_graph, clustering_results, results_dir / "clustering_comparison.png", figure_title="Clustering coefficients on the MASLD subgraph",labels=True)
    plot_multiple_paths(graph, paths, results_dir / "shortest_paths.png", labels=True)

    summary = (
        f"Network: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges; "
        f"{nx.number_weakly_connected_components(graph)} weak component(s).\n"
        f"Results: {results_dir}\n"
        "Figures: community comparison, centrality comparison, clustering comparison, shortest paths."
    )
    print(summary)
