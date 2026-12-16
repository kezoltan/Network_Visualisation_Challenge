
# File for fixed file locations and parameters used across files

import networkx as nx
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
user_input_loc = repo_root / "data" / "user_input"

valid_extensions = {
        ".graphml": nx.read_graphml,
        ".gml": nx.read_gml,
        ".gexf": nx.read_gexf} # Must be in file suffix format
