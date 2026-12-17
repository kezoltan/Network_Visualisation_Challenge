"""Configuration file for the Sphinx documentation builder."""
#
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
import sys

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'Biological Network Visualisation Software'
copyright = '2026, Katie Zoltan, Melina Bell, Carl Jones, Laura Davidson, Xiang Li, Ruby Croxton'
author = 'Katie Zoltan, Melina Bell, Carl Jones, Laura Davidson, Xiang Li, Ruby Croxton'
release = '0.1'

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

sys.path.insert(0, os.path.abspath(".."))
sys.path.insert(0, os.path.abspath("../src"))

extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon", 'myst_parser']

autodoc_default_options = {
    "members": True,
    "undoc-members": False,
    "show-inheritance": True,
}

templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']



# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = 'furo'
# html_static_path = ['_static']
