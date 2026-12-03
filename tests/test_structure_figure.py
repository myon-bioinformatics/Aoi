import unittest

from dragowing import structure_figure


class StructureFigureTests(unittest.TestCase):
    def test_uses_measured_coordinates_and_only_supplied_edges(self):
        atom = dict(type="Atom", chain="A", residue="CYS", element="S", name="SG", altloc="", x=1, y=2)
        nodes = [dict(atom, id="a0", z=3, residue_id="3"), dict(atom, id="a1", z=5, residue_id="40")]
        contact = dict(source="a0", target="a1", relation="nearAtom", labels=["disulfide-candidate"], distance_angstrom=2)
        graph = dict(schema="structure-graph/1", unit="angstrom", nodes=nodes, edges=[contact], model="1", contact_count=1)
        figure = structure_figure(graph)
        line, markers = figure["data"]
        self.assertEqual(line["z"], [3, 5, None])
        self.assertIn("2.000 Å", line["text"][0])
        self.assertEqual(markers["z"], [3, 5])
        self.assertEqual(figure["layout"]["scene"]["aspectmode"], "data")

    def test_chain_guides_keep_exact_coordinates_and_gaps(self):
        import json
        def atom(i, chain, residue, number, name, x):
            return dict(id=i, type="Atom", chain=chain, residue=residue,
                        residue_id=number, name=name, altloc="", element="C", x=x, y=2, z=3)
        nodes = [atom("a0", "A", "ALA", "1", "CA", 0),
                 atom("a1", "A", "GLY", "2", "CA", 4),
                 atom("a2", "A", "ALA", "4", "CA", 8),
                 atom("a3", "E", "DA", "1", "C4'", 1),
                 atom("a4", "E", "DT", "2", "C4'", 7),
                 atom("a5", "F", "DA", "1", "C4'", 2),
                 atom("a6", "F", "DT", "2", "C4'", 8)]
        graph = dict(schema="structure-graph/1", unit="angstrom", nodes=nodes,
                     edges=[], model="1", contact_count=0)
        paths = [dict(chain="A", kind="protein", atom_ids=["a0", "a1"]),
                 dict(chain="A", kind="protein", atom_ids=["a2"]),
                 dict(chain="E", kind="dna", atom_ids=["a3", "a4"]),
                 dict(chain="F", kind="dna", atom_ids=["a5", "a6"])]
        result = structure_figure(graph, group_by="chain", backbone_paths=paths)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        guides, markers = result["data"][:3], result["data"][3:]
        self.assertEqual(guides[0]["x"], [0, 4, None, 8, None])
        self.assertEqual(guides[0]["customdata"], ["a0", "a1", None, "a2", None])
        self.assertEqual(guides[0]["meta"]["atom_paths"], [["a0", "a1"], ["a2"]])
        self.assertEqual(guides[1]["x"], [1, 7, None])
        self.assertEqual(guides[2]["x"], [2, 8, None])
        self.assertEqual([m["ids"] for m in markers],
                         [["a0", "a1", "a2"], ["a3", "a4"], ["a5", "a6"]])
        self.assertEqual(len({m["marker"]["color"] for m in markers}), 3)
        for guide, mark in zip(guides, markers):
            self.assertEqual(guide["line"]["color"], mark["marker"]["color"])
            for i, x, y, z in zip(guide["customdata"], guide["x"], guide["y"], guide["z"]):
                if i is not None:
                    a = next(n for n in nodes if n["id"] == i)
                    self.assertEqual((x, y, z), (a["x"], a["y"], a["z"]))
        for bad in ([dict(chain="E", kind="dna", atom_ids=["a0"])],
                    [dict(chain="A", kind="protein", atom_ids=["missing"])],
                    [dict(chain="A", kind="protein", atom_ids=["a0", "a0"])],
                    [dict(chain="A", kind="dna", atom_ids=["a0"])]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                structure_figure(graph, backbone_paths=bad)
        with self.assertRaises(ValueError):
            structure_figure(graph, group_by="unknown")
