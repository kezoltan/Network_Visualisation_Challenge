For authors to read only. 

In this folder I included the output images from a run of main.py, which runs Melina's filtering into the terminal first and then produces Katie's images. 

I have a few thoughts of things we could change at a later date:

- We need a better way to deal with the enormous number of nodes. The pictures look terrible if there is more than 100 odd nodes, which requires very stringent filtering.
- It should be clear whether the node filtering by e.g. degree is inclusive of the min and max degrees or not? I assume it is?
- The graphs produced lack many edges - how was the filtering done? Were induced subgraphs produced?
- As our supervisor suggested, we should consider identifying the communities first, saving those, then filtering as well - this would help make the networks smaller.
- Cleanup functions for old sessions would be useful

I changed Melina's network filtering main slightly to not prompt for a file path - main.py deals with this and provides the graph to the function instead.
