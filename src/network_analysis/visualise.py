"""Create static network images coloured by analysis results.

This file needs to be moved to a visualisation folder.
Refer to in future updates.
"""

from __future__ import annotations

from pathlib import Path
from itertools import cycle

import matplotlib.pyplot as plt
import networkx as nx


def plot_network_metrics(
    graph: nx.Graph,
    output_path: str | Path,
    *,
    node_values: dict | None = None,
    communities: list[set] | None = None,
    path: list | None = None,
    labels: dict | bool | None = None,
    size_by_degree: bool = True,
    seed: int = 7,
    max_nodes: int = 500,
    title: str | None = None,
) -> Path:
    """Save a static graph image with metric or path emphasis.

    ``node_values`` colours nodes on a continuous scale, useful for displaying
    centrality. ``communities`` colours detected groups with distinct colours.
    A supplied ``path`` overrides other colouring with a distinct path colour
    and marks its edges. Supply a node-to-label mapping, or ``True`` to use
    each node's ``name`` attribute (falling back to its ID). Node size can
    encode degree. For large
    graphs, the visualization uses the highest-degree ``max_nodes`` nodes
    (plus any path nodes); pass a smaller graph to guarantee all nodes appear.

    Returns the output path. The input graph is not modified.
    """
    if graph.is_multigraph():
        raise nx.NetworkXNotImplemented("Plotting helper expects a simple graph")
    if max_nodes < 1:
        raise ValueError("max_nodes must be positive")

    if graph.number_of_nodes() > max_nodes:
        top = {n for n, _ in sorted(graph.degree, key=lambda item: item[1], reverse=True)[:max_nodes]}
        top.update(path or [])
        view = graph.subgraph(top).copy()
    else:
        view = graph.copy()
    path_nodes = set(path or [])
    missing_path = path_nodes - set(view)
    if missing_path:
        raise ValueError(f"Path nodes are not present in plotted graph: {missing_path!r}")

    degrees = dict(view.degree())
    node_sizes = [100 + 30 * degrees[n] if size_by_degree else 180 for n in view]
    if path:
        node_colours = ["#e4572e" if n in path_nodes else "#b8c4ce" for n in view]
    elif communities is not None:
        community_by_node = {node: i for i, group in enumerate(communities) for node in group}
        # Saturated, high-contrast qualitative colours keep adjacent groups distinct.
        palette = cycle([
            "#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#42d4f4",
            "#f032e6", "#bfef45", "#fabed4", "#469990", "#dcbeff", "#9a6324",
            "#800000", "#aaffc3", "#000075", "#a9a9a9",
        ])
        community_colours = [next(palette) for _ in communities]
        node_colours = [community_colours[community_by_node[node]]
                        if node in community_by_node else "#d9d9d9" for node in view]
    elif node_values is not None:
        node_colours = [node_values.get(n, 0) for n in view]
    else:
        node_colours = "#4c78a8"

    positions = nx.spring_layout(view, seed=seed)
    fig, ax = plt.subplots(figsize=(12, 9))
    nodes = nx.draw_networkx_nodes(view, positions, node_size=node_sizes,
                                   node_color=node_colours, cmap="viridis", ax=ax)
    nx.draw_networkx_edges(view, positions, alpha=0.35, arrows=view.is_directed(),
                           edge_color="black", ax=ax)
    if node_values is not None and not path and communities is None:
        fig.colorbar(nodes, ax=ax, label="Metric value", shrink=0.75)
    if path:
        path_edges = list(zip(path, path[1:]))
        nx.draw_networkx_edges(view, positions, edgelist=path_edges, edge_color="#e4572e",
                               width=2.5, arrows=view.is_directed(), ax=ax)
        nx.draw_networkx_nodes(view, positions, nodelist=list(path_nodes), node_size=260,
                               node_color="#e4572e", ax=ax)
    if labels:
        label_map = ({node: view.nodes[node].get("name", str(node)) for node in view}
                     if labels is True else labels)
        nx.draw_networkx_labels(view, positions,
                                labels={node: label_map[node] for node in view if node in label_map},
                                font_size=7, font_color="#111111", ax=ax)
    ax.set_title(title or "Network metric")
    ax.set_axis_off()
    fig.tight_layout()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output


def plot_community_resolutions(graph, results, output_path, *, labels=True, seed=7):
    """Save one multi-panel figure comparing Louvain resolutions.

    ``results`` maps each resolution value to the result dictionary returned
    by ``communities``. Every panel uses the same node positions.
    """
    if not results:
        raise ValueError("At least one resolution result is required")
    positions = nx.spring_layout(graph, seed=seed)
    entries = list(results.items())
    columns = min(3, len(entries))
    rows = (len(entries) + columns - 1) // columns
    fig, axes = plt.subplots(rows, columns, figsize=(6 * columns, 5.5 * rows), squeeze=False)
    palette = plt.get_cmap("tab20")
    label_map = ({n: graph.nodes[n].get("name", str(n)) for n in graph}
                 if labels is True else labels if labels else {})

    for ax, (resolution, result) in zip(axes.flat, entries):
        groups = result["groups"]
        membership = {node: i for i, group in enumerate(groups) for node in group}
        colors = [palette(membership[n] % 20) if n in membership else "#d9d9d9" for n in graph]
        nx.draw_networkx_edges(graph, positions, edge_color="black", alpha=0.35,
                               arrows=graph.is_directed(), ax=ax)
        nx.draw_networkx_nodes(graph, positions, node_color=colors, node_size=240, ax=ax)
        if label_map:
            nx.draw_networkx_labels(graph, positions, labels=label_map, font_size=6, ax=ax)
        ax.set_title(f"Resolution {resolution:g} · {len(groups)} communities")
        ax.set_axis_off()

    for ax in axes.flat[len(entries):]:
        ax.set_visible(False)
    fig.suptitle("Louvain communities across resolution settings")
    fig.tight_layout()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output


def plot_community_methods(graph, results, output_path, *, labels=True, seed=7):
    """Compare community groups from multiple algorithms in one figure.

    ``results`` maps method names to ``communities`` result dictionaries.
    Clique memberships can overlap; overlapping nodes are marked in dark gray.
    """
    if not results:
        raise ValueError("At least one method result is required")
    positions = nx.spring_layout(graph, seed=seed)
    entries = list(results.items())
    columns = min(3, len(entries))
    rows = (len(entries) + columns - 1) // columns
    fig, axes = plt.subplots(rows, columns, figsize=(6 * columns, 5.5 * rows), squeeze=False)
    palette = plt.get_cmap("tab20")
    label_map = ({n: graph.nodes[n].get("name", str(n)) for n in graph}
                 if labels is True else labels if labels else {})
    for ax, (method, result) in zip(axes.flat, entries):
        memberships = {node: [] for node in graph}
        for index, group in enumerate(result["groups"]):
            for node in group:
                if node in memberships:
                    memberships[node].append(index)
        colors = [
            "#3d3d3d" if len(memberships[node]) > 1
            else palette(memberships[node][0] % 20) if memberships[node]
            else "#d9d9d9"
            for node in graph
        ]
        nx.draw_networkx_edges(graph, positions, edge_color="black", alpha=0.3,
                               arrows=graph.is_directed(), ax=ax)
        nx.draw_networkx_nodes(graph, positions, node_color=colors, node_size=240, ax=ax)
        if label_map:
            nx.draw_networkx_labels(graph, positions, labels=label_map, font_size=6, ax=ax)
        ax.set_title(f"{method.replace('_', ' ').title()} · {len(result['groups'])} groups")
        ax.set_axis_off()
    for ax in axes.flat[len(entries):]:
        ax.set_visible(False)
    fig.suptitle("Community detection methods (excluding Louvain)")
    fig.tight_layout()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output


def plot_centrality_comparison(graph, values, output_path, *, labels=True, seed=7):
    """Save all supplied centrality score maps in one multi-panel figure.

    ``values`` maps metric names to node-score dictionaries. Both panels use
    the same layout and independent colour scales so each score's variation
    is visible.
    """
    metrics = list(values.items())
    if not metrics:
        raise ValueError("At least one centrality result is required")
    positions = nx.spring_layout(graph, seed=seed)
    label_map = ({n: graph.nodes[n].get("name", str(n)) for n in graph}
                 if labels is True else labels if labels else {})
    fig, axes = plt.subplots(1, len(metrics), figsize=(7 * len(metrics), 6), squeeze=False)
    for ax, (metric, scores) in zip(axes.flat, metrics):
        colors = [scores.get(node, 0) for node in graph]
        nx.draw_networkx_edges(graph, positions, edge_color="black", alpha=0.35,
                               arrows=graph.is_directed(), ax=ax)
        nodes = nx.draw_networkx_nodes(graph, positions, node_color=colors,
                                       node_size=260, cmap="magma", ax=ax)
        if label_map:
            nx.draw_networkx_labels(graph, positions, labels=label_map, font_size=6, ax=ax)
        fig.colorbar(nodes, ax=ax, label=metric.replace("_", " "), shrink=0.75)
        ax.set_title(metric.replace("_", " ").title())
        ax.set_axis_off()
    fig.suptitle("Centrality comparison")
    fig.tight_layout()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output


def plot_multiple_paths(graph, paths, output_path, *, labels=True, seed=7):
    """Plot several paths on one graph with a distinct colour per path.

    ``paths`` maps display names to ordered node lists. Shared nodes and edges
    may show multiple path colours, indicating overlap.
    """
    if not paths:
        raise ValueError("At least one path is required")
    positions = nx.spring_layout(graph, seed=seed)
    label_map = ({n: graph.nodes[n].get("name", str(n)) for n in graph}
                 if labels is True else labels if labels else {})
    palette = ["#e6194b", "#4363d8", "#3cb44b"]
    fig, ax = plt.subplots(figsize=(12, 9))
    nx.draw_networkx_edges(graph, positions, edge_color="black", alpha=0.3,
                           arrows=graph.is_directed(), ax=ax)
    nx.draw_networkx_nodes(graph, positions, node_color="#c8c8c8", node_size=220, ax=ax)
    if label_map:
        nx.draw_networkx_labels(graph, positions, labels=label_map, font_size=7, ax=ax)

    for index, (name, path) in enumerate(paths.items()):
        color = palette[index % len(palette)]
        path_edges = list(zip(path, path[1:]))
        nx.draw_networkx_edges(
            graph, positions, edgelist=path_edges, edge_color=color,
            width=4, arrows=graph.is_directed(), connectionstyle=f"arc3,rad={0.14 if index == 0 else -0.14}",
            min_source_margin=10, min_target_margin=10, ax=ax,
        )
        nx.draw_networkx_nodes(graph, positions, nodelist=list(path), node_color=color,
                               node_size=330, edgecolors="white", linewidths=1.5, ax=ax)
        nx.draw_networkx_nodes(graph, positions, nodelist=[path[0]], node_color=color,
                               node_shape="s", node_size=430, edgecolors="black", linewidths=1.5, ax=ax)
        nx.draw_networkx_nodes(graph, positions, nodelist=[path[-1]], node_color=color,
                               node_shape="D", node_size=430, edgecolors="black", linewidths=1.5, ax=ax)
    from matplotlib.lines import Line2D
    handles = [Line2D([0], [0], color=palette[i % len(palette)], lw=3, label=name)
               for i, name in enumerate(paths)]
    ax.legend(handles=handles, loc="best")
    ax.set_title("Shortest paths from the same source")
    ax.set_axis_off()
    fig.tight_layout()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output


def plot_node_metric_panels(graph, values, output_path, *, figure_title, labels=True, seed=7):
    """Plot several node-level metric maps side by side on one shared layout."""
    if not values:
        raise ValueError("At least one node metric is required")
    positions = nx.spring_layout(graph, seed=seed)
    label_map = ({n: graph.nodes[n].get("name", str(n)) for n in graph}
                 if labels is True else labels if labels else {})
    entries = list(values.items())
    columns = min(3, len(entries))
    rows = (len(entries) + columns - 1) // columns
    fig, axes = plt.subplots(rows, columns, figsize=(7 * columns, 6 * rows), squeeze=False)
    for ax, (metric, scores) in zip(axes.flat, entries):
        nodes = nx.draw_networkx_nodes(
            graph, positions, node_color=[scores.get(node, 0) for node in graph],
            node_size=260, cmap="magma", ax=ax,
        )
        nx.draw_networkx_edges(graph, positions, edge_color="black", alpha=0.3,
                               arrows=graph.is_directed(), ax=ax)
        if label_map:
            nx.draw_networkx_labels(graph, positions, labels=label_map, font_size=6, ax=ax)
        fig.colorbar(nodes, ax=ax, label=metric, shrink=0.75)
        ax.set_title(metric)
        ax.set_axis_off()
    for ax in axes.flat[len(entries):]:
        ax.set_visible(False)
    fig.suptitle(figure_title)
    fig.tight_layout()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output
