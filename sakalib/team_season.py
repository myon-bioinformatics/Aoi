"""SakAnalytics — データから、まだ見ぬ構造を。

観測データセット（1試合1行: key, date, home, away, hs, as）から、チーム×シーズンの指標を作る。
ここでは「測れるもの」を測るだけで、良し悪しの判断や除外はしない（PythDRagoras の仕事）。

チームの所属リーグと表示名は、分析設定（TOML の [teams]）で明示的に与える。
取得元に依存しないため、野球以外の「対戦の記録」にも使える形にしている。

主な列:
  W, L, T, RF, RA, wpct            引き分けは勝率の分母から除く
  pythag_fixed / pythag_var        ピタゴラス期待勝率（指数1.83固定 / Pythagenpat）
  resid_fixed / resid_var          実勝率 − 期待勝率
  logit_resid                      logit(W%) − 1.83·log(RF/RA)。比でなく差なので常に定義される
  k_eff                            得点比を勝ちに変える実効指数。RF≒RA（±2%未満）では空
  w_1..l_4plus                     1/2/3/4点以上差ごとの勝敗
  wpct_1run / wpct_2run            1点差・2点差の勝率（競合仮説の材料）
  *_median / *_mode / *_iqr        勝ち試合の点差・負け試合の点差・得点・失点の中央値・最頻値・IQR
  rank / rank_tie                  リーグ内の勝率順位（派生値）。同率は小さい順位にそろえ、rank_tie=True
  upper_half                       rank <= リーグの球団数/2（6球団なら3位以内）
  rd                               得失点差 RF − RA
  rank_pythag / rank_rf / rank_ra / rank_rd
                                   ピタゴラス期待勝率・得点・失点（少ない順）・得失点差のリーグ内順位
  rank_gap                         rank − rank_pythag（正なら、得失点から期待される順位より下）
  wins_vs_pythag                   W − (W+L)·pythag_fixed（期待勝利数との差。正なら期待以上）
  one_run_net / two_run_net        1点差・2点差の勝ち越し数（w − l）
  blowout_net                      4点以上差の勝ち越し数（w_4plus − l_4plus）
  rank_wpct_1run                   1点差勝率のリーグ内順位（高い順）
  rd_home_g / rd_away_g            ホーム・ビジターの試合での得失点差／試合
  home_away_gap                    rd_home_g − rd_away_g（観測した差。補正の係数には使わない）
  home_away_gap_vs_league          home_away_gap − 同じ年・同じリーグの他球団の home_away_gap の平均
  rf_def_floor / _mid / _ceiling   得点／試合の他球団平均との差を、得点帯（0〜2点 / 3〜5点 / 6点以上）に分けたもの（R3）
  rf_def_total                     3つの合計 = 得点／試合 − 同じ年・同じリーグの他球団の得点／試合の平均
  rf_def_floor_minus_ceiling       rf_def_floor − rf_def_ceiling（負なら、床の不足が天井の不足より大きい）
  vs_upper_wpct / vs_lower_wpct    リーグ内で上位半分・下位半分だった相手との勝率（R12。最終順位から逆にたどる面がある）
  vs_top_wpct / vs_battle_wpct     上の相手（6球団なら1・2位）、3位を争う相手（3〜5位、自分を除く）との勝率（R13）
  focus_gap                        vs_battle_wpct − vs_top_wpct（争う相手に重点を置けていたか、R13）
  vs_lower_wpct_d                  vs_lower_wpct − 同じ年・同じリーグの他球団の平均（R13）
  pair34_*_diff                    3位と4位の間で、相手チームとの差（vs_lower_wpct / vs_battle_wpct / focus_gap、R13）
  vs_near_net / pair34_net         順位が1つ違いの相手、3位と4位どうしの（勝 − 敗）（R12）
  half1_vs_pythag / half2_vs_pythag  前半・後半それぞれの（勝 − 期待勝利数）（R12）
  max_win_streak / max_lose_streak / max_lose_streak_d  最長連勝・最長連敗と、連敗の他球団平均との差（R12）
  opp_adj_top / mid / low / total  相手の強さ（自分との試合を除く）から見込まれる勝ち数との差を、相手のグループごとに足したもの（R15）
  pair34_opp_adj_*_diff            その3位と4位の間の差（R15）
  opp_rf_gap_* / opp_ra_gap_* / opp_conv_*  相手のグループごとの、得点・失点の見込みとの差と、点の差では説明できない勝ち負け（R16）
  opp_top_rf_minus_ra              強い相手に対する（得点の差 − 失点の差）。負なら得点の側に大きい（R16）
  opp_rf_gap_*_c / opp_ra_gap_*_c  同じ年・同じリーグの全球団の平均を引いた値（見込みの式の、相手グループごとの偏りを除く）
  opp_net_gap_*_c / opp_env_gap_*_c  上の2つを回した軸（R17）。net = 得点の差 + 失点の差（どちらが上回ったか）、
                                   env = 得点の差 − 失点の差（試合全体の点の多さ。負なら点の入りにくい試合）
  wl_rf_win / wl_rf_loss (+ _exp / _gap)  勝ち試合・負け試合の得点／試合と、得点・失点の組み合わせだけをランダムにしたときの見込み、その差（R20）
  wl_wpct_low / wl_wpct_high (+ _exp / _gap)  両チームの合計得点が、リーグの試合の中央値以下／より多い試合の勝率と、その見込み・差（R20）
  wl_*8（日程に hs8・as8 があるとき） 上の 12 列を、両チームの 8 回までの得点で作り直したもの。延長と 9 回の終わり方で
                                   見込みとの差が片側に寄るのを除く（c001 の探索 kind_reask 第3〜6弾）。無ければ列を足さない
  course_wpct_h1 / _h2 / _diff     前半・後半の勝率と、後半 − 前半（R20）
  course_rank_q1 / _h1 / _q3       試合数の 1/4・1/2・3/4 までの勝率での順位（R20）
  course_fade                      最終順位 − course_rank_h1（正なら前半の位置より下で終わった、R20）
  course_rf_d / course_ra_d        後半と前半の得点／試合・失点／試合の差の、他球団の平均との差（R20）
  course_ra_h1_d                   前半の失点／試合の、他球団の平均との差（R20）
  course_close_win_h1(_d)          前半の勝ちのうち2点差以内の割合と、その他球団の平均との差（R20）
  traj_rank_* / traj_wl_*          日付ごとの順位の高さ・貯金の線を3次式でならした形（山・谷・その位置・最後の傾き）と、
                                   力が一定でも山・谷ができる割合 *_base（R22。season_trajectory）。traj_start_* は線の始まり
  wave_*                           順位の線を、始まりの値から出発して減衰する波で表したもの（収束する先・決まった位置・周期、R23）
  clinch_in_* / clinch_out_* / decided_x  A クラスに入る・入れないが数の上で確かになった日と残り試合、リーグの顔ぶれが決まった日（R26）
  rank_fixed_* / live_* / dead_*  最終順位が確かになった日と、A・B が決まる前（効く試合）・後（効かない試合）の勝率と点の差（R57）
  lock_g / lock_x / lg_set_lock_x / q_wl_* / lone_down_n  順位表で A・B の側が最後と同じに落ち着いた試合数（N）と日、4つの区間の勝 − 敗、自分だけ負け越した区間の数（R60）
  series_*                         カード（同じ相手・同じ球場で続けての試合）ごとの勝ち数: 負け越したカード、勝ち数の散らばり、
                                   1試合目とそれ以外の勝率の差、3連戦の 0〜3勝の数と、力が一定のときとの比べ（R24。series_features）
  inn_size_rank / inn_size_low_streak / rf_low_streak  低いままの状態が何年続いているか（R14。add_persistence）
  inn_size_low_streak_censored / rf_low_streak_censored  その値が下限（手前の年が不明で、本当は n 以上）のとき True。値は変えず、印だけ足した
  rf_adv / ra_adv / run_balance / short_share  得点・失点の優位を1試合あたりの点で（他球団平均との差）。収支と、0〜1 の取り分（R32。add_balance）
  rf_adv_z / ra_adv_z / *_zone     優位を全単位の標準偏差で割ったものと、その3区分（1・0・−1）。|z| < 1 を 0 の近くとして読む（R33）
  rf_sd_g / ra_sd_g / *_adv_se / *_zone_se  試合ごとの点の標準偏差と、優位の誤差・誤差1つ分での3区分（R34）
  rf_adv_t / ra_adv_t / run_balance_t / bat_routes / vs_top_minus_lower / adv_shape_se  研究で使った読みを列にしたもの（R39。add_composites。式は関数の説明と README）
  path_* / b_paths                 B に着く道筋の参考値（R45。add_b_paths、規則は B_PATHS。判定には使わない）
  lg_lead_gap / lg_gap34 / lg_rest_sd  その年・そのリーグの順位の形（1位と2位の差、3位と4位の差、1位以外の散らばり。R46。add_league_shape）
  lg_line / line_gap_pythag        A の線（3位と4位の勝率の中間）と、点の差で見込む勝率の線からの距離（R50）
  lg_rank_at_500                   勝率 .500 が何位に当たるか（滑らかな順位、R51）
  lg_break_after / lg_break_gap / lg_tier / lg_tier_of_3rd  データの散らばりから引く線: いちばん大きな隙間と、3つの塊（R52）
  lg_bar                           越えるべき高さ: ほかの球団の中で上位半分の最後の勝率（R56）
  lg_bar_pythag / pbar_gap         点の差から見たその年の越えるべき高さ（ほかの球団の点の差で見込む勝率の上位半分の最後）と、自分の点の差で見込む勝率との差（R73）
  mix_lo / mix_hi / mix_zone       A と B が混ざる帯（ほかの年の A の最低勝率〜B の最高勝率）と、帯の下・中・上（−1・0・+1、R53。add_mix_zone）
  live_mix_lo / _hi / _zone        同じ帯を、A・B に効く試合だけの勝率（live_wpct）で引いたもの（R58）
  rf_mix_* / bal_mix_* / vsl_mix_* / sim_mix_*  同じ帯を、得点の優位・収支・下の相手との勝率・分布から見た A の確率の値で引いたもの（R66・R67）
  *_bgap / rfg_mix_* / balg_mix_* / vslg_mix_*  その年の高さ（ほかの球団の上位半分の最後の値）からの差と、その差で引いた帯（R74）
  rf_state2 / ra_state2            得点・失点の優位の2本線の状態（A・AB・B、R67。add_state2）
  sim_p_upper / sim_wpct           得点・失点の分布だけからシーズンを作り直したときの、上位半分に入る確率・勝率の期待値（R10）
  rf_def_k67 / rf_def_floor_minus_k67  k = 6〜7 の帯（幅2）と、床（幅2）との差（R7。帯の幅をそろえた比較）
  inn_*（--innings があるとき）     イニング単位の集計からの列（R4）。inn_I/S/R: 攻撃回数・得点した回の数・得点
    inn_dlog_rpi/_freq/_size       log(得点/回)・log(得点した回の割合)・log(得点した回の平均得点) の、他球団平均との差
    inn_freq_minus_size            inn_dlog_freq − inn_dlog_size（負なら、頻度の不足が大きさの不足より大きい）
    *_6                            双方が6回まで攻撃した試合の1〜6回だけで同じ計算
    *_home / *_away                ホーム・ビジターの試合だけで同じ計算（球場の係数ではない。比べる範囲を分けるだけ）
  bat_*（--batting があるとき）     チーム打撃成績から計算した率（R6）。打数・本塁打数などの原票の値は出力しない
  fld_*（--fielding があるとき）    チーム守備成績から計算した率（守備率・失策/試合・併殺/試合・捕逸/試合・補殺/刺殺）と他球団との差 fld_d_*
  ls_*（--linescore があるとき）    試合ごとの得点表（R H E）からの失策の差（1点差・勝ち・負け・最後の区間）。取得した年だけ埋まる
    bat_avg / obp / slg / iso      打率・出塁率・長打率・ISO（長打率 − 打率）
    bat_hr_pa / bb_pa / so_pa      本塁打・四死球・三振の、打席あたりの割合
    bat_xbh_h                      安打のうち長打（二塁打・三塁打・本塁打）の割合
    bat_walk_share                 出塁（安打＋四球＋死球）のうち、四球・死球の割合（R8）
    bat_ibb_bb                     四球のうち故意四球の割合（R8）
    bat_r_ab / r_pa                打数あたり・打席あたりの得点（R9）
    bat_r_runner                   走者（安打＋四球＋死球）1人あたりの得点（R9。本塁打の打者も走者に数える）
    bat_d_*                        それぞれの、同じ年・同じリーグの他球団の平均との差
    inn_single_share / big_share   得点した回のうち、1点の回・3点以上の回の割合（R5）
    inn_d_single_share / _big_share  それぞれの、同じ年・同じリーグの他球団の平均との差
  alloc_*                          得点・失点の配分効果（cycles/c001-chunichi/research/R1-score-allocation.md）
                                   試合ごとの得点の並びと失点の並びを保ち、組み合わせだけをランダムにした基準との差
    alloc_exp_net / alloc_var      基準の（勝 − 敗）の期待値と分散（Hoeffding の厳密な公式。乱数を使わない）
    alloc_net / alloc_z            実際の（勝 − 敗）− 期待値、その標準化
    *_home / *_away                ホームどうし・ビジターどうしの中だけで入れ替えた基準
    *_strat                        ホームとビジターを分けた基準の合計
    *_opp                          対戦相手 × ホーム/ビジターの組ごとに入れ替えた基準の合計（球場の係数ではない。比べる範囲を狭めるだけ）
    alloc_z_abs / alloc_same_sign  |alloc_z|、ホームとビジターで alloc_net の符号がそろうか
    alloc_z_next                   同じチームの翌シーズンの alloc_z（翌年がなければ空）
"""

from __future__ import annotations

import argparse, json, math, operator, random, sys, tomllib
from bisect import bisect_right
from collections import Counter, defaultdict; from datetime import date; from functools import cached_property; from pathlib import Path

import polars as pl

# 汎用の計算（ε の境界判定）はトップの sakanalytics.py。直接実行しても読めるように足す
_TOP = str(Path(__file__).resolve().parents[1])
if _TOP not in sys.path:
    sys.path.insert(1, _TOP)

from sakalib.team_summary import SCORING_COLUMNS, SPREAD_COLUMNS, TEAM_GAME_COLUMNS, summarize_team_games
from sakanalytics import check_eps, lift, pythagorean_balance

K_FIXED = 1.83
PYTHAGENPAT_EXP = 0.287

# 名前のなかった許容値（暗黙の ε）に名前をつける。値は変えていない。--meta-out で出力に記録する。
# ε の数値と扱いは今後決める。ここに置いた値は「今まで使っていた値」の記録で、推奨値ではない。
EPS_CUBIC_COEF = 1e-12       # cubic_extrema: 3次・2次の係数の絶対値がこれ以下なら、次数を下げて極値を探す
EPS_FLAT_SLOPE = 1e-9        # _shape: 区間の中央の傾きの絶対値がこれ未満なら "flat"
EPS_WAVE_SOLVE = 1e-12       # wave_fit: 分母・行列式がこれ以下の波は候補にしない
EPS_WAVE_TIE = 1e-12         # wave_fit: 誤差の2乗和がこれより大きく小さくならなければ、先に並べた（簡単な）式のままにする
K_EFF_MIN_LOG_RATIO = 0.02   # k_eff: |log(RF/RA)| がこれ未満なら空（0/0 に近く、値が不安定）
BREAK_GAP_DECIMALS = 9       # natural_breaks: 勝率の隙間を丸める桁（丸めて同じ差を同じに扱う）
RATE_DISPLAY_TOL = 0.0005 + 1e-9  # 打撃・守備の率を計算し直した値とページの値（表示3桁）の照合の許容
TOLERANCES = {
    "EPS_CUBIC_COEF": EPS_CUBIC_COEF, "EPS_FLAT_SLOPE": EPS_FLAT_SLOPE, "EPS_WAVE_SOLVE": EPS_WAVE_SOLVE,
    "EPS_WAVE_TIE": EPS_WAVE_TIE, "K_EFF_MIN_LOG_RATIO": K_EFF_MIN_LOG_RATIO,
    "BREAK_GAP_DECIMALS": BREAK_GAP_DECIMALS, "RATE_DISPLAY_TOL": RATE_DISPLAY_TOL,
}


def to_team_games(games: pl.DataFrame, teams: dict[str, dict]) -> pl.DataFrame:
    """1試合1行 → 両チーム視点の2行。表の作成は最後の一回だけ。"""
    unknown = (set(games["home"]) | set(games["away"])) - set(teams)
    if unknown:
        raise ValueError(f"teams に定義のないチーム: {sorted(unknown)}")
    eighth = "hs8" in games.columns
    if eighth != ("as8" in games.columns):
        raise ValueError("incomplete eighth-inning column pair")
    columns = ["date", "home", "away", "hs", "as"] + (["hs8", "as8"] if eighth else [])
    rows = []
    for day, home, away, hs, a_s, *extra in games.select(*columns).iter_rows():
        season = int(day[:4])
        for team, opp, rf, ra, is_home in ((home, away, hs, a_s, True), (away, home, a_s, hs, False)):
            scores8 = tuple(extra if is_home else reversed(extra))
            rows.append((day, team, opp, rf, ra, is_home, *scores8,
                         season, teams[team]["league"], teams[team]["name"]))
    # Former concatenation placed home rows before away rows for equal keys.
    rows.sort(key=lambda r: (r[0], r[1], not r[5]))
    schema = {"date": pl.Utf8, "team": pl.Utf8, "opp": pl.Utf8,
              "rf": games.schema["hs"], "ra": games.schema["as"], "is_home": pl.Boolean,
              **({"rf8": games.schema["hs8"], "ra8": games.schema["as8"]} if eighth else {}),
              "season": pl.Int32, "league": pl.Utf8, "team_name": pl.Utf8}
    # Both perspectives use the same score type, including an all-null side.
    for left, right in (("rf", "ra"), *([("rf8", "ra8")] if eighth else [])):
        if schema[left] == pl.Null:
            schema[left] = schema[right]
        if schema[right] == pl.Null:
            schema[right] = schema[left]
        if schema[left] != schema[right]:
            raise ValueError("home and away score types differ")
    return pl.DataFrame(rows, schema=schema, orient="row")


def _sign(x: int) -> int:
    return (x > 0) - (x < 0)


def allocation(rf: list[int], ra: list[int]) -> tuple[float, float]:
    """得点の並び rf と失点の並び ra を、組み合わせだけランダムにしたときの（勝 − 敗）の期待値と分散。

    T = Σ_i c(i, π(i))、c = 符号(rf_i − ra_j)、π は一様な順列。Hoeffding (1951):
      E[T]   = (1/n) Σ_ij c_ij
      Var[T] = 1/(n−1) Σ_ij d_ij²,  d_ij = c_ij − 行平均_i − 列平均_j + 全体平均
    同じ値の試合はまとめて数える（結果は試合ごとの総当たりと同じ）。
    """
    if len(rf) != len(ra):
        raise ValueError("rf と ra の試合数が違う")
    return _allocation_counts(Counter(rf), Counter(ra))


def _allocation_counts(xs: Counter, ys: Counter) -> tuple[float, float]:
    n = xs.total()
    if n == 0:
        return 0.0, 0.0
    c = {(x, y): _sign(x - y) for x in xs for y in ys}
    row = {x: sum(ys[y] * c[x, y] for y in ys) / n for x in xs}
    col = {y: sum(xs[x] * c[x, y] for x in xs) / n for y in ys}
    total = sum(xs[x] * ys[y] * c[x, y] for x in xs for y in ys)
    mean = total / (n * n)
    expected = total / n
    if n == 1:
        return expected, 0.0
    ss = sum(xs[x] * ys[y] * (c[x, y] - row[x] - col[y] + mean) ** 2 for x in xs for y in ys)
    return expected, ss / (n - 1)


def _score_groups(rows):
    """Count distinct observed score pairs; retain no per-game score lists."""
    groups = defaultdict(Counter)
    for key, rf, ra in rows:
        if rf is None or ra is None:
            raise ValueError("score groups require observed scores")
        groups[key][rf, ra] += 1
    return groups


def _rollup_scores(groups, key):
    out = defaultdict(Counter)
    for k, cell in groups.items():
        out[key(k)].update(cell)
    return out


def _combine_scores(cells):
    out = Counter()
    for cell in cells:
        out.update(cell)
    return out


def _marginals(cell):
    xs, ys, net = Counter(), Counter(), 0
    for (rf, ra), n in cell.items():
        xs[rf] += n
        ys[ra] += n
        net += n * _sign(rf - ra)
    return xs, ys, net


def _allocation_stats(cell):
    rf, ra, net = _marginals(cell)
    exp, var = _allocation_counts(rf, ra)
    return exp, var, net - exp


def allocation_table(tg: pl.DataFrame) -> pl.DataFrame:
    """チーム×シーズンごとの配分効果（全試合、ホームだけ、ビジターだけ、層別の合計）。"""
    cells = _score_groups(((s, t, o, h), rf, ra) for s, t, o, h, rf, ra in
                          tg.select("season", "team", "opp", "is_home", "rf", "ra").iter_rows())
    return _allocation_from_scores(cells)


def _allocation_from_scores(cells):
    teams = defaultdict(dict)
    for (s, t, o, h), cell in cells.items():
        teams[s, t][o, h] = cell
    rows = []
    for (season, team), parts in teams.items():
        out = {"season": season, "team": team}
        observed = {key: _allocation_stats(cell) for key, cell in parts.items()}

        def write(tag, stats):
            exp, var, net = stats
            out.update({f"alloc_exp_net{tag}": exp, f"alloc_var{tag}": var,
                        f"alloc_net{tag}": net,
                        f"alloc_z{tag}": net / math.sqrt(var) if var > 0 else None})

        def stats(keys):
            keys = list(keys)
            # No recomputation when a venue (or the entire season) has one stratum.
            return observed[keys[0]] if len(keys) == 1 else _allocation_stats(
                _combine_scores(parts[k] for k in keys))

        write("", stats(parts))
        for tag, home in (("_home", True), ("_away", False)):
            write(tag, stats(k for k in parts if k[1] is home))
        write("_strat", tuple(out[f"alloc_{c}_home"] + out[f"alloc_{c}_away"]
                              for c in ("exp_net", "var", "net")))
        write("_opp", tuple(sum(v[i] for v in observed.values()) for i in range(3)))
        z = out["alloc_z"]
        out["alloc_z_abs"] = abs(z) if z is not None else None
        out["alloc_same_sign"] = out["alloc_net_home"] * out["alloc_net_away"] > 0
        rows.append(out)
    by_team = {(r["season"], r["team"]): r["alloc_z"] for r in rows}
    for r in rows:
        r["alloc_z_next"] = by_team.get((r["season"] + 1, r["team"]))
    schema = {"season": pl.Int32, "team": pl.Utf8,
              **{f"alloc_{c}{tag}": pl.Float64 for tag in ("", "_home", "_away", "_strat", "_opp")
                 for c in ("exp_net", "var", "net", "z")},
              "alloc_z_abs": pl.Float64, "alloc_same_sign": pl.Boolean, "alloc_z_next": pl.Float64}
    return pl.DataFrame(rows, schema=schema)


def inning_decomposition(st: pl.DataFrame, innings: pl.DataFrame) -> pl.DataFrame:
    """イニング単位の集計（R4）を結合し、1イニングあたりの得点の差を「頻度」と「大きさ」に分ける。

    innings: 1行 = チーム×シーズン×window。列 season, team, window（"all" / "first6"）, games, innings, runs, scoring_innings
             （外部の集計を読む。最終スコア側の G・RF と1つでも合わなければ ValueError で止める）
    得点／イニング = 得点した回の割合 × 得点した回の平均得点。対数を取り、同じ年・同じリーグの他球団の平均との差にすると
      inn_dlog_rpi = inn_dlog_freq + inn_dlog_size  （ちょうど一致する）
    first6（双方が6回まで攻撃した試合の1〜6回）は、9回裏の省略・延長の影響を小さくした比較（列名の末尾 _6）。
    """
    over = ["season", "league"]
    out = st
    if "venue" not in innings.columns:
        innings = innings.with_columns(venue=pl.lit("all"))
    shares = {"single_run_inning_rate", "big_inning_rate"} <= set(innings.columns)
    parts = [("all", "all", ""), ("all", "first6", "_6"), ("home", "all", "_home"), ("away", "all", "_away")]
    for venue, window, tag in parts:
        sel = innings.filter((pl.col("venue") == venue) & (pl.col("window") == window))
        if sel.height == 0:
            continue
        w = sel.select(
            "season", "team", pl.col("games").alias("_g"), pl.col("innings").alias(f"inn_I{tag}"),
            pl.col("runs").alias("_r"), pl.col("scoring_innings").alias(f"inn_S{tag}"),
            *([(pl.col("single_run_inning_rate") * pl.col("innings") / pl.col("scoring_innings")).alias(f"inn_single_share{tag}"),
               (pl.col("big_inning_rate") * pl.col("innings") / pl.col("scoring_innings")).alias(f"inn_big_share{tag}")]
              if shares else []))
        if (venue, window) == ("all", "all"):
            chk = st.select("season", "team", "G", "RF").join(w, on=["season", "team"], how="inner")
            bad = chk.filter((pl.col("G") != pl.col("_g")) | (pl.col("RF") != pl.col("_r")))
            if bad.height:
                raise ValueError(f"イニング集計が最終スコアと合わない: {bad.select('season', 'team').rows()[:5]}")
        out = out.join(w.rename({"_r": f"inn_R{tag}"}).drop("_g"), on=["season", "team"], how="left")
        I, S, R = pl.col(f"inn_I{tag}"), pl.col(f"inn_S{tag}"), pl.col(f"inn_R{tag}")
        logs = {"rpi": (R / I).log(), "freq": (S / I).log(), "size": (R / S).log()}
        out = out.with_columns(**{f"_l{k}": v for k, v in logs.items()})
        out = out.with_columns(**{f"inn_dlog_{k}{tag}": _vs_others(f"_l{k}", over) for k in logs}).drop([f"_l{k}" for k in logs])
        out = out.with_columns(**{f"inn_freq_minus_size{tag}": pl.col(f"inn_dlog_freq{tag}") - pl.col(f"inn_dlog_size{tag}")})
        if shares:  # 得点した回のうち 1点の回・3点以上の回の割合の、他球団平均との差（R5）
            out = out.with_columns(**{
                f"inn_d_{k}{tag}": _vs_others(f"inn_{k}{tag}", over)
                for k in ("single_share", "big_share")
            })
    if {"inn_R_home", "inn_R_away"} <= set(out.columns):  # ホームとビジターの和が全体と合うか
        bad = out.filter(pl.col("inn_R").is_not_null() & ((pl.col("inn_R_home") + pl.col("inn_R_away") != pl.col("inn_R"))
                                                          | (pl.col("inn_I_home") + pl.col("inn_I_away") != pl.col("inn_I"))))
        if bad.height:
            raise ValueError(f"イニング集計のホーム＋ビジターが全体と合わない: {bad.select('season', 'team').rows()[:5]}")
    return out


BATTING_RATES = {
    "avg": lambda: pl.col("h") / pl.col("ab"),
    "obp": lambda: (pl.col("h") + pl.col("bb") + pl.col("hbp")) / (pl.col("ab") + pl.col("bb") + pl.col("hbp") + pl.col("sf")),
    "slg": lambda: pl.col("tb") / pl.col("ab"),
    "iso": lambda: (pl.col("tb") - pl.col("h")) / pl.col("ab"),
    "hr_pa": lambda: pl.col("hr") / pl.col("pa"),
    "bb_pa": lambda: (pl.col("bb") + pl.col("hbp")) / pl.col("pa"),
    "so_pa": lambda: pl.col("so") / pl.col("pa"),
    "xbh_h": lambda: (pl.col("b2") + pl.col("b3") + pl.col("hr")) / pl.col("h"),
    # 出塁のうち、四球・死球による割合（R8）。安打で出たのか、四死球で出たのか
    "walk_share": lambda: (pl.col("bb") + pl.col("hbp")) / (pl.col("h") + pl.col("bb") + pl.col("hbp")),
    # 四球のうち故意四球の割合（勝負を避けられた分）
    "ibb_bb": lambda: pl.col("ibb") / pl.col("bb"),
    # 機会あたりの得点（R9）。打数あたり・打席あたり・走者（安打＋四球＋死球）1人あたり
    "r_ab": lambda: pl.col("r") / pl.col("ab"),
    "r_pa": lambda: pl.col("r") / pl.col("pa"),
    "r_runner": lambda: pl.col("r") / (pl.col("h") + pl.col("bb") + pl.col("hbp")),
}


def batting_join(st: pl.DataFrame, bat: pl.DataFrame) -> pl.DataFrame:
    """チーム打撃成績（R6）から率を計算して結合する。結合するのは率と、同じ年・同じリーグの他球団の平均との差だけ。

    照合（1つでも合わなければ ValueError）:
      - 試合数・得点が、最終スコア由来の G・RF と一致する
      - 打数などから計算し直した打率・長打率・出塁率が、ページの値と表示桁（小数3桁）で一致する
    率: bat_avg / obp / slg / iso（= 長打率 − 打率）/ hr_pa（本塁打／打席）/ bb_pa（四死球／打席）/ so_pa / xbh_h（長打／安打）
    """
    over = ["season", "league"]
    b = bat.with_columns(pl.col("season").cast(pl.Int32)).with_columns(
        **{f"bat_{k}": f() for k, f in BATTING_RATES.items()})
    chk = st.select("season", "team", "G", "RF").join(b, on=["season", "team"], how="inner")
    bad = chk.filter((pl.col("G") != pl.col("g")) | (pl.col("RF") != pl.col("r")))
    if bad.height:
        raise ValueError(f"打撃成績の試合数・得点が最終スコアと合わない: {bad.select('season', 'team').rows()[:5]}")
    for k in ("avg", "obp", "slg"):
        off = b.filter((pl.col(f"bat_{k}") - pl.col(k)).abs() > RATE_DISPLAY_TOL)
        if off.height:
            raise ValueError(f"打撃成績の {k} を計算し直すとページの値と合わない: {off.select('season', 'team').rows()[:5]}")
    cols = [f"bat_{k}" for k in BATTING_RATES]
    out = st.join(b.select("season", "team", *cols), on=["season", "team"], how="left")
    return out.with_columns(**{f"bat_d_{k}": _vs_others(f"bat_{k}", over) for k in BATTING_RATES})



FIELDING_RATES = {  # チーム守備成績（R59 の準備）。どれも1試合あたりか割合。原票の数は出力しない
    "fpct": lambda: (pl.col("po") + pl.col("a")) / (pl.col("po") + pl.col("a") + pl.col("e")),
    "e_g": lambda: pl.col("e") / pl.col("g"),
    "dp_g": lambda: pl.col("dp") / pl.col("g"),
    "pb_g": lambda: pl.col("pb") / pl.col("g"),
    "a_po": lambda: pl.col("a") / pl.col("po"),   # 刺殺に対する補殺（内野で打球を処理した多さの目安）
}


def fielding_join(st: pl.DataFrame, fld: pl.DataFrame) -> pl.DataFrame:
    """チーム守備成績から率を計算して結合する（fld_* と、同じ年・同じリーグの他球団の平均との差 fld_d_*）。

    照合（1つでも合わなければ ValueError）:
      - 試合数が、最終スコア由来の G と一致する
      - 守備機会 = 刺殺 + 補殺 + 失策
      - (刺殺 + 補殺) ÷ 守備機会 が、ページの守備率と表示桁（小数3桁）で一致する
    fld_e_g は失策が少ないほど小さい（他球団との差 fld_d_e_g がマイナスなら、失策が少なかった）。
    """
    over = ["season", "league"]
    f = fld.with_columns(pl.col("season").cast(pl.Int32)).with_columns(
        **{f"fld_{k}": fn() for k, fn in FIELDING_RATES.items()})
    chk = st.select("season", "team", "G").join(f, on=["season", "team"], how="inner")
    bad = chk.filter(pl.col("G") != pl.col("g"))
    if bad.height:
        raise ValueError(f"守備成績の試合数が最終スコアと合わない: {bad.select('season', 'team').rows()[:5]}")
    bad = f.filter(pl.col("tc") != pl.col("po") + pl.col("a") + pl.col("e"))
    if bad.height:
        raise ValueError(f"守備機会が 刺殺 + 補殺 + 失策 と合わない: {bad.select('season', 'team').rows()[:5]}")
    off = f.filter((pl.col("fld_fpct") - pl.col("fpct")).abs() > RATE_DISPLAY_TOL)
    if off.height:
        raise ValueError(f"守備率を計算し直すとページの値と合わない: {off.select('season', 'team').rows()[:5]}")
    cols = [f"fld_{k}" for k in FIELDING_RATES]
    out = st.join(f.select("season", "team", *cols), on=["season", "team"], how="left")
    return out.with_columns(**{f"fld_d_{k}": _vs_others(f"fld_{k}", over) for k in FIELDING_RATES})


def linescore_join(st: pl.DataFrame, tg: pl.DataFrame, ls: pl.DataFrame) -> pl.DataFrame:
    """試合ごとの得点表（R H E、BlueProbe npb_game_linescore）を試合ごとの結果に結び、失策の差をチーム×シーズンで出す（R64 の準備）。

    結び方: 日付とチーム（NPB の公式戦に同じ日の同じチームの2試合はない前提。あれば止まる）。相手の失策は、同じ日の相手の行。
    照合（合わなければ ValueError）: 同じ日付・チームの行が1つ、得点表の R が日程の得点と一致する。
    出す列（得点表のある試合だけで数える。原票の数は出さない）:
      ls_cov        : 得点表のある試合の割合（取得した年だけ埋まる）
      ls_e_g / ls_opp_e_g : 自分の失策／試合、相手の失策／試合
      ls_e_net_g    : （自分の失策 − 相手の失策）／試合。マイナスなら相手より失策が少ない
      ls_e_net_close / ls_e_net_win / ls_e_net_loss / ls_e_net_q4 : 同じ差を、1点差の試合・勝った試合・負けた試合・
                      最後の区間（自分の試合の最後の 1/4）だけで1試合あたりに
    """
    l2 = ls.select(pl.col("date"), pl.col("team"), pl.col("r").alias("ls_r"), pl.col("e").alias("ls_e"))
    dup = l2.group_by("date", "team").len().filter(pl.col("len") > 1)
    if dup.height:
        raise ValueError(f"得点表に同じ日付・チームの行が2つ以上ある: {dup.select('date', 'team').rows()[:5]}")
    g = tg.sort("date").with_columns(n=pl.int_range(pl.len()).over("season", "team"), m=pl.len().over("season", "team"))
    g = g.join(l2, on=["date", "team"], how="inner").join(
        l2.select("date", pl.col("team").alias("opp"), pl.col("ls_e").alias("ls_opp_e")), on=["date", "opp"], how="inner")
    bad = g.filter(pl.col("ls_r") != pl.col("rf"))
    if bad.height:
        raise ValueError(f"得点表の R が日程の得点と合わない: {bad.select('date', 'team').rows()[:5]}")
    net = pl.col("ls_e") - pl.col("ls_opp_e")

    def mean_net(cond):
        return net.filter(cond).mean()
    agg = g.group_by("season", "team").agg(
        ls_g=pl.len(), ls_e_g=pl.col("ls_e").mean(), ls_opp_e_g=pl.col("ls_opp_e").mean(), ls_e_net_g=net.mean(),
        ls_e_net_close=mean_net((pl.col("rf") - pl.col("ra")).abs() == 1),
        ls_e_net_win=mean_net(pl.col("rf") > pl.col("ra")), ls_e_net_loss=mean_net(pl.col("rf") < pl.col("ra")),
        ls_e_net_q4=mean_net(pl.col("n") >= pl.col("m") * 3 // 4))
    out = st.join(agg, on=["season", "team"], how="left")
    return out.with_columns(ls_cov=(pl.col("ls_g") / pl.col("G")).fill_null(0.0)).drop("ls_g")

def _season_wpct_pmf(xs: Counter, ys: Counter) -> tuple[list[float], list[float]]:
    """1試合 = 自分の得点の分布から1つ、失点の分布から1つを独立に引く。それを試合数だけ繰り返したときの勝率の分布。

    返り値: (勝率の値（昇順）, その確率)。勝率 = 勝 / (勝 + 敗)。引き分けは数えない（全試合引き分けの組は除く）
    """
    n = xs.total()
    pw = sum(xs[x] * ys[y] for x in xs for y in ys if x > y) / (n * n)
    pt = sum(xs[x] * ys[x] for x in xs) / (n * n)
    pl_ = 1.0 - pw - pt
    logs = [math.log(q) if q > 0 else None for q in (pw, pt, pl_)]
    lg = [math.lgamma(k + 1) for k in range(n + 1)]
    dist: dict[float, float] = {}
    for w in range(n + 1):
        for t in range(n - w + 1):
            l_ = n - w - t
            if w + l_ == 0 or any(c > 0 and lq is None for c, lq in zip((w, t, l_), logs)):
                continue
            lp = lg[n] - lg[w] - lg[t] - lg[l_] + sum(c * lq for c, lq in zip((w, t, l_), logs) if c > 0)
            v = w / (w + l_)
            dist[v] = dist.get(v, 0.0) + math.exp(lp)
    vals = sorted(dist)
    total = sum(dist.values())
    return vals, [dist[v] / total for v in vals]


def rank_probability(tg: pl.DataFrame) -> pl.DataFrame:
    """R10: 各チームの得点・失点の分布だけからシーズンを作り直したとき、上位半分（A クラス）に入る確率。

    乱数で何度もシーズンを作る代わりに、その極限（作り直しを無限に繰り返したときの割合）を厳密に計算する。
    順位はリーグ内の勝率で、同率は上の順位に数える（rank "min" と同じ）。各チームは独立に作り直す。
      sim_p_upper : 上位半分に入る確率
      sim_wpct    : 勝率の期待値
    """
    cells = _score_groups(((s, lg, t), rf, ra) for s, lg, t, rf, ra in
                          tg.select("season", "league", "team", "rf", "ra").iter_rows())
    return _rank_from_scores(cells)


def _rank_from_scores(cells):
    leagues = defaultdict(dict)
    for (s, lg, t), cell in cells.items():
        leagues[s, lg][t] = cell
    rows = []
    for (season, _), members in leagues.items():
        # Keep the probability distributions of only one league-season at a time.
        pmf = {t: _season_wpct_pmf(*_marginals(cell)[:2]) for t, cell in members.items()}
        tails = {}
        for team, (vals, probs) in pmf.items():
            acc, suffix = 0.0, [0.0] * (len(vals) + 1)
            for i in range(len(vals) - 1, -1, -1):
                acc += probs[i]
                suffix[i] = acc
            tails[team] = (vals, suffix)
        allowed = len(members) // 2 - 1
        descending = range(allowed, 0, -1)
        for team, (vals, probs) in pmf.items():
            others = [tails[t] for t in members if t != team]
            p_up = 0.0
            if allowed >= 0:
                for v, pv in zip(vals, probs):
                    # Above the cutoff, adding opponents cannot restore eligibility.
                    # Update just the retained prefix, in reverse so the previous
                    # lower count remains available. Keep the original addition order.
                    dp = [1.0] + [0.0] * allowed
                    for ov, suf in others:
                        q = suf[bisect_right(ov, v)]
                        below = 1 - q
                        for c in descending:
                            dp[c] = (0.0 + dp[c - 1] * q) + dp[c] * below
                        dp[0] = 0.0 + dp[0] * below
                    p_up += pv * sum(dp)
            rows.append({"season": season, "team": team, "sim_p_upper": p_up,
                         "sim_wpct": sum(v * pv for v, pv in zip(vals, probs))})
    return pl.DataFrame(rows, schema={"season": pl.Int32, "team": pl.Utf8, "sim_p_upper": pl.Float64, "sim_wpct": pl.Float64})


def _streaks(results: list[int]) -> tuple[int, int]:
    """勝敗の並び（+1 勝 / −1 敗 / 0 引き分け）から、最長連勝・最長連敗。引き分けは連続を切る。"""
    best_w = best_l = cur = 0
    for r in results:
        cur = (cur + 1 if cur > 0 else 1) if r > 0 else (cur - 1 if cur < 0 else -1) if r < 0 else 0
        best_w, best_l = max(best_w, cur), max(best_l, -cur)
    return best_w, best_l


def _pythag_gap(rf: list[int], ra: list[int]) -> float | None:
    """その試合の集まりでの（勝 − 期待勝利数）。期待勝利数 = (勝 + 敗) × ピタゴラス（指数 K_FIXED）。"""
    w = sum(a > b for a, b in zip(rf, ra))
    l_ = sum(a < b for a, b in zip(rf, ra))
    r, a = sum(rf), sum(ra)
    if r == 0 or a == 0 or w + l_ == 0:
        return None
    return w - (w + l_) * pythagorean_balance(r, a, exponent=K_FIXED)


def boundary_features(tg: pl.DataFrame, st: pl.DataFrame) -> pl.DataFrame:
    """R12: 順位の境目（3位と4位）で効きそうな、試合の並びと相手から作る指標。st には最終順位（rank）が要る。

    対戦相手の指標は同じリーグの相手との試合だけで数える（交流戦の相手の順位は別のリーグの順位なので使わない）。
      vs_upper_wpct / vs_lower_wpct : 最終的に上位半分・下位半分だったリーグ内の相手との勝率（引き分けを除く）
      vs_near_net                    : 最終順位が1つ違いの相手との（勝 − 敗）
      pair34_net                     : 3位のチームは4位の相手と、4位のチームは3位の相手との（勝 − 敗）。他の順位は空
      half1_vs_pythag / half2_vs_pythag : シーズンを試合数で前後半に分け、それぞれの（勝 − 期待勝利数）
      max_win_streak / max_lose_streak : 最長連勝・最長連敗（引き分けで切れる）
      max_lose_streak_d              : 最長連敗 − 同じ年・同じリーグの他球団の平均
    最終順位を使う指標（vs_upper など）は、勝ち負けで決まった順位から逆にたどる面がある（相手の順位も自分との試合で決まる）。
    """
    rank = {(s, t): (r, lg, up) for s, t, r, lg, up in
            st.select("season", "team", "rank", "league", "upper_half").iter_rows()}
    sizes = Counter((s, lg) for (s, _), (_, lg, _) in rank.items())
    rows = []
    for (season, team), g in tg.sort("date").group_by(["season", "team"], maintain_order=True):
        my_rank, league, _ = rank[(season, team)]
        rf, ra = g["rf"].to_list(), g["ra"].to_list()
        res = [(a > b) - (a < b) for a, b in zip(rf, ra)]
        opps = g["opp"].to_list()
        same = [(r, rank[(season, o)]) for r, o in zip(res, opps) if rank[(season, o)][1] == league]
        def wpct(rs):
            w, l_ = sum(x > 0 for x in rs), sum(x < 0 for x in rs)
            return w / (w + l_) if w + l_ else None
        other34 = {3: 4, 4: 3}.get(my_rank)
        half = len(rf) // 2
        win_s, lose_s = _streaks(res)
        same = [(r, values) for r, values in same if values[0] is not None]
        near = [r for r, (rk, _, _) in same if my_rank is not None and abs(rk - my_rank) == 1]
        pair = [r for r, (rk, _, _) in same if rk == other34] if other34 else []
        size = sizes[season, league]
        cut = size // 2  # 上位半分の最後の順位（6球団なら3位）
        rows.append({
            "season": season, "team": team,
            "vs_top_wpct": wpct([r for r, (rk, _, _) in same if rk < cut]),
            "vs_battle_wpct": wpct([r for r, (rk, _, _) in same if cut <= rk <= cut + 2]),
            "vs_upper_wpct": wpct([r for r, (_, _, up) in same if up]),
            "vs_lower_wpct": wpct([r for r, (_, _, up) in same if not up]),
            "vs_near_net": sum(near) if near else None,   # 対戦がなければ 0 ではなく空
            "pair34_net": sum(pair) if pair else None,
            "half1_vs_pythag": _pythag_gap(rf[:half], ra[:half]),
            "half2_vs_pythag": _pythag_gap(rf[half:], ra[half:]),
            "max_win_streak": win_s, "max_lose_streak": lose_s,
        })
    schema = {"season": pl.Int32, "team": pl.Utf8, "vs_top_wpct": pl.Float64, "vs_battle_wpct": pl.Float64,
              "vs_upper_wpct": pl.Float64, "vs_lower_wpct": pl.Float64,
              "vs_near_net": pl.Int64, "pair34_net": pl.Int64, "half1_vs_pythag": pl.Float64, "half2_vs_pythag": pl.Float64,
              "max_win_streak": pl.Int64, "max_lose_streak": pl.Int64}
    out = st.select("season", "team", "league", "rank").join(pl.DataFrame(rows, schema=schema), on=["season", "team"], how="left")
    out = out.with_columns(focus_gap=pl.col("vs_battle_wpct") - pl.col("vs_top_wpct"))
    over = ["season", "league"]
    out = out.with_columns(**{f"{c}_d": _vs_others(c, over) for c in ("max_lose_streak", "vs_lower_wpct")})
    return _pair34_diff(out, ["vs_lower_wpct", "vs_battle_wpct", "focus_gap"]).drop("league", "rank")


def _others_mean(x: pl.Expr, over=("season", "league")) -> pl.Expr:
    """同じ年・同じリーグの、自分を除く他球団の平均。比べる他球団がいなければ空（0 で割った値を残さない）。
    値が空の球団は数えない（count）。"""
    n = x.count().over(over)
    return pl.when(n > 1).then((x.sum().over(over) - x) / (n - 1))


def _vs_others(c: str, over=("season", "league")) -> pl.Expr:
    """自分の値 − 他球団の平均。自分の値が空、または比べる他球団がいなければ空。"""
    x = pl.col(c)
    return pl.when(x.is_not_null()).then(x - _others_mean(x, over))


def _wl_sums(pairs, cut: float) -> dict[str, float]:
    """(得点, 失点, 重み) の並びから、勝ち・負けの数と得点の和、点の少ない・多い試合の勝ち数と勝敗のついた数を足す。"""
    s = dict.fromkeys(("n_win", "rf_win", "n_loss", "rf_loss", "w_low", "d_low", "w_high", "d_high"), 0.0)
    for x, y, w in pairs:
        if x == y:
            continue
        side = "low" if x + y <= cut else "high"
        s[f"d_{side}"] += w
        if x > y:
            s["n_win"], s["rf_win"], s[f"w_{side}"] = s["n_win"] + w, s["rf_win"] + w * x, s[f"w_{side}"] + w
        else:
            s["n_loss"], s["rf_loss"] = s["n_loss"] + w, s["rf_loss"] + w * x
    return s


def win_loss_split(tg: pl.DataFrame, tie_weight: float = 0.0) -> pl.DataFrame:
    """R20: 勝ち試合・負け試合の得点と、点の少ない試合・多い試合の勝率。

    見込みは、同じチーム・同じシーズンの得点と失点を、ホームとビジターそれぞれの中で組み合わせだけランダムにしたときの値
    （alloc_*_strat と同じ基準。球場の違いは組み合わせの中にとどまるので、係数は使わない）。点の数え上げで厳密に計算する。
      wl_rf_win / wl_rf_loss             : 勝ち試合・負け試合の得点／試合（実際）
      wl_rf_win_exp / wl_rf_loss_exp     : 同じ量の見込み（「この得点・失点の分布なら、勝つときは平均何点で勝つはずか」）
      wl_rf_win_gap / wl_rf_loss_gap     : 実際 − 見込み。勝ちで負なら勝ち試合は見込みより点が少ない（投手戦で勝った）、
                                           負けで正なら負け試合に見込みより多くの点が入った
      wl_wpct_low / wl_wpct_high         : 両チームの合計得点が、同じ年・同じリーグの試合の中央値以下／より多い試合の勝率
      wl_wpct_low_exp / _high_exp / _gap : その見込み（見込みの勝ち数 ÷ 見込みの勝敗のついた試合数）と、実際 − 見込み

    tie_weight（0〜1。既定の 0 は今までと同じ）: 見込みの中の同点の組を、この重みで「半分は 1 点足して勝ち・半分は 1 点取られて負け」
    に数える。実際の試合は 9 回の同点を延長で決めるのに、見込みは同点の組を外すので、既定では勝ち試合の得点の差が片側に寄る
    （144 球団年中 133 が負）。1 にすると、得点を最終のまま寄りが消え（76）、球団年の並びは既定の列とほぼ同じ（順位相関 0.97。
    c001 の探索 kind_reask 第10・11弾）。8 回までで作り直す win_loss_split_eighth は、終盤を除いた別の量になる。
    注意: 重みは 4 つの列すべての見込みに効く。1 にすると、負け試合の得点の差は反対側に少し寄る（正が 144 中 86 → 49。
    負けた側は延長で点を足さない置き方のため）。勝率の 2 つの列はほとんど動かない。
    """
    if not 0.0 <= tie_weight <= 1.0:
        raise ValueError(f"tie_weight は 0 以上 1 以下: {tie_weight}")
    cells = _score_groups(((s, lg, t, h), rf, ra) for s, lg, t, h, rf, ra in
                          tg.select("season", "league", "team", "is_home", "rf", "ra").iter_rows())
    return _win_loss_from_scores(cells, tie_weight)


def _score_median(counts):
    """Median of integer score totals, without expanding repeated observations."""
    from bisect import bisect_right
    from itertools import accumulate

    values = sorted(counts)
    ends = list(accumulate(counts[v] for v in values))
    n = ends[-1]
    return (values[bisect_right(ends, (n - 1) // 2)] + values[bisect_right(ends, n // 2)]) / 2


def _expected_score_pairs(parts, tie_weight):
    for venue in (True, False):
        xs, ys, _ = _marginals(parts.get(venue, {}))
        n = xs.total()
        for x, nx in xs.items():
            for y, ny in ys.items():
                w = nx * ny / n
                if x != y:
                    yield x, y, w
                elif tie_weight:
                    yield x + 1, y, tie_weight * w / 2
                    yield x, y + 1, tie_weight * w / 2


def _win_loss_from_scores(cells, tie_weight):
    totals, teams = defaultdict(Counter), defaultdict(dict)
    for (s, lg, t, h), cell in cells.items():
        teams[s, lg, t][h] = cell
        for (x, y), n in cell.items():
            totals[s, lg][x + y] += n
    cut = {k: _score_median(counts) for k, counts in totals.items()}
    keys = (("rf_win", "rf_win", "n_win"), ("rf_loss", "rf_loss", "n_loss"),
            ("wpct_low", "w_low", "d_low"), ("wpct_high", "w_high", "d_high"))
    rows = []
    for (season, league, team), parts in teams.items():
        m = cut[season, league]
        act = _wl_sums(((x, y, n) for cell in parts.values() for (x, y), n in cell.items()), m)
        exp = _wl_sums(_expected_score_pairs(parts, tie_weight), m)
        row = {"season": season, "team": team}
        for name, num, den in keys:
            a = act[num] / act[den] if act[den] else None
            e = exp[num] / exp[den] if exp[den] else None
            row |= {f"wl_{name}": a, f"wl_{name}_exp": e, f"wl_{name}_gap": a - e if a is not None and e is not None else None}
        rows.append(row)
    schema = {"season": pl.Int32, "team": pl.Utf8,
              **{f"wl_{n}{s}": pl.Float64 for n, _, _ in keys for s in ("", "_exp", "_gap")}}
    return pl.DataFrame(rows, schema=schema)


def win_loss_split_eighth(tg: pl.DataFrame) -> pl.DataFrame:
    """win_loss_split を、両チームの 8 回までの得点（rf8・ra8）で作り直す。列名の後ろに 8 を付ける。

    最終の得点で作ると、見込み（組み合わせだけランダム）との差が片側に寄る。9 回で同点の試合が延長で 1 点差の勝ち負けに変わり、
    9 回裏が無い・サヨナラで攻撃が打ち切られるため（c001 の探索 kind_reask 第3〜5弾。勝ち試合の得点の差は 144 球団年中 133 が負、
    8 回までで作ると 71）。8 回に届かない試合は数えない。勝ち負けも 8 回までの得点で付け直す。
    """
    cells = _score_groups(((s, lg, t, h), rf, ra) for s, lg, t, h, rf, ra in
                          tg.select("season", "league", "team", "is_home", "rf8", "ra8").iter_rows()
                          if rf is not None and ra is not None)
    out = _win_loss_from_scores(cells, 0.0)
    return out.rename({c: f"{c}8" for c in out.columns if c.startswith("wl_")})


def season_course(tg: pl.DataFrame, st: pl.DataFrame) -> pl.DataFrame:
    """R20: シーズンの前半と後半。各チームの試合数で半分に分ける（half1_vs_pythag と同じ分け方）。st には最終順位が要る。

      course_wpct_h1 / course_wpct_h2 : 前半・後半の勝率（引き分けを除く）。course_wpct_diff = 後半 − 前半（負なら後半に落ちた）
      course_rank_h1                  : 前半の勝率でのリーグ内の順位（ある日付の順位表ではなく、各チームの前半の試合だけで並べたもの）
      course_rank_q1 / course_rank_q3 : 同じく、各チームの試合数の 1/4・3/4 までの勝率での順位（順位の動きをたどるため）
      course_fade                     : 最終順位 − course_rank_h1（正なら、前半の位置より下で終わった）
      course_rf_d / course_ra_d       : （後半の得点／試合 − 前半の得点／試合）の、同じ年・同じリーグの他球団の平均との差。失点も同じ
                                        （季節による点の入りやすさの変化を他球団の平均で除く）
      course_ra_h1_d                  : 前半の失点／試合の、他球団の平均との差（後半の変化を、前半の水準からの戻りと分けて読むため）
      course_close_win_h1             : 前半の勝ちのうち、2点差以内の勝ちの割合
      course_close_win_h1_d           : その、他球団の平均との差（正なら、前半の勝ちが接戦に偏っていた）
    """
    def wpct(rf, ra):
        w, l_ = sum(x > y for x, y in zip(rf, ra)), sum(x < y for x, y in zip(rf, ra))
        return w / (w + l_) if w + l_ else None

    def change(v, half):
        return sum(v[half:]) / len(v[half:]) - sum(v[:half]) / len(v[:half]) if half and len(v) > half else None

    rows = []
    for (season, team), g in tg.sort("date").group_by(["season", "team"], maintain_order=True):
        rf, ra = g["rf"].to_list(), g["ra"].to_list()
        half = len(rf) // 2
        wins = [x - y for x, y in zip(rf[:half], ra[:half]) if x > y]
        q1, q3 = len(rf) // 4, len(rf) * 3 // 4
        rows.append({"season": season, "team": team, "_q1": wpct(rf[:q1], ra[:q1]), "_q3": wpct(rf[:q3], ra[:q3]),
                     "course_wpct_h1": wpct(rf[:half], ra[:half]), "course_wpct_h2": wpct(rf[half:], ra[half:]),
                     "_rf": change(rf, half), "_ra": change(ra, half), "_ra_h1": sum(ra[:half]) / half if half else None,
                     "course_close_win_h1": sum(m <= 2 for m in wins) / len(wins) if wins else None})
    schema = {"season": pl.Int32, "team": pl.Utf8, "_q1": pl.Float64, "_q3": pl.Float64,
              "course_wpct_h1": pl.Float64, "course_wpct_h2": pl.Float64,
              "_rf": pl.Float64, "_ra": pl.Float64, "_ra_h1": pl.Float64, "course_close_win_h1": pl.Float64}
    over = ["season", "league"]
    out = st.select("season", "team", "league", "rank").join(pl.DataFrame(rows, schema=schema), on=["season", "team"], how="left")
    rank = lambda c: pl.col(c).rank("min", descending=True).over(over).cast(pl.Int32)  # noqa: E731
    out = out.with_columns(course_wpct_diff=pl.col("course_wpct_h2") - pl.col("course_wpct_h1"),
                           course_rank_q1=rank("_q1"), course_rank_h1=rank("course_wpct_h1"), course_rank_q3=rank("_q3"))
    out = out.with_columns(course_fade=pl.col("rank") - pl.col("course_rank_h1"), course_rf_d=_vs_others("_rf"),
                           course_ra_d=_vs_others("_ra"), course_ra_h1_d=_vs_others("_ra_h1"),
                           course_close_win_h1_d=_vs_others("course_close_win_h1"))
    return out.drop("league", "rank", "_rf", "_ra", "_ra_h1", "_q1", "_q3")


TRAJ_MIN_GAMES = 10   # リーグの全球団がこの試合数に届いた日から線を引く（序盤の数試合の順位は揺れが大きすぎる）
TRAJ_SIMS = 200       # 力が一定のときの基準を作る、シーズンの作り直しの回数


def _inverse(a: list[list[float]]) -> list[list[float]]:
    """小さな正方行列の逆行列（部分ピボットつきのガウス・ジョルダン法）。"""
    n = len(a)
    m = [row[:] + [float(i == j) for j in range(n)] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        m[c] = [v / m[c][c] for v in m[c]]
        for r in range(n):
            if r != c and m[r][c]:
                f = m[r][c]
                m[r] = [v - f * w for v, w in zip(m[r], m[c])]
    return [row[n:] for row in m]


def cubic_projection(xs: list[float]) -> list[list[float]]:
    """3次式 y = c0 + c1·x + c2·x² + c3·x³ の最小二乗の係数を、y との掛け算1回で出す行列（4 × n）。"""
    pw = [[x ** k for x in xs] for k in range(4)]
    inv = _inverse([[sum(a * b for a, b in zip(pw[i], pw[j])) for j in range(4)] for i in range(4)])
    return [[sum(inv[i][k] * pw[k][t] for k in range(4)) for t in range(len(xs))] for i in range(4)]


def cubic_extrema(c: list[float], lo: float, hi: float = 1.0) -> list[tuple[float, str]]:
    """3次式の (lo, hi) の中の極大（peak）・極小（valley）を x の小さい順に。f'(x) = c1 + 2c2·x + 3c3·x² の根で、f'' の符号で分ける。"""
    a, b, d = 3 * c[3], 2 * c[2], c[1]
    if abs(a) > EPS_CUBIC_COEF:
        disc = b * b - 4 * a * d
        roots = sorted(((-b - math.sqrt(disc)) / (2 * a), (-b + math.sqrt(disc)) / (2 * a))) if disc > 0 else []
    else:
        roots = [-d / b] if abs(b) > EPS_CUBIC_COEF else []
    return [(r, "peak" if 2 * c[2] + 6 * c[3] * r < 0 else "valley") for r in roots if lo < r < hi]


def _shape(c: list[float], lo: float, hi: float = 1.0) -> dict:
    ext = cubic_extrema(c, lo, hi)
    mid = (lo + hi) / 2
    slope_mid = c[1] + 2 * c[2] * mid + 3 * c[3] * mid * mid
    shape = "-".join(k for _, k in ext) or ("flat" if abs(slope_mid) < EPS_FLAT_SLOPE else "rise" if slope_mid > 0 else "fall")
    peaks = [x for x, k in ext if k == "peak"]
    return {"shape": shape, "peak": bool(peaks), "peak_x": peaks[0] if peaks else None,
            "valley": any(k == "valley" for _, k in ext), "end_slope": c[1] + 2 * c[2] * hi + 3 * c[3] * hi * hi}


WAVE_DECAYS = (0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 13.0)  # 減衰の速さ λ（横軸1つ分 = 1シーズンあたり）。0 は減衰しない
WAVE_PERIODS = (None, 2.0, 1.0, 0.75, 0.5, 1 / 3, 0.25)    # 波の周期（シーズンの何割で1周するか）。None は波なし
WAVE_SETTLE = 0.5                                          # ゆれの幅が半順位を下回ったら「順位が決まった」とみなす


def wave_basis(xs: list[float], eps: float | None = None) -> list[dict]:
    """減衰する波 h(x) = L + e^(−λt)·((h0 − L)·cos ωt + B·sin ωt)（t = x − 線の始まり）を当てるための、格子ごとの量。

    h0 は線の始まり（全球団が決めた試合数に届いた日）の値そのもので、当てはめで動かさない（切片を置かない）。
    λ と周期は格子から選び、L（収束する先）と B（始まりの傾きを決める量）は最小二乗で決める。どの格子でも連続で微分できる。

    eps: 減衰しない波の行（λ = 0、格子の境界）の λ を ε に置き換える。None なら今までどおり λ = 0（出力は変わらない）。
    ε の値は決めていないので、呼ぶ側が渡す。どの行が境界の行かは各行の "boundary" に残す（ε の有無によらない）。
    sin・cos の角（ω·t）は境界ではない（最初の点で sin 0 = 0 は正しい値）ので、ε にしない。
    """
    t = [x - xs[0] for x in xs]
    undamped, _ = lift(0.0, eps, lo=0.0)  # 減衰しない波の λ: 0.0 のまま、または ε
    # 同じ当てはまりなら簡単なほうを選ぶ順: 波なしで近づく → 減衰する波 → 減衰しない波（始まりの値のまま動かない線は候補にしない）
    grid = ([(lam, None, False) for lam in WAVE_DECAYS if lam > 0]
            + [(lam, per, False) for lam in WAVE_DECAYS if lam > 0 for per in WAVE_PERIODS if per]
            + [(undamped, per, True) for per in WAVE_PERIODS if per])
    out = []
    for lam, per, boundary in grid:
        w = 2 * math.pi / per if per else 0.0
        ec = [math.exp(-lam * u) * math.cos(w * u) for u in t]
        es = [math.exp(-lam * u) * math.sin(w * u) for u in t]
        sec, sec2, sese = sum(ec), sum(e * e for e in ec), sum(a * b for a, b in zip(ec, es))
        out.append({"lam": lam, "per": per, "w": w, "ec": ec, "es": es, "sec": sec, "sec2": sec2, "sese": sese,
                    "uu": len(t) - 2 * sec + sec2, "uv": sum(es) - sese, "vv": sum(e * e for e in es), "boundary": boundary})
    return out


def wave_fit(ys: list[float], basis: list[dict], x0: float, x1: float = 1.0) -> dict:
    """wave_basis の格子から、誤差の2乗和が最も小さい減衰する波を選ぶ。

    返り値: limit（x → ∞ で収束する先 L。λ = 0 なら収束しないので空）、end（最後の日 x = 1 の値）、decay（λ）、
    period（周期。波がなければ空）、settle_x（ゆれの幅 e^(−λt)·√((h0 − L)² + B²) が WAVE_SETTLE を下回る位置。
    1 を超えればシーズン中には決まらない。減衰しなければ空）、rmse、boundary（選ばれたのが減衰しない波の行 = λ の境界の行か。
    ε に置き換えた格子でも真）
    """
    h0, n = ys[0], len(ys)
    sy, sy2 = sum(ys), sum(y * y for y in ys)
    best = None
    for b in basis:
        ech = sum(map(operator.mul, b["ec"], ys))
        ur = sy - h0 * b["sec"] - ech + h0 * b["sec2"]          # Σ u·r（u = 1 − e·cos、r = y − h0·e·cos）
        rr = sy2 - 2 * h0 * ech + h0 * h0 * b["sec2"]            # Σ r²
        if b["per"] is None:
            if b["uu"] <= EPS_WAVE_SOLVE:
                continue
            lim, bb = ur / b["uu"], 0.0
            sse = rr - lim * ur
        else:
            vr = sum(map(operator.mul, b["es"], ys)) - h0 * b["sese"]   # Σ v·r（v = e·sin）
            det = b["uu"] * b["vv"] - b["uv"] ** 2
            if det <= EPS_WAVE_SOLVE:
                continue
            lim, bb = (b["vv"] * ur - b["uv"] * vr) / det, (b["uu"] * vr - b["uv"] * ur) / det
            sse = rr - lim * ur - bb * vr
        if best is None or sse < best[0] - EPS_WAVE_TIE:
            best = (sse, b, lim, bb)
    sse, b, lim, bb = best
    amp, t1 = math.hypot(h0 - lim, bb), x1 - x0   # x1: 線の終わり（ふつうはシーズンの最後の日 = 1）
    if amp <= WAVE_SETTLE:
        settle = x0
    else:
        settle = x0 + math.log(amp / WAVE_SETTLE) / b["lam"] if b["lam"] > 0 else None
    end = lim + math.exp(-b["lam"] * t1) * ((h0 - lim) * math.cos(b["w"] * t1) + bb * math.sin(b["w"] * t1))
    return {"limit": lim if b["lam"] > 0 else None, "end": end, "decay": b["lam"], "period": b["per"],
            "settle_x": settle, "rmse": math.sqrt(max(sse, 0.0) / n), "boundary": b["boundary"]}


def _clinch_days(days: list[list[tuple]], winners: list, members_by_league: dict) -> dict:
    """上位半分（6球団なら3位以内）に入る・入れないが、数の上で確かになった日（days の番号）と、その日の残り試合数。

    各日の終わりに、残り試合（その年の実際の試合数 − 消化した試合数）をすべて勝つ・すべて負けるとしたときの勝率を上限・下限とする。
      入れない: 自分の上限より、下限が高い球団が k 以上（k = 球団数 ÷ 2）
      入る    : 自分の下限より、上限が低い球団が（球団数 − k）以上
    残り試合どうしの直接対決（片方が勝てば片方が負ける）は考えないので、実際に決まった日より遅く出ることはあっても、早く出ることはない。
    最終順位の確定（R57）: 自分より下限が高い球団の数 + 1（ありうる最高の順位）と、球団数 − 自分の下限より上限が低い球団の数
    （ありうる最低の順位）が一致した日。同じく控えめ（遅く出ることはあっても、早く出ることはない）。
    返り値: {"in": {球団: (日, 残り)}, "out": {球団: (日, 残り)}, "decided": {リーグ: 日},
             "fixed": {球団: (日, 残り, 順位)}}（決まらなければ入らない）
    """
    total, played, w, l_ = Counter(), Counter(), Counter(), Counter()
    for games in days:
        for _, h, a in games:
            total[h] += 1
            total[a] += 1
    inn, out, decided, fixed = {}, {}, {}, {}
    for i, games in enumerate(days):
        for g, h, a in games:
            played[h] += 1
            played[a] += 1
            if winners[g] is not None:
                w[winners[g]] += 1
                l_[a if winners[g] == h else h] += 1
        for lg, members in members_by_league.items():
            k = len(members) // 2
            left = {t: total[t] - played[t] for t in members}
            hi = {t: (w[t] + left[t]) / (w[t] + left[t] + l_[t]) if w[t] + left[t] + l_[t] else None for t in members}
            lo = {t: w[t] / (w[t] + l_[t] + left[t]) if w[t] + l_[t] + left[t] else None for t in members}
            for t in members:
                if (t in fixed and lg in decided) or hi[t] is None or lo[t] is None:
                    continue
                above = sum(lo[u] is not None and lo[u] > hi[t] for u in members if u != t)
                below = sum(hi[u] is not None and hi[u] < lo[t] for u in members if u != t)
                if t not in fixed and 1 + above == len(members) - below:
                    fixed[t] = (i, left[t], 1 + above)
                if lg not in decided:
                    if t not in out and above >= k:
                        out[t] = (i, left[t])
                    if t not in inn and below >= len(members) - k:
                        inn[t] = (i, left[t])
            if lg not in decided and all(t in inn or t in out for t in members):
                decided[lg] = i
    return {"in": inn, "out": out, "decided": decided, "fixed": fixed}


class _SeasonSchedule:
    """One call's chronological home-game schedule and shared observed facts."""

    def __init__(self, season, records, league_of):
        self.season = season
        self.dates = sorted({row[0] for row in records})
        self.ordinals = [date.fromisoformat(d).toordinal() for d in self.dates]
        index = {d: i for i, d in enumerate(self.dates)}
        self.days = [[] for _ in self.dates]
        self.winners, self.played_on, self.pairs = [], [], []
        self.wins, self.losses = Counter(), Counter()
        teams = set()
        for g, (d, home, away, hs, as_) in enumerate(records):
            di = index[d]
            self.days[di].append((g, home, away))
            self.played_on.append((di, home, away, hs, as_))
            self.pairs.append((home, away))
            win = home if hs > as_ else away if as_ > hs else None
            self.winners.append(win)
            teams.update((home, away))
            if win is not None:
                self.wins[win] += 1
                self.losses[away if win == home else home] += 1
        self.teams = sorted(teams)
        self.members = {}
        for t in self.teams:
            self.members.setdefault(league_of[season, t], []).append(t)
        self.league_days = {lg: [] for lg in self.members}
        for i, games in enumerate(self.days):
            for lg in {league_of[season, t] for _, h, a in games for t in (h, a)}:
                self.league_days[lg].append(i)
        self.pct = {t: self.wins[t] / (self.wins[t] + self.losses[t])
                    if self.wins[t] + self.losses[t] else 0.5 for t in self.teams}

    @cached_property
    def clinch(self):
        return _clinch_days(self.days, self.winners, self.members)

    @cached_property
    def match_probabilities(self):
        return {}

    def match_probability(self, team, opponent):
        key = (team, opponent)
        if key not in self.match_probabilities:
            # Keep each direction's original arithmetic (not 1 - reverse).
            self.match_probabilities[key] = log5(self.pct[team], self.pct[opponent])
        return self.match_probabilities[key]


def _season_schedules(tg):
    """Build the existing date-sorted home-game ordering only once."""
    league_of = {(s, t): lg for s, t, lg in tg.select("season", "team", "league").iter_rows()}
    return [_SeasonSchedule(s, sg.select("date", "team", "opp", "rf", "ra").rows(), league_of)
            for (s,), sg in tg.filter(pl.col("is_home")).sort("date").group_by(["season"], maintain_order=True)]


def clinch_dates(tg: pl.DataFrame, *, _schedules=None) -> pl.DataFrame:
    """R26: 上位半分（A クラス）に入る・入れないが数の上で確かになった日（_clinch_days）。位置は日付（リーグの最初の日 0、最後の日 1）。
      clinch_in_x / clinch_in_left   : 入るが確定した日の位置と、その日の自分の残り試合数（入らなかった球団は空）
      clinch_out_x / clinch_out_left : 入れないが確定した日の位置と残り試合数（B クラスが確定した日。入った球団は空）
      decided_x                      : そのリーグで、全球団の入る・入れないが決まった日の位置（同率で決まらなければ空）
      rank_fixed_x / rank_fixed_left / rank_fixed : 最終順位が数の上で確かになった日の位置・残り試合・その順位（R57）
      live_g / live_wpct / live_rd_g : 自分の入る・入れないが決まった日まで（その日を含む）の試合数・勝率・1試合あたりの点の差（R57）。
                                       決まらなければ全試合
      dead_g / dead_wpct / dead_rd_g : 決まった日より後の試合（A・B には効かない試合）。なければ dead_g = 0、ほかは空
      h2_live_g / h2_live_wpct       : 後半（自分の試合の後ろ半分、境は 試合数 ÷ 2 の切り捨て）のうち、効く試合の数と勝率（R63。
                                       後半の下がりが、決まった後の試合で起きたのかを分ける）
      h1_rd_g / h1_wl_vs_upper / h1_wl_vs_lower : 前半の1試合あたりの点の差と、同じリーグの上位半分・下位半分の相手との勝 − 敗（R64）
      h2_live_rd_g / h2_live_wl_vs_upper / h2_live_wl_vs_lower : 後半の効く試合だけの同じもの（R64）。
                                       上位・下位は最終の勝率で決める（同率は上位側、前提）。交流戦の相手は数えない
    """
    rows = []
    for schedule in _season_schedules(tg) if _schedules is None else _schedules:
        season, dates, members = schedule.season, schedule.dates, schedule.members
        played_on = schedule.played_on
        c = schedule.clinch
        fw, fl = schedule.wins, schedule.losses
        for lg, ms in members.items():
            lg_days = schedule.league_days[lg]
            o0, o1 = (schedule.ordinals[i] for i in (lg_days[0], lg_days[-1]))

            def x(i):
                return (schedule.ordinals[i] - o0) / (o1 - o0) if o1 > o0 else None
            fwp = {u: fw[u] / (fw[u] + fl[u]) if fw[u] + fl[u] else 0.0 for u in ms}
            upper = {u for u in ms if 1 + sum(fwp[v] > fwp[u] for v in ms) <= len(ms) // 2}   # 最終の上位半分（同率は上位側）
            for t in ms:
                cin, cout, fx = c["in"].get(t), c["out"].get(t), c["fixed"].get(t)
                cut = (cin or cout or (len(dates), None))[0]   # この日まで（含む）が A・B に効く試合
                part = {"live": [0, 0, 0, 0], "dead": [0, 0, 0, 0]}  # 勝・負・試合・点の差
                mine = [(di, *((hs, as_, a) if t == h else (as_, hs, h))) for di, h, a, hs, as_ in played_on if t in (h, a)]
                h1_ = [(my, op, o) for di, my, op, o in mine[:len(mine) // 2]]
                h2 = [(my, op, o) for di, my, op, o in mine[len(mine) // 2:] if di <= cut]
                h2w, h2l = sum(my > op for my, op, _ in h2), sum(my < op for my, op, _ in h2)

                def split(games, prefix):
                    def net(cond):
                        return sum((my > op) - (my < op) for my, op, o in games if cond(o))
                    return {f"{prefix}_rd_g": sum(my - op for my, op, _ in games) / len(games) if games else None,
                            f"{prefix}_wl_vs_upper": net(lambda o: o in ms and o in upper),
                            f"{prefix}_wl_vs_lower": net(lambda o: o in ms and o not in upper)}
                for di, my, op, _ in mine:
                    q = part["live" if di <= cut else "dead"]
                    q[0] += my > op
                    q[1] += my < op
                    q[2] += 1
                    q[3] += my - op
                rec = {}
                for name, (pw, pl_, pg, prd) in part.items():
                    rec[f"{name}_g"] = pg
                    rec[f"{name}_wpct"] = pw / (pw + pl_) if pw + pl_ else None
                    rec[f"{name}_rd_g"] = prd / pg if pg else None
                rows.append({"season": season, "team": t,
                             "clinch_in_x": x(cin[0]) if cin else None, "clinch_in_left": cin[1] if cin else None,
                             "clinch_out_x": x(cout[0]) if cout else None, "clinch_out_left": cout[1] if cout else None,
                             "decided_x": x(c["decided"][lg]) if lg in c["decided"] else None,
                             "rank_fixed_x": x(fx[0]) if fx else None, "rank_fixed_left": fx[1] if fx else None,
                             "rank_fixed": fx[2] if fx else None, **rec,
                             "h2_live_g": len(h2), "h2_live_wpct": h2w / (h2w + h2l) if h2w + h2l else None,
                             **split(h1_, "h1"), **split(h2, "h2_live")})
    schema = {"season": pl.Int32, "team": pl.Utf8, "clinch_in_x": pl.Float64, "clinch_in_left": pl.Int64,
              "clinch_out_x": pl.Float64, "clinch_out_left": pl.Int64, "decided_x": pl.Float64,
              "rank_fixed_x": pl.Float64, "rank_fixed_left": pl.Int64, "rank_fixed": pl.Int64,
              "live_g": pl.Int64, "live_wpct": pl.Float64, "live_rd_g": pl.Float64,
              "dead_g": pl.Int64, "dead_wpct": pl.Float64, "dead_rd_g": pl.Float64,
              "h2_live_g": pl.Int64, "h2_live_wpct": pl.Float64,
              **{f"{p_}_{k}": (pl.Float64 if k == "rd_g" else pl.Int64) for p_ in ("h1", "h2_live")
                 for k in ("rd_g", "wl_vs_upper", "wl_vs_lower")}}
    return pl.DataFrame(rows, schema=schema)



def standing_lock(tg: pl.DataFrame, *, _schedules=None) -> pl.DataFrame:
    """R60: 何試合目の時点の順位表で、最後の A・B がおおよそ分かるか（その日の順位表 = 各日の終わりの勝率の並び）。

      lock_g / lock_x  : 自分の上位半分か否か（勝率で自分より上の球団の数 + 1 ≤ 球団数 ÷ 2）が、最後と同じになり、
                         その後一度も変わらなくなった日の、自分の消化試合数と日付の位置（0 = 開幕、1 = 最終日）。
                         一度も変わらなければ初日（同率は上位側に数える）
      lg_set_lock_x    : そのリーグで、上位半分の顔ぶれが最後と同じになり、その後変わらなくなった日の位置
      q_wl_1〜4        : 自分の試合を消化順に4つに分けた（境は 試合数 × q ÷ 4 の切り捨て）それぞれの勝 − 敗
      lone_down_n      : 4つの区間のうち、そのリーグで自分だけが勝 − 敗 < 0 だった区間の数（ほかの球団の区間は同じ番号どうしで比べる）
      pre_lock_wpct / post_lock_g / post_lock_wpct : 落ち着いた日まで（その日を含む）の勝率と、その後の試合数・勝率（R61。
                         最後の側に落ち着いた後も同じ向きで戦ったか、五分に戻したか）
      q4_g / q4_rd_g / q4_one_run_net / q4_wl_vs_upper / q4_wl_vs_lower : 4つ目の区間（最後の 1/4）の試合数、1試合あたりの点の差、
                         1点差の勝 − 敗、同じリーグの上位半分（最終順位）・下位半分の相手との勝 − 敗（R62。交流戦の相手は数えない）
    R26 の確定日（数の上で決まった日）と違い、実際の順位表がいつから最後と同じ側に落ち着いたかを見る。
    """
    rows = []
    for schedule in _season_schedules(tg) if _schedules is None else _schedules:
        season, dates, teams, members = schedule.season, schedule.dates, schedule.teams, schedule.members
        w, l_, n = Counter(), Counter(), Counter()
        seq = {t: [] for t in teams}                       # 消化順の 1（勝）・−1（負）・0（分）
        det = {t: [] for t in teams}                       # 消化順の（自分の点, 相手の点, 相手）
        side_by_day, played_by_day, set_by_day = [], [], []
        for games in schedule.days:
            for g, h, a in games:
                _, _, _, hs, as_ = schedule.played_on[g]
                for t, my, op in ((h, hs, as_), (a, as_, hs)):
                    n[t] += 1
                    w[t] += my > op
                    l_[t] += my < op
                    seq[t].append(1 if my > op else -1 if my < op else 0)
                    det[t].append((my, op, a if t == h else h))
            wp = {t: w[t] / (w[t] + l_[t]) if w[t] + l_[t] else None for t in teams}
            side, sets = {}, {}
            for lg, ms in members.items():
                k = len(ms) // 2
                up = {t for t in ms if wp[t] is not None and 1 + sum(wp[u] is not None and wp[u] > wp[t] for u in ms) <= k}
                sets[lg] = frozenset(up)
                for t in ms:
                    side[t] = t in up
            side_by_day.append(side)
            played_by_day.append(dict(n))
            set_by_day.append(sets)
        last = len(dates) - 1
        for lg, ms in members.items():
            lg_days = schedule.league_days[lg]
            o0, o1 = (schedule.ordinals[i] for i in (lg_days[0], lg_days[-1]))

            def x(i):
                return (schedule.ordinals[i] - o0) / (o1 - o0) if o1 > o0 else None

            def lock_day(differs):
                bad = [i for i in lg_days if differs(i)]
                return lg_days[0] if not bad else next((i for i in lg_days if i > bad[-1]), last)
            final_set = set_by_day[last][lg]
            set_lock = lock_day(lambda i: set_by_day[i][lg] != final_set)
            qs = {}
            for t in ms:
                m = len(seq[t])
                bounds = [m * q // 4 for q in range(5)]
                qs[t] = [sum(seq[t][bounds[q]:bounds[q + 1]]) for q in range(4)]
            for t in ms:
                final = side_by_day[last][t]
                lk = lock_day(lambda i: side_by_day[i][t] != final)
                lone = sum(qs[t][q] < 0 and all(qs[u][q] >= 0 for u in ms if u != t) for q in range(4))
                g0 = played_by_day[lk].get(t, 0)
                pre, post = seq[t][:g0], seq[t][g0:]

                def wp(xs):
                    w_, l2 = xs.count(1), xs.count(-1)
                    return w_ / (w_ + l2) if w_ + l2 else None
                m = len(seq[t])
                last_q = det[t][m * 3 // 4:]
                up_set = set_by_day[last][lg]

                def net(cond):
                    return sum((my > op) - (my < op) for my, op, o in last_q if cond(my, op, o))
                q4 = {"q4_g": len(last_q),
                      "q4_rd_g": sum(my - op for my, op, _ in last_q) / len(last_q) if last_q else None,
                      "q4_one_run_net": net(lambda my, op, o: abs(my - op) == 1),
                      "q4_wl_vs_upper": net(lambda my, op, o: o in ms and o in up_set),
                      "q4_wl_vs_lower": net(lambda my, op, o: o in ms and o not in up_set)}
                rows.append({"season": season, "team": t, "lock_g": g0, "lock_x": x(lk), **q4,
                             "lg_set_lock_x": x(set_lock), **{f"q_wl_{q + 1}": qs[t][q] for q in range(4)},
                             "lone_down_n": lone, "pre_lock_wpct": wp(pre), "post_lock_g": len(post), "post_lock_wpct": wp(post)})
    schema = {"season": pl.Int32, "team": pl.Utf8, "lock_g": pl.Int64, "lock_x": pl.Float64, "lg_set_lock_x": pl.Float64,
              **{f"q_wl_{q}": pl.Int64 for q in range(1, 5)}, "lone_down_n": pl.Int64,
              "pre_lock_wpct": pl.Float64, "post_lock_g": pl.Int64, "post_lock_wpct": pl.Float64,
              "q4_g": pl.Int64, "q4_rd_g": pl.Float64, "q4_one_run_net": pl.Int64, "q4_wl_vs_upper": pl.Int64,
              "q4_wl_vs_lower": pl.Int64}
    return pl.DataFrame(rows, schema=schema)

def _season_paths(days: list[list[tuple]], grid: dict, winners: list) -> dict:
    """1シーズン分の試合（日付順。各日 [(試合の番号, ホーム, ビジター), ...]）と各試合の勝者（引き分けは None）から、
    各球団の「順位の高さ」（リーグの球団数 + 1 − 順位）と貯金（勝 − 敗）を、そのリーグの線を引く日ごとに並べる。"""
    w, l_ = Counter(), Counter()
    paths = {t: ([], []) for info in grid.values() for t in info["teams"]}
    for i, games in enumerate(days):
        for g, home, away in games:
            if winners[g] is not None:
                w[winners[g]] += 1
                l_[away if winners[g] == home else home] += 1
        for info in grid.values():
            if i in info["index"]:
                pct = {t: w[t] / (w[t] + l_[t]) if w[t] + l_[t] else 0.5 for t in info["teams"]}
                ordered = sorted(pct.values())
                for t in info["teams"]:
                    paths[t][0].append(bisect_right(ordered, pct[t]))  # 同率は同じ高さ（上にいる球団だけを除く）
                    paths[t][1].append(w[t] - l_[t])
    return paths


def season_trajectory(tg: pl.DataFrame, sims: int = TRAJ_SIMS, min_games: int = TRAJ_MIN_GAMES,
                      end: str = "season", wave_eps: float | None = None, *, _schedules=None) -> pl.DataFrame:
    """R22: シーズンの中の順位と貯金の線を3次式でならし、山（極大）と谷（極小）があるかを見る。

    横軸は日付（そのリーグの最初の試合の日 0 〜 最後の試合の日 1）。リーグの全球団が min_games 試合に届いた日から最後の日まで、
    そのリーグの試合のあった日ごとの値に3次式を最小二乗で当てる。カクカクした日ごとの線を、なめらかな式に置き換えて形を読むため。
      traj_start_games / traj_start_x / traj_start_date : 線の始まり（全球団が何試合に届いた日からか、その位置と日付）
      traj_end / traj_end_x : 線の終わり。end="season" は最後の日まで、end="decided" はそのリーグで上位半分の顔ぶれが
                    数の上で決まった日まで（R26。その後の試合は順位を動かさない。決まらない年は最後の日まで）
      traj_rank_* : 順位の高さ（6球団なら 1位 = 6、6位 = 1。上がれば正）  traj_wl_* : 貯金（勝 − 敗）
      *_shape     : 線の形。rise / fall（山も谷もない）、peak（山）、valley（谷）、peak-valley / valley-peak（両方、起きた順）
      *_peak / *_peak_x : 線を引いた範囲の内側に山があるか / その位置（0〜1）。*_valley は谷があるか
      *_end_slope : 最後の日の傾き f'(1)（横軸1つ分 = 1シーズン分あたりの変化。順位の高さなら何位分、貯金なら何勝分）
      *_peak_base / *_valley_base : 力が一定（その年の勝率）でも山・谷ができる割合。実際の日程のまま、引き分けでない試合の勝敗を
                    両チームの勝率の Log5 で引き直したシーズンを sims 回作り、同じ線の引き方で数える（乱数の種は年で固定）
    山や谷は、力が一定でも順位や貯金のゆらぎだけでできる。読むときは必ず *_base と比べる。
      traj_rank_rmse : 順位の高さの線と3次式の差の大きさ（2乗平均の平方根、順位の単位）
    R23: 順位の高さの線に、始まりの値から出発して減衰する波（wave_fit）を当てる。順位の単位に直して:
      wave_limit_rank : 線が収束する先の順位（減衰しなければ空）  wave_end_rank : 最後の日の値  wave_decay : λ
      wave_period     : 波の周期（波がなければ空）  wave_osc : 波があるか  wave_rmse : 当てはまりの差の大きさ
      wave_settle_x   : 順位が決まった位置（ゆれの幅が半順位を下回る。1 を超えればシーズン中には決まっていない）
      wave_settle_pct : 力が一定のシーズンのうち、決まった位置が実際より早かった割合（同じなら半分数える。小さいほど実際が早い）
      wave_osc_base   : 力が一定のシーズンのうち、波のある式が選ばれた割合
      wave_limit_rank_h1 : 前半（横軸 0.5 まで）の線だけから当てた波が収束する先の順位（前半でもう行き先が見えていたか）
      wave_lifted     : （wave_eps を渡したときだけ出る列）選ばれた波が、λ = 0 を ε に置き換えた行か。ε の値は決めていないので
                    呼ぶ側が渡す。None なら列は増えず、出力は今までと同じ（減衰しない波は wave_decay = 0 で分かる）
    R26: traj_wl_peak_after_clinch : 上位半分に入るのが確定した球団で、貯金の線の山が確定より後にあるか（山がなければ偽）
         traj_wl_peak_after_clinch_base : 力が一定のシーズンで、同じ確定の日より後に貯金の山ができた割合
    """
    wave_eps = check_eps(wave_eps, "wave_eps")
    rows = []
    for schedule in _season_schedules(tg) if _schedules is None else _schedules:
        season, dates, days = schedule.season, schedule.dates, schedule.days
        winners, pairs = schedule.winners, schedule.pairs
        by_league = dict(sorted(schedule.members.items()))
        clinch = schedule.clinch
        decided = clinch["decided"] if end == "decided" else {}
        grid, proj, waves, clinch_x = {}, {}, {}, {}
        for lg, members in by_league.items():
            lg_days = schedule.league_days[lg]
            played, start = Counter(), None
            for i, games in enumerate(days):
                for _, h, a in games:
                    played[h] += 1
                    played[a] += 1
                if all(played[t] >= min_games for t in members):
                    start = i
                    break
            if start is None or start >= lg_days[-1]:
                continue
            o = schedule.ordinals
            last = decided.get(lg, lg_days[-1])
            idx = [i for i in lg_days if start <= i <= last]
            if len(idx) < 5:
                continue
            xs = [(o[i] - o[lg_days[0]]) / (o[lg_days[-1]] - o[lg_days[0]]) for i in idx]
            half = sum(x <= 0.5 for x in xs)  # 前半（横軸 0.5 まで）だけから当てる波（行き先がもう見えていたか）
            grid[lg] = {"teams": members, "index": set(idx), "lo": xs[0], "hi": xs[-1], "xs": xs, "date": dates[idx[0]],
                        "half": half}
            proj[lg], waves[lg] = cubic_projection(xs), wave_basis(xs, wave_eps)
            waves[(lg, "h1")] = wave_basis(xs[:half], wave_eps) if half >= 3 else None
            for t in members:  # 上位半分に入るのが確定した日の位置（その後の山は、決まった後の試合での山）
                if t in clinch["in"]:
                    clinch_x[t] = (o[clinch["in"][t][0]] - o[lg_days[0]]) / (
                        o[lg_days[-1]] - o[lg_days[0]])
        if not grid:
            continue

        def fit(paths):
            out = {}
            for lg, info in grid.items():
                for t in info["teams"]:
                    rk, wl = paths[t]
                    cr, cw = ([sum(map(operator.mul, row, path)) for row in proj[lg]] for path in (rk, wl))
                    out[t] = (_shape(cr, info["lo"], info["hi"]), _shape(cw, info["lo"], info["hi"]),
                              wave_fit(rk, waves[lg], info["lo"], info["hi"]), cr)
            return out

        paths = _season_paths(days, grid, winners)
        actual = fit(paths)
        match_prob = {(h, a): schedule.match_probability(h, a) for h, a in dict.fromkeys(pairs)} if sims else {}
        rng, base = random.Random(season * 1000 + 22), Counter()
        settle_ref = {t: math.inf if wv["settle_x"] is None else wv["settle_x"]
                      for t, (_, _, wv, _) in actual.items()}
        for _ in range(sims):
            sim = [None if win is None else (h if rng.random() < match_prob[h, a] else a)
                   for win, (h, a) in zip(winners, pairs)]
            for t, (rk, wl, wv, _) in fit(_season_paths(days, grid, sim)).items():
                for name, s_ in (("rank", rk), ("wl", wl)):
                    base[(t, name, "peak")] += s_["peak"]
                    base[(t, name, "valley")] += s_["valley"]
                base[(t, "wave", "osc")] += wv["period"] is not None
                v = math.inf if wv["settle_x"] is None else wv["settle_x"]
                base[(t, "wave", "settle")] += 2 * (v < settle_ref[t]) + (v == settle_ref[t])
                if t in clinch_x:
                    base[(t, "wl", "after")] += wl["peak"] and wl["peak_x"] > clinch_x[t]
        for lg, info in grid.items():
            n_teams = len(info["teams"])
            for t in info["teams"]:
                rk, wl, wv, cr = actual[t]
                row = {"season": season, "team": t, "traj_start_games": min_games, "traj_start_x": info["lo"],
                       "traj_start_date": info["date"], "traj_end": end, "traj_end_x": info["hi"]}
                for name, s_ in (("rank", rk), ("wl", wl)):
                    row |= {f"traj_{name}_{k}": v for k, v in s_.items()}
                    row |= {f"traj_{name}_{k}_base": base[(t, name, k)] / sims if sims else None for k in ("peak", "valley")}
                cx = clinch_x.get(t)
                row["traj_wl_peak_after_clinch"] = None if cx is None else bool(wl["peak"] and wl["peak_x"] > cx)
                row["traj_wl_peak_after_clinch_base"] = None if cx is None or not sims else base[(t, "wl", "after")] / sims
                fitted = [cr[0] + cr[1] * x + cr[2] * x * x + cr[3] * x ** 3 for x in info["xs"]]
                row["traj_rank_rmse"] = math.sqrt(sum((y - f) ** 2 for y, f in zip(paths[t][0], fitted)) / len(fitted))
                h1 = waves[(lg, "h1")]
                w1 = wave_fit(paths[t][0][: info["half"]], h1, info["lo"]) if h1 else None
                row["wave_limit_rank_h1"] = None if w1 is None or w1["limit"] is None else n_teams + 1 - w1["limit"]
                row |= {"wave_limit_rank": None if wv["limit"] is None else n_teams + 1 - wv["limit"],
                        "wave_end_rank": n_teams + 1 - wv["end"], "wave_decay": wv["decay"], "wave_period": wv["period"],
                        "wave_osc": wv["period"] is not None, "wave_settle_x": wv["settle_x"], "wave_rmse": wv["rmse"],
                        "wave_settle_pct": base[(t, "wave", "settle")] / (2 * sims) if sims else None,
                        "wave_osc_base": base[(t, "wave", "osc")] / sims if sims else None}
                if wave_eps is not None:
                    row["wave_lifted"] = bool(wv["boundary"])
                rows.append(row)
    schema = {"season": pl.Int32, "team": pl.Utf8, "traj_start_games": pl.Int64, "traj_start_x": pl.Float64,
              "traj_start_date": pl.Utf8, "traj_end": pl.Utf8, "traj_end_x": pl.Float64}
    for name in ("rank", "wl"):
        schema |= {f"traj_{name}_shape": pl.Utf8, f"traj_{name}_peak": pl.Boolean, f"traj_{name}_peak_x": pl.Float64,
                   f"traj_{name}_valley": pl.Boolean, f"traj_{name}_end_slope": pl.Float64,
                   f"traj_{name}_peak_base": pl.Float64, f"traj_{name}_valley_base": pl.Float64}
    schema |= {"traj_rank_rmse": pl.Float64, "wave_limit_rank": pl.Float64, "wave_end_rank": pl.Float64,
               "wave_decay": pl.Float64, "wave_period": pl.Float64, "wave_osc": pl.Boolean, "wave_settle_x": pl.Float64,
               "wave_rmse": pl.Float64, "wave_settle_pct": pl.Float64, "wave_osc_base": pl.Float64,
               "wave_limit_rank_h1": pl.Float64, "traj_wl_peak_after_clinch": pl.Boolean,
               "traj_wl_peak_after_clinch_base": pl.Float64}
    if wave_eps is not None:
        schema["wave_lifted"] = pl.Boolean
    return pl.DataFrame(rows, schema=schema)


SERIES_GAP_DAYS = 3  # 同じ相手・同じ球場でも、前の試合から3日以上あいたら別のカード


def _series_of(games: list[tuple]) -> list[list[int]]:
    """1球団の試合（日付順の (日の通し番号, 試合の番号, 相手, ホームか)）を、カード（同じ相手・同じ球場で続けての試合）に分ける。"""
    out, cur = [], []
    for d, g, opp, home in games:
        if cur and (opp != cur[-1][2] or home != cur[-1][3] or d - cur[-1][0] >= SERIES_GAP_DAYS):
            out.append([x[1] for x in cur])
            cur = []
        cur.append((d, g, opp, home))
    return out + ([[x[1] for x in cur]] if cur else [])


def _prepare_series(team: str, series: list[list[int]], winners: list, p: dict):
    """Prepare fixed decisive games, expectations and observed-only features.

    The simulation retains the observed tie mask and per-game probabilities.
    Accumulate the variance in the original series order.
    """
    eligible = []
    g1w = g1n = rw = rn = 0
    den = 0.0
    counts, exp = [0] * 4, [0.0] * 4
    for s in series:
        dec = tuple(g for g in s if winners[g] is not None)
        if len(dec) >= 2:
            eligible.append((dec, sum(p[g] for g in dec)))
            den += sum(p[g] * (1 - p[g]) for g in dec)
        if len(s) == 3 and len(dec) == 3:
            counts[sum(winners[g] == team for g in dec)] += 1
            dist = [1.0]
            for g in dec:
                q = p[g]
                dist = [(dist[k] if k < len(dist) else 0) * (1 - q) + (dist[k - 1] * q if k else 0)
                        for k in range(len(dist) + 1)]
            exp = [e + x for e, x in zip(exp, dist)]
        if len(s) >= 2:
            for g in dec:
                if g == s[0]:
                    g1n, g1w = g1n + 1, g1w + (winners[g] == team)
                else:
                    rn, rw = rn + 1, rw + (winners[g] == team)
    return (eligible, den), {"n": len(eligible), "counts": counts, "expected": exp,
                             "g1_minus_rest": g1w / g1n - rw / rn if g1n and rn else None}


def _series_stats(team: str, prepared, winners: list) -> dict:
    """Count only the two features compared across actual and simulated seasons."""
    eligible, den = prepared
    lost = 0
    num = 0.0
    for dec, expected in eligible:
        w = sum(winners[g] == team for g in dec)
        lost += w < len(dec) - w
        num += (w - expected) ** 2
    return {"lost": lost, "disp": num / den if den else None}


def series_features(tg: pl.DataFrame, sims: int = TRAJ_SIMS, *, _schedules=None) -> pl.DataFrame:
    """R24: カード（同じ相手・同じ球場で続けての試合。3日以上あけば別のカード）ごとの勝ち数。

    力が一定（その年の勝率）なら、各試合の勝敗は独立で、勝つ見込みは両チームの勝率の Log5。それと比べて:
      series_n / series_lost / series_lost_share : 勝敗のついた試合が2つ以上のカードの数、負け越したカードの数とその割合
      series_lost_pct  : 力が一定のシーズン（実際の日程のまま勝敗を引き直す、sims 回）のうち、負け越したカードが実際より少なかった割合
                         （同じなら半分数える）。大きいほど、実際は力が一定のときより多くのカードを負け越した
      series_disp      : カードごとの勝ち数の散らばり Σ(勝ち数 − 見込み)² ÷ Σ 見込みの分散。毎試合独立ならおよそ 1。
                         1 より小さいとカードの中で勝ち負けが釣り合う（1勝2敗・2勝1敗に寄る。決まった並び順があるときの形）、
                         大きいとカードごとに偏る（3連勝・3連敗に寄る）
      series_disp_pct  : 力が一定のシーズンのうち、散らばりが実際より小さかった割合（小さいほど、実際の散らばりが小さい）
      series_g1_minus_rest : カードの1試合目の勝率 − 2試合目以降の勝率（2試合以上のカード）
      series3_w0..w3 / *_exp : 3試合とも勝敗のついた3連戦で、0〜3勝だったカードの数と、力が一定のときの見込み
    """
    rows = []
    for schedule in _season_schedules(tg) if _schedules is None else _schedules:
        season, winners, pairs = schedule.season, schedule.winners, schedule.pairs
        by_team = {}
        for g, (di, home, away, _, _) in enumerate(schedule.played_on):
            o = schedule.ordinals[di]
            by_team.setdefault(home, []).append((o, g, away, True))
            by_team.setdefault(away, []).append((o, g, home, False))
        prob = {t: {g: schedule.match_probability(t, opp) for _, g, opp, _ in gs} for t, gs in by_team.items()}
        prepared, actual = {}, {}
        for t, gs in by_team.items():
            prepared[t], observed = _prepare_series(t, _series_of(gs), winners, prob[t])
            actual[t] = observed | _series_stats(t, prepared[t], winners)
        rng = random.Random(season * 1000 + 24)
        compared, twice_below = Counter(), Counter()
        for _ in range(sims):
            sim = [None if win is None else (h if rng.random() < prob[h][g] else a)
                   for g, (win, (h, a)) in enumerate(zip(winners, pairs))]
            for t in by_team:
                stats = _series_stats(t, prepared[t], sim)
                for key in ("lost", "disp"):
                    v, ref = stats[key], actual[t][key]
                    if v is not None and ref is not None:
                        compared[t, key] += 1
                        twice_below[t, key] += 2 * (v < ref) + (v == ref)
        for t, a in actual.items():
            def pct_below(key):
                n = compared[t, key]
                return twice_below[t, key] / (2 * n) if n else None
            rows.append({"season": season, "team": t, "series_n": a["n"], "series_lost": a["lost"],
                         "series_lost_share": a["lost"] / a["n"] if a["n"] else None,
                         "series_lost_pct": pct_below("lost"), "series_disp": a["disp"],
                         "series_disp_pct": pct_below("disp"), "series_g1_minus_rest": a["g1_minus_rest"],
                         **{f"series3_w{k}": a["counts"][k] for k in range(4)},
                         **{f"series3_w{k}_exp": a["expected"][k] for k in range(4)}})
    schema = {"season": pl.Int32, "team": pl.Utf8, "series_n": pl.Int64, "series_lost": pl.Int64,
              "series_lost_share": pl.Float64, "series_lost_pct": pl.Float64, "series_disp": pl.Float64,
              "series_disp_pct": pl.Float64, "series_g1_minus_rest": pl.Float64,
              **{f"series3_w{k}": pl.Int64 for k in range(4)}, **{f"series3_w{k}_exp": pl.Float64 for k in range(4)}}
    return pl.DataFrame(rows, schema=schema)


def log5(p: float, q: float) -> float:
    """勝率 p のチームが勝率 q のチームに勝つ見込み（Log5）。リーグ平均 .500 を基準にした形。"""
    d = p + q - 2 * p * q
    return 0.5 if d == 0 else (p - p * q) / d


def _pythag_wpct(rf: int, ra: int) -> float | None:
    if rf <= 0 and ra <= 0:
        return None
    return pythagorean_balance(rf, ra, exponent=K_FIXED)


def _pair34_diff(out: pl.DataFrame, cols: list[str]) -> pl.DataFrame:
    """3位と4位の間で、相手（4位なら3位、3位なら4位。同率で複数いれば平均）との差。他の順位は空。"""
    over = ["season", "league"]
    is34 = pl.col("rank").is_in([3, 4])
    if not cols:
        return out
    means = {c: f"_pair34_mean_{c}" for c in cols}
    partner = out.filter(is34).group_by([*over, "rank"]).agg(
        [pl.col(c).mean().alias(m) for c, m in means.items()])
    partner = partner.with_columns(rank=7 - pl.col("rank"))  # 3 ↔ 4
    return out.join(partner, on=[*over, "rank"], how="left").with_columns(
        **{f"pair34_{c}_diff": pl.when(is34).then(pl.col(c) - pl.col(m))
           for c, m in means.items()}).drop(list(means.values()))


def opponent_adjusted(tg: pl.DataFrame, st: pl.DataFrame) -> pl.DataFrame:
    """R15・R16: 相手の強さから見込まれる勝ち数・得点・失点との差を、相手のグループごとに足す。

    リーグ内の相手だけ（交流戦は外す）。相手 O との試合の見込みは、
      自分の強さ  = O との試合を除いた自分の得点・失点からのピタゴラス勝率
      相手の強さ  = 自分との試合を除いた O の得点・失点からのピタゴラス勝率
      見込み      = Log5(自分の強さ, 相手の強さ)
    O との（勝 − 見込みの勝ち数 × (勝 + 敗)）を、O の強さ（自分との試合を除く）で並べたグループごとに足す。
      opp_adj_top : 強いほうから2チーム   opp_adj_mid : その次の2チーム   opp_adj_low : 残り（6球団なら1チーム）
      opp_adj_total : リーグ内の相手すべて
    相手の強さを最終順位で決めないので、自分との対戦結果が相手のグループ分けを動かすことはない。

    R16: 得点・失点の側に分ける（1試合あたりの得点の見込み = 自分の得点力 × 相手の失点の多さ ÷ リーグ平均）。
      opp_rf_gap_* : 実際の得点 − 見込みの得点（O との試合を除いた自分の得点/試合 × 自分との試合を除いた O の失点/試合 ÷ リーグ平均 × 試合数）
      opp_ra_gap_* : 見込みの失点 − 実際の失点（同じ形。正なら見込みより失点が少ない）
      opp_conv_*   : 勝 − (勝 + 敗) × ピタゴラス(その相手との実際の得点, 失点)。点の差では説明できない勝ち負け
      opp_top_rf_minus_ra : opp_rf_gap_top − opp_ra_gap_top（負なら、強い相手との差は得点の側に大きい）
      リーグ平均 = そのリーグの球団の得点の合計 ÷ 試合数の合計（交流戦も含む全試合。強さの計算と同じ）
    """
    league_of = {(r["season"], r["team"]): r["league"] for r in st.iter_rows(named=True)}
    tot: dict[tuple, list[int]] = {}  # (season, team) -> [rf, ra, games]
    vs: dict[tuple, list[int]] = {}  # (season, team, opp) -> [rf, ra, w, l, games]
    for r in tg.iter_rows(named=True):
        t = tot.setdefault((r["season"], r["team"]), [0, 0, 0])
        t[0], t[1], t[2] = t[0] + r["rf"], t[1] + r["ra"], t[2] + 1
        v = vs.setdefault((r["season"], r["team"], r["opp"]), [0, 0, 0, 0, 0])
        v[0] += r["rf"]
        v[1] += r["ra"]
        v[2] += r["rf"] > r["ra"]
        v[3] += r["rf"] < r["ra"]
        v[4] += 1
    lg: dict[tuple, list[int]] = {}
    for (season, team), (rf, _, g) in tot.items():
        a = lg.setdefault((season, league_of[(season, team)]), [0, 0])
        a[0], a[1] = a[0] + rf, a[1] + g
    groups = {"top": slice(0, 2), "mid": slice(2, 4), "low": slice(4, None)}
    rows = []
    for (season, team), (rf, ra, g) in tot.items():
        league = league_of[(season, team)]
        lg_rpg = lg[(season, league)][0] / lg[(season, league)][1]
        opps = [o for (s_, t_, o) in vs if s_ == season and t_ == team and league_of.get((season, o)) == league]
        parts = []
        for o in opps:
            orf, ora, w, l_, n = vs[(season, team, o)]
            o_rf, o_ra, o_g = tot[(season, o)]
            me = _pythag_wpct(rf - orf, ra - ora)
            them = _pythag_wpct(o_rf - ora, o_ra - orf)  # O の得点 − 自分から取った分、O の失点 − 自分が取った分
            if me is None or them is None or g == n or o_g == n:
                continue
            exp_rf = n * ((rf - orf) / (g - n)) * ((o_ra - orf) / (o_g - n)) / lg_rpg
            exp_ra = n * ((o_rf - ora) / (o_g - n)) * ((ra - ora) / (g - n)) / lg_rpg
            actual = _pythag_wpct(orf, ora)
            parts.append({"them": them, "adj": w - (w + l_) * log5(me, them), "rf_gap": orf - exp_rf, "ra_gap": exp_ra - ora,
                          "conv": w - (w + l_) * actual if actual is not None else 0.0})
        parts.sort(key=lambda x: -x["them"])
        row = {"season": season, "team": team, "opp_adj_total": sum(x["adj"] for x in parts) if parts else None}
        for name, sl in groups.items():
            sel = parts[sl]
            for key, col in (("adj", "opp_adj"), ("rf_gap", "opp_rf_gap"), ("ra_gap", "opp_ra_gap"), ("conv", "opp_conv")):
                row[f"{col}_{name}"] = sum(x[key] for x in sel) if sel else None
        rows.append(row)
    cols = ["opp_adj_total"] + [f"{c}_{g}" for c in ("opp_adj", "opp_rf_gap", "opp_ra_gap", "opp_conv") for g in groups]
    schema = {"season": pl.Int32, "team": pl.Utf8, **{c: pl.Float64 for c in cols}}
    out = st.select("season", "team", "league", "rank").join(pl.DataFrame(rows, schema=schema), on=["season", "team"], how="left")
    out = out.with_columns(opp_top_rf_minus_ra=pl.col("opp_rf_gap_top") - pl.col("opp_ra_gap_top"))
    # 見込みの式は相手のグループで偏る（強い相手には全球団平均で +7点ほど多く取れる形になる）。
    # 同じ年・同じリーグの全球団の平均を引いた値も出す（R16 の自分への異議から）
    over = ["season", "league"]
    out = out.with_columns(**{f"{c}_c": pl.col(c) - pl.col(c).mean().over(over)
                              for c in (f"opp_{k}_gap_{g}" for k in ("rf", "ra") for g in groups)})
    # 得点の差と失点の差を、2本の軸に回す（R17）。
    #   net : 得点の差 + 失点の差（どちらが多く取ったか。正なら自分が見込みより多く上回った）
    #   env : 得点の差 − 失点の差（試合全体の点の多さ。負なら両方とも点の入りにくい試合だった）
    out = out.with_columns(**{f"opp_net_gap_{g}_c": pl.col(f"opp_rf_gap_{g}_c") + pl.col(f"opp_ra_gap_{g}_c") for g in groups},
                           **{f"opp_env_gap_{g}_c": pl.col(f"opp_rf_gap_{g}_c") - pl.col(f"opp_ra_gap_{g}_c") for g in groups})
    return _pair34_diff(out, ["opp_adj_top", "opp_adj_mid", "opp_adj_low", "opp_adj_total"]).drop("league", "rank")


def streak(st: pl.DataFrame, cond: pl.Expr, name: str) -> pl.DataFrame:
    """条件が、そのシーズンまで何年続けて成り立っているか（同じチーム、連続した年）。成り立たなければ 0、値が空なら空。

    前の年が表にない・値が空のとき、連続は今の年から数え直す（値は 1）。ただし本当は、その前にも続いていたかもしれない。
    そういう連続の値 n は「n 以上」（本当は n + u、u ≥ 0 は表にない前の年の分）なので、印を `{name}_censored` に付ける。
      {name}            : 観測した長さ n（前の年が不明なら 0 とみなして数えた値。従来どおり。値は変えていない）
      {name}_censored   : 連続の手前の年が不明で、n が下限のとき True。手前の年が条件を満たさないと分かっていれば False（n が確定）。
                          成り立たない年は False、値が空の年は空。u の値は決めない（後から埋める）
    """
    flags = st.select("team", "season", f=cond)
    by = {(r["team"], r["season"]): r["f"] for r in flags.iter_rows(named=True)}
    out = []
    for (team, season), f in sorted(by.items()):
        if f is None:
            n, cut = None, None
        elif not f:
            n, cut = 0, False
        else:
            prev = out[-1] if out and out[-1][0] == team and out[-1][1] == season - 1 else None
            if prev is None or prev[2] is None:        # 前の年が表にない・空: 数え直し。手前は不明
                n, cut = 1, True
            elif prev[2] == 0:                          # 前の年が成り立たないと分かっている: 確定
                n, cut = 1, False
            else:                                       # 連続の途中: 手前の不明さは引き継ぐ
                n, cut = prev[2] + 1, prev[3]
        out.append((team, season, n, cut))
    tbl = pl.DataFrame(out, schema={"team": pl.Utf8, "season": pl.Int32, name: pl.Int64, f"{name}_censored": pl.Boolean}, orient="row")
    return st.join(tbl, on=["team", "season"], how="left")


def add_persistence(st: pl.DataFrame) -> pl.DataFrame:
    """R14: 低いままの状態が何年続いているか。

      inn_size_rank        : 得点した回の大きさ（inn_dlog_size）のリーグ内の順位（小さいほうが 1）
      inn_size_low_streak  : inn_size_rank が 2 以下の年が、その年まで何年続いているか
      rf_low_streak        : 得点のリーグ順位が 5 位以下の年が、その年まで何年続いているか
      *_censored           : 連続の手前の年が不明で、上の値が下限（n 以上）のとき True。前の年を 0 とみなした値は従来どおりで、変えていない
    """
    if "inn_dlog_size" in st.columns:
        st = st.with_columns(inn_size_rank=pl.col("inn_dlog_size").rank("min").over(["season", "league"]).cast(pl.Int32))
        st = streak(st, pl.col("inn_size_rank") <= 2, "inn_size_low_streak")
    return streak(st, pl.col("rank_rf") >= 5, "rf_low_streak")


def add_balance(st: pl.DataFrame) -> pl.DataFrame:
    """R32: 得点・失点の優位を、順位ではなく1試合あたりの点で表す（同じ年・同じリーグの他球団の平均との差）。

      rf_adv       : 得点／試合 − 他球団の得点／試合の平均（プラスほど取った。rf_def_total と同じ量を、得点・失点から直接）
      ra_adv       : 他球団の失点／試合の平均 − 失点／試合（プラスほど抑えた）
      run_balance  : rf_adv + ra_adv（得点の不足を失点の優位で補えたか。プラスなら補えた）
      short_share  : 不足 ÷（不足 + 優位）。不足 = max(0, −rf_adv)、優位 = ra_adv。0〜1 に収まる（割る数が 0 の近くでも発散しない、R31）
                     不足があって優位が不足を打ち消せない（不足 + 優位 ≤ 0）なら 1。不足がなく優位が正なら 0。不足も優位もなければ空
    順位（rank_rf・rank_ra）は3位のところで中身がない（優位がほぼ 0 か負）ことがある（R31）ので、量で見る列を置く。
      rf_adv_z / ra_adv_z : 優位 ÷ 表の全単位の優位の標準偏差（R33）。|z| ≥ 1 なら 0 から1標準偏差以上離れている
      rf_zone / ra_zone   : z ≥ 1 なら 1、z ≤ −1 なら −1、その間（0 の近く）なら 0。範囲（where）は「かつ」しか書けないので、
                            「0 の近くを除く」を zone != 0 で書けるようにする
      rf_adv_se / ra_adv_se / rf_zone_se / ra_zone_se : その年の平均の不確かさ（試合ごとの点の標準偏差 rf_sd_g・ra_sd_g から）と、
                            優位が誤差1つ分以上離れているかの3区分（R34）。試合ごとの列がないシーズン表では作らない
    """
    over = ["season", "league"]
    others = lambda e: _others_mean(e, over)  # noqa: E731
    rf_g, ra_g = pl.col("RF") / pl.col("G"), pl.col("RA") / pl.col("G")
    st = st.with_columns(rf_adv=rf_g - others(rf_g), ra_adv=others(ra_g) - ra_g)
    d, a = pl.max_horizontal(-pl.col("rf_adv"), pl.lit(0.0)), pl.col("ra_adv")
    share = (pl.when(d + a > 0).then((d / (d + a)).clip(0.0, 1.0))
             .when(d > 0).then(pl.lit(1.0))
             .otherwise(None))
    st = st.with_columns(run_balance=pl.col("rf_adv") + a, short_share=share)
    # R33: 0 からの離れ方を、全単位の優位の散らばり（標準偏差）を物差しにして表す。|z| < 1 は「0 の近く」で、
    # 符号で範囲を決めると出入りしやすい（R32）。物差しは表に入っている全単位で決まるので、年を足すと少し動く
    st = st.with_columns(rf_adv_z=pl.col("rf_adv") / pl.col("rf_adv").std(), ra_adv_z=pl.col("ra_adv") / pl.col("ra_adv").std())
    zone = lambda z: pl.when(z >= 1).then(1).when(z <= -1).then(-1).when(z.is_not_null()).then(0).cast(pl.Int32)  # noqa: E731
    st = st.with_columns(rf_zone=zone(pl.col("rf_adv_z")), ra_zone=zone(pl.col("ra_adv_z")))
    if not {"rf_sd_g", "ra_sd_g"} <= set(st.columns):
        return st
    # R34: その年の平均の不確かさを物差しにする。優位 = 自分の平均 − 他球団の平均の平均 なので、
    # 誤差² = 自分の平均の誤差²（sd² ÷ 試合数）+ 他球団の平均の誤差²の和 ÷ 他球団の数²（各チームの試合は独立とみなす）
    n = pl.len().over(over) - 1
    var = lambda sd: sd.pow(2) / pl.col("G")  # noqa: E731
    se = lambda sd: pl.when(n > 0).then((var(sd) + (var(sd).sum().over(over) - var(sd)) / n.pow(2)).sqrt())  # noqa: E731
    st = st.with_columns(rf_adv_se=se(pl.col("rf_sd_g")), ra_adv_se=se(pl.col("ra_sd_g")))
    return st.with_columns(rf_zone_se=zone(pl.col("rf_adv") / pl.col("rf_adv_se")),
                           ra_zone_se=zone(pl.col("ra_adv") / pl.col("ra_adv_se")))


def add_composites(st: pl.DataFrame) -> pl.DataFrame:
    """R39: これまでの研究で使った読みを、使い回せる列にする。どれも既存の列だけから計算する（新しい観測はない）。

      rf_adv_t / ra_adv_t : 優位 ÷ 優位の誤差（rf_adv / rf_adv_se、ra_adv / ra_adv_se）。誤差の何倍 0 から離れているかの連続値。
                            *_zone_se（1・0・−1）は |t| ≥ 1 で区切った同じ量
      run_balance_t       : 収支 ÷ 収支の誤差 = run_balance / √(rf_adv_se² + ra_adv_se²)。得点と失点の誤差は独立とみなす
      bat_routes          : 打撃の経路の数（0〜2）= [bat_d_bb_pa ≥ 0] + [bat_d_iso ≥ 0]。四死球／打席・長打率−打率（ISO）が
                            同じ年・同じリーグの他球団の平均以上なら 1 つ。どちらかが空なら空（R33・R34: 経路が1つあれば大きな不足は避けられた）
      vs_top_minus_lower  : 上の相手との勝率 − 下の相手との勝率（vs_top_wpct − vs_lower_wpct）。上・下は最終順位で決める
                            （docs/propositions.md の Groups Defined By The Final Outcome）。プラスなら上の相手のほうに勝っている
      adv_shape_se        : 得点・失点の誤差での区分を1つにした文字列 "得点/失点"。それぞれ "-1"・"0"・"+1" で9通り
                            （例 "-1/+1" = 得点ははっきり足りず、失点ははっきり上回る。"-1/0" = 得点ははっきり足りず、失点は平均と区別できない）。
                            範囲（where）を1つの条件で書くためのもの
    元になる列がない表では、その列を作らない（試合ごとの列がない表には *_t と adv_shape_se がない）。
    """
    cols = set(st.columns)
    out = []
    if {"rf_adv_se", "ra_adv_se"} <= cols:
        out += [(pl.col("rf_adv") / pl.col("rf_adv_se")).alias("rf_adv_t"),
                (pl.col("ra_adv") / pl.col("ra_adv_se")).alias("ra_adv_t"),
                (pl.col("run_balance") / (pl.col("rf_adv_se").pow(2) + pl.col("ra_adv_se").pow(2)).sqrt()).alias("run_balance_t")]
    if {"rf_zone_se", "ra_zone_se"} <= cols:
        label = lambda c: pl.col(c).replace_strict({-1: "-1", 0: "0", 1: "+1"}, default=None, return_dtype=pl.Utf8)  # noqa: E731
        out.append(pl.concat_str([label("rf_zone_se"), pl.lit("/"), label("ra_zone_se")]).alias("adv_shape_se"))  # どちらかが空なら空
    if {"bat_d_bb_pa", "bat_d_iso"} <= cols:
        out.append((pl.col("bat_d_bb_pa") >= 0).cast(pl.Int32).add((pl.col("bat_d_iso") >= 0).cast(pl.Int32)).alias("bat_routes"))
    if {"vs_top_wpct", "vs_lower_wpct"} <= cols:
        out.append((pl.col("vs_top_wpct") - pl.col("vs_lower_wpct")).alias("vs_top_minus_lower"))
    return st.with_columns(out) if out else st


def rank_at(wpcts: list, level: float = 0.5) -> float | None:
    """勝率の並び（高い順）の中で、勝率 level が何位に当たるかを、隣り合う2チームの間を直線でつないで返す（R51）。

    例: 勝率 .52・.51・.49 … なら .500 は 2.5位。全チームが level より上（下）なら、いちばん下（上）の順位の外側として空。
    """
    w = sorted((x for x in wpcts if x is not None), reverse=True)
    for k in range(len(w) - 1):
        if w[k] >= level >= w[k + 1]:
            if w[k] == w[k + 1]:
                return k + 1.5
            return (k + 1) + (w[k] - level) / (w[k] - w[k + 1])
    return None


def natural_breaks(wpcts: list, n_breaks: int = 1) -> list[int]:
    """勝率を高い順に並べ、隣り合う2チームの差の大きい順に n_breaks 個の切れ目を返す（R52）。

    返り値は「k 位と k+1 位の間」の k（昇順）。差が同じなら上位側を先にとる。データの散らばりだけで決まり、人が決めた区切りを使わない。
    """
    w = sorted((x for x in wpcts if x is not None), reverse=True)
    gaps = sorted(((round(w[k] - w[k + 1], BREAK_GAP_DECIMALS), -k) for k in range(len(w) - 1)), reverse=True)  # 丸めて同じ差を同じに扱う
    return sorted(-g[1] + 1 for g in gaps[:n_breaks])


def tier_of(rank: int | None, breaks: list[int]) -> int | None:
    """切れ目 breaks（k 位と k+1 位の間）で分けた塊の番号（上から 1, 2, …）。"""
    if rank is None:
        return None
    return 1 + sum(rank > b for b in breaks)


def add_league_shape(st: pl.DataFrame) -> pl.DataFrame:
    """R46: その年・そのリーグの順位の形（リーグ全体で1つの値を、各単位に付ける）。勝率（wpct）と順位（rank）だけから作る。

      lg_lead_gap   : 1位の勝率 − 2位の勝率（大きいほど1位が抜けている。「一人勝ち」の目安）
      lg_gap34      : 3位の勝率 − 4位の勝率（小さいほど A と B の境が近い）
      lg_rest_sd    : 2〜6位（1位を除く）の勝率の標準偏差（小さいほど、1位以外が狭い範囲に押し込まれている）
      lg_line       : A の線 = （3位の勝率 + 4位の勝率）÷ 2（R50。その年・そのリーグで A と B を分ける高さ）
      lg_rank_at_500 : 勝率 .500 が何位に当たるか（隣り合う2チームの間を直線でつないだ順位、R51。rank_at）。
                       3.5 より小さいほど、.500 が上位寄り（五分を超えるチームが少ない）
      lg_break_after / lg_break_gap : 勝率のいちばん大きな隙間が「k 位と k+1 位の間」の k と、その差（R52。natural_breaks）
      lg_tier / lg_tier_of_3rd      : 大きい隙間2つで分けた3つの塊のうち、自分のいる塊と3位のいる塊（上から 1・2・3、R52）
      lg_bar        : 越えるべき高さ = ほかの球団の中で（球団数 ÷ 2）番目の勝率（6球団なら3番目、R56）。ほかの球団だけで決まり、自分の勝率は入らない
      line_gap_pythag : 点の差で見込む勝率（pythag_fixed）− A の線（R50）。マイナスなら、点の差どおりでは線に届かない。
                        勝率 − A の線 = line_gap_pythag + resid_fixed（点の差より勝った分）の算術の恒等式で分ける
    勝率を高い順に並べた k 番目の値を使う（同率でも k 番目）。リーグのチームが足りなければ空。
    """
    if not {"season", "league", "rank", "wpct"} <= set(st.columns):
        return st
    over = ["season", "league"]
    nth = lambda k: pl.col("wpct").sort(descending=True).slice(k - 1, 1).first().over(over)  # noqa: E731  # 同率でも k 番目。足りなければ空
    st = st.with_columns(
        lg_lead_gap=nth(1) - nth(2),
        lg_gap34=nth(3) - nth(4),
        lg_rest_sd=pl.col("wpct").filter(pl.col("wpct") < pl.col("wpct").max()).std().over(over),
        lg_line=(nth(3) + nth(4)) / 2,
        lg_rank_at_500=pl.col("wpct").map_batches(lambda w: pl.Series([rank_at(w.to_list(), 0.5)] * len(w)),
                                                   return_dtype=pl.Float64).over(over),
    )
    # R52: データの散らばりから引く線。いちばん大きな隙間（1つ）と、大きい隙間2つで分けた3つの塊
    keys = st.select("season", "league").unique()
    rows = []
    for season, league in keys.iter_rows():
        lg = st.filter((pl.col("season") == season) & (pl.col("league") == league))
        w = lg["wpct"].to_list()
        one, two = natural_breaks(w, 1), natural_breaks(w, 2)
        ordered = sorted((x for x in w if x is not None), reverse=True)
        gap = ordered[one[0] - 1] - ordered[one[0]] if one else None
        for team, wp in lg.select("team", "wpct").iter_rows():
            pos = 1 + sum(x > wp for x in ordered) if wp is not None else None  # 勝率での位置（同率は上位側）
            others = sorted((x for t2, x in lg.select("team", "wpct").iter_rows() if t2 != team and x is not None), reverse=True)
            k = len(w) // 2  # 上位半分の数（6球団なら3）
            rows.append({"season": season, "team": team, "lg_break_after": one[0] if one else None, "lg_break_gap": gap,
                         "lg_tier": tier_of(pos, two), "lg_tier_of_3rd": tier_of(3, two),
                         "lg_bar": others[k - 1] if 0 < k <= len(others) else None})
    if rows:
        st = st.join(pl.DataFrame(rows, schema={"season": st.schema["season"], "team": pl.Utf8, "lg_break_after": pl.Int64,
                                                 "lg_break_gap": pl.Float64, "lg_tier": pl.Int64, "lg_tier_of_3rd": pl.Int64,
                                                 "lg_bar": pl.Float64}),
                     on=["season", "team"], how="left")
    # R50: A の線（3位と4位の勝率の中間）までの距離を、点の差で見込む勝率で測る。
    #   wpct − lg_line = line_gap_pythag（点の差で見込む位置）+ resid_fixed（点の差より勝った分）  ← 算術の恒等式
    if "pythag_fixed" in st.columns:
        st = st.with_columns(line_gap_pythag=pl.col("pythag_fixed") - pl.col("lg_line"))
        # R73: その年の本来の超えるべき高さを、点の差から出す（固定の .500 と比べない。独走の1位がいる年・拮抗した年で変わる）
        #   lg_bar_pythag : ほかの球団の「点の差で見込む勝率」を高い順に並べた（球団数 ÷ 2）番目
        #   pbar_gap      : 自分の点の差で見込む勝率 − lg_bar_pythag（マイナスなら、点の差どおりではその年の高さに届かない）
        prow = []
        for season, league in keys.iter_rows():
            lg = st.filter((pl.col("season") == season) & (pl.col("league") == league)).select("team", "pythag_fixed").rows()
            k = len(lg) // 2
            for team, py in lg:
                others = sorted((x for t2, x in lg if t2 != team and x is not None), reverse=True)
                bar = others[k - 1] if 0 < k <= len(others) else None
                prow.append({"season": season, "team": team, "lg_bar_pythag": bar,
                             "pbar_gap": py - bar if py is not None and bar is not None else None})
        if prow:
            st = st.join(pl.DataFrame(prow, schema={"season": st.schema["season"], "team": pl.Utf8, "lg_bar_pythag": pl.Float64,
                                                    "pbar_gap": pl.Float64}), on=["season", "team"], how="left")
    return st




def add_bands_and_states(st: pl.DataFrame, excl=()) -> pl.DataFrame:
    """帯（1年抜き）・その年の高さからの差・2本線の状態を、まとめて足す（measure の最後。テストも同じ関数を呼ぶ）。"""
    st = add_mix_zone(add_mix_zone(st, exclude=excl), exclude=excl, col="live_wpct", prefix="live_mix")
    for col, prefix in (("rf_adv", "rf_mix"), ("run_balance", "bal_mix"), ("vs_lower_wpct", "vsl_mix"),
                        ("sim_p_upper", "sim_mix")):   # R66・R67: 指標の値の帯
        st = add_mix_zone(st, exclude=excl, col=col, prefix=prefix)
    st = add_bar_gaps(st, ("rf_adv", "run_balance", "vs_lower_wpct", "rd"))     # R74・R76: その年の高さからの差
    st = add_vs_top_bar_gap(st)
    for col, prefix in (("rf_adv_bgap", "rfg_mix"), ("run_balance_bgap", "balg_mix"), ("vs_lower_wpct_bgap", "vslg_mix")):
        st = add_mix_zone(st, exclude=excl, col=col, prefix=prefix)
    return add_state2(add_state2(st, "rf_adv", "rf_state2"), "ra_adv", "ra_state2")   # R67: 得点・失点の側の2本線の状態


def add_vs_top_bar_gap(st: pl.DataFrame) -> pl.DataFrame:
    """R76: 上の相手（1・2位）との勝率 − その年の高さ（lg_bar）。固定の .500 ではなく、その年の A の最後の勝率と比べる。"""
    if not {"vs_top_wpct", "lg_bar"} <= set(st.columns):
        return st
    return st.with_columns(vs_top_bar_gap=pl.col("vs_top_wpct") - pl.col("lg_bar"))


def add_bar_gaps(st: pl.DataFrame, cols) -> pl.DataFrame:
    """R74: 指標ごとの、その年の高さからの差（<列>_bgap）。

    その年・そのリーグのほかの球団の値を高い順に並べた（球団数 ÷ 2）番目を、その年の高さとし、自分の値 − その高さを出す。
    固定の値（0 や .500）と比べず、独走の1位がいる年と拮抗した年の違いをそのまま持つ（R73 の lg_bar_pythag と同じ考え方）。
    大きいほどよい指標だけに使う。
    """
    cols = [c for c in cols if c in st.columns]
    if not cols or not {"season", "league", "team"} <= set(st.columns):
        return st
    rows = []
    for (season, league), g in st.group_by(["season", "league"]):
        recs = g.select("team", *cols).rows(named=True)
        k = len(recs) // 2
        for r in recs:
            out = {"season": season, "team": r["team"]}
            for c in cols:
                others = sorted((x[c] for x in recs if x["team"] != r["team"] and x[c] is not None), reverse=True)
                bar = others[k - 1] if 0 < k <= len(others) else None
                out[f"{c}_bgap"] = r[c] - bar if r[c] is not None and bar is not None else None
            rows.append(out)
    schema = {"season": st.schema["season"], "team": pl.Utf8, **{f"{c}_bgap": pl.Float64 for c in cols}}
    return st.join(pl.DataFrame(rows, schema=schema), on=["season", "team"], how="left")

def add_mix_zone(st: pl.DataFrame, exclude=(), col: str = "wpct", prefix: str = "mix") -> pl.DataFrame:
    """R53: A と B が混ざる帯。自分の年を除いたほかの年（exclude の年も除く）の全単位から引く（1年抜き）。

      mix_lo   : ほかの年の A（upper_half）の勝率の最低。これより下には、ほかの年に A が1つもない
      mix_hi   : ほかの年の B の勝率の最高。これより上には、ほかの年に B が1つもない
      mix_zone : 勝率 < mix_lo なら −1（帯の下）、勝率 > mix_hi なら +1（帯の上）、それ以外は 0（A と B が混ざる帯の中）
    リーグはまとめて扱う。自分の年のデータで線を決めないので、その年の A・B を当てる読みに使える。
    ほかの年に A（または B）がなければ空。mix_lo > mix_hi（帯が開かない）でも値はそのまま出す。
    col / prefix: 勝率の列と出力の列名の頭（R58: col="live_wpct", prefix="live_mix" で効く試合だけの帯）。
    """
    if not {"season", col, "upper_half"} <= set(st.columns):
        return st
    lo_, hi_, zone_ = f"{prefix}_lo", f"{prefix}_hi", f"{prefix}_zone"
    pool = st.filter(~pl.col("season").is_in(list(exclude))).select("season", pl.col(col).alias("wpct"), "upper_half") \
        .filter(pl.col("wpct").is_not_null())
    seasons = sorted(set(st.get_column("season").to_list()))
    rows = []
    for s in seasons:
        other = pool.filter(pl.col("season") != s)
        a, b = other.filter(pl.col("upper_half"))["wpct"], other.filter(~pl.col("upper_half"))["wpct"]
        rows.append({"season": s, lo_: a.min() if len(a) else None, hi_: b.max() if len(b) else None})
    st = st.join(pl.DataFrame(rows, schema={"season": st.schema["season"], lo_: pl.Float64, hi_: pl.Float64}),
                 on="season", how="left")
    return st.with_columns(
        pl.when(pl.col(col).is_null() | pl.col(lo_).is_null() | pl.col(hi_).is_null()).then(None)
        .when(pl.col(col) < pl.col(lo_)).then(-1)
        .when(pl.col(col) > pl.col(hi_)).then(1)
        .otherwise(0).cast(pl.Int64).alias(zone_))


def add_state2(st: pl.DataFrame, col: str, name: str) -> pl.DataFrame:
    """R66・R67: 2本線の状態。同じ年・同じリーグの球団の値を大きい順に並べ、2番目と3番目の真ん中・4番目と5番目の真ん中で
    "A"（上）・"AB"（間）・"B"（下）に分ける（6球団の前提。値のない球団があるリーグ年は空）。順位ではなく値の線。"""
    if not {"season", "league", col} <= set(st.columns):
        return st
    rows = []
    for (season, league), g in st.group_by(["season", "league"]):
        vals = sorted((v for v in g[col].to_list() if v is not None), reverse=True)
        ok = len(vals) == g.height and len(vals) >= 5
        hi, lo = ((vals[1] + vals[2]) / 2, (vals[3] + vals[4]) / 2) if ok else (None, None)
        for team, v in g.select("team", col).iter_rows():
            rows.append({"season": season, "team": team,
                         name: None if not ok or v is None else "A" if v > hi else "B" if v < lo else "AB"})
    return st.join(pl.DataFrame(rows, schema={"season": st.schema["season"], "team": pl.Utf8, name: pl.Utf8}),
                   on=["season", "team"], how="left")

# R45: B に着く道筋の参考値。規則はこれまでの研究で決めたものを固定して使う（値を見て変えない）。判定には使わない
B_PATHS = {
    "offense": "得点不足: 得点の優位が誤差を超えてマイナス（rf_zone_se = −1、R35・R40）",
    "defense": "失点の劣り: 失点の優位が誤差を超えてマイナス（ra_zone_se = −1、R40・R44）",
    "convert": "点の差を勝ちに変えられない: 点の差より2勝を超えて少ない（wins_vs_pythag < −2）か、組み合わせ方 < −1（R38・R44）",
    "collapse": "後半の崩れ: 前半より3つ以上下で終わり、後半に得点が減り失点が増え、後半は点の差より2勝を超えて少ない（R43・R44）",
}


def add_b_paths(st: pl.DataFrame) -> pl.DataFrame:
    """R45: B に着く道筋の参考値（B_PATHS の規則）。A の単位にも付く（道筋に当たりながら A に入った、と読む）。

      path_offense / path_defense / path_convert / path_collapse : それぞれの規則に当たるか。元の列が空なら空
      b_paths : 当たった道筋を "+" でつないだ文字列（例 "offense+convert"）。どれにも当たらなければ "none"、
                どの規則も判定できなければ空。判定（命題の終了コード）には使わない参考値
    元の列がない表では作らない。
    """
    need = {"rf_zone_se", "ra_zone_se", "wins_vs_pythag", "alloc_z_strat", "course_fade", "course_rf_d", "course_ra_d",
            "half2_vs_pythag"}
    if not need <= set(st.columns):
        return st
    col = pl.col
    flags = {
        "path_offense": col("rf_zone_se") == -1,
        "path_defense": col("ra_zone_se") == -1,
        # 片方が空でも、もう片方で当たれば当たり。両方空なら空
        "path_convert": (col("wins_vs_pythag") < -2).fill_null(False) | (col("alloc_z_strat") < -1).fill_null(False),
        "path_collapse": (col("course_fade") >= 3) & (col("course_rf_d") < 0) & (col("course_ra_d") > 0) & (col("half2_vs_pythag") < -2),
    }
    flags["path_convert"] = (pl.when(col("wins_vs_pythag").is_null() & col("alloc_z_strat").is_null())
                             .then(None).otherwise(flags["path_convert"]))
    st = st.with_columns(**flags)
    names = [k.removeprefix("path_") for k in flags]
    hit = [pl.when(col(f"path_{n}")).then(pl.lit(n)) for n in names]
    joined = pl.concat_list(hit).list.drop_nulls().list.join("+")
    known = pl.any_horizontal([col(f"path_{n}").is_not_null() for n in names])
    return st.with_columns(b_paths=pl.when(~known).then(None).when(joined == "").then(pl.lit("none")).otherwise(joined))


def season_table(tg: pl.DataFrame, trajectory: dict | None = None, wave_eps: float | None = None) -> pl.DataFrame:
    # Detailed research measures require observed scores; the standalone SQL
    # summary also supports incomplete observations without fabricating wins.
    if tg["rf"].null_count() or tg["ra"].null_count():
        raise ValueError("season_table requires observed scores")
    counts = ("G", "W", "L", "T", "w_1", "l_1", "w_2", "l_2", "w_3", "l_3", "w_4plus", "l_4plus")
    schema = {"season": pl.Int32, "team": pl.Utf8, "team_name": pl.Utf8, "league": pl.Utf8,
              **{c: pl.UInt32 for c in counts}, "RF": pl.Int64, "RA": pl.Int64,
              "missing_scores": pl.Int64,
              **{c: pl.Float64 for c in ("rd_home_g", "rd_away_g", "wpct", "wpct_1run", "wpct_2run")},
              "rank": pl.Int32, "rank_tie": pl.Boolean, "league_size": pl.Int32, "upper_half": pl.Boolean,
              **{c: pl.Int64 if c.endswith("_mode") else pl.Float64 for c in SPREAD_COLUMNS},
              "rf_sd_g": pl.Float64, "ra_sd_g": pl.Float64,
              **{c: pl.Float64 for c in SCORING_COLUMNS}}
    summary = pl.DataFrame(summarize_team_games(tg.select(*TEAM_GAME_COLUMNS).iter_rows(), include_spread=True), schema=schema)
    rank_columns = ("rank", "rank_tie", "league_size", "upper_half")
    base = summary.select(
        "season", "team", "team_name", "league", "G", "W", "L", "T", "RF", "RA", *counts[4:],
        *SPREAD_COLUMNS,
        "rd_home_g", "rd_away_g", "rf_sd_g", "ra_sd_g", "wpct", "wpct_1run", "wpct_2run", *rank_columns, *SCORING_COLUMNS)
    RF, RA, G = (pl.col(c) for c in ("RF", "RA", "G"))
    log_ratio = (RF / RA).log()
    logit = (pl.col("wpct") / (1 - pl.col("wpct"))).log()
    st = (
        base.with_columns(k_var=((RF + RA) / G) ** PYTHAGENPAT_EXP)
        .with_columns(
            pythag_fixed=1 / (1 + (RA / RF) ** K_FIXED),
            pythag_var=1 / (1 + (RA / RF) ** pl.col("k_var")),
            logit_resid=logit - K_FIXED * log_ratio,
            k_eff=pl.when(log_ratio.abs() >= K_EFF_MIN_LOG_RATIO).then(logit / log_ratio),
        )
        .with_columns(resid_fixed=pl.col("wpct") - pl.col("pythag_fixed"),
                      resid_var=pl.col("wpct") - pl.col("pythag_var"))
    )
    # Keep the established output column sequence while moving the calculation.
    cols = [c for c in st.columns if c not in (*rank_columns, *SCORING_COLUMNS, "k_var")]
    cols.insert(cols.index("wpct") + 1, "k_var")
    st = add_explanatory(st.select(*cols, *rank_columns, *SCORING_COLUMNS))
    scoring = st.select("season", "team", *SCORING_COLUMNS)
    st = st.drop(*SCORING_COLUMNS)
    return _assemble_season_metrics(st, _season_metric_tables(tg, st, scoring, trajectory, wave_eps)).sort(
        "season", "league", "rank", "team", nulls_last=True)


def _season_metric_tables(tg, st, scoring, trajectory, wave_eps):
    # Read scores once for allocation, rank probabilities and win/loss split.
    cells = _score_groups(((s, lg, t, o, h), rf, ra) for s, lg, t, o, h, rf, ra in
                          tg.select("season", "league", "team", "opp", "is_home", "rf", "ra").iter_rows())
    yield _allocation_from_scores({(s, t, o, h): cell for (s, lg, t, o, h), cell in cells.items()})
    venues = _rollup_scores(cells, lambda k: (*k[:3], k[4]))
    del cells
    yield scoring
    yield _rank_from_scores(_rollup_scores(venues, lambda k: k[:3]))
    yield boundary_features(tg, st)
    yield opponent_adjusted(tg, st)
    yield _win_loss_from_scores(venues, 0.0)
    del venues
    if "rf8" in tg.columns:
        yield win_loss_split_eighth(tg)
    yield season_course(tg, st)
    traj = trajectory or {}
    sims = int(traj.get("sims", TRAJ_SIMS))
    schedules = _season_schedules(tg)
    yield season_trajectory(tg, sims=sims, min_games=int(traj.get("min_games", TRAJ_MIN_GAMES)),
                            end=str(traj.get("end", "season")), wave_eps=wave_eps, _schedules=schedules)
    yield series_features(tg, sims=sims, _schedules=schedules)
    yield clinch_dates(tg, _schedules=schedules)
    yield standing_lock(tg, _schedules=schedules)


def _assemble_season_metrics(base, parts):
    """Assemble the season report's one-row-per-team metrics in schema order.

    Consume each result once; absent observations are null. Reject ambiguous
    identities or columns instead of multiplying rows or silently overwriting.
    """
    keys = ("season", "team")
    schema = dict(base.schema)
    records = {}
    for row in base.iter_rows(named=True):
        key = tuple(row[k] for k in keys)
        if None in key or key in records:
            raise ValueError(f"invalid or duplicate base season/team: {key}")
        records[key] = row
    for part in parts:
        fields = dict(part.schema)
        if any(fields.pop(k, None) != schema[k] for k in keys):
            raise ValueError("season/team key schema differs")
        if fields.keys() & schema.keys():
            raise ValueError("overlapping season metric columns")
        schema.update(fields)
        seen = set()
        for row in part.iter_rows(named=True):
            key = tuple(row.pop(k) for k in keys)
            if key not in records or key in seen:
                raise ValueError(f"unknown or duplicate metric season/team: {key}")
            records[key].update(row)
            seen.add(key)
        missing = dict.fromkeys(fields)
        for key in records.keys() - seen:
            records[key].update(missing)
    return pl.DataFrame(list(records.values()), schema=schema)


def add_explanatory(st: pl.DataFrame) -> pl.DataFrame:
    """命題の判定に使う、得失点から見た「期待」の列。2列の比較は必ずここで列にして見える形にする。"""
    over = ["season", "league"]
    r = lambda col, desc: pl.col(col).rank("min", descending=desc).over(over).cast(pl.Int32)  # noqa: E731
    return (
        st.with_columns(rd=pl.col("RF") - pl.col("RA"))
        .with_columns(rank_pythag=r("pythag_fixed", True), rank_rf=r("RF", True),
                      rank_ra=r("RA", False), rank_rd=r("rd", True),
                      wins_vs_pythag=pl.col("W") - (pl.col("W") + pl.col("L")) * pl.col("pythag_fixed"))
        .with_columns(rank_gap=pl.col("rank") - pl.col("rank_pythag"),
                      one_run_net=pl.col("w_1").cast(pl.Int64) - pl.col("l_1").cast(pl.Int64),
                      two_run_net=pl.col("w_2").cast(pl.Int64) - pl.col("l_2").cast(pl.Int64),
                      blowout_net=pl.col("w_4plus").cast(pl.Int64) - pl.col("l_4plus").cast(pl.Int64),
                      rank_wpct_1run=r("wpct_1run", True),
                      home_away_gap=pl.col("rd_home_g") - pl.col("rd_away_g"))
        .with_columns(home_away_gap_vs_league=_vs_others("home_away_gap", over))
    )


def null_nonfinite(df: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, dict[str, int]]]:
    """浮動小数点の列の NaN・±inf を空（null）にし、列ごとの数を返す。すべて有限なら何も変えない。

    polars では 0 で割った値は空ではなく NaN / inf になり、`count()` や `is_not_null()` はそれを数えてしまう。
    書き出し（write_ndjson）は NaN / inf を null にするので、書き出した表では「空」と区別がつかない。
    ここで先に空にして、数を記録に残す（--meta-out）。
    """
    float_cols = [c for c, t in df.schema.items() if t in (pl.Float32, pl.Float64)]
    report: dict[str, dict[str, int]] = {}
    for c in float_cols:
        s = df.get_column(c)
        nan, inf = int(s.is_nan().sum() or 0), int(s.is_infinite().sum() or 0)
        if nan or inf:
            report[c] = {"nan": nan, "inf": inf}
    if report:
        df = df.with_columns([pl.when(pl.col(c).is_finite()).then(pl.col(c)) for c in report])
    return df, report


def wave_boundary_rows(st: pl.DataFrame, eps: float | None) -> dict:
    """波を当てた行のうち、選ばれたのが減衰しない波（λ の境界の行）だった数。ε の有無によらず数える（見つけるだけ）。"""
    if "wave_decay" not in st.columns:
        return {"wave_fits": None, "wave_on_boundary": None}
    fitted = st.filter(pl.col("wave_decay").is_not_null())
    on = fitted["wave_lifted"].sum() if eps is not None else fitted.filter(pl.col("wave_decay") == 0.0).height
    return {"wave_fits": fitted.height, "wave_on_boundary": int(on or 0)}


def load_config(path: Path) -> dict:
    with path.open("rb") as f:
        return tomllib.load(f)


def read_games(paths) -> pl.DataFrame:
    """JSONLを一度ずつ読み、余分な列を保持せず、同じ試合（key）の重なりを止める。"""
    base = ("key", "date", "home", "away", "hs", "as")
    extra = ("hs8", "as8")
    rows, seen = [], set()
    eighth = True
    for path in paths:
        fields = set()
        with Path(path).open(encoding="utf-8") as source:
            for number, line in enumerate(source, 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"{path}:{number}: expected an observation object")
                fields.update(row)
                if any(not isinstance(row.get(c), str) or not row[c] for c in base[:4]):
                    raise ValueError(f"{path}:{number}: missing or invalid game identity")
                key = row["key"]
                if key in seen:
                    raise SystemExit(f"同じ試合が2つの観測にある: {key!r}")
                seen.add(key)
                rows.append(tuple(row.get(c) for c in base + extra))
        if set(base) - fields:
            raise ValueError(f"{path}: missing game fields {sorted(set(base) - fields)}")
        eighth &= set(extra) <= fields
    if not rows:
        raise ValueError("no game observations")
    columns = base + extra if eighth else base
    if not eighth:
        for i, row in enumerate(rows):
            rows[i] = row[:len(base)]
    return pl.DataFrame(rows, schema=list(columns), orient="row", infer_schema_length=None,
                        schema_overrides={c: pl.Utf8 for c in base[:4]})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="観測データセットからチーム×シーズンの指標を作る")
    ap.add_argument("--games", type=Path, nargs="+", required=True,
                    help="日程の観測（JSONL）。複数なら並べてつなぐ（例: 過去の年 + 今季の暫定）。同じ key が2回出たら止める")
    ap.add_argument("--config", type=Path, required=True, help="分析設定（[teams] を含む TOML）")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--innings", type=Path, help="イニング単位の集計（CSV / CSV.gz、R4）。あれば inn_* の列を加える")
    ap.add_argument("--batting", type=Path, help="チーム打撃成績の観測（JSONL、R6）。あれば bat_* の率を加える")
    ap.add_argument("--fielding", type=Path, help="チーム守備成績の観測（JSONL）。あれば fld_* の率を加える")
    ap.add_argument("--linescore", type=Path, help="試合ごとの得点表の観測（JSONL）。あれば ls_* の失策の差を加える")
    ap.add_argument("--sensitivity-out", type=Path,
                    help="線の始まりの試合数（[trajectory] sensitivity）や終わり（ends、R26）を変えた線の読み（R25）の書き出し先")
    ap.add_argument("--meta-out", type=Path,
                    help="実行の記録（JSON）の書き出し先。polars の版、名前をつけた許容値（TOLERANCES）、"
                         "NaN・inf を空にした列と数、行数・列数、ε（wave_eps）と λ の境界の行の数")
    ap.add_argument("--wave-eps", type=float, metavar="EPS",
                    help="波の当てはめで、減衰しない波（λ = 0、格子の境界）の λ を ε に置き換える。ε の値は決めていないので、"
                         "渡したときだけ置き換える（渡さなければ出力は今までと同じ）。wave_lifted の列が増える")
    args = ap.parse_args(argv)
    try:
        wave_eps = check_eps(args.wave_eps, "--wave-eps")
    except ValueError as exc:
        ap.error(str(exc))

    cfg = load_config(args.config)
    tg = to_team_games(read_games(args.games), cfg["teams"])
    st = season_table(tg, trajectory=cfg.get("trajectory"), wave_eps=wave_eps)
    if args.innings:
        raw = pl.read_csv(args.innings)
        if "year" in raw.columns:  # PR #3 の形式: year, team, venue, role, window, ...
            raw = raw.filter(pl.col("role") == "off").rename({"year": "season"})
        st = inning_decomposition(st, raw.with_columns(pl.col("season").cast(pl.Int32)))
    if args.batting:
        st = batting_join(st, pl.read_ndjson(args.batting, infer_schema_length=None))
    if args.fielding:
        st = fielding_join(st, pl.read_ndjson(args.fielding, infer_schema_length=None))
    if args.linescore:
        st = linescore_join(st, tg, pl.read_ndjson(args.linescore, infer_schema_length=None))
    st = add_league_shape(add_b_paths(add_composites(add_balance(add_persistence(st)))))
    excl = [int(e["season"]) for e in cfg.get("exclude", [])]
    st = add_bands_and_states(st, excl)
    st, nonfinite = null_nonfinite(st)
    if nonfinite:  # 黙って空にしない
        print(f"NaN・inf を空にした列: {len(nonfinite)}（{', '.join(sorted(nonfinite)[:5])}{' ...' if len(nonfinite) > 5 else ''}）。"
              "詳しくは --meta-out", file=sys.stderr)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    st.write_ndjson(args.out)
    if args.meta_out:
        args.meta_out.parent.mkdir(parents=True, exist_ok=True)
        args.meta_out.write_text(json.dumps({
            "polars": pl.__version__, "tolerances": TOLERANCES, "nonfinite_nulled": nonfinite,
            "epsilon": {"wave_lambda": wave_eps, **wave_boundary_rows(st, wave_eps)},
            "rows": st.height, "columns": st.width,
        }, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.sensitivity_out:
        traj = cfg.get("trajectory") or {}
        sims, main_games = int(traj.get("sims", TRAJ_SIMS)), int(traj.get("min_games", TRAJ_MIN_GAMES))
        variants = [(int(m), "season") for m in traj.get("sensitivity", [])] + [(main_games, str(e)) for e in traj.get("ends", [])]
        parts = [season_trajectory(tg, sims=sims, min_games=m, end=e, wave_eps=wave_eps) for m, e in variants]
        if parts:
            st.select("season", "team", "team_name", "league", "rank", "upper_half").join(
                pl.concat(parts), on=["season", "team"], how="inner").write_ndjson(args.sensitivity_out)
    focus = cfg.get("focus", {}).get("team")
    if focus:
        pl.Config.set_tbl_rows(40).set_tbl_cols(20).set_float_precision(3)
        print(st.filter(pl.col("team") == focus).select(
            "season", "rank", "rank_tie", "W", "L", "T", "wpct", "pythag_fixed", "resid_fixed",
            "logit_resid", "wpct_1run", "wpct_2run").sort("season"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
