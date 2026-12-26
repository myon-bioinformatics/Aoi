# ドット絵原本・波・手続き材質の結合観測

既存 C004 の NumericCacheIntegration による 2026-12-26 の実測である。
PythDRagoras がパレット・画素と編集原本、SSIS が FFT/IFFT・整数 Haar/5/3、
TalkCompress が整数パケットの可逆性と選択、QueRyu の固定 CCCC がバイト保存・検証、
DRAW が PNG、Matsynth が手続き材質を担う。Aoi はこれらを接続して検査する。
TOON は既存 Ironmate を使用し、原本と材質ID・シード・解像度・波のパラメータを保持する。

- 16×16、32×16、17×9（計921画素、透過RGBと重複パレット含む）は完全復元し、PNG原本もバイト一致。
- SSISの実数 FFT を行・列に組み合わせたフーリエ往復：2つの2の累乗画像の全RGBAで最大誤差 4.83e-14 未満。
  低周波だけの赤チャネル表示では隣接差二乗和は元の3.71%・4.60%。
  低周波表示は近似であり、元のドット絵や透過マスクを書き換えない。17×9はFFTの対象外（暗黙の補間・パディングなし）。
- TalkCompress は identity/Haar/5/3 × TNI1/TNB1 の6候補をCCCCの実記録込みで比較。
  この3例はすべてidentityが最小（418/408/405バイト）。波変換による無条件の圧縮改善は主張しない。
- Matsynth 0.1.0 を固定Cargo.lock・Rust 1.95.0で独立ビルド。bark、seed=7、256²を2回生成し4 PNGの全バイト完全一致。
  seed=8では変化し、1024²も再生成成功。4 PNGをネイティブモードで復号し、16-bit高さは元のPNGのまま保管する。
  同UV領域の256→1024拡大との差はRGB平均絶対差9.17（0–255尺度）。2×2つなぎ目の平均絶対差x=3.39/y=1.43。
  これは表示品質や継ぎ目なしの保証ではない。本試験はCPUでマスクの合成と原本復元を確認したものである。
- Rustは外部の任意環境。正式C004では原本・波・ストレージ検査を通し、ネイティブ検査は明示したバイナリを供給したときだけ実行する。
  3D工房のPlotly編集器を置き換えない。実ブラウザの3D/PBR表示、GPU性能は未検証。
  次は既存MAKIMONO Three.js表面、PSWBのドット絵編集・保存復元をAoi/BTKで照合。

## 測定証跡

同一ローカル run の観測。時間はプロセス起動込み、maxrssは子プロセス群の最大値（合計RAMではない）。バイナリや画像は同梱しない。

```toon
schema: aoi-pixel-material-observation/1
aoi_base: ca2a3b5e0d0f9f7d88f758f3a44da354cd5d5412
ssis: 11d1bfa151f3b537014eebed0308ca2bf95d41f1
talkcompress: 1c2428305a28609f58d61405929bc64d9412e634
matsynth: 43de6b6ff9ce85756360b4a750c2d28e41ec39f0
rustc: 1.95.0
python: "3.12"
scope: isolated native local CPU; browser not run
pixel_cases[3]:
  - case: checker
    shape[2]: 16,16
    pixels: 256
    png_sha256: d66a2f231f6b048f4b05e18bd72cbb692c4836598914ab07c29726f07844ac26
    method: identity
    identity_bytes: 418
    selected_bytes: 418
    fft_error: 3.0697278294174987e-14
    smooth_energy_ratio: 0.037102551391916636
    wave_error: 1.5612511283791264e-17
  - case: stripes
    shape[2]: 32,16
    pixels: 512
    png_sha256: dca690413f5aaf498ff3f5168b1eac4520764862ec23ea3155b3d1084c21643c
    method: identity
    identity_bytes: 408
    selected_bytes: 408
    fft_error: 4.8209252895388265e-14
    smooth_energy_ratio: 0.045997489571132415
    wave_error: 1.5612511283791264e-17
  - case: odd
    shape[2]: 17,9
    pixels: 153
    png_sha256: 3fa5f0b5e7c716bb26231a119fe3cb010a379ad39331a2483ccb4906bc25d80c
    method: identity
    identity_bytes: 405
    selected_bytes: 405
    fft_error: null
    smooth_energy_ratio: null
    wave_error: 1.5612511283791264e-17
native:
  maps[4:]{diff,nor_gl,rough,disp}:
    a: 30483af6c9f18f1f3eb75985215579870c40ee5f08f1a5e60896894db078d2a0,c5d91f5e0e3b287cb30d812ffd03856552caa28bdeb56b16f159d703d4b96a9e,262c159b2a0f59c32963ed507257ec05cf99014b29e139ec0d0648c4eb08b060,6025cfcfac37961fd7e40499de316de973ee375108c3669ae71d2caa4f409e7d
    repeat: 30483af6c9f18f1f3eb75985215579870c40ee5f08f1a5e60896894db078d2a0,c5d91f5e0e3b287cb30d812ffd03856552caa28bdeb56b16f159d703d4b96a9e,262c159b2a0f59c32963ed507257ec05cf99014b29e139ec0d0648c4eb08b060,6025cfcfac37961fd7e40499de316de973ee375108c3669ae71d2caa4f409e7d
    other: 6519444a9b0ecfc1107f01325a970d79a99ce20dc7ee535476a53bfe23f86fc9,6f865ffd228313d8dce6cd5734755605c35a9defd158b635d7c2f7c7e8b8ed62,5a682f8e32514634ac7bc2fad80cb4cb4a86220722f1de829904408fc486c4a5,51823020b05020bf47927b93f9ddaa7914d4858a9f361c069eff770bec31c125
    large: e761df59d065355017a568e94f227fd1ffed910eb5a84be50101f15b2cbe9b7d,b7a7539ab1f7e4bd0b6358afe9a9b3b42452f3561a1ece6c72b01539c0352181,566554996ea88b0389112bc1274ee8333a8412e0af6ab8d47c5ae31f39b8867c,8c4108b0cd566511302c9bd05f53f79f80c6a921e0f394bd2d39041f154d9405
  bytes:
    a: 379078
    repeat: 379078
    other: 378410
    large: 5304374
  seconds:
    a: 0.09733166800003801
    repeat: 0.09411335000004328
    other: 0.12898155899995345
    large: 1.786804189999998
  child_maxrss_kib: 88368
  cargo_lock_sha256: 9fc787d6558cdaadbcc1eeacb28a91fa8a56f8423f788973b23219481bf81772
  binary_sha256: 5f2619a203e7c817f68a403987d925e6f7bf4c5b04e2e0f3fee0b087c254b889
  crop_mae: 9.173416137695312
  seam_mean_absolute_rgb:
    x: 3.392578125
    y: 1.4339192708333333
  preview_sha256: 26f5232b45a0db676b50d3408163420f0212c38675a88d1242da08c6dde0a615
  original_sha256: c72623d7a84af6f4b8e7f4fcdba8aa64a396e8d6d07da2be7802420690b92f28

```
