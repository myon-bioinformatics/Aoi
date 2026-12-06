"""Independent truth-table oracle for finite row-index partitions."""
from collections import Counter
import itertools
import unittest

from pythlib.finite_partition import MAX_WIDTH, partition_signatures


class FinitePartitionTests(unittest.TestCase):
    def check_partition(self, signatures, width):
        # Cartesian truth vectors are independent of the provider's bit codes.
        patterns = [tuple(reversed(pattern)) for pattern in
                    itertools.product((False, True), repeat=width)]
        expected = {pattern: [] for pattern in patterns}
        for index, signature in enumerate(signatures):
            expected[signature].append(index)
        regions = partition_signatures(signatures, width=width)
        self.assertEqual(regions, list(expected.items()))
        self.assertEqual(Counter(index for _, indices in regions for index in indices),
                         Counter(range(len(signatures))))

    def test_all_truth_vectors_repeated_and_reordered(self):
        for width in range(MAX_WIDTH + 1):
            with self.subTest(width=width):
                patterns = list(itertools.product((False, True), repeat=width))
                signatures = list(reversed(patterns + patterns[:2] + patterns[-1:]))
                self.check_partition(signatures, width)

    def test_dependent_signatures_leave_unreachable_regions_empty(self):
        signatures = [(True, True, False, False), (False, False, False, False),
                      (False, False, True, False), (False, False, False, False),
                      (True, True, False, False)]
        for order in ((0, 1, 2, 3), (3, 2, 1, 0), (1, 3, 0, 2)):
            with self.subTest(order=order):
                self.check_partition([tuple(row[i] for i in order) for row in signatures], 4)

    def test_empty_inputs_and_zero_width(self):
        for width in range(MAX_WIDTH + 1):
            with self.subTest(width=width):
                self.check_partition([], width)
        self.assertEqual(partition_signatures([(), (), ()], width=0), [((), [0, 1, 2])])

    def test_outer_and_inner_iterators_are_consumed_once(self):
        class Once:
            def __init__(self, values):
                self.values = values
                self.reads = 0

            def __iter__(self):
                self.reads += 1
                if self.reads != 1:
                    raise AssertionError("input was traversed again")
                return iter(self.values)

        rows = [Once([True, False]), Once([False, True]), Once([True, False])]
        source = Once(rows)
        self.assertEqual(partition_signatures(source, width=2),
                         [((False, False), []), ((True, False), [0, 2]),
                          ((False, True), [1]), ((True, True), [])])
        self.assertEqual([source.reads, *(row.reads for row in rows)], [1, 1, 1, 1])

    def test_invalid_width_precedes_input_consumption(self):
        class Unread:
            def __iter__(self):
                raise AssertionError("invalid width consumed input")

        for width in (-1, MAX_WIDTH + 1, True, False, 1.0, "2", None):
            with self.subTest(width=width), self.assertRaisesRegex(ValueError, "width"):
                partition_signatures(Unread(), width=width)

    def test_invalid_shapes_and_non_boolean_values(self):
        for signature in ((), (True,), (True, False, True),
                          (0, False), (True, 1), (None, False),
                          (float("nan"), False), ("true", False), "01", None, 3):
            with self.subTest(signature=signature), self.assertRaisesRegex(ValueError, "signature 1"):
                partition_signatures([(False, False), signature], width=2)
        with self.assertRaisesRegex(ValueError, "signatures"):
            partition_signatures(None, width=0)


if __name__ == "__main__":
    unittest.main()
