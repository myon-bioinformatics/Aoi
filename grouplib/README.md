# grouplib — Aoi finite group & category primitives

stdlib のみの有限対称群・部分群・作用・圏論（関手・自然変換）API。物理閉形式は SciSeqInfSuites (`ssislib/periodic_shell_reference.py`)、時間発展・確率混合シミュレーションは FluidFullSpeedSimulation (`fluidlib/periodic_shell_sim.py`, `fluidlib/symmetry_walk_sim.py`) へ分離する。

| モジュール / API | 内容 |
|---|---|
| `grouplib/symmetric.py`: `validate_permutation`, `compose_perm`, `invert_perm`, `cycle_decomposition`, `cycle_type`, `perm_order`, `perm_parity` | 置換の検証・合成・逆元・巡回分解・位・符号 |
| `grouplib/symmetric.py`: `generate_subgroup`, `cyclic_group`, `dihedral_group`, `symmetric_group`, `alternating_group` | $C_n, D_n, S_n, A_n$ と BFS 部分群生成 |
| `grouplib/symmetric.py`: `cayley_table`, `conjugacy_classes`, `group_action_orbit`, `group_action_stabilizer`, `orbit_stabilizer_check`, `burnside_orbit_count`, `is_homomorphism`, `permutation_matrix`, `permutation_character` | 乗積表・共役類・軌道/安定化群・Burnside 計数・準同型判定・置換表現 |
| `grouplib/symmetric.py`: `generator_tuple_orbits` | 生成元だけで有限点・有向/無向を明示したタプル作用域の軌道分割。全群列挙なし、入力・遷移上限、閉性確認、重複拒否。 |
| `grouplib/categories.py`: `verify_category`, `group_as_category`, `verify_functor`, `verify_natural_transformation` | 有限圏・群の 1 対象圏化 $BG$・関手・自然変換の可換性検証と 3D プリズム座標 (`prism_3d`) |
| `grouplib/cyclotomic.py`: `gaussian_*`, `eisenstein_*`, `root_of_unity`, `angle_to_cyclic_order`, `cyclic_phase_group`, `complex_monomial_*`, `complex_torus_group`, `complex_reflection_group` | ガウス整数 $\mathbb{Z}[i]$（90°/$C_4$）、アイゼンシュタイン整数 $\mathbb{Z}[\omega]$（60°/$C_6$・120°/$C_3$）、1 の $n$ 乗根・指標表、$\mathbb{C}^d$ の単項群 $C_m \wr S_d$ と Shephard–Todd 群 $G(m, p, d) \subset U(d)$ |
| `grouplib/representations.py`: `cyclic_dft`, `cyclic_idft`, `cyclic_convolution`, `convolution_theorem_check`, `verify_projector_decomposition`, `torus_dft`, `gaussian_d4_orbit`, `eisenstein_d6_orbit`, `reciprocal_basis_2d`, `su2_from_axis_angle`, `su2_to_so3`, `binary_cyclic_group`, `binary_dihedral_group` | ユニタリ DFT・指標射影・多次元トーラス DFT、$D_4$/$D_6$ 格子軌道・逆格子基底、$SU(2) \to SO(3)$ 二重被覆と二項群 $2C_n, 2D_n$ |
| `grouplib/quotients.py`: `left_cosets`, `right_cosets`, `is_normal_subgroup`, `quotient_group`, `center`, `commutator_subgroup`, `abelianization` | 剰余類・正規部分群判定・商群 $G/N$・中心 $Z(G)$・交換子部分群 $[G,G]$・アーベル化 $G/[G,G]$ |
| `grouplib/heisenberg.py`: `clock_matrix`, `shift_matrix`, `weyl_operator`, `weyl_heisenberg_mul`, `weyl_heisenberg_inv`, `weyl_heisenberg_group`, `verify_weyl_commutation`, `weyl_characteristic_function` | 有限 Weyl–Heisenberg（clock/shift）群 $H_d(\mathbb{Z}_d)$、交換関係 $ZX=\zeta_d XZ$・DFT 双対性検証、離散位相空間特性関数と Parseval 残差 |
| `grouplib/characters.py`: `verify_character_table`, `character_table`, `decompose_representation`, `tensor_product_character` | 有限群（$C_3, C_4, C_6, D_3, D_4, D_6, Q_8, A_4, S_4$）の指標表・Schur 直交性検証・既約表現分解・テンソル積（Clebsch–Gordan）分解 |
| `grouplib/polyhedral.py`: `binary_tetrahedral_group`, `binary_octahedral_group`, `binary_icosahedral_group`, `polyhedral_rotation_group`, `ade_mckay_summary`, `so3_irrep_character`, `su2_irrep_character` | 正多面体二項群 $2T, 2O, 2I \subset SU(2)$（ADE: $E_6, E_7, E_8$）・二重被覆 $T, O, I \subset SO(3)$・McKay 対応・スピン $j$/軌道角運動量 $l$ 指標 |
