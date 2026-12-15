
# December 2026
# Author: KZ

# File management helper functions for backend

from pathlib import Path
from fixed_parameters import user_input_loc
from uuid import uuid4
import shutil

def create_session_directory(parent_loc=user_input_loc):
    """
    Create a unique directory for a network comparison session.

    Parameters
    ----------
    loc : str or Path, optional
        Parent directory in which to create the session directory.

    Returns
    -------
    Path
        Path to the newly created session directory.
    """
    # Create a unique subfolder in the input directory for data upload
    session_loc = Path(parent_loc) / str(uuid4())
    session_loc.mkdir(parents=True, exist_ok=False)

    return session_loc

def cleanup_session(loc):
    """
    Removes the folder for a given session.

    Parameters
    ----------
    loc : str or Path
        The path to the session folder where files should be deleted.
    """
    
    raise NotImplementedError("Potentially unsafe cleanup functions not yet implemented.")
    # Convert to path object
    loc = Path(loc)

    # Validation:

    if not loc.exists():
        raise FileNotFoundError(f"Session directory {loc} does not exist.")

    if not loc.is_dir():
        raise NotADirectoryError(f"Location {loc} must be a directory.")

    # Delete the session

def file_upload(file_path_list, loc=None):
    """
    Validate files specified at locations in file_path_list and save them,
    either to loc if specified or otherwise a new session directory is created.
    
    If files are accepted, convert them to networkx format.

    Parameters
    ----------
    file_path_list : list of str
        List of string paths to network files on the local machine.
    loc : str, optional
        Path to an existing session directory. If None, a new
        session directory is created.

    Returns
    -------
    Path
        Path to the session directory containing the newly uploaded files.
    """
    valid_extensions = [".graphml", ".networkx"]
    
    if not isinstance(file_path_list, list):
        raise TypeError("A list of file paths must be supplied.")
    
    num_graphs = len(file_path_list)
    
    # Allow only 1 or 2 networks for visualisation at present

    if num_graphs < 1 or num_graphs > 2:
        raise ValueError(f"Number of files to upload: {num_graphs} is not compatible, select 1 or 2 networks to inspect. See src/file_manager/fixed_parameters.py.")

    # Validation: check that all paths exist and that they are compatible file types

    for f_path in file_path_list:
        f_path = Path(f_path)
        
        if not f_path.exists():
            raise FileNotFoundError(f"File location {f_path} does not exist; aborting.")
        
        if f_path.is_dir():
            raise IsADirectoryError(f"Location {f_path} is a directory; aborting.")
        
        f_type = Path(f_path).suffix.lower()
        if f_type not in valid_extensions:
            raise ValueError(f"File at location {f_path} with extension {f_type} is not valid,"
                                f"supply either .networkx (preferred) or .graphml file types; aborting.")

    # Check for duplicate filenames

    filenames = [Path(f_path).name.lower() for f_path in file_path_list]

    if len(filenames) != len(set(filenames)):
        raise ValueError("Duplicate filenames supplied; aborting.")

    # Create a new session for this user run and check it

    if loc is None:
        loc = create_session_directory()
    else:
        loc = Path(loc).resolve()
        if not loc.exists():
            raise FileNotFoundError(f"Directory {loc} does not exist.")
        if not loc.is_dir():
            raise NotADirectoryError(f"Location {loc} is not a directory.")

    # Clean up old files -- should not need given session structure

    # if cleanup:
    #     cleanup_files(loc=loc)

    # Lastly, copy new files into the loc folder

    for f_path in file_path_list:
        shutil.copy(f_path, loc)

    return loc # The location of the successfully uploaded files
