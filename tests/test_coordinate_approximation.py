"""Orthogonal coordinate frames reuse the canonical SVD, not a second solver."""
import math
from pythlib.coordinate_frames import approximate_coordinates, restore_coordinate_frame
import pytest


def restore(frame):
    return restore_coordinate_frame(frame["origin"], frame["basis"],
                                    frame["coefficients"], step=frame["step"])


class TestCoordinateFrame:
    def test_identity_grid_and_measured_error(self):
        points = [[1.24, -2.26, .04], [0., 0., 0.], [7.02, 4.01, -.03]]
        frame = approximate_coordinates(points, step=.1)
        assert frame["basis"] == [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]]
        assert frame["coefficients"] == [[12, -23, 0], [0, 0, 0], [70, 40, 0]]
        assert frame["origin"] == [0., 0., 0.]
        errors = [math.dist(a, b) for a, b in zip(points, restore(frame))]
        assert errors == frame["error"]["point_distances"]
        assert max(errors) == frame["error"]["max_distance"]
        assert math.sqrt(sum(v*v for v in errors)/len(errors)) == pytest.approx(frame["error"]["rms_distance"], rel=0, abs=5e-08)
        assert max(errors) <= (math.sqrt(3)*.1/2 + 1e-12)

    def test_svd_rank_one_preserves_line_and_local_origin(self):
        points = [[10.+t, 20.+2*t, 30.-2*t] for t in (-2, -1, 0, 1, 2)]
        frame = approximate_coordinates(points, step=.01, basis="svd", rank=1)
        assert frame["origin"] == [10., 20., 30.]
        assert len(frame["basis"]) == 1
        assert math.hypot(*frame["basis"][0]) == pytest.approx(1., rel=0, abs=5e-08)
        assert frame["error"]["max_distance"] < 1e-10
        for a, b in zip(points, restore(frame)):
            assert math.dist(a,b) < 1e-10

    def test_short_and_degenerate_inputs(self, subtests):
        for points in ([[3.,4.,5.]], [[3.,4.,5.], [3.,4.,5.]],
                       [[0.,0.,0.], [1.,2.,3.]], [[0.,0.], [1.,2.]]):
            with subtests.test(points=points):
                f = approximate_coordinates(points, step=.001, basis="svd")
                assert len(f["basis"]) == len(points[0])
                assert f["error"]["max_distance"] <= (math.sqrt(len(points[0]))*.001/2+1e-10)
        assert restore(approximate_coordinates([[10.,20.]], step=.1,
                                                         origin=[10.,20.])) == [[10.,20.]]

    def test_lossy_rank_is_visible_and_invalid_inputs_rejected(self, subtests):
        frame = approximate_coordinates([[1., 2., 3.]], step=1., rank=2)
        assert restore(frame) == [[1.,2.,0.]]
        assert frame["error"]["max_distance"] == 3.
        for points, kwargs in (([[0, 1, float("nan")]], {"step":1}),
                               ([[True, 1]], {"step":1}), ([[1, 2]], {"step":0}),
                               ([[1, 2]], {"step":1, "rank":3}),
                               ([[1, 2]], {"step":1, "origin":[0]}),
                               ([[1e100, 2]], {"step":1})):
            with subtests.test(kwargs=kwargs), pytest.raises(ValueError):
                approximate_coordinates(points, **kwargs)
        with pytest.raises(ValueError):
            restore_coordinate_frame([0.,0.], [[1.,1.]], [[1]], step=1)
        with pytest.raises(ValueError):
            restore_coordinate_frame([0.,0.], [[1.,0.]], [[1.5]], step=1)

    def test_both_coordinate_previews_use_the_same_error_limit(self, subtests):
        from pythlib.coordinate_frames import littlebit_coordinate_preview
        points = [[0., 0.], [1., 0.], [0., 1.]]
        for preview, options in ((approximate_coordinates, {"step": 1., "rank": 1}),
                                 (littlebit_coordinate_preview, {"rank": 1, "stages": 1})):
            with subtests.test(preview=preview.__name__):
                baseline = preview(points, **options)
                bound = baseline["error"]["max_distance"]
                assert bound > 0.
                assert preview(points, max_error=bound, **options)["error"] == baseline["error"]
                with pytest.raises(ValueError, match="exceeds requested max error"):
                    preview(points, max_error=math.nextafter(bound, 0.), **options)
                for invalid in (True, -1., float("inf"), float("nan"), "1", 10**1000):
                    with subtests.test(invalid=invalid), pytest.raises(ValueError):
                        preview(points, max_error=invalid, **options)
        assert points == [[0., 0.], [1., 0.], [0., 1.]]

    def test_local_frame_and_internal_coordinates(self):
        from pythlib.coordinate_frames import local_frame_3d, place_internal_point
        a,b,c = [0.,1.,0.],[0.,0.,0.],[1.,0.,0.]
        assert local_frame_3d(a,b,c) == {"origin":c,"basis":[[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]}
        d=place_internal_point(a,b,c,distance=2.,angle_deg=90.,torsion_deg=90.)
        assert math.dist(d,[1.,0.,2.]) < 1e-12
        for angle in (60.,109.5,120.):
            for torsion in (-180.,-60.,0.,60.,180.):
                d=place_internal_point(a,b,c,distance=1.5,angle_deg=angle,torsion_deg=torsion)
                assert math.dist(d,c) == pytest.approx(1.5, rel=0, abs=5e-08)
                v=[x-y for x,y in zip(d,c)]
                assert math.degrees(math.acos(-v[0]/1.5)) == pytest.approx(angle, rel=0, abs=5e-08)
                assert math.cos(math.radians(torsion)) == pytest.approx(v[1]/math.hypot(*v[1:]), rel=0, abs=5e-08)
                assert math.sin(math.radians(torsion)) == pytest.approx(v[2]/math.hypot(*v[1:]), rel=0, abs=5e-08)
        with pytest.raises(ValueError):
            local_frame_3d([2.,0.,0.],b,c)
        with pytest.raises(ValueError):
            place_internal_point(a,b,c,distance=0.,angle_deg=90.,torsion_deg=0.)

    def test_littlebit_coordinate_candidate_and_error_gate(self):
        from pythlib.coordinate_frames import littlebit_coordinate_preview
        points=[[0.,0.,0.],[1.,2.,3.],[-1.,-2.,-3.],[2.,4.,6.]]
        original=[row[:] for row in points]
        result=littlebit_coordinate_preview(points,rank=1,stages=2)
        distances=[math.dist(a,b) for a,b in zip(points,result["positions"])]
        assert result["error"]["point_distances"] == distances
        assert result["error"]["max_distance"] == max(distances)
        assert points == original
        assert littlebit_coordinate_preview([[1.,2.,3.]],rank=1)["positions"] == [[1.,2.,3.]]
        with pytest.raises(ValueError):
            littlebit_coordinate_preview(points,rank=0)
        with pytest.raises(ValueError, match="max error"):
            littlebit_coordinate_preview([[0.,0.],[1.,0.],[0.,1.]],rank=1,stages=1,max_error=0.)

    def test_rigid_template_transfer_preserves_distances_and_handedness(self):
        from pythlib.coordinate_frames import transfer_local_points
        source=[[0.,1.,0.],[0.,0.,0.],[1.,0.,0.]]
        target=[[2.,3.,5.],[3.,3.,5.],[3.,4.,5.]]
        points=source+[[1.,0.,2.],[2.,3.,4.]]
        moved=transfer_local_points(points,source_anchors=source,target_anchors=target)
        for x,y in zip(moved[:3],target):
            assert math.dist(x,y) < 1e-12
        assert math.dist(moved[3],[3.,4.,7.]) < 1e-12
        for i in range(len(points)):
            for j in range(i):
                assert math.dist(points[i],points[j]) == pytest.approx(math.dist(moved[i],moved[j]), rel=0, abs=5e-08)
        for i,j in zip(transfer_local_points(moved,source_anchors=target,target_anchors=source),points):
            assert math.dist(i,j) < 1e-12
        with pytest.raises(ValueError):
            transfer_local_points(points,source_anchors=source,target_anchors=[[0.,0.,0.]]*3)
