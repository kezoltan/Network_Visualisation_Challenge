
"""Run a single, unique graph comparison session.

This should be the only file that a user needs to interact with.
"""

# December 2026
# Author(s): KZ, CJ, MB, LD, RC, XL

# Run a single, unique graph comparison session from this file
# This should be the only file that a user need interact with

from pathlib import Path

from src.file_manager.graphml_manager.validate_graphml import retrieve_networkx_object
from src.file_manager.upload_files import file_upload

if __name__ == "__main__":

    # Start a new session and upload files:

    file_path_list = None # Set to a list of str if you want to avoid reuploading, otherwise leave
    session_dir = file_upload(file_path_list=file_path_list)

    # Create the NetworkX objects:

    graphs = [retrieve_networkx_object(file_path)
        for file_path in Path(session_dir).iterdir()
        if file_path.is_file()]
    
    # Maybe check for issues but we should be clear here - maybe could check for cleanup

    

    # Run the exporter pipeline as needed
        








