
"""
Test NetworkX to SBML conversion using
three MASLD example networks.

Output files are saved directly in data/.
"""

from pathlib import Path

import libsbml
import networkx as nx

from Convert_to_SBML import (
    save_sbml,
    read_sbml_network,
    validate_round_trip
)


# 1. File paths

DATA_DIR = Path(__file__).resolve().parent

# Save SBML files alongside the MASLD GraphML files
OUTPUT_DIR = DATA_DIR


# 2. Test one network

def test_network(filename, model_id):

    print(f"\n=== Testing {model_id} ===", flush=True)

    input_path = DATA_DIR / filename

    if not input_path.exists():
        raise FileNotFoundError(input_path)

    # Read GraphML into NetworkX
    G = nx.read_graphml(input_path)

    print("Original nodes:", G.number_of_nodes())
    print("Original edges:", G.number_of_edges())
    print("Directed:", G.is_directed())
    print("Multigraph:", G.is_multigraph())

    # Convert NetworkX into SBML
    output_path = OUTPUT_DIR / f"{model_id}.sbml"

    save_sbml(
        G,
        output_path,
        model_id=model_id
    )

    print("SBML saved:", output_path, flush=True)

    # Restore graph from SBML
    restored = read_sbml_network(output_path)

    print("Restored nodes:", restored.number_of_nodes())
    print("Restored edges:", restored.number_of_edges())

    # Verify graph structure and attributes
    validate_round_trip(G, restored)

    print("Graph round-trip: PASSED")

    # Validate SBML document
    document = libsbml.readSBMLFromFile(
        str(output_path)
    )

    if document.getModel() is None:
        raise AssertionError("SBML model could not be read")

    issue_count = document.checkConsistency()

    errors = []
    warnings = []

    for i in range(issue_count):
        issue = document.getError(i)

        if issue.getSeverity() >= libsbml.LIBSBML_SEV_ERROR:
            errors.append(issue.getMessage())
        else:
            warnings.append(issue.getMessage())

    print("SBML errors:", len(errors))
    print("SBML warnings:", len(warnings))

    for message in errors[:5]:
        print("ERROR:", message)

    for message in warnings[:5]:
        print("WARNING:", message)

    if errors:
        raise AssertionError(
            f"SBML validation found {len(errors)} errors"
        )

    print(f"{model_id}: PASSED", flush=True)


# 3. Test all three networks

def main():

    networks = [
        (
            "MASLD_undirected_network.graphml",
            "MASLD_undirected"
        ),
        (
            "MASLD_directed_network.graphml",
            "MASLD_directed"
        ),
        (
            "reference_network.graphml",
            "reference_network"
        )
    ]

    for filename, model_id in networks:
        test_network(filename, model_id)

    print("\nAll MASLD network tests passed!")


if __name__ == "__main__":
    main()
