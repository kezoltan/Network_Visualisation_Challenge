Application Entry Point
=======================

``src.main`` is the repository's command-line entry point for the current
analysis workflow. It uploads the configured input network into a unique
session, creates a matching directory under ``results/``, loads the graph, and
writes community, centrality, clustering, and shortest-path figures there.

Run it from the repository root:

.. code-block:: console

   python -m src.main

The current example input is the saved directed MASLD subgraph. The
``valid_extensions`` mapping in ``src.main`` defines supported file suffixes
and their NetworkX readers.

.. automodule:: src.main
   :members:
