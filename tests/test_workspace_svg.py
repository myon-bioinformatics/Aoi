"""3D工房描画: 形状×Transform分離・退避表示・ダイヤル視覚（DRAgoWing #362）。"""
import unittest

from dragolib.workspace_svg import dial_feedback_svg, workspace_svg

CUBE = {
    "id": "cube",
    "vertices": [(x, y, z) for z in (0, 1) for y in (0, 1) for x in (0, 1)],
    "faces": [(0, 1, 3), (4, 6, 7)],
}


class WorkspaceSvgTests(unittest.TestCase):
    def test_transform_moves_rendering_not_shape(self):
        before = [tuple(v) for v in CUBE["vertices"]]
        plain = workspace_svg([CUBE], width=200, height=200, unit=10)
        moved = workspace_svg(
            [{**CUBE, "position": (2, 0, 0), "rotation_deg": (0, 0, 90),
              "scale": (2, 2, 2)}], width=200, height=200, unit=10)
        self.assertIn('data-object-id="cube"', plain)
        self.assertNotEqual(plain, moved)
        self.assertEqual([tuple(v) for v in CUBE["vertices"]], before)
        # 移動のみなら全点が +20px（unit10 × 2）ずれる
        shifted = workspace_svg(
            [{**CUBE, "position": (2, 0, 0)}], width=200, height=200, unit=10)
        self.assertIn("120,100", shifted)  # 原点頂点: 中心100+20, 100
        self.assertIn("100,100", plain)

    def test_stashed_is_shown_as_kept_not_deleted(self):
        svg = workspace_svg(
            [CUBE, {**CUBE, "id": "sheet", "stashed": True}],
            width=200, height=200)
        self.assertIn('data-stashed-count="1"', svg)
        self.assertIn("退避中 1（保持）", svg)
        self.assertIn("stroke-dasharray", svg)
        self.assertIn('data-object-id="sheet"', svg)  # 消えていない
        self.assertNotIn("workspace-stash-badge", workspace_svg([CUBE]))

    def test_id_is_escaped_and_invalid_input_raises(self):
        svg = workspace_svg([{**CUBE, "id": 'a"><script>'}])
        self.assertNotIn("<script>", svg)
        with self.assertRaises(ValueError):
            workspace_svg([{**CUBE, "vertices": []}])
        with self.assertRaises(ValueError):
            workspace_svg([{**CUBE, "position": (0, float("nan"), 0)}])


    def test_face_index_mutations_match_shape_contract(self):
        original = workspace_svg([CUBE])
        for face in ((-1, 1, 3), (True, 1, 3), (8, 1, 3),
                     (0.0, 1, 3), ("0", 1, 3), 0, (0, 1), "013", None):
            with self.subTest(face=face), self.assertRaises(ValueError):
                workspace_svg([{**CUBE, "faces": [face]}])
        self.assertEqual(workspace_svg([CUBE]), original)
        # JSON arrays and Python tuples denote the same zero-based face.
        self.assertEqual(workspace_svg([{**CUBE, "faces": [list(f) for f in CUBE["faces"]]}]),
                         original)
        self.assertIn('points="320,240 360,240 360,200"', original)


    def test_contour_only_sheet_keeps_local_shape_under_transform(self):
        # 輪郭はオブジェクト固有座標で保持し、位置だけが描画を動かす（#362）。
        sheet = {"id": "sheet",
                 "contour": [(-1, -0.5), (1, -0.5), (1, 0.5), (-1, 0.5)]}
        plain = workspace_svg([sheet], width=200, height=200, unit=10)
        self.assertIn('class="workspace-object workspace-contour"', plain)
        self.assertIn('points="90,105 110,105 110,95 90,95"', plain)
        moved = workspace_svg([{**sheet, "position": (2, 0, 0), "stashed": True}],
                              width=200, height=200, unit=10)
        self.assertIn('points="110,105 130,105 130,95 110,95"', moved)
        self.assertIn("stroke-dasharray", moved)  # 退避中も輪郭は保持表示
        self.assertEqual(sheet["contour"],
                         [(-1, -0.5), (1, -0.5), (1, 0.5), (-1, 0.5)])
        # 3点の輪郭も同じ経路。頂点と併記すれば両方描く。
        both = workspace_svg([{**CUBE, "contour": [(0, 0, 1), (1, 0, 1), (0, 1, 1)]}],
                             width=200, height=200, unit=10)
        self.assertIn("workspace-contour", both)
        self.assertEqual(both.count('data-object-id="cube"'), 3)  # 輪郭1＋面2
        for bad in ({"id": "x"}, {"id": "x", "contour": [(0, 0), (1, 1)]},
                    {"id": "x", "contour": [(0, 0), (1, 0), (0, float("nan"))]},
                    {"id": "x", "contour": [(0, 0), (1, 0), "01"]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                workspace_svg([bad])


class DialFeedbackTests(unittest.TestCase):
    def test_rotation_arc_and_stopper_state_are_rendered_only(self):
        turning = dial_feedback_svg(rotation_deg=45, travel_deg=90,
                                    at_stopper=False)
        self.assertIn('data-rotation="45"', turning)
        self.assertIn('data-at-stopper="false"', turning)
        reached = dial_feedback_svg(rotation_deg=120, travel_deg=90,
                                    at_stopper=True)
        self.assertIn('data-rotation="90"', reached)  # 表示はtravelで止まる
        self.assertIn("at-stopper", reached)
        with self.assertRaises(ValueError):
            dial_feedback_svg(rotation_deg=0, travel_deg=0, at_stopper=False)

    def test_return_animation_is_rendering_only_and_opt_in(self):
        still = dial_feedback_svg(rotation_deg=90, travel_deg=90,
                                  at_stopper=True)
        self.assertNotIn("animateTransform", still)
        self.assertNotIn("data-returning", still)
        returning = dial_feedback_svg(rotation_deg=90, travel_deg=90,
                                      at_stopper=True, returning=True,
                                      return_ms=450)
        self.assertIn('data-returning="true"', returning)
        self.assertIn("workspace-dial-rotor", returning)
        # 現在角90度から0へ、中心まわりに宣言的アニメーションで戻る
        self.assertIn('from="90 560 400"', returning)
        self.assertIn('to="0 560 400"', returning)
        self.assertIn('dur="450ms"', returning)
        self.assertIn('fill="freeze"', returning)
        # 0度では戻る距離がないのでアニメーション自体を出さない
        at_rest = dial_feedback_svg(rotation_deg=0, travel_deg=90,
                                    at_stopper=False, returning=True)
        self.assertNotIn("animateTransform", at_rest)
        with self.assertRaises(ValueError):
            dial_feedback_svg(rotation_deg=90, travel_deg=90,
                              at_stopper=True, returning=True, return_ms=0)


if __name__ == "__main__":
    unittest.main()
