# Modular coefficient replay and two-stage verification

## Responsibility and scope

Aoi evaluates a restricted, deterministic coefficient family, not a general
compressor, OCR model, or physical controller. For seed byte b and the explicit
consecutive exponents e=11..20 or e=15..17, compute
b^e modulo 2^64 and interpret the residue as signed two's-complement int64.
The original little-endian matrix is the integrity target. Distinct seeds
may give identical columns; original seed/source text is not recovered.
An arbitrary or changed column outside this finite family is rejected by
the candidate and kept in the existing exact integer representation.

Use Python's integer `pow` and `struct` as independent arithmetic references;
TalkCompress TNI1/TNB1 owns integer packet coding and the canonical
`pack_modular_power_rows` / `unpack_modular_power_rows` candidate; CaChereCyCle BinaryCache
and measure_binary_cache via QueRyu's existing locked copy own exact storage
and verified size measurement; Ironmate's existing TOON codec owns metadata.
SSIS signal FFT already has independent spatial reconstruction coverage in
this same NumericCacheIntegration class; this experiment does not replace
or claim equivalence to NumPy's multidimensional irfftn. No new provider,
GPU, training, workflow, classifier, codec, or production acceptance API.

The first gate is an offline synthetic test on the existing C004
integration lane (Python 3.12 and 3.15). It verifies coefficients,
membership, matching byte digests, negative cases, actual canonical
packet/cache handoffs and complete measured storage (including metadata).
It is valid to reject the candidate or retain identity. Agreement of two
classifiers can only screen; independently labelled truth is mandatory for
accuracy or acceptance claims. No production approval follows from CI.

The strict labelled regression was independently rerun using the exact
local source and dataset SHA256 below, the 10,000 labelled raw uint8 28x28
MNIST test images, 64-bit NumPy, and exact prediction digests, now with the
restored coefficients from the formally merged TalkCompress provider.
Any future production candidate must repeat that verification with compatible
NumPy and independent labels; agreement alone does not approve production.
The test split is public; the search/training split, upstream search process,
and generalization are not independently verified. The original and fixed-
provider CPU observations are recorded below; PR CI does not download data,
execute external model source, or repeat that benchmark. No screenshot,
coefficients or source from social media are committed here. Source provenance of the shortened
formula was visually disambiguated; an original machine-readable post was
not available. Do not infer production accuracy on arbitrary images.

Data: [MNIST image test set](https://storage.googleapis.com/cvdf-datasets/mnist/t10k-images-idx3-ubyte.gz),
[MNIST label test set](https://storage.googleapis.com/cvdf-datasets/mnist/t10k-labels-idx1-ubyte.gz).
Arithmetic reference: [NumPy gradient](https://numpy.org/doc/1.26/reference/generated/numpy.gradient.html),
[NumPy irfftn](https://numpy.org/doc/2.2/reference/generated/numpy.fft.irfftn.html).

## One structured record

The synthetic seed pattern is independently constructed and not a trained
weight string. The observed sizes use the verification-only eight-byte
format header from the earlier experiment, not the canonical TNB1 packet
used by this CI; compare the new measured packets on their own terms.
Both observed CCCC size comparisons include a 32-byte independent raw
digest receipt; the new fixed provider uses the existing 14-byte TNB1
header. In actual CI, complete synthetic measurements include TOON shape,
exponent and digest metadata and therefore have separate sizes.
The reported source lengths exclude final newline, the runtime and the data.

An additional case tests a periodic numeric signal with a 3×21 coefficient
matrix. The published 103-byte arithmetic source was matched to
[Lixin Xu's MIT repository README](https://github.com/DavidLXu/revo3-heuristic-learning/blob/02a6f6889383f280f6ab8ff1b3fbbaef496f2983/README.md)
and [minimal.py](https://github.com/DavidLXu/revo3-heuristic-learning/blob/02a6f6889383f280f6ab8ff1b3fbbaef496f2983/minimal.py).
Its license identifies the source as MIT and attributes RevoSysID-derived
assets; the author reports prior optimization (CMA-ES teacher, symbolic
regression and discrete search), so a short evaluation expression does not
establish a search-free process. Our local CPU observation executed only
the numeric expression on a synthetic time namespace. It did not run the
MuJoCo scene, actuators, physical simulation or real hardware. Neither the
author's ball-rotation performance nor robustness claim was independently
tested. Output range has no established device interpretation here.
The numerical source is not reproduced in this repository. The CI test
uses the same independently constructed seed pattern as the earlier case,
not the author's seed. It tests finite, periodic arithmetic, packet recovery
and strict fallback, not classification accuracy or physical movement.

```toon
schema: aoi-modular-coefficient-replay/1
synthetic:
  seed_pattern[12]: 0,1,2,3,15,16,31,32,63,127,128,255
  widths[2]: 57,54
  exponent_first: 11
  exponent_count: 10
  word_bits: 64
  random_seed: 20261228
synthetic_periodic:
  width: 21
  exponent_first: 15
  exponent_count: 3
  omega: 8
  time_samples: 257
observation:
  scope: previous_cpu_replay_not_ci
  python: "3.12.16"
  numpy: "2.3.5"
  samples: 10000
  image_shape[2]: 28,28
  image_dtype: uint8
  image_sha256: 8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6
  label_sha256: f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6
  models[2]{source_bytes,source_sha256,prediction_sha256,correct,columns,matrix_sha256,matrix_bytes,seed_bytes,seed_header_bytes,raw_zlib6_bytes,canonical_ccz_receipt_bytes,seed_ccz_receipt_bytes}:
    154,fc5c9c26a0b8a3070219a59473ef96804cbcdb145dfe48d835455f2bad2e5b39,acb4d3bee83103f9416531a1b8737912e84c85a869e3886db05356c930c6eae4,9511,57,9a49ceb0180fb98799aa19534b58ef740f90e39bc53dfabbd92bd93ae6acf4bb,4560,57,8,3300,3407,181
    147,22345f8d748d5aeabf18893c5cd561295b8d480273e78e7b5d595b988540937a,fc62bc2e3b838b7c9b22eb5fa34b3a8a2186e9efe0da434d97d7f94da109b7c1,9526,54,8e429b3efcde8a93780c416d3a0903dc1f47a76323db5826e225e2df23390fdc,4320,54,8,3226,3338,178
  paired:
    both_correct: 9324
    first_only_correct: 187
    second_only_correct: 202
    both_wrong: 287
    same_wrong: 223
    different_wrong: 64
  production_approved: false
fixed_provider_replay:
  scope: fixed_provider_labelled_cpu_replay_not_ci
  revision: 1e4cb68238445f55908552771f009a19d69ebcfa
  numeric_rows_sha256: 54096425da7dc207c97df93e833b07d757ab853efe35357be1c177f3997ee7db
  facade_sha256: b0f4c99e91355068feaf3f09dc8b2ad151100ba63923ead0d7a40a6e53b84f33
  numpy: "2.3.5"
  samples: 10000
  packet_header_bytes: 14
  raw_digest_receipt_bytes: 32
  models[2]{source_bytes,packet_bytes,packet_sha256,matrix_sha256,prediction_sha256,correct,ccz_raw_sha_receipt_bytes}:
    154,71,321e79e0feae9bc02f7e72f46a3d7e3cb11f0823fcd846a6a92e5fdadfafdf2d,9a49ceb0180fb98799aa19534b58ef740f90e39bc53dfabbd92bd93ae6acf4bb,acb4d3bee83103f9416531a1b8737912e84c85a869e3886db05356c930c6eae4,9511,185
    147,68,5d3241aaea5da2a68349aacba841dde9517e0ee9dc7cc6fde889a89e8c85264a,8e429b3efcde8a93780c416d3a0903dc1f47a76323db5826e225e2df23390fdc,fc62bc2e3b838b7c9b22eb5fa34b3a8a2186e9efe0da434d97d7f94da109b7c1,9526,182
  paired:
    both_correct: 9324
    agreement: 9547
    same_wrong: 223
periodic_numeric_observation:
  scope: arithmetic_only_no_native_scene_or_hardware
  source_repo: DavidLXu/revo3-heuristic-learning
  source_commit: 02a6f6889383f280f6ab8ff1b3fbbaef496f2983
  source_blob: 1f5f896f450d010e6d32a7083afa78a75bf30a51
  source_bytes: 103
  source_sha256: 74d5aefa45a1ea679c619912fee5794cbc357d137606042abe2f03586105378f
  scene_blob: 4495856e2f9149b8eb09cffe6097482635a0948f
  scene_executed: false
  provider_commit: 1e4cb68238445f55908552771f009a19d69ebcfa
  numpy: "2.3.5"
  rows: 3
  columns: 21
  exponent_first: 15
  word_bits: 64
  matrix_sha256: 8a8d14620cae42f748505f3ac3935c7ae46938cac2da33dceb02a3d35c4a251e
  matrix_bytes: 504
  seed_bytes: 21
  packet_header_bytes: 14
  raw_zlib6_bytes: 469
  raw_digest_receipt_bytes: 32
  cases[2]{representation,packet_bytes,packet_sha256,ccz_digest_total,full_json_receipt_bytes,ccz_full_total}:
    TNI1,517,98a2c4d6bee22612b955a52ba6a2f94cfcd3d17bbb08215823dbb75f46e792c7,590,294,852
    TNB1_seed,35,ea27471d3f582fc39fe6967e7d5bbb9d289a4a7a8848daddce37536fff679292,149,300,417
  observations: 86037
  time_samples: 4097
  period_time_units: 0.7853981633974483
  independent_max_abs_error: 4.440892098500626e-16
  periodic_max_abs_error: 6.661338147750939e-16
  sampled_value_sha256: 3284fbfc36285a6404a976c5525327ac0792754763ea87150602e2e00d2d6347
  packed_replay_bit_exact: true
  one_bit_change_rejected: true
  random_matrix_rejected: true
```

From the paired counts, agreement accepts 9547/10000, including
223 incorrect accepts. Error conditional on agreement is 223/9547;
the miss rate among the 676 cases where at least one prediction is
wrong is 223/676. All are distinct from the oracle that knows both
classifiers are correct (9324/10000). No independence assumption is made.
