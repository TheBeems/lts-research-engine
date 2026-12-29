# A finite order versus a theorem

Suppose the assigned graph has vertices 0,1,2 and edges 0→2 and 1→2.
A topological order must be a permutation. The list [1,0,2] passes,
while [1,1,2] duplicates a vertex. After checking the vertex set and
length, build inverse positions and test every directed edge strictly.
A self-loop immediately fails. With indexed vertices and constant-time
array access the checks take O(V+E) time and O(V) extra space.

If the actual Lean target quantifies over all finite acyclic directed
graphs, this instance is insufficient. A nonempty finite acyclic graph
has a source. Otherwise repeatedly following predecessors eventually
repeats a vertex, producing a cycle. Delete a source, use induction on
vertex count, then prepend it. Check the empty graph and prove the
transport of labels and edge inequalities back to the original graph.
Use the exact assigned type and its definition of cycles.
