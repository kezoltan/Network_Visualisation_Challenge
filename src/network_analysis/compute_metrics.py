"""Compute useful nodal metrics across the network by calling existing functions.

The module wraps NetworkX measures behind a consistent interface for node
centrality, whole-network structure, clustering, degrees, and edge scores.
Select nodes to limit returned per-node results; ``induced=True`` computes
against the subgraph formed by those nodes. Global structure metrics describe
the analysis graph as a whole.

- Centrality Measures
- Global Statistics
- Clustering Coefficients
- Degree

Author(s): KZ
"""

import networkx as nx

from ._shared_functions import dispatch, select


def centrality(G, nodes=None, metric="betweenness", *, induced=False, **kwargs):
    """Compute node centrality scores.

    Parameters
    ----------
    G : networkx.Graph
        Input graph; algorithm-specific graph restrictions apply.
    nodes : iterable, optional
        Selected node identifiers. None selects every node.
    induced : bool, default=False
        Analyse the induced subgraph rather than the full graph.
    metric : str, default="betweenness"
        One of: degree, in_degree, out_degree, betweenness, closeness, eigenvector, katz, harmonic, pagerank, subgraph, current_flow_betweenness, current_flow_closeness, percolation, load, laplacian, reaching.
    **kwargs : dict
        Arguments forwarded to the selected NetworkX algorithm.

    Returns
    -------
    dict
        Mapping from selected node identifiers to metric values.
    """
    H, selected = select(G, nodes, induced)
    options = {'degree': nx.degree_centrality,
        'in_degree': nx.in_degree_centrality,
        'out_degree': nx.out_degree_centrality,
        'betweenness': nx.betweenness_centrality,
        'closeness': nx.closeness_centrality,
        'eigenvector': nx.eigenvector_centrality,
        'pagerank': nx.pagerank,
        'subgraph': nx.subgraph_centrality}
    values = dict(dispatch(options, metric)(H, **kwargs))
    return {n: values[n] for n in selected}

def network_structure(G, nodes=None, metric="density", *, induced=False, **kwargs):
    """Compute global network statistics.

    Parameters
    ----------
    G : networkx.Graph
        Input graph; algorithm-specific graph restrictions apply.
    nodes : iterable, optional
        Selected node identifiers. None selects every node.
    induced : bool, default=False
        Analyse the induced subgraph rather than the full graph.
    metric : str, default="density"
        Select a global statistic from the options in this function.
    **kwargs : dict
        Algorithm-specific arguments.

    Returns
    -------
    object
        Scalar, histogram, or list of component node sets.
    """
    H, _ = select(G, nodes, induced)
    options = {
        "order": lambda H: H.number_of_nodes(), "size": lambda H: H.number_of_edges(),
        "density": nx.density, "degree_histogram": nx.degree_histogram,
        "components": lambda H: list(nx.connected_components(H)),
        "diameter": nx.diameter, "radius": nx.radius,
        "average_path_length": nx.average_shortest_path_length,
        "cycles": lambda H, **kw: list(nx.simple_cycles(H, **kw)),
    }
    return dispatch(options, metric)(H, **kwargs)

def clustering(G, nodes=None, metric="local", *, induced=False, **kwargs):
    """Compute local clustering and triangle statistics.

    Parameters
    ----------
    G : networkx.Graph
        Input graph; algorithm-specific graph restrictions apply.
    nodes : iterable, optional
        Selected node identifiers. None selects every node.
    induced : bool, default=False
        Analyse the induced subgraph rather than the full graph.
    metric : str, default="local"
        One of: local, weighted, triangles, square.
    **kwargs : dict
        Arguments forwarded to the selected NetworkX algorithm.

    Returns
    -------
    dict
        Mapping from selected node identifiers to metric values.
    """
    H, selected = select(G, nodes, induced)
    options = {
        'local': nx.clustering,
        'weighted': lambda H, weight="weight", **kw: nx.clustering(H, weight=weight, **kw),
        'triangles': nx.triangles,
        'square': nx.square_clustering,
    }
    values = dict(dispatch(options, metric)(H, **kwargs))
    return {n: values[n] for n in selected}

def degrees(G, nodes=None, metric="degree", *, induced=False, **kwargs):
    """Compute node degrees and neighbouring degree statistics.

    Parameters
    ----------
    G : networkx.Graph
        Input graph; algorithm-specific graph restrictions apply.
    nodes : iterable, optional
        Selected node identifiers. None selects every node.
    induced : bool, default=False
        Analyse the induced subgraph rather than the full graph.
    metric : str, default="degree"
        One of: degree, in_degree, out_degree, strength, average_neighbor_degree.
    **kwargs : dict
        Arguments forwarded to the selected NetworkX algorithm.

    Returns
    -------
    dict
        Mapping from selected node identifiers to metric values.
    """
    H, selected = select(G, nodes, induced)
    options = {
        'degree': lambda H, **kw: H.degree(**kw),
        'in_degree': lambda H, **kw: H.in_degree(**kw),
        'out_degree': lambda H, **kw: H.out_degree(**kw),
        'strength': lambda H, weight="weight", **kw: H.degree(weight=weight, **kw),
        'average_neighbor_degree': nx.average_neighbor_degree,
    }
    values = dict(dispatch(options, metric)(H, **kwargs))
    return {n: values[n] for n in selected}

def edge_metrics(G, nodes=None, metric="betweenness", *, induced=False, **kwargs):
    """Compute edge-level scores.

    Parameters
    ----------
    G : networkx.Graph
        Input graph; algorithm-specific graph restrictions apply.
    nodes : iterable, optional
        Selected node identifiers. None selects every node.
    induced : bool, default=False
        Analyse the induced subgraph rather than the full graph.
    metric : {"betweenness", "current_flow_betweenness", "bridge"}
        Edge metric to compute.
    **kwargs : dict
        Arguments forwarded to the algorithm.

    Returns
    -------
    dict
        Edge tuple to score, restricted to edges incident to selected nodes.
    """
    H, selected = select(G, nodes, induced)
    options = {"betweenness": nx.edge_betweenness_centrality,
               "current_flow_betweenness": nx.edge_current_flow_betweenness_centrality,
               "bridge": lambda H, **kw: {e: e in b or e[::-1] in b for b in [set(nx.bridges(H, **kw))] for e in H.edges()}}
    chosen = set(selected)
    return {e: v for e, v in dispatch(options, metric)(H, **kwargs).items() if chosen.intersection(e[:2])}
