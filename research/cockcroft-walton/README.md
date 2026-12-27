# コッククロフト・ウォルトン回路（事前登録）

YouTube の解説「この長い回路、何に使う？」から取り出した恒等式。2011 年東大物理の第 2 問 II。動画は再生しない。

見られたコマは、電源 `+1 V` と `-1 V`、接地点 `0 V`、導通しているダイオードの両端 `1 V`。左下のコンデンサーは `?`。`2 V` と書いたコマは、取得できた範囲では見ていない。

- 一段目で、`-1 V` に切り替えたあと電荷が分かれると、`P1` と `P2` の電位は `0 V`
- 切り替えごとに移る電荷の比は `1/2`。和は初項の電荷に等しい
- `+V0` に繋いだ落ち着いた電位は、`V_{2N-1} = (2N-1) V0`、`V_{2N} = (2N+1) V0`

閉形式の所有者は SciSeqInfSuites `ssislib/cockcroft_walton_reference.py`。

```sh
python3 -S research/cockcroft_walton_math.py --check
python3 -S research/cockcroft_walton_math.py --check --ssis /path/to/SciSeqInfSuites
```

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（`P1` と `P2` の電位 0 に V）。値・命題・判定の基準は変えていない。
