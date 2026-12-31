# poselib — Aoi rigid-pose / camera-projection primitives

AR 拡張と 3D 工房の土台になる、stdlib のみの姿勢変換 API。命題側は
`research/hamilton-algebra`（四元数代数）と `research/six-dof-rigid-body`
（Euler ZYX・SO(3) 判定）に既にあり、ここは再利用可能な API 側だけを持つ。

## 規約（ここで固定する）

- 右手系、列ベクトル `p' = R p + t`
- 四元数は `(w, x, y, z)`、回転では単位長
- カメラは局所 `-Z` を向き、`+X` 右・`+Y` 上（OpenGL / WebXR 式）。
  画素 `v` は下向きに増えるので `v = cy - fy * y / (-z)`
- `compose(a, b)` は `b` を先に、`a` を後に適用する（行列積の順）

| 関数 | 内容 |
|---|---|
| `RigidTransform` / `identity_pose` | SE(3) 姿勢（回転行列 + 並進） |
| `pose_from_quaternion` / `pose_from_axis_angle` | 四元数・軸角から姿勢 |
| `compose` / `inverse` / `relative_pose` | 姿勢の合成・逆変換・相対姿勢 |
| `apply_to_point` / `apply_to_direction` | 点（並進あり）・方向（回転のみ）の変換 |
| `quaternion_to_matrix` / `matrix_to_quaternion` | 四元数 ↔ 回転行列（180° でも安定な分岐、符号は `w >= 0` に正規化） |
| `quaternion_from_axis_angle` / `quaternion_normalize` / `quaternion_slerp` | 軸角→四元数、正規化、最短弧 slerp |
| `look_at` | eye / target / up からカメラ姿勢（カメラ→ワールド） |
| `project_point` / `unproject_pixel` / `project_world_point` | ピンホール透視射影と逆射影。カメラ平面上・背後の点は鏡像画素にせずエラー |
| `focal_from_fov` / `fov_from_focal` | 画角 ↔ 焦点距離（px） |

閉形式の物理は SciSeqInfSuites、離散シミュレーションは
FluidFullSpeedSimulation、組み立て（3D 工房 / AR 表示）は github.io、
共通 UI は PySaiyanWeBoo が担当し、ここには汎用数学だけを置く。
