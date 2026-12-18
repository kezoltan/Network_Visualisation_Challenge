"""Find groups of related nodes and inspect their graph neighbourhoods.

Use :func:`communities` as the single entry point for community detection.
It supports three methods: Louvain and greedy modularity seek groups that
maximize modularity; Louvain provides a resolution setting, while greedy
modularity builds groups by successive merges. ``cliques`` finds maximal
fully connected groups; these can overlap and are not a partition.

The separate :func:`neighbourhood` function answers a different question: how
far selected nodes are from one source, or what their source-centred subgraph
looks like.
"""
from __future__ import annotations

from typing import Any

import networkx as nx

from ._shared_functions import dispatch, select


def communities(
    graph: nx.Graph,
    nodes=None,
    method: str = "louvain",
    *,
    induced: bool = False,
    weight: str | None = None,
    resolution: float = 1.0,
    **kwargs,
) -> dict[str, Any]:
    """Detect communities and describe how selected nodes belong to them.

    Choose a community detection method:

    * ``louvain`` finds a modularity-based partition and supports ``resolution``.
      Higher resolution generally favours smaller groups. This is the default.
    * ``greedy`` also optimizes modularity, joining groups step by step. It is
      a straightforward baseline for modularity-based grouping.
    * ``cliques`` returns maximal fully connected node sets. These can overlap,
      so a node may occur in several groups.

    Parameters
    ----------
    graph : networkx.Graph
        Input graph. Directed graphs are converted to undirected graphs for
        community detection.
    nodes : iterable, optional
        Nodes to report membership for. By default all graph nodes are used.
        When ``induced=False``, detection still runs on the full graph and the
        result is filtered to these nodes. When ``induced=True``, detection
        runs on the subgraph induced by these nodes.
    method : {"louvain", "greedy", "cliques"}
        Detection method. Defaults to ``"louvain"``.
    induced : bool, default=False
        Whether to detect groups on the selected nodes' induced subgraph.
    weight : str or None, default=None
        Edge attribute to treat as weight for methods that support weights.
        ``None`` treats edges equally.
    resolution : float, default=1.0
        Modularity resolution for Louvain. Larger values generally yield more,
        smaller communities. Ignored by other methods.
    **kwargs
        Additional options passed to the selected NetworkX algorithm, such as
        ``seed`` for Louvain.

    Returns
    -------
    dict
        A dictionary with four keys:

        ``groups``
            List of detected node sets. Clique groups may overlap.
        ``selected_groups``
            The same groups restricted to the requested nodes.
        ``membership``
            Mapping from each requested node to a list of group indices. A
            node can have multiple indices when it belongs to overlapping
            cliques.
        ``modularity``
            Partition modularity, or ``None`` when it does not apply.
    """
    if not isinstance(graph, nx.Graph):
        raise TypeError("graph must be a NetworkX graph")

    analysis_graph, selected = select(graph, nodes, induced)
    # Community definitions are based on undirected connectivity.
    analysis_graph = (analysis_graph.to_undirected(as_view=False)
                      if analysis_graph.is_directed() else analysis_graph.copy())

    options = {
        "louvain": nx.community.louvain_communities,
        "greedy": nx.community.greedy_modularity_communities,
        "cliques": nx.find_cliques,
    }
    algorithm = dispatch(options, method)
    algorithm_options = dict(kwargs)
    if method in {"louvain", "greedy"}:
        algorithm_options.setdefault("weight", weight)
    if method == "louvain":
        algorithm_options.setdefault("resolution", resolution)
    groups = [set(group) for group in algorithm(analysis_graph, **algorithm_options)]
    selected_set = set(selected)
    partition_methods = {"louvain", "greedy"}
    modularity = None
    if method in partition_methods and analysis_graph.number_of_edges() > 0:
        modularity = nx.community.modularity(analysis_graph, groups, weight=weight)

    return {
        "groups": groups,
        "selected_groups": [group & selected_set for group in groups],
        "membership": {
            node: [index for index, group in enumerate(groups) if node in group]
            for node in selected
        },
        "modularity": modularity,
    }


def neighbourhood(
    G,
    nodes=None,
    metric="order",
    *,
    induced=False,
    source,
    cutoff=None,
    direction="out",
):
    """Describe selected nodes by distance or connectivity from a source.

    Explores the source-centred neighbourhood and returns distances, distance layers, 
    direct adjacency, or an ego subgraph.

    Parameters
    ----------
    G : networkx.Graph
        Input graph.
    nodes : iterable, optional
        Nodes to include in the result; defaults to all graph nodes.
    metric : {"order", "layers", "ego", "adjacency"}, default="order"
        ``order`` maps selected nodes to hop distances; ``layers`` groups them
        by distance; ``adjacency`` returns direct neighbours and their edge
        data; ``ego`` returns a graph containing the source and selected nodes
        reachable within the cutoff.
    induced : bool, default=False
        Analyse the subgraph induced by selected nodes before searching.
    source : hashable
        Reference node from which distances are measured.
    cutoff : int, optional
        Maximum hop distance to search.
    direction : {"out", "in", "both"}, default="out"
        For directed graphs, follow outgoing edges, incoming edges, or either
        direction. Undirected graphs ignore this setting.

    Returns
    -------
    dict or networkx.Graph
        Result shape depends on ``metric``. Unreachable selected nodes have a
        distance of ``None`` in ``order`` and are grouped under ``None`` in
        ``layers``. The ego graph includes the source and reachable selected
        nodes; omitted intermediate nodes may mean it is disconnected.
    """
    H, selected = select(G, nodes, induced)
    dispatch({k: True for k in ("order", "layers", "ego", "adjacency")}, metric)
    dispatch({k: True for k in ("out", "in", "both")}, direction)
    if H.is_directed():
        H = H.reverse(copy=False) if direction == "in" else H.to_undirected(as_view=True) if direction == "both" else H
    distances = nx.single_source_shortest_path_length(H, source, cutoff=cutoff)
    values = {n: distances.get(n) for n in selected}
    if metric == "order":
        return values
    if metric == "layers":
        layers = {}
        for n, d in values.items():
            layers.setdefault(d, []).append(n)
        return layers
    if metric == "adjacency":
        return {n: dict(H[source][n]) for n in selected if values[n] == 1}
    return H.subgraph([n for n in selected if values[n] is not None] + [source]).copy()
