File Management: Loading, Coverting and Cleaning Up Files
=========================================================

These functions are required for the essential file management within this 
repository. In particular, they are responsible for accepting user input files,
reading a variety of input file types as networkx objects, conversion of these
formats into SMBL, and cleaning up files once a user has completed any tasks 
they are working on.  

Upload and Load Files
---------------------

.. automodule:: file_manager.upload_files
   :members:

.. automodule:: file_manager.get_networkx
   :members:

Export Pipeline
---------------

.. automodule:: file_manager.export_files
   :members:

GraphML Format Manager
----------------------

.. automodule:: file_manager.graphml_manager.to_graphml
   :members:

.. automodule:: file_manager.graphml_manager.validate_graphml
   :members:

SBML Format Manager
-------------------

.. automodule:: file_manager.sbml_manager.networkx_to_sbml
   :members:

.. automodule:: file_manager.sbml_manager.validate_sbml
   :members:

File Conversion Demo
--------------------

The interactive conversion demonstration is implemented in
``file_manager.demo.Demo``. Its user-facing instructions are in
``file_manager.demo.demo_help.md``.
