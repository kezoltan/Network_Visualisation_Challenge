
"""
Connect the network reader and the two existing exporters.

Author(s): CJ
"""

from pathlib import Path

from src.file_manager.get_networkx import retrieve_networkx_object as retrieve_network
from src.file_manager.graphml_manager.to_graphml import convert_to_graphml

from .sbml_manager.networkx_to_sbml import export_sbml


def run_pipeline(input_path, *, valid_extensions, graphml_path=None, sbml_path=None):
    """Load a network once and export the requested file formats.

    Parameters
    ----------
    input_path : str or pathlib.Path
        Original supported network file.
    graphml_path : str or pathlib.Path, optional
        GraphML destination. Omit to skip GraphML export.
    sbml_path : str or pathlib.Path, optional
        SBML destination (.sbml or .xml). Omit to skip SBML export.
    

    Returns
    -------
    dict
        Source NetworkX graph under ``graph`` and output Path objects under
        ``graphml_path`` and ``sbml_path`` (None for unrequested outputs).

    Raises
    ------
    ValueError
        If no output is requested, an extension is invalid or paths conflict.
    FileExistsError
        If an output already exists. Use a new destination or call the
        individual exporter explicitly to replace a file.

    Notes
    -----
    Each exporter performs its own validation. If the second export fails,
    the first validated output remains available. No intermediate GraphML
    is required for SBML-only export. This function does not compare an
    independent reference or request full annotated-file libSBML validation.
    """
    source = Path(input_path)
    graphml = Path(graphml_path) if graphml_path is not None else None
    sbml = Path(sbml_path) if sbml_path is not None else None

    if graphml is None and sbml is None:
        raise ValueError("Choose at least one output format.")

    if graphml is not None and graphml.suffix.lower() != ".graphml":
        raise ValueError("GraphML output must end in .graphml.")

    if sbml is not None and sbml.suffix.lower() not in (".sbml", ".xml"):
        raise ValueError("SBML output must end in .sbml or .xml.")

    # Check both destinations before either exporter writes a file.
    outputs = [path for path in (graphml, sbml) if path is not None]

    if len({path.resolve() for path in [source, *outputs]}) != len(outputs) + 1:
        raise ValueError("Input and output paths must be distinct.")

    for path in outputs:
        if path.exists():
            raise FileExistsError(path)

    if graphml is not None:
        graph = convert_to_graphml(source, graphml, valid_extensions)
    else:
        graph = retrieve_network(source, valid_extensions)

    if sbml is not None:
        export_sbml(graph, sbml)

    return {
        "graph": graph,
        "graphml_path": graphml,
        "sbml_path": sbml,
    }
