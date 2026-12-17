
After creating a new session, upload biological network files in one of the following file formats:

- NetworkX (preferred)
- GraphML

**Do not keep any other files in this folder or its subfolders** as they are likely to get cleaned up and deleted.

These files should be read using the conversion files in [src/read_and_convert_data](Network_Visualisation_Challenge/src/read_and_convert_data) and then deleted once they have been read (to ensure the program can be rerun without duplicating inputs).

We include a sample dataset in [data/example_MASLD_network](./example_MASLD_network/) which can be loaded into the user input location. Ensure that the data is duplicated into the user folder to avoid deletion -- copying of files rather than moving them should be prioritised.