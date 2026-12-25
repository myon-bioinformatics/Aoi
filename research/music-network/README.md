# ミュージックネットワーク：オントロジーと伝達命題

DAW の接続切替を、実機 MIDI／既存楽器の出番を奪わずに **宣言的な配線グラフ** として扱うための事前登録です。感覚器（カーソル当て頻度・時間・回数）やパッド割当は Endpoint／Assignment に載り、活性化関数は **表現域への伝達**（velocity／gate／clamp）として命題化します。

- ここ（Aoi research）：オントロジー語彙（📜 `ontology.toon`、事前登録。抽象グラフだけで Tone の音源・Web MIDI のドライバ・DAW の画面は持たない）と stdlib 判定
- 活性化の点目録そのもの：[`sigmoid-neuron`](../sigmoid-neuron/)、[`deep-learning-formulas`](../deep-learning-formulas/)（重複しない）
- 時刻付き Plan：SSIS `note_plan`（ここは解決関係だけ）
- MusicXML バイト：Ironmate（Score は Plan の投影であり配線図ではない）
- 再生／SMF：MAKIMONO Tone / `tone-midi`
- 感覚器・スタジオ UI：PSWB

DHCP／ARP アナロジーは **Lease 排他** と **label 一意解決** の命題に落とす。仮想ケーブル本体の再発明はしない。

## オントロジー（要約）

| 種 | 役割 |
|---|---|
| Endpoint | midi_device / tone_voice / musicxml_part / sensory_pad / plan_track |
| Port | Endpoint 上の in / out / bidirectional |
| Route | Port→Port；切替は `active` |
| Lease | ポートの一時排他確保（バックアップは failover 群） |
| Probe | 既知波形エコーで疎通判定 |
| Assignment | 仮想ボタン → MIDI／channel／voice |
| Plan | 疎イベント（ref, start_us, duration_us, velocity） |
| Score | Plan の楽譜投影 |
| Transfer | 活性化 → MIDI 表現 |

## 命題

| id | 主張 |
|---|---|
| M1 | グラフ整形式 |
| M2 | Lease 排他 |
| M3 | active Route の両端存在 |
| M4 | Probe 波疎通 |
| M5 | Assignment 一意・MIDI 範囲 |
| M6 | Plan → Assignment 解決 |
| M7 | Score 投影の件数一致 |
| M8 | σ → velocity |
| M9 | SoftShrink ゲート |
| M10 | HardTanh クランプ |
| M11 | SoftSign 奇性・有界 |
| M12 | HardShrink |
| M13 | 単極圧力ゲート max(0,x) |
| M14 | Failover XOR |
| M15 | 名前解決の一意性 |

## 再現

```sh
python3 -S research/music-network/music_network_math.py --check
python3 -S research/music-network/music_network_math.py --ontology
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

結果を見て基準を動かさない。DAW・Web MIDI ドライバ・アニメーションは書かない。
