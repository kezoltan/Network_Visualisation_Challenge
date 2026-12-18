
# Demo - User Guide

I've put together some notes on how to get the conversion and
filtering demonstrations working and what they are doing.

## 1. Getting set up

If you haven't already downloaded the repository, open the terminal
in VS Code and run:

```powershell
cd ~/Desktop
git clone -b carl-simplified-conversion https://github.com/kezoltan/Network_Visualisation_Challenge.git
cd Network_Visualisation_Challenge
code .
```

Check that Python is installed:

```powershell
python --version
```

I've been using Python 3.13.

### Creating the virtual environment

The virtual environment keeps the libraries we need for this project
separate from other Python projects.

```powershell
python -m venv .venv
```

You only need to create this once.

### Activating the virtual environment

Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Mac/Linux:

```bash
source .venv/bin/activate
```

You should now see `(.venv)` at the start of your terminal.

If Windows won't let you activate it, try:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Then try activating it again.

### Installing the libraries

```powershell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

This should install the libraries we have listed in `pyproject.toml`.

When returning to the project, you only need to activate the
virtual environment again.

## 2. Running the conversion demo

From the main project directory, run:

```powershell
python -m test.Demo
```

The general logic of the conversion is:

Original file -> NetworkX -> GraphML -> Validation

Our retrieval function currently accepts GraphML, GML and GEXF files
using the existing NetworkX readers.

The demo uses the original directed MASLD network as an example.

## 3. Understanding the output

You should see the following network summary:

```text
Nodes: 7234
Edges: 75625
Directed: True
Multigraph: False
```

Nodes = biological entities within the network.

Edges = connections between those entities.

Directed = the connections have a defined direction.

Multigraph = whether multiple edges between the same nodes are supported.

The demo also shows examples of the biological information
associated with a node and an edge.

For example, n0 is the internal node ID and IL20RB is the gene name
stored against that node.

### Validation

To check that we haven't lost any information during conversion,
we read the exported GraphML file back into NetworkX and compare
it with the original network.

Original network -> Save GraphML -> Read back in -> Compare

This is what we mean by round-trip validation.

We check the node and edge counts, directionality, identifiers,
connections and associated metadata.

If validation passes, the file is saved here:

```text
results/demo_directed.graphml
```

You can now run the demo repeatedly without having to delete the
previous output. The previous file is replaced once the new file
has been successfully validated.

## 4. Running Laura's filtering demo

Once the conversion demo has been run, execute:

```powershell
python -m test.demo_name_filtering
```

There are three options:

| Option | What it does |
|---|---|
| 1 | Find a node by its biological name |
| 2 | Filter the network using a list of names |
| 3 | Look at the neighbouring nodes around a selected node |

### Option 1 - Finding a node

Try entering `IL20RB`.

This should return:

```text
Matching node IDs: ['n0']
```

### Option 2 - Filtering by names

Try entering:

```text
IL20RB, IL22RA1
```

This creates a smaller network containing the selected nodes
and any existing connections between them.

### Option 3 - Looking at neighbouring nodes

Try entering:

```text
Node name: IL20RB
Radius: 1
Direction: both
```

Radius is essentially how far away from the selected node we
want to look, measured by the number of connections.

Radius 0 = the matching node or nodes only.

Radius 1 = directly connected neighbours.

Radius 2 = nodes reachable within two connections.

Direction determines whether we follow incoming connections,
outgoing connections or both.

Options 2 and 3 save the filtered networks as GraphML files in
the results folder.

The original network remains unchanged.

## 5. Running the tests

To run all our automated tests:

```powershell
python -m pytest -q
```

The latest local test run returned 49 passing tests.

I've amended the integration test so that it now generates its
own temporary GraphML file and automatically removes it when
the test finishes.

This means we no longer need to run the demo before running
the automated tests.

## 6. Cleaning up

The demo files are kept in the results folder so that we can
look at them or use them for further analysis.

If you no longer need the prepared network, you can delete it
using:

```powershell
Remove-Item results/demo_directed.graphml
```

Any additional filtered files can also be deleted individually
when they are no longer needed.

We shouldn't need to commit these generated files to GitHub.

When you've finished working, you can leave the virtual
environment using:

```powershell
deactivate
```

This doesn't delete the environment or the libraries.

## 7. If something isn't working

- Check that your virtual environment is activated.
- Check that the libraries have been installed.
- Make sure your terminal is in the main project directory.
- Run the conversion demo before the interactive filtering demo.
- Use the terminal commands rather than the VS Code play button.

I've tested the functionality on my laptop using Windows and
Python 3.13, but haven't tested the setup on a completely fresh
machine yet. Please let me know if you encounter any issues!
