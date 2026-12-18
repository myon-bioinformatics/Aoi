# π の無理数軌道の数学命題（事前登録）

X [@quarksquasarsx](https://x.com/quarksquasarsx) の π irrational visualization から取り出した**複素軌道の恒等式**を命題として固定する。

- ここ（Aoi research）は $z(\theta)=e^{i\theta}+e^{i\pi\theta}$ の閉包・残余判定だけ
- `research/euler-formula` の E1–E5 は複製しない（単位円・螺旋投影の延長）
- 物理エンジンや離散保存シミュレーションは置かない

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| P1 | $\omega=\pi$ では整数周期で閉じない |
| P2 | $22/7$ は閉じ、同じ周期の $\pi$ は開く |
| P3 | $\pi n$ の小数部距離が正の下限を超える |
| P4 | 有理 Lissajous は共通周期で閉じる |

## 再現

```sh
python3 -S research/pi-irrational-orbit/pi_irrational_orbit_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
