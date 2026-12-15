
# File for fixed file locations and parameters

from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
print(repo_root)
user_input_loc = repo_root / "data" / "user_input"
file_path_list = None # Set to a list of str if you want to avoid reuploading