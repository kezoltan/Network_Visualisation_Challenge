def select(G, nodes, induced):
    """Return analysis graph and validated, ordered node selection."""
    nodes = list(G) if nodes is None else list(dict.fromkeys(nodes))
    missing = [n for n in nodes if n not in G]
    if missing:
        raise ValueError(f"Unknown nodes: {missing!r}")
    return (G.subgraph(nodes) if induced else G), nodes


def dispatch(options, metric):
    """Resolve a named metric."""
    if metric not in options:
        raise ValueError(f"Unknown metric {metric!r}; choose from {list(options)}")
    return options[metric]
