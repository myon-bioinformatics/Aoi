# 90 度回転する文字タイル（事前登録）

文字タイルを 90 度回すことと、1 文字ごとに盤を 1 マス送ることを判定する。動画のレゴ製タイプライターでは、キーを押すとタイルが重力で落ち、部品を通るときに正確に 90 度回り、キーを離すとゴムで盤にはまる。落ちる時間とゴムの力は SciSeqInfSuites。タイルの枚数と盤の送りの受け入れは FluidFullSpeedSimulation。ここは回転と送りの恒等式だけを置き、アニメーションは書かない。

動画は寸法もばね定数も印刷していない。辺の長さは模型の整数である。

## 命題

| id | 主張 |
|---|---|
| QT1 | 正方形は 90 度でも辺が変わらない |
| QT2 | 90 度で辺が入れ替わる |
| QT3 | 4 回で元に戻る |
| QT4 | 正方形でないタイルは向きが変わる |
| QT5 | n 文字で盤は n マス進む |

## 再現

```sh
python3 -S research/quarter-turn-tile/quarter_turn_tile_math.py --check
```


## 横断回帰

[SSIS の閉形式](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/346) の既定模型は落下距離 0.08 m、重力加速度 9.80665 m/s²、伸び 0.02 m、ばね定数 40 N/m。落下時間 0.1277319827124235 s、着地速さ 1.2526228482667878 m/s、復元力 −0.8 N、弾性エネルギー 0.008 J。実機の計測値ではない。

[FFSS の全状態投影](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/262) は、開始から1文字ごとにのみ記録する。TEAM では 0・1・2・3・4 の5状態で、1枚ずつ減る残数と増える装着数・列を確認する。落下時間を文字送りの周期として使わず、途中の回転・ゴムの時刻も仮定しない。入力文字数の離散軸を DRAW のマーカー・端末・PSWB のTOON手順パネルへ渡し、壊れた記録は描画前に拒否する。

既存の [canonical-package-integration](../../.github/workflows/canonical-package-integration.yml) で、供給元の固定版と実Chromiumを用い、2幅×2テーマ×5状態をBTKのクリックとDOMで照合する。通常の数学検査は単独で実行できる。ローカルで全供給元を用意した場合は、そのチェックアウト（FFSS・SSIS・DRAW・PSWB・ASCII・Markdown・Ironmateの `vendor/toon_format` の親パス・BTK）を `PYTHONPATH` に加え、次を実行する。

```sh
AOI_TYPEWRITER_REAL=1 AOI_TYPEWRITER_BROWSER=1 python -m unittest discover -s tests -p test_quarter_turn_tile.py -v
```

既存Chromiumの実行ファイルを指定する場合は `AOI_TYPEWRITER_CHROME` を使う。ブラウザが利用できないときは `AOI_TYPEWRITER_BROWSER` を指定しない（ブラウザ検査の成功とは扱わない）。
