
# December 2026
# Author(s): KZ, CJ, MB, LD, RC, XL

# Run a single, unique graph comparison session from this file
# This should be the only file that a user need interact with

from src.file_manager.retrieve_and_validate_network import retrieve_networkx_object
from src.file_manager.upload_files import file_upload

if __name__ == "__main__":

    # Start a new session and upload files:

    file_path_list = None # Set to a list of str if you want to avoid reuploading, otherwise leave
    session_dir = file_upload(file_path_list=file_path_list)

    # Create the NetworkX object:

    for file in session_dir:
        # Create the graphs 
        # Maybe check for issues but we should be clear here - maybe could check for cleanup
        








