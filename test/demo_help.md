# Demonstration Module – User Guide

## 1. Purpose

I've put together a small demonstration script (`Demo.py`) to show how our individual conversion modules work together.

The demonstration:

- Imports the original directed MASLD RData file.
- Reconstructs the network in NetworkX.
- Exports the network to GraphML and SBML.
- Validates the preservation of existing biological information.
- Returns a NetworkX graph for further analysis and visualisation.

The idea is to demonstrate the functionality without having to interact with each individual module.

## 2. Running the demonstration

Ensure that you are in the main project directory and have activated your virtual environment.

From the VS Code terminal, run:

```powershell
python -m test.Demo
```

> **Note:** Running the script directly using the VS Code play button can cause a Python import error. Please use the terminal command above instead.

## 3. Generated files

The demonstration generates two files within the `results/` directory:

| File | Description |
|---|---|
| `demo_directed.graphml` | GraphML representation of the network |
| `demo_directed.sbml` | SBML representation with network annotations |

## 4. Understanding the output

The terminal will display a summary of the converted network and the results of the validation checks.

| Output | Explanation |
|---|---|
| Nodes | Number of biological nodes (7,234) |
| Edges | Number of connections between nodes (75,625) |
| Directed | Whether connections have a defined direction |
| Multigraph | Whether multiple edges between the same nodes are supported |
| Round-trip validation | Whether the exported network can be reconstructed without losing or altering existing information |
| Example node | Biological attributes associated with an individual gene |
| Example edge | Interaction labels, database annotations and numerical weights |

### Expected network summary

```text
=== NETWORK SUMMARY ===
Nodes: 7234
Edges: 75625
Directed: True
Multigraph: True
```

### SBML validation warnings

You will notice that libSBML reports:

- **0 core validation errors**
- **21,704 core validation warnings**

The warning count is consistent with the absence of quantitative information identified during synthetic testing, such as species concentrations, initial amounts and units.

I've avoided assigning arbitrary values to these fields as they are not provided in our original dataset.

Full annotated-file libSBML validation has not been performed on the complete MASLD network. However, all eight network round-trip validation checks have passed.

## 5. Running the demonstration more than once

Overwrite protection has been included to prevent existing network files from being accidentally replaced.

If you run the demonstration more than once, you may encounter the following error:

```text
FileExistsError: results\demo_directed.graphml
```

This is intentional and does not indicate a problem with the conversion itself.

If you no longer require the previous demonstration outputs, run:

```powershell
Remove-Item results/demo_directed.graphml
Remove-Item results/demo_directed.sbml
```

You can then rerun the demonstration:

```powershell
python -m test.Demo
```

> **Important:** These commands remove the two generated demonstration files only. They do not affect the original MASLD datasets.

Alternatively, you can change the output filenames within `Demo.py` if you wish to retain the previous results.

## 6. Accessing the NetworkX graph

The pipeline also returns the NetworkX graph itself, which can be accessed using:

```python
graph = result["graph"]
```

For example:

```python
print(graph.number_of_nodes())
print(graph.number_of_edges())
print(graph.nodes["n0"])
```

This should hopefully make it relatively straightforward to integrate the conversion functionality with our other modules for searching, filtering, analysis and visualisation without having to reload the network from a file.

Hey! If you want to try running the demonstration on your own laptop, I've put together the following steps.

**1. Download my branch from GitHub**

Open the terminal in VS Code and run:

```
cd ~/Desktop
git clone -b carl-simplified-conversion https://github.com/kezoltan/Network_Visualisation_Challenge.git
cd Network_Visualisation_Challenge
code .
```

**2. Set up and activate a virtual environment**

```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If you have issues activating the environment on Windows, run:

```
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Then try activating it again.

**3. Install the dependencies**

```
python -m pip install --upgrade pip
python -m pip install -e .
```

This should install all the required libraries from the `pyproject.toml` file.

**4. Run the demonstration**

```
python -m test.Demo
```

This should automatically retrieve the directed MASLD network, convert it to GraphML and SBML, perform the validation checks and print a summary of the network.

Both output files will be saved in the `results` folder.

**5. If you want to run it again**

I've included overwrite protection, so you'll need to clear the previously generated files before running the demonstration again.

```
Remove-Item results/demo_directed.graphml
Remove-Item results/demo_directed.sbml
python -m test.Demo
```

**6. If you want to run the automated tests**

```
python -m pip install pytest
python -m pytest test/test_retrieve_network.py test/test_networkx_to_sbml.py test/test_pipeline.py -q
```

You should get 31 passing tests.

I've tested the functionality on my laptop but haven't yet tested the installation process on a completely fresh machine, so please let me know if you encounter any issues!

These instructions are for Windows and PowerShell. Also, as this is on a separate branch, nothing you do here should interfere with the main branch.