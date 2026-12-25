# MAKIMONO の任意ライブラリを属性グラフで見る

巻物に入っているブラウザレシピを、属性のグラフにして ONTO の中心性とベクトルで読む。順位は宣言したグラフの順位であり、利用回数や採用の優先度ではない。

- レシピの正本は MAKIMONO `tools/build/browser-modules/build.py`。この周期が固定した版は `f305779e602a5d0abc633c24a8de308ec3afb685` で、任意の `webgpu` と `three-webgpu` を含む。`main` の `4d934ae` にはまだ無い。
- グラフ演算、PageRank、媒介中心性、固有ベクトル中心性、属性ベクトルの近傍、文字 n-gram の検索は ONTO `8a7a2877305d2c0d288da0030e6361c275044459`。
- 能力、実行面、同伴、退避は `mapping.toon` の読み。ライセンス、上流、配送形態はレシピから取る。語彙は `ontology.toon`。格納したグラフは `graph.toon`、評価は `evaluation.toon`。

```sh
python3 -S research/makimono-library-ontology/evaluate.py \
  --makimono /path/to/MAKIMONO --onto /path/to/ONTO --check
```

ライブラリ同士の射影は、能力を一つでも共有すれば結ぶ。音声の標本フォルダは同じ能力の塊になるので、次数と固有ベクトルはその塊を同じ高さに置く。能力をまたぐ媒介は `curtainsjs`、`three`、`paper-motion`、`three-webgpu`、`pixelsprite` に残る。

## 次に口寄せを考える候補

今のグラフで WebGPU の能力は `webgpu` と `three-webgpu` だけである。3D の WebGL 側は既に厚い。次に足すなら、既存の記録が「まだレシピにしていない」と書いているもののうち、ソフトウェア描画か既存の CPU 経路で動くものに限る。

1. Effekseer / EffekseerForWeb。粒子。公式の WebGL または WebGPU と、対応する WASM。ソフトウェア描画で画素が読めることを先に確かめる。
2. Three.js の GLTFLoader。今の `three` は核だけである。具体的な消費者が要るときに、同じピンの公式ローダを足す。
3. Transformers.js の WebGPU デバイス。今の試験は `device: 'wasm'` で、巻物の llama.cpp は CPU のまま残す。WebGPU が無くても WASM で動くことを条件にする。

InstantMesh、Make-It-Animatable、Blender は CUDA や別ランタイムが要るので、この条件では足さない。vgpu と Dawn も、ブラウザの WebGPU 接続の代わりにはしない。
