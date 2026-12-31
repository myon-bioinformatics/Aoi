"""Unit tests for Aoi grouplib finite group and category primitives."""

from __future__ import annotations

import unittest

from grouplib import (
    alternating_group,
    burnside_orbit_count,
    cayley_table,
    compose_perm,
    conjugacy_classes,
    cycle_decomposition,
    cycle_type,
    cyclic_group,
    dihedral_group,
    generate_subgroup,
    generator_tuple_orbits,
    group_action_orbit,
    group_action_stabilizer,
    group_as_category,
    identity_perm,
    invert_perm,
    is_homomorphism,
    orbit_stabilizer_check,
    perm_order,
    perm_parity,
    permutation_character,
    permutation_matrix,
    symmetric_group,
    validate_permutation,
    verify_category,
    verify_functor,
    verify_natural_transformation,
)


class SymmetricGroupTests(unittest.TestCase):
    def test_generator_tuple_orbits_do_not_enumerate_s8(self) -> None:
        # The transposition and the 8-cycle generate S8, but its order 40320
        # exceeds the full subgroup API's default bound. The tuple action is small.
        gens = ((1, 0, 2, 3, 4, 5, 6, 7), (1, 2, 3, 4, 5, 6, 7, 0))
        with self.assertRaisesRegex(ValueError, "max_order"):
            generate_subgroup(gens)
        self.assertEqual(generator_tuple_orbits(gens, max_steps=16),
                         [[(point,) for point in range(8)]])
        directed = [(a, b) for a in range(8) for b in range(8)]
        partitions = generator_tuple_orbits(gens, directed, max_steps=128)
        self.assertEqual([len(orbit) for orbit in partitions], [8, 56])
        self.assertEqual(partitions[0], [(point, point) for point in range(8)])
        self.assertEqual(partitions[1], [(a, b) for a, b in directed if a != b])
        undirected = [(a, b) for a in range(8) for b in range(a, 8)]
        result = generator_tuple_orbits(gens, undirected, unordered=True)
        self.assertEqual([len(orbit) for orbit in result], [8, 28])
        self.assertEqual(result[1], [(a, b) for a, b in undirected if a != b])
        self.assertEqual(generator_tuple_orbits(reversed(gens), reversed(undirected), unordered=True), result)

    def test_generator_tuple_orbits_respect_orientation_and_domain_closure(self) -> None:
        rotate = (1, 2, 3, 0)
        reflect = (3, 2, 1, 0)
        directed = [(i, (i + 1) % 4) for i in range(4)]
        self.assertEqual(generator_tuple_orbits([rotate], directed), [sorted(directed)])
        with self.assertRaisesRegex(ValueError, "not closed"):
            generator_tuple_orbits([rotate, reflect], directed)
        normalized = sorted(tuple(sorted(pair)) for pair in directed)
        self.assertEqual(generator_tuple_orbits([rotate, reflect], directed, unordered=True), [normalized])
        self.assertEqual(generator_tuple_orbits([identity_perm(4)], [(0, 1), (1, 0)]), [[(0, 1)], [(1, 0)]])
        self.assertEqual(generator_tuple_orbits([identity_perm(4)], []), [])
        # Compare the point partition to the existing enumerated-group API.
        generators = [(1, 0, 3, 2, 4)]
        group = generate_subgroup(generators)["elements"]
        expected = sorted({tuple(group_action_orbit(group, i)) for i in range(5)})
        self.assertEqual(generator_tuple_orbits(generators),
                         [[(i,) for i in orbit] for orbit in expected])

    def test_generator_tuple_orbits_reject_bad_or_exhausted_inputs(self) -> None:
        g = (1, 0, 2)
        invalid = (
            ([], None, {}, "generators"),
            (None, None, {}, "iterable"),
            ([(0, 0, 2)], None, {}, "bijection"),
            ([g, (1, 0)], None, {}, "degree"),
            ([g], 42, {}, "iterable"),
            ([g], [(0,), (0, 1)], {}, "arity"),
            ([g], [()], {}, "arity"),
            ([g], [(True,)], {}, "integer"),
            ([g], [(float("inf"),)], {}, "integer"),
            ([g], [(3,)], {}, "tuple point"),
            ([g], [(0, 1), (1, 0)], {"unordered": True}, "unique"),
            ([g], [(0,), (0,)], {}, "unique"),
            ([g], [(0,)], {}, "not closed"),
            ([g], None, {"unordered": 1}, "bool"),
            ([g], None, {"max_items": 2}, "max_items"),
            ([g], None, {"max_steps": 2}, "max_steps"),
            ([g, g, g], [], {"max_steps": 2}, "generator input"),
            ([g], [], {"max_items": 0}, "max_items"),
            ([g], [], {"max_steps": 0}, "max_steps"),
        )
        for generators, items, kwargs, reason in invalid:
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(ValueError, reason):
                    generator_tuple_orbits(generators, items, **kwargs)

    def test_standard_groups_and_conjugacy_classes(self) -> None:
        self.assertEqual(len(cyclic_group(4)), 4)
        self.assertEqual(len(dihedral_group(4)), 8)
        s3 = symmetric_group(3)
        s4 = symmetric_group(4)
        a4 = alternating_group(4)
        self.assertEqual(len(s3), 6)
        self.assertEqual(len(s4), 24)
        self.assertEqual(len(a4), 12)
        self.assertEqual(sorted(len(c) for c in conjugacy_classes(s3)), [1, 2, 3])
        self.assertEqual(sorted(len(c) for c in conjugacy_classes(s4)), [1, 3, 6, 6, 8])

        tbl_c4 = cayley_table(cyclic_group(4))
        tbl_s3 = cayley_table(s3)
        self.assertTrue(tbl_c4["is_abelian"])
        self.assertFalse(tbl_s3["is_abelian"])

    def test_cycles_parity_and_matrix_character(self) -> None:
        p = (1, 2, 0, 4, 3)
        self.assertEqual(cycle_decomposition(p), [(0, 1, 2), (3, 4)])
        self.assertEqual(cycle_type(p), (3, 2))
        self.assertEqual(perm_order(p), 6)
        parity = perm_parity(p)
        self.assertEqual(parity["transposition_count"], 3)
        self.assertEqual(parity["sign"], -1)
        self.assertFalse(parity["is_even"])
        self.assertEqual(compose_perm(p, invert_perm(p)), identity_perm(5))
        mat = permutation_matrix(p)
        trace = sum(mat[i][i] for i in range(5))
        self.assertEqual(trace, permutation_character(p))
        self.assertEqual(trace, 0)
        self.assertEqual(permutation_character((0, 2, 1, 3)), 2)

    def test_orbit_stabilizer_and_burnside_necklaces(self) -> None:
        d4 = dihedral_group(4)
        self.assertEqual(group_action_orbit(d4, 0), [0, 1, 2, 3])
        self.assertEqual(len(group_action_stabilizer(d4, 0)), 2)
        check = orbit_stabilizer_check(d4, 0)
        self.assertTrue(check["ok"])
        self.assertEqual(check["product"], 8)

        # Classic 2-colorings of a square under D4 = 6 distinct necklaces/bracelets.
        burn = burnside_orbit_count(d4, colors=2)
        self.assertEqual(burn["orbit_count"], 6)
        pts = burnside_orbit_count(d4)
        self.assertEqual(pts["orbit_count"], 1)

    def test_parity_homomorphism_s4_to_c2(self) -> None:
        s4 = symmetric_group(4)
        c2 = cyclic_group(2)
        mapping = {g: (c2[0] if perm_parity(g)["is_even"] else c2[1]) for g in s4}
        res = is_homomorphism(s4, mapping)
        self.assertTrue(res["ok"])
        self.assertEqual(res["domain_order"], 24)
        self.assertEqual(res["kernel_order"], 12)
        self.assertEqual(res["image_order"], 2)

        # Break the mapping on one element.
        broken = dict(mapping)
        broken[s4[0]] = c2[1]
        self.assertFalse(is_homomorphism(s4, broken)["ok"])

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_permutation((0, 0))
        with self.assertRaises(ValueError):
            validate_permutation((True, False))  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            generate_subgroup(((1, 0), (1, 2, 0)))
        with self.assertRaises(ValueError):
            generate_subgroup(((1, 0, 2), (0, 2, 1)), max_order=3)
        with self.assertRaises(ValueError):
            cayley_table(((0, 1, 2), (1, 2, 0)))  # missing inverse (2, 0, 1)


class CategoryAndNaturalTransformationTests(unittest.TestCase):
    def test_group_delooping_functor_and_conjugation_nattrans(self) -> None:
        s3 = symmetric_group(3)
        c2 = cyclic_group(2)
        bs3 = group_as_category(s3, object_name="X")
        bc2 = group_as_category(c2, object_name="Y")
        self.assertTrue(verify_category(**bs3)["ok"])
        self.assertTrue(verify_category(**bc2)["ok"])

        # Parity homomorphism lifts to a functor BS3 -> BC2.
        m_map = {
            "(" + ",".join(str(x) for x in g) + ")": ("(0,1)" if perm_parity(g)["is_even"] else "(1,0)")
            for g in s3
        }
        fun = verify_functor(source=bs3, target=bc2, object_map={"X": "Y"}, morphism_map=m_map)
        self.assertTrue(fun["ok"])

        # Conjugation by h in S3 defines a natural isomorphism id_BS3 => conj_h.
        h = (1, 2, 0)
        h_inv = invert_perm(h)
        lbl = lambda p: "(" + ",".join(str(x) for x in p) + ")"
        f_id = {"object_map": {"X": "X"}, "morphism_map": {lbl(g): lbl(g) for g in s3}}
        g_conj = {
            "object_map": {"X": "X"},
            "morphism_map": {lbl(g): lbl(compose_perm(compose_perm(h, g), h_inv)) for g in s3},
        }
        nt = verify_natural_transformation(
            source=bs3,
            target=bs3,
            functor_f=f_id,
            functor_g=g_conj,
            components={"X": lbl(h)},
        )
        self.assertTrue(nt["ok"])
        self.assertEqual(nt["squares_checked"], 6)
        self.assertEqual(nt["commuting_squares"], 6)
        self.assertEqual(len(nt["prism_3d"]["nodes"]), 2)

        # Wrong component fails naturality since S3 is non-abelian.
        bad_nt = verify_natural_transformation(
            source=bs3,
            target=bs3,
            functor_f=f_id,
            functor_g=g_conj,
            components={"X": lbl(identity_perm(3))},
        )
        self.assertFalse(bad_nt["ok"])
        self.assertTrue(bad_nt["violations"])

    def test_broken_category_associativity_detected(self) -> None:
        # Non-associative magma on 1 object with {e, a, b} where a*a=b, b*b=e, a*b=e, b*a=a.
        objs = ["*"]
        morphs = {"e": ("*", "*"), "a": ("*", "*"), "b": ("*", "*")}
        ids = {"*": "e"}
        comp = {
            ("e", "e"): "e", ("e", "a"): "a", ("e", "b"): "b",
            ("a", "e"): "a", ("b", "e"): "b",
            ("a", "a"): "b", ("b", "b"): "e",
            ("a", "b"): "e", ("b", "a"): "a",
        }
        res = verify_category(objects=objs, morphisms=morphs, identities=ids, composition=comp)
        self.assertFalse(res["ok"])
        self.assertTrue(any("associativity" in v for v in res["violations"]))


if __name__ == "__main__":
    unittest.main()
