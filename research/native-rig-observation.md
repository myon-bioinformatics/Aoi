# Make-It-Animatable v2 の Blender 結合観測

MAKIMONO の巻物は提供元と呼出条件のみ登録し、実行環境・成果物の結合検査は Aoi に分離する。2026-12-26 の実 Blender 4.3.2（内蔵 NumPy 2.2.4）で MIT の [正規ヘルパー](https://github.com/jasongzy/Make-It-Animatable/blob/10d2f2a05452f44c9e757745e4311090810d0d55/util/blender_utils.py) を固定 checkout から直接ロードした。合成の 2 骨、4 頂点、2 面。モデル・データ・Mixamo 素材・GPU・ARP は使用しない。

- 正規 API の骨格／静止骨読取・設定、親子関係、ウェイト 1/0・0/1・0.5/0.5、頂点数の不一致拒否を照合。
- 先端骨の 90 度回転は独立な平面回転とウェイト加重から最大誤差 4.47e-8 の一致、元の姿勢へ戻して全頂点完全一致。
- Blender の標準 GLB 書出し（Draco なし）と正規 load_file で再読込し、骨の親子関係・4頂点の座標・ウェイトの全件を照合。GLB のバイトを既存 CCCC の検証付きキャッシュで完全復元。
- 実画像→自動推定・学習モデル・FBX・動画・Blender v1 の実行は未測定。本試験は手続きの幾何結合であり、リグ推定精度を保証しない。

明示的な既存環境だけで実行（Aoi はダウンロードも依存追加もしない）:

```sh
AOI_MIA_V2_ROOT=/path/to/pinned/Make-It-Animatable AOI_BLENDER_BINARY=/path/to/blender \
  python -S -m unittest discover -s tests -p test_canonical_package_integration.py -k test_native_mia -v
```

```toon
provider: jasongzy/Make-It-Animatable
revision: 10d2f2a05452f44c9e757745e4311090810d0d55
code_license: MIT
source: util/blender_utils.py
source_sha256: d882b2be632066cd5c0ace7452273f2eb53c5e93059b84ba55c05e4bb5ef6f68
blender: "4.3.2"
vertices: 4
bones: 2
faces: 2
pose_max_error: 4.470348358154297e-8
rest_max_error: 0
glb_bytes: 1740
glb_sha256: 931ec416be7eba742674e56b0fdcc5e8c575d066358dcca0cd55fbc1e8a42742
checkpoint_used: false
native_test: passed
inference_accuracy: unmeasured
```
