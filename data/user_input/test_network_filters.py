import tempfile
import unittest
from pathlib import Path
import networkx as nx
from network_filters import *


class FilterTests(unittest.TestCase):
    def setUp(self):
        self.g = nx.MultiDiGraph(project='test', node_default={'flag': False})
        self.g.add_nodes_from([('A', {'flag': True, 'type': 'gene'}),
                               ('B', {'flag': False, 'type': 'protein'}),
                               ('C', {'type': 'protein'}), ('D', {})])
        self.g.add_edge('A', 'B', key='x', source=True, interaction='activation', weight=2.0)
        self.g.add_edge('A', 'B', key='y', source=False, interaction='inhibition')
        self.g.add_edge('B', 'C', key='z', source=True, interaction='activation')
        self.g.add_edge('C', 'C', key='loop', source=False, interaction='inhibition')

    def test_degree(self):
        self.assertEqual(set(filter_nodes_by_degree(self.g, 2, 2)), {'A'})
        self.assertEqual(set(filter_nodes_by_degree(self.g, max_degree=0)), {'D'})
        self.assertEqual(set(filter_nodes_by_degree(self.g, min_degree=3)), {'B','C'})
        self.assertEqual(set(filter_nodes_by_degree(self.g, min_degree=2, degree_type='in')), {'B','C'})
        self.assertEqual(set(filter_nodes_by_degree(self.g, min_degree=2, degree_type='out')), {'A'})
        with self.assertRaises(ValueError): filter_nodes_by_degree(self.g, 4, 2)

    def test_attributes(self):
        self.assertEqual(set(filter_nodes_by_attribute(self.g, 'flag', True)), {'A'})
        self.assertEqual(set(filter_nodes_by_attribute(self.g, 'flag', False)), {'B','C','D'})
        self.assertEqual(set(filter_nodes_by_type(self.g, 'protein', 'type')), {'B','C'})
        self.assertEqual(inspect_node_attributes(self.g)['flag'], {True:1, False:3})
        self.assertEqual(inspect_edge_attributes(self.g)['source'], {True:2, False:2})
        with self.assertRaises(ValueError): filter_nodes_by_type(self.g, 'gene', 'absent')
        with self.assertRaises(ValueError): filter_edges_by_attribute(self.g, 'absent', True)

    def test_edges(self):
        result = filter_edges_by_attribute(self.g, 'source', True)
        self.assertEqual(set(result), set(self.g))
        self.assertEqual(set(result.edges(keys=True)), {('A','B','x'), ('B','C','z')})
        self.assertEqual(result['A']['B']['x'], self.g['A']['B']['x'])
        self.assertTrue(result.is_directed() and result.is_multigraph())
        self.assertEqual(result.graph, self.g.graph)
        result.remove_node('A')
        self.assertEqual(self.g.number_of_edges(), 4)
        result = filter_edges_by_type(self.g, 'activation', 'interaction', keep_isolates=False)
        self.assertEqual(set(result), {'A','B','C'})
        self.assertEqual(set(filter_edges_by_attribute(self.g, 'source', 'True', keep_isolates=False)), set())

    def test_order(self):
        first = filter_nodes_by_degree(filter_edges_by_attribute(self.g, 'source', True), min_degree=2)
        second = filter_edges_by_attribute(filter_nodes_by_degree(self.g, min_degree=2), 'source', True)
        self.assertEqual(set(first), {'B'})
        self.assertEqual(set(second), {'A','B','C'})

    def test_graphml(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'source.graphml'
            output = Path(tmp)/'filtered.graphml'
            nx.write_graphml(self.g, source)
            original = load_network(source)
            result = filter_edges_by_attribute(original, 'source', True)
            export_network(result, output, input_path=source)
            loaded = load_network(output)
            self.assertTrue(loaded.is_directed())
            self.assertEqual(loaded.number_of_edges(), 2)
            self.assertEqual(loaded.graph['project'], 'test')
            self.assertEqual(loaded.nodes['A']['flag'], True)
            with self.assertRaises(ValueError): export_network(result, source, input_path=source)
            with self.assertRaises(FileExistsError): export_network(result, output, input_path=source)


if __name__ == '__main__':
    unittest.main()
