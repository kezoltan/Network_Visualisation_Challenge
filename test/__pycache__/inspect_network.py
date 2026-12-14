from pathlib import Path

import networkx as nx

## This needs to be the exact path to the test directory, 
## otherwise the test will fail
filename = "MASLD_directed_network.graphml"

## Look for the graphml file in the same folder as this script
file_path = Path(__file__).parent / filename

## Read the file and store the network in a variable called graph
graph = nx.read_graphml(file_path)

print("Nodes:", graph.number_of_nodes())
print("Edges:", graph.number_of_edges())
print("Directed", graph.is_directed())

print("\nFirst 3 nodes and their attributes:")
for node_id, attributes in list(graph.nodes(data=True))[:3]:
    print(f"Node ID: {node_id}, Attributes: {attributes}")

print("\nFirst 3 edges and their attributes:")
for source, target, attributes in list(graph.edges(data=True))[:3]:
    print(source, "->" if graph.is_directed() else "-", target, "Attributes:", attributes)