# 回転工房：円分整数と複素空間の回転

60°は Eisenstein 整数の ζ₆=1+ω、120°は ω、90°は Gaussian 整数の i。整数座標を厳密に保持し、描画座標だけを複素数から投影する。

複素2次元の U=diag(i,1) の作用の位数は4。初期ベクトル (1,1)、(0,1)、(10⁻¹²,1) の初回帰はそれぞれ4、1、4。FFSS の有限観測における座標相対許容差1e−9であり、作用の位数と各点の軌道を区別する。数値例であり実物測定・無損失機構を主張しない。

C4/C6 の SSIS 固有値は eV、FFSS の Schrödinger 模型の数値係数は s⁻¹ の結合率。α=0、β=-1 と J=1 の数値係数だけを照合し、単位換算とはしない。

- SSIS: [正規 lattice reference](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/6224fa7b3eba6b2affddeec9322abf7869525572/ssislib/crystal_lattice_reference.py)
- FFSS: [正規 cyclotomic observations](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/c5cdea0903b68b1adb07fce0e7607ff971696de6/fluidlib/cyclotomic_orbit_sim.py)
- Aoi: research.cyclotomic_replay.build_record()、既存の grouplib.cyclotomic、Ironmate TOON 往復。

```toon
schema: aoi-cyclotomic-replay/1
scope: finite_algebraic_and_numerical_examples_not_measured_motion
angles[3]:
  - angle_deg: 60
    order: 6
    ring: eisenstein
    generator_symbol: ζ_6 = -ω² = 1+ω
    restriction:
      schema: ssis-crystallographic-restriction/1
      n: 6
      angle_deg: 60
      trace: 1.0000000000000002
      nearest_int: 1
      allowed: true
      lattice_family: hexagonal_eisenstein
    integer_points[7]:
      - [2]: 1,0
      - [2]: 1,1
      - [2]: 0,1
      - [2]: -1,0
      - [2]: -1,-1
      - [2]: 0,-1
      - [2]: 1,0
    points[7]:
      - [2]: 1,0
      - [2]: 0.5,0.8660254037844386
      - [2]: -0.5,0.8660254037844386
      - [2]: -1,0
      - [2]: -0.5,-0.8660254037844386
      - [2]: 0.5,-0.8660254037844386
      - [2]: 1,0
    character_orthogonality_error: 2.220446049250313e-16
  - angle_deg: 120
    order: 3
    ring: eisenstein
    generator_symbol: ω
    restriction:
      schema: ssis-crystallographic-restriction/1
      n: 3
      angle_deg: 120
      trace: -0.9999999999999996
      nearest_int: -1
      allowed: true
      lattice_family: hexagonal_eisenstein
    integer_points[4]:
      - [2]: 1,0
      - [2]: 0,1
      - [2]: -1,-1
      - [2]: 1,0
    points[4]:
      - [2]: 1,0
      - [2]: -0.5,0.8660254037844386
      - [2]: -0.5,-0.8660254037844386
      - [2]: 1,0
    character_orthogonality_error: 2.220446049250313e-16
  - angle_deg: 90
    order: 4
    ring: gaussian
    generator_symbol: i
    restriction:
      schema: ssis-crystallographic-restriction/1
      n: 4
      angle_deg: 90
      trace: 0
      nearest_int: 0
      allowed: true
      lattice_family: square_gaussian
    integer_points[5]:
      - [2]: 1,0
      - [2]: 0,1
      - [2]: -1,0
      - [2]: 0,-1
      - [2]: 1,0
    points[5]:
      - [2]: 1,0
      - [2]: 0,1
      - [2]: -1,0
      - [2]: 0,-1
      - [2]: 1,0
    character_orthogonality_error: 0
monomial:
  m: 4
  dimension: 2
  perm[2]: 0,1
  phases[2]: 1,0
  operator_order: 4
  cases[3]:
    - id: generic
      initial[2]:
        - [2]: 1,0
        - [2]: 1,0
      return_step: 4
      max_norm_error: 0
      observations[9]:
        - step: 0
          z[2]:
            - [2]: 1,0
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
        - step: 1
          z[2]:
            - [2]: 6.123233995736766e-17,1
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
        - step: 2
          z[2]:
            - [2]: -1,1.2246467991473532e-16
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
        - step: 3
          z[2]:
            - [2]: -1.8369701987210297e-16,-1
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
        - step: 4
          z[2]:
            - [2]: 1,0
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
        - step: 5
          z[2]:
            - [2]: 6.123233995736766e-17,1
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
        - step: 6
          z[2]:
            - [2]: -1,1.2246467991473532e-16
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
        - step: 7
          z[2]:
            - [2]: -1.8369701987210297e-16,-1
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
        - step: 8
          z[2]:
            - [2]: 1,0
            - [2]: 1,0
          norm_sq: 2
          norm_error: 0
    - id: fixed
      initial[2]:
        - [2]: 0,0
        - [2]: 1,0
      return_step: 1
      max_norm_error: 0
      observations[9]:
        - step: 0
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 1
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 2
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 3
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 4
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 5
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 6
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 7
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 8
          z[2]:
            - [2]: 0,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
    - id: mixed_scale
      initial[2]:
        - [2]: 1e-12,0
        - [2]: 1,0
      return_step: 4
      max_norm_error: 0
      observations[9]:
        - step: 0
          z[2]:
            - [2]: 1e-12,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 1
          z[2]:
            - [2]: 6.123233995736766e-29,1e-12
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 2
          z[2]:
            - [2]: -1e-12,1.2246467991473533e-28
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 3
          z[2]:
            - [2]: -1.8369701987210296e-28,-1e-12
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 4
          z[2]:
            - [2]: 1e-12,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 5
          z[2]:
            - [2]: 6.123233995736766e-29,1e-12
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 6
          z[2]:
            - [2]: -1e-12,1.2246467991473533e-28
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 7
          z[2]:
            - [2]: -1.8369701987210296e-28,-1e-12
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
        - step: 8
          z[2]:
            - [2]: 1e-12,0
            - [2]: 1,0
          norm_sq: 1
          norm_error: 0
bloch[2]:
  - sites: 4
    reference:
      schema: ssis-bloch-ring/1
      sites: 4
      angle_step_deg: 90
      on_site_ev: 0
      hopping_ev: -1
      levels_by_k[4]: -2,0,2,0
      sorted_levels_ev[4]: -2,0,0,2
      trace_ev: 0
      bandwidth_ev: 4
    walk:
      model: cyclic_ring_quantum_walk
      sites: 4
      angle_step_deg: 90
      duration_s: 2
      steps: 400
      hopping_rate: 1
      bloch_energies[4]: -2,-1.2246467991473532e-16,2,3.6739403974420594e-16
      final_probabilities[4]: 0.029990685298746187,0.14318750414283787,0.6836343064127989,0.14318750414283787
      max_norm_error: 2.7792212975441544e-12
      max_bloch_error: 1.373473279556578e-10
      observations[9]:
        - time_s: 0
          probabilities[4]: 1,0,0,0
          norm_error: 0
          bloch_error: 1.1704836984704332e-16
          step: 0
          rate: null
        - time_s: 0.25
          probabilities[4]: 0.8813290691971699,0.05746221175767759,0.0037465072871270917,0.05746221175767759
          norm_error: 3.4783287361506154e-13
          bloch_error: 1.836569785192472e-11
          step: 1
          rate: 4
        - time_s: 0.5
          probabilities[4]: 0.5931327984193898,0.17701835454920367,0.052830492481506564,0.17701835454920367
          norm_error: 6.963318810448982e-13
          bloch_error: 3.4872466026080126e-11
          step: 2
          rate: 4
        - time_s: 0.75
          probabilities[4]: 0.28661953882550617,0.24874906207012712,0.21588233703319545,0.24874906207012712
          norm_error: 1.0441647546599597e-12
          bloch_error: 6.230471694135642e-11
          step: 3
          rate: 4
        - time_s: 1
          probabilities[4]: 0.08522112916288523,0.20670545263890902,0.5013679655579054,0.20670545263890902
          norm_error: 1.3913314944602462e-12
          bloch_error: 7.606160146181714e-11
          step: 4
          rate: 4
        - time_s: 1.25
          probabilities[4]: 0.009885965421971007,0.08954222686672757,0.8110295808428359,0.08954222686672757
          norm_error: 1.73794312274822e-12
          bloch_error: 8.292927455898486e-11
          step: 5
          rate: 4
        - time_s: 1.5
          probabilities[4]: 0.00002503753125986685,0.004978714186146244,0.9900175340943623,0.004978714186146244
          norm_error: 2.0853319071534315e-12
          bloch_error: 1.2359700762858872e-10
          step: 6
          rate: 4
        - time_s: 1.75
          probabilities[4]: 0.0010094381443367278,0.03076221815903401,0.9374661255351632,0.03076221815903401
          norm_error: 2.432054557743868e-12
          bloch_error: 1.3698756018422049e-10
          step: 7
          rate: 4
        - time_s: 2
          probabilities[4]: 0.029990685298746187,0.14318750414283787,0.6836343064127989,0.14318750414283787
          norm_error: 2.7792212975441544e-12
          bloch_error: 1.2522119452469293e-10
          step: 8
          rate: 4
  - sites: 6
    reference:
      schema: ssis-bloch-ring/1
      sites: 6
      angle_step_deg: 60
      on_site_ev: 0
      hopping_ev: -1
      levels_by_k[6]: -2,-1.0000000000000002,0.9999999999999996,2,1.0000000000000009,-1.0000000000000002
      sorted_levels_ev[6]: -2,-1.0000000000000002,-1.0000000000000002,0.9999999999999996,1.0000000000000009,2
      trace_ev: 0
      bandwidth_ev: 4
    walk:
      model: cyclic_ring_quantum_walk
      sites: 6
      angle_step_deg: 60
      duration_s: 2
      steps: 400
      hopping_rate: 1
      bloch_energies[6]: -2,-1.0000000000000002,0.9999999999999996,2,1.0000000000000009,-1.0000000000000002
      final_probabilities[6]: 0.24533440469586604,0.0025838560230004907,0.006267191409347702,0.7369635004375281,0.006267191409347702,0.0025838560230004907
      max_norm_error: 1.9094725800528067e-12
      max_bloch_error: 9.199926931454708e-11
      observations[9]:
        - time_s: 0
          probabilities[6]: 1,0,0,0,0,0
          norm_error: 0
          bloch_error: 5.601005166209691e-16
          step: 0
          rate: null
        - time_s: 0.25
          probabilities[6]: 0.8807243175553414,0.05869790210025969,0.0009267936990283769,0.000026290845843247674,0.0009267936990283769,0.05869790210025969
          norm_error: 2.391420395042587e-13
          bloch_error: 1.266509119813805e-11
          step: 1
          rate: 4
        - time_s: 0.5
          probabilities[6]: 0.5854634134344919,0.1938630694928481,0.01263977456180129,0.0015308984557315121,0.01263977456180129,0.1938630694928481
          norm_error: 4.778399897986674e-13
          bloch_error: 2.4074076065987895e-11
          step: 2
          rate: 4
        - time_s: 0.75
          probabilities[6]: 0.26150096085954866,0.3132766821133456,0.04853967846903668,0.014866317974969704,0.04853967846903668,0.3132766821133456
          norm_error: 7.170930516053886e-13
          bloch_error: 4.330313885248356e-11
          step: 3
          rate: 4
        - time_s: 1
          probabilities[6]: 0.04905601502478567,0.34057667015583015,0.10164388463825505,0.06650287538608851,0.10164388463825505,0.34057667015583015
          norm_error: 9.554579349924097e-13
          bloch_error: 5.362110755413915e-11
          step: 4
          rate: 4
        - time_s: 1.25
          probabilities[6]: 0.003229985744662798,0.26606915947595206,0.13849958662607928,0.18763252205008016,0.13849958662607928,0.26606915947595206
          norm_error: 1.1943779298917434e-12
          bloch_error: 5.667261105059076e-11
          step: 5
          rate: 4
        - time_s: 1.5
          probabilities[6]: 0.07999810605648083,0.14404934518167858,0.12501638808059412,0.3818704274175411,0.12501638808059412,0.14404934518167858
          norm_error: 1.432631790976302e-12
          bloch_error: 8.278833174639259e-11
          step: 6
          rate: 4
        - time_s: 1.75
          probabilities[6]: 0.18574628844300115,0.0445495204368207,0.06387592912213398,0.5974028124374189,0.06387592912213398,0.0445495204368207
          norm_error: 1.6706636074559356e-12
          bloch_error: 9.185469052209831e-11
          step: 7
          rate: 4
        - time_s: 2
          probabilities[6]: 0.24533440469586604,0.0025838560230004907,0.006267191409347702,0.7369635004375281,0.006267191409347702,0.0025838560230004907
          norm_error: 1.9094725800528067e-12
          bloch_error: 8.664434447805412e-11
          step: 8
          rate: 4
```
