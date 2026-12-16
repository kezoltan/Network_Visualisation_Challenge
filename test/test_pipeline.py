"""Test coordination between the reader and the two validated exporters."""

from pathlib import Path

import networkx as nx
import pytest

from src.file_manager import pipeline, retrieve_network
from src.file_manager.validate_sbml import read_sbml_network


@pytest.fixture
def source_file(tmp_path):
    """Create a small network file with parallel edges and an isolated node.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary directory supplied by pytest.

    Returns
    -------
    pathlib.Path
        Synthetic GraphML input.
    """
    graph = nx.MultiDiGraph(dataset="synthetic")
    graph.add_node("A", name="Gene A", active=True)
    graph.add_node("B", name="Gene B", active=False)
    graph.add_node("C", name="Isolated")
    graph.add_edge("A", "B", key="first", weight=0.5)
    graph.add_edge("A", "B", key="second", weight=0.8)
    path = tmp_path / "input.graphml"
    nx.write_graphml(graph, path)
    return path


@pytest.mark.parametrize("formats", ["graphml", "sbml", "both"])
def test_output_selection(source_file, tmp_path, formats):
    """Check that the pipeline produces only the requested output files.

    Parameters
    ----------
    source_file : pathlib.Path
        Synthetic GraphML input.
    tmp_path : pathlib.Path
        Temporary output directory.
    formats : str
        GraphML, SBML or both outputs.
    """
    graphml = tmp_path / "output.graphml" if formats in ("graphml", "both") else None
    sbml = tmp_path / "output.sbml" if formats in ("sbml", "both") else None
    result = pipeline.run_pipeline(source_file, graphml_path=graphml, sbml_path=sbml)
    assert result["graphml_path"] == graphml
    assert result["sbml_path"] == sbml
    assert result["graph"].number_of_nodes() == 3
    assert result["graph"].number_of_edges() == 2
    assert (tmp_path / "output.graphml").is_file() == (graphml is not None)
    assert (tmp_path / "output.sbml").is_file() == (sbml is not None)
    if sbml is not None:
        assert read_sbml_network(sbml).number_of_edges() == 2


@pytest.mark.parametrize("case", ["no_output", "invalid_suffix", "input_collision", "existing_sbml"])
def test_preflight(source_file, tmp_path, case):
    """Reject unsafe or invalid requests before any conversion starts.

    Parameters
    ----------
    source_file : pathlib.Path
        Synthetic source network.
    tmp_path : pathlib.Path
        Temporary directory.
    case : str
        Type of invalid request to exercise.
    """
    graphml, sbml = tmp_path / "output.graphml", tmp_path / "output.sbml"
    options = {"graphml_path": graphml, "sbml_path": sbml}
    error = ValueError
    if case == "no_output":
        options = {}
    elif case == "invalid_suffix":
        options["sbml_path"] = tmp_path / "output.csv"
    elif case == "input_collision":
        options["graphml_path"] = source_file
    else:
        sbml.write_bytes(b"existing")
        error = FileExistsError
    original = source_file.read_bytes()
    with pytest.raises(error):
        pipeline.run_pipeline(source_file, **options)
    assert not graphml.exists()
    assert source_file.read_bytes() == original
    if case == "existing_sbml":
        assert sbml.read_bytes() == b"existing"
    else:
        assert not sbml.exists()


def test_load_once_and_failed_sbml(source_file, tmp_path, monkeypatch):
    """Check one source read and safe handling of a failed second export.

    Parameters
    ----------
    source_file : pathlib.Path
        Synthetic GraphML input.
    tmp_path : pathlib.Path
        Temporary output directory.
    monkeypatch : pytest.MonkeyPatch
        Record reader calls and simulate a failed SBML export.
    """
    original = retrieve_network.retrieve_network
    calls = []

    def tracked_load(file_path, object_name=None):
        """Record the source path, then call the real network reader.

        Parameters
        ----------
        file_path : str or pathlib.Path
            Input file requested by the pipeline.
        object_name : str, optional
            Requested RData object name.

        Returns
        -------
        networkx.Graph
            Graph returned by the real reader.
        """
        calls.append(Path(file_path))
        return original(file_path, object_name)

    def fail_export(graph, output_path):
        """Simulate an SBML export error.

        Parameters
        ----------
        graph : networkx.Graph
            Source graph passed to the exporter.
        output_path : pathlib.Path
            Requested destination; deliberately not written.

        Raises
        ------
        ValueError
            Always, to exercise the pipeline failure path.
        """
        raise ValueError("Simulated SBML failure")

    monkeypatch.setattr(retrieve_network, "retrieve_network", tracked_load)
    monkeypatch.setattr(pipeline, "retrieve_network", tracked_load)
    monkeypatch.setattr(pipeline, "export_sbml", fail_export)
    graphml, sbml = tmp_path / "output.graphml", tmp_path / "output.sbml"
    with pytest.raises(ValueError, match="Simulated SBML failure"):
        pipeline.run_pipeline(source_file, graphml_path=graphml, sbml_path=sbml)
    assert calls == [source_file]
    assert graphml.is_file()
    assert not sbml.exists()
    assert all(retrieve_network.validate_graphml(original(source_file), graphml).values())


@pytest.mark.parametrize("direction, edge_count", [("directed", 75625), ("undirected", 70398)])
def test_masld_pipeline(direction, edge_count, tmp_path):
    """Export both formats from the actual MASLD RData files.

    Parameters
    ----------
    direction : str
        Directed or undirected dataset.
    edge_count : int
        Previously verified edge count.
    tmp_path : pathlib.Path
        Temporary output directory.

    Notes
    -----
    The exporters already validate the outputs. Independent comparison
    with the R-generated GraphML is performed in test_retrieve_network.py.
    """
    folder = Path(__file__).resolve().parents[1] / "data" / "example_MASLD_network"
    source = folder / f"MASLD_unified_{direction}_network_with_semantics.RData"
    assert source.is_file(), f"Missing example dataset: {source}"
    result = pipeline.run_pipeline(
        source,
        graphml_path=tmp_path / f"{direction}.graphml",
        sbml_path=tmp_path / f"{direction}.sbml",
    )
    graph = result["graph"]
    assert graph.number_of_nodes() == 7234
    assert graph.number_of_edges() == edge_count
    assert graph.is_directed() == (direction == "directed")
    assert result["graphml_path"].is_file()
    assert result["sbml_path"].is_file()
