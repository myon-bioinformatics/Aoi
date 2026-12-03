"""Orthogonal coordinate frames reuse the canonical SVD, not a second solver."""
import math
import unittest
from pythlib.coordinate_frames import approximate_coordinates, restore_coordinate_frame


def restore(frame):
    return restore_coordinate_frame(frame["origin"], frame["basis"],
                                    frame["coefficients"], step=frame["step"])


class CoordinateFrameTests(unittest.TestCase):
    def test_identity_grid_and_measured_error(self):
        points = [[1.24, -2.26, .04], [0., 0., 0.], [7.02, 4.01, -.03]]
        frame = approximate_coordinates(points, step=.1)
        self.assertEqual(frame["basis"], [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])
        self.assertEqual(frame["coefficients"], [[12, -23, 0], [0, 0, 0], [70, 40, 0]])
        self.assertEqual(frame["origin"], [0., 0., 0.])
        errors = [math.dist(a, b) for a, b in zip(points, restore(frame))]
        self.assertEqual(errors, frame["error"]["point_distances"])
        self.assertEqual(max(errors), frame["error"]["max_distance"])
        self.assertAlmostEqual(math.sqrt(sum(v*v for v in errors)/len(errors)),
                               frame["error"]["rms_distance"])
        self.assertLessEqual(max(errors), math.sqrt(3)*.1/2 + 1e-12)

    def test_svd_rank_one_preserves_line_and_local_origin(self):
        points = [[10.+t, 20.+2*t, 30.-2*t] for t in (-2, -1, 0, 1, 2)]
        frame = approximate_coordinates(points, step=.01, basis="svd", rank=1)
        self.assertEqual(frame["origin"], [10., 20., 30.])
        self.assertEqual(len(frame["basis"]), 1)
        self.assertAlmostEqual(math.hypot(*frame["basis"][0]), 1.)
        self.assertLess(frame["error"]["max_distance"], 1e-10)
        for a, b in zip(points, restore(frame)):
            self.assertLess(math.dist(a,b), 1e-10)

    def test_short_and_degenerate_inputs(self):
        for points in ([[3.,4.,5.]], [[3.,4.,5.], [3.,4.,5.]],
                       [[0.,0.,0.], [1.,2.,3.]], [[0.,0.], [1.,2.]]):
            with self.subTest(points=points):
                f = approximate_coordinates(points, step=.001, basis="svd")
                self.assertEqual(len(f["basis"]), len(points[0]))
                self.assertLessEqual(f["error"]["max_distance"], math.sqrt(len(points[0]))*.001/2+1e-10)
        self.assertEqual(restore(approximate_coordinates([[10.,20.]], step=.1,
                                                         origin=[10.,20.])), [[10.,20.]])

    def test_lossy_rank_is_visible_and_invalid_inputs_rejected(self):
        frame = approximate_coordinates([[1., 2., 3.]], step=1., rank=2)
        self.assertEqual(restore(frame), [[1.,2.,0.]])
        self.assertEqual(frame["error"]["max_distance"], 3.)
        for points, kwargs in (([[0, 1, float("nan")]], {"step":1}),
                               ([[True, 1]], {"step":1}), ([[1, 2]], {"step":0}),
                               ([[1, 2]], {"step":1, "rank":3}),
                               ([[1, 2]], {"step":1, "origin":[0]}),
                               ([[1e100, 2]], {"step":1})):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                approximate_coordinates(points, **kwargs)
        with self.assertRaises(ValueError):
            restore_coordinate_frame([0.,0.], [[1.,1.]], [[1]], step=1)
        with self.assertRaises(ValueError):
            restore_coordinate_frame([0.,0.], [[1.,0.]], [[1.5]], step=1)
