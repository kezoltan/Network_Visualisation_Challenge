
"""
File management helper functions for backend.

Author(s): KZ, CJ
"""

import shutil
from pathlib import Path
from uuid import uuid4


def create_session_directory(parent_loc):
    """
    Create a unique directory for a network comparison session.

    Parameters
    ----------
    parent_loc : str or Path
        Parent directory in which to create the session directory.

    Returns
    -------
    Path
        Path to the newly created session directory.
    """
    # Create a unique subfolder in the input directory for data upload
    session_id = str(uuid4())
    
    session_loc = Path(parent_loc) / session_id
    session_loc.mkdir(parents=True, exist_ok=False)

    return session_loc

def get_file_extension(f_path):
    """
    Retrieve the extension of the file at f_path, standardised.

    Parameters
    ----------
    f_path : str or Path

    Returns
    -------
    str
        File suffix, for example ".graphml".
    """
    f_path = Path(f_path)
    return Path(f_path).suffix.lower()

def check_valid_file(f_path, valid_extensions):
    """
    Validate the file at location f_path.

    Verify that the file extension supports an in-built NetworkX reader.

    Parameters
    ----------
    f_path : Path or str
        The location of a file to check.
        This function will not verify the validity of this path.
    valid_extensions : dict
        Keys are the graph file type suffixes that are accepted for upload.
        Values are the corresponding networkx reader functions. 

    Raises
    ------
    FileNotFoundError

    IsADirectoryError

    NotImplementedError

    ValueError

    Returns
    -------
    None
    """
    # Define the accepted input formats that support networkx reading
    f_path = Path(f_path)
    if not f_path.exists():
        raise FileNotFoundError(f"File location {f_path} does not exist; aborting.")

    if f_path.is_dir():
        raise IsADirectoryError(f"Location {f_path} is a directory; aborting.")
    
    f_type = get_file_extension(f_path)
    if f_type in [".rdata", ".rda"]:
        raise NotImplementedError("iGraph object to networkx object construction not available."
                                  "Please reach out to the repository managers for its inclusion in" \
                                  "future versions.")
    elif f_type not in valid_extensions:
        raise ValueError(f"File at location {f_path} with extension {f_type} is not valid,"
                         f"supply input file with compatible networkx reader; aborting.")

def create_results_folder(upload_location, results_parent=None):
    """Create a matching results subfolder for an uploaded session.

    The final path component of ``upload_location`` is used as the session
    name, so files from one upload session can be kept together under
    ``results/``. By default, ``results/`` is located at the repository root.

    Parameters
    ----------
    upload_location : str or Path
        Existing upload session directory (or a path within that directory).
    results_parent : str or Path, optional
        Parent directory for result sessions. Defaults to the repository's
        ``results`` directory.

    Returns
    -------
    Path
        The created or existing results directory for this upload session.

    Raises
    ------
    FileNotFoundError
        If ``upload_location`` does not exist.
    """
    upload_location = Path(upload_location).resolve()
    if not upload_location.exists():
        raise FileNotFoundError(f"Upload location {upload_location} does not exist.")

    # Accept either the session directory itself or a file inside it.
    session_directory = upload_location if upload_location.is_dir() else upload_location.parent
    session_name = session_directory.name
    if results_parent is None:
        results_parent = Path(__file__).resolve().parents[2] / "results"
    results_directory = Path(results_parent) / session_name
    results_directory.mkdir(parents=True, exist_ok=True)
    return results_directory


def file_upload(file_path_list, parent_loc, valid_extensions, loc=None):
    """
    Validate files specified at locations in file_path_list and save them.
    
    Either to loc if specified or otherwise a new session directory is created.
    If files are accepted, convert them to networkx format.

    Parameters
    ----------
    file_path_list : list of str
        List of string paths to network files on the local machine.
    parent_loc : str or Path
        Parent directory in which to create a session directory.
    valid_extensions : dict
        Keys are the graph file type suffixes that are accepted for upload.
        Values are the corresponding networkx reader functions.     
    loc : str, optional
        Path to an existing session directory. If None, a new
        session directory is created.

    Returns
    -------
    Path
        Path to the session directory containing the newly uploaded files.
    """
    if not isinstance(file_path_list, list):
        raise TypeError("A list of file paths must be supplied.")
    
    num_graphs = len(file_path_list)
    
    # Allow only 1 or 2 networks for visualisation at present

    if num_graphs < 1 or num_graphs > 2:
        raise ValueError(f"Number of files to upload: {num_graphs} is not compatible, select 1 or 2 networks to inspect. See src/file_manager/fixed_parameters.py.")

    # Validation: check that all paths exist and that they are compatible file types

    for f_path in file_path_list:
        f_path = Path(f_path)
        check_valid_file(f_path, valid_extensions)

    # Check for duplicate filenames

    filenames = [Path(f_path).name.lower() for f_path in file_path_list]

    if len(filenames) != len(set(filenames)):
        raise ValueError("Duplicate filenames supplied; aborting.")

    # Create a new session for this user run and check it

    if loc is None:
        loc = create_session_directory(parent_loc)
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

