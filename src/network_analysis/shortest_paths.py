"""Determine one (or multiple) shortest paths between a node pair."""

from itertools import combinations, pairwise, permutations

import networkx as nx

from ._shared_functions import dispatch, select


def shortest_paths(G, nodes=None, metric="dijkstra", *, induced=False, pairs=None, weight=None, all_ties=False):
    """Compute shortest paths with ordered node and edge sequences.

    This function reports path lengths and the corresponding node and edge
    sequences for selected node pairs. It supports weighted Dijkstra or
    Bellman–Ford searches, unweighted breadth-first search, and optionally all
    equally short paths; unreachable pairs are included with no length.

    Parameters
    ----------
    G : networkx.Graph
        Input graph; algorithm-specific graph restrictions apply.
    nodes : iterable, optional
        Selected node identifiers. None selects every node.
    induced : bool, default=False
        Analyse the induced subgraph rather than the full graph.
    metric : {"dijkstra", "bellman-ford"}, default="dijkstra"
        Weighted path algorithm. Unweighted paths use BFS.
    pairs : iterable of tuple, optional
        Explicit source-target pairs within the selection. Otherwise use
        all ordered distinct pairs (unordered for undirected graphs).
    weight : str or callable, optional
        Edge cost attribute or NetworkX-compatible cost function.
    all_ties : bool, default=False
        Return all equally short simple paths instead of one.

    Returns
    -------
    dict
        Pair-keyed records with length and paths. Each path contains
        ordered nodes and edges. Unreachable pairs have length None.

    Notes
    -----
    Pairwise computation and enumeration of tied paths can be expensive. Weights are costs, not strengths.
    """
    H, selected = select(G, nodes, induced)
    dispatch({"dijkstra": True, "bellman-ford": True}, metric)
    if H.is_multigraph():
        raise nx.NetworkXNotImplemented("Path edge keys are ambiguous for multigraphs")
    allowed = set(selected)
    if pairs is None:
        pairs = (permutations if H.is_directed() else combinations)(selected, 2)
    result = {}
    for u, v in pairs:
        if u not in allowed or v not in allowed:
            raise ValueError("Pair endpoints must belong to selected nodes")
        try:
            length = nx.shortest_path_length(H, u, v, weight=weight, method=metric)
            paths = (nx.all_shortest_paths(H, u, v, weight=weight, method=metric)
                     if all_ties else [nx.shortest_path(H, u, v, weight=weight, method=metric)])
            result[u, v] = {"length": length, "paths": [
                {"nodes": path, "edges": list(pairwise(path))} for path in paths]}
        except nx.NetworkXNoPath:
            result[u, v] = {"length": None, "paths": []}
    return result
