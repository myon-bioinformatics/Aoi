# triglib — Aoi trigonometry primitives

math-buff の提供元 `Aoi` として使う、stdlib のみの三角関数 API。

| 関数 | 内容 |
|---|---|
| `angle_to_trig` / `trig_to_angle` | 角 ↔ cos/sin |
| `angle_roundtrip` | 角の往復誤差 |
| `nfold` | de Moivre による n 倍角 |
| `phasor_roundtrip` | `e^{iθ}` 往復 |
| `wave_roundtrip` | 既知周波数の正弦和の合成→最小二乗復元 |
| `periodic_trace` / `polar_trace` | 周期曲線を標本し、形 `(x, y)` とほどいた波を返す |
| `normalize_2d` | `length <= eps` をゼロ除算ガード（退化 → `(0, 0)`）にした 2 次元の単位ベクトル |
| `clamp` / `quantize` | 区間への切り詰め／小数 `places` 桁への四捨五入（零から遠い側、`-0` を出さない） |
| `degenerate_extent` | 幅・高さのうち `<= eps` の辺（`0×0` 等の退化寸法）を返す。負の寸法はエラー |
| `normalize_angle_deg` / `normalize_angle_rad` / `angle_diff_deg` / `magsafe_potential` / `magsafe_force_2d` / `classify_magsafe_state` | MagSafe 磁気リングの周期角度正規化 `(-180°, 180°]`、有効ポテンシャル `U(r, Δθ)` と解析勾配・トルク（`1/r` なし）、捕捉・`snapped` の `ε` 判定（`triglib/magsafe.py`） |
| `magsafe_gap_attenuation` / `magsafe_gap_state` / `magsafe_gap_curve` | MagSafe ケース厚み（z方向ギャップ）の減衰 `(g0/(g0+g))**p` と捕捉／剥離ヒステリシス（捕捉閾値≤剥離閾値、帯域内は履歴依存）。既定値は模式スケールで実測・仕様値ではない（`triglib/magsafe_gap.py`、github.io #1103 Phase 2 の Aoi 層） |
| `snap_to_grid_cell` / `grid_cell_center` / `classify_grid_placement` / `nearest_free_grid_cell` / `clamp_point_to_bounds` | 部屋・仮想盤面の配置判定: グリッド吸着（境界は右／下セル、盤面右端・下端は範囲外 reject）・占有 reject と最寄り空きセル提案（自動配置しない）・自由配置の境界クランプ（`triglib/grid_placement.py`、github.io #1174 の Aoi 層。状態・履歴・保存は組み立て側） |
| `polar_angle_deg` / `forward_rotation_deg` / `clamp_forward_rotation` / `stopper_reached` / `classify_stash_drop` / `equal_spacing_positions` | 3D工房（AR作業空間）の感覚的操作判定: 真上から時計回りの極座標角・順方向回転クランプ・ストッパー到達ε判定・視界外/フリック退避判定・等間隔整列座標（`triglib/workspace_geometry.py`、UI/描画非依存の純粋関数） |

視線などの CSS 変数は `normalize_2d` → 倍率 → `clamp` → `quantize` の順に組む（例: `--gaze-x`）。`eps` は呼び出し側が決め、ここでは定数を持たない。

波の復元には異なる正の周波数と、成分数の2倍＋1以上の標本が必要。直流成分は `offset` に指定する。負の振幅は正の振幅と位相の π シフトに正規化して比較する。

SSIS `sample_wave` が物理・標本化契約の正規提供元である。現状の内部合成は往復検査のためだけに使い、標本化 API の移管はこの変更に含めない。命題側は
`research/trig-core`。
| `regular_polygon_geometry` / `spherical_meridian_point` / `double_shell_section` / `thrust_line_section_check` | 八角（正 n 角）平面・球面子午線（接線/法線/曲率）・二重殻断面・推力線偏心の断面内/中核（middle third）判定（`triglib/octagonal_dome.py`、github.io #1118 の Aoi 層。膜力閉形式は SSIS、リング積層は FFS） |
| `surface_curvature` / `gauss_bonnet_total_curvature` / `polyhedron_gauss_bonnet` / `polyhedron_total_mean_curvature` / `convex_body_measures` / `steiner_2d` / `steiner_3d` / `volume_derivative_by_parameter` | 曲面の平均曲率・ガウス曲率、ガウス・ボネ定理と多面体角欠損、凸立体の体積・表面積・全平均曲率と固有体積（Hadwiger intrinsic volumes）、2D/3D シュタイナーの公式と法線移動率による体積微分（`triglib/steiner_curvature.py`。物理の Young–Laplace 圧・表面エネルギーは `SciSeqInfSuites/ssislib/capillarity_reference.py`） |
| `UNIT_TO_METERS` / `unit_scale_to_meters` / `validate_mesh3d` / `transform_mesh3d` / `inspect_mesh3d` / `mesh3d_to_stl_ascii` / `mesh3d_to_stl_binary` / `mesh3d_to_glb` / `mesh3d_scene_to_usdz` / `parse_glb_summary` / `mesh3d_export_payload` | 単体配布可能な `mesh3d` 検証・実寸変換・右手系 Z-up↔Y-up 変換・床接地・体積/表面積/多様体診断・ASCII/Binary STL（3Dプリント用）、glTF 2.0 GLB（AR/WebXR 用）、複数の物体を1つにまとめる USDZ（iPhone・iPad の AR 表示用、実寸または指定の大きさ）エンコーダ（`triglib/mesh3d.py`、stdlib のみ・内部 `triglib` 依存なし） |
| `silhouette_edges_mesh3d` / `mesh3d_vertex_centroid` / `move_mesh3d_preserving_contour` | 視線方向（対象→視点）に対する可視輪郭辺の抽出（前向き面と非前向き面の共有辺＋境界辺、周長付き）と、輪郭・相対オフセット・辺長・重心移動の不変条件を検証付きで返す剛体並進（`triglib/mesh3d.py` 内、単体配布維持。射影・遮蔽は含まない） |
