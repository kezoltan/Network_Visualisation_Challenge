
"""Run a single, unique graph comparison session.

This should be the only file that a user needs to interact with.
"""

# December 2026
# Author(s): KZ, CJ, MB, LD, RC, XL

# Run a single, unique graph comparison session from this file
# This should be the only file that a user need interact with

from pathlib import Path

import networkx as nx

from src.file_manager.get_networkx import retrieve_networkx_object
from src.file_manager.upload_files import file_upload

repo_root = Path(__file__).resolve().parent.parent
user_input_loc = repo_root / "data" / "user_input"

valid_extensions = {
        ".graphml": nx.read_graphml,
        ".gml": nx.read_gml,
        ".gexf": nx.read_gexf} # Must be in file suffix format


if __name__ == "__main__":

    # Start a new session and upload files:

    file_path_list = None # Set to a list of str if you want to avoid reuploading, otherwise leave
    session_dir = file_upload(file_path_list=file_path_list, parent_loc=user_input_loc, valid_extensions=valid_extensions)

    # Create the NetworkX objects:

    graphs = [retrieve_networkx_object(file_path, valid_extensions)
        for file_path in Path(session_dir).iterdir()
        if file_path.is_file()]
    
    # Maybe check for issues but we should be clear here - maybe could check for cleanup

    

    # Run the exporter pipeline as needed
        








