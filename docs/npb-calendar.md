# NPB observation source contracts

Each source keeps its own confirmed shape, parsing boundary, and evidence.

## npb_calendar

### Source npb_calendar: npb.jp's HTML structure by year

Even if the published information is the same across years, the DOM structure and the tags used may have changed.
This file records which page of which year was checked for what, **separating observed facts from unconfirmed points**.
Gaps are not filled by guessing (xprobe: Inference presented as measurement; Aoi: Separate Facts From Explanations).

#### Sources

| Period | URL | Unit | Status |
|---|---|---|---|
| 2012–2025 | `https://npb.jp/bis/{year}/calendar/index_{MM}.html` | 1 page = 1 month, all 12 teams | Adopted |
| 2016– | `https://npb.jp/games/{year}/schedule_{MM}_detail.html` | 1 page = 1 month | Not adopted (404 for 2012–2015) |

Back numbers under `games/` exist only from 2016 (confirmed 2026-10-03).
So everything was unified on `bis/{year}/calendar/`, which exists from 2012.

#### Parsing contract

1. Only official game links whose path **fully matches** `/bis/{year}/games/s{year}{MMDD}{serial}.html` are targeted. If the path's year and the first 4 digits of the game ID don't match, it is excluded.
2. After normalizing the link text, it must **fully match** `{home abbreviation} {runs} - {runs} {visitor abbreviation}`.
   - Normalization: replace NUL with U+FFFD, apply NFKC, and collapse consecutive whitespace into one.
   - Abbreviations are limited to the 12 teams' single characters (巨 ヤ デ 中 神 広 ソ 日 オ 楽 西 ロ).
   - Runs are limited to half-width 0–99.
   - Characters treated as dashes: `-` `‐` `‑` `‒` `–` `—` `−`
3. The team written first is home. The score is in "home − visitor" order.
4. **Non-official tournaments are separated by heading.** CS, the Japan Series, the All-Star Game, and the Asia Series also appear as the same `/bis/{year}/games/` links and can be on the same day as official games (e.g. 2013-10-12). They can't be separated by path or date.
   - On the page, each day's box (`class="stvsteam"`) contains a tournament heading (`class="tescheaten"`), and the games after it belong to that tournament.
   - Headings are normalized, then compared by full match with the 6 known ones (`CS ファーストS`, `CS ファイナルS`, `クライマックスS` (Pacific 2020), `日本シリーズ`, `オールスター`, `アジアシリーズ`).
   - Unknown headings go into `unknown` (neither accepted nor silently discarded).
5. What is dropped is not silently discarded but reported as counts.

| Category | Condition | Handling |
|---|---|---|
| `games` | Game link and score form | Accepted |
| `cancelled` | Game link and `* - *`, `中止` (cancelled), or `ノーゲーム` (no game) | Count only |
| `non_regular` | Score form but not a game link | Count only |
| `non_regular:<heading>` | Game link, but under a non-official tournament heading | Count per heading |
| `unknown` | A game link matching none of the above, or an unknown heading | Keep count and source text. **Suspect a notation change** |

This oversight in categorization (headings weren't checked before) was found by PR #3 (GPT's research R001) running against real pages for 2013–2025.
There, 276 were excluded (All-Star 25, CS First Stage 63, CS Final Stage 102, Japan Series 75, Asia Series 9, Climax Series 2),
and the remaining 11,028 games matched the official annual stats for 156 team-years × 6 items. When run on real data, compare against these counts.
Contamination is also caught by the check against known game counts (below), so the pipeline stops before measuring if the check fails (`--strict`).

When a new notation is found, add a case to `blueprobe/tests/cases/npb_score_text.jsonl` before widening the regex.

#### Confirmation status by year

The method of confirmation was "reading the rendered result with WebFetch", not the raw DOM.
The raw DOM is cached in `data/raw/npb_calendar/` during the first bulk fetch, then summarized into `cycles/c001-chunichi/outputs/observed.md` by the pipeline's `inspect` step (no network access).

| Year | Page checked | Observed facts | Unconfirmed |
|---|---|---|---|
| 2012 | `calendar/index_04.html` | March–April are on one page. Game links are of the form `s2012040100187.html`. Text is `巨 4 - 2 ヤ`. Cancellations are `ヤ * - * 神` | Parent elements in the DOM, May–November |
| 2012 | `calendar/index_11.html` | The Japan Series and Asia Series appear in the form `日本シリーズ[日 2 - 10 巨]` | Whether there are official game links |
| 2012 | `games/schedule_03,04_detail.html` | 404 | — |
| 2013 | None | — | Everything |
| 2014–2019, 2021–2023 | `calendar/index_06.html` for each year | The page exists. All Chunichi game links are of the form `/bis/{year}/games/s{year}{MMDD}{5 digits}.html`, with text `{abbr} {runs} - {runs} {abbr}`. Interleague games (西, ロ, ソ, 楽, 日, オ) use the same form | Parent elements in the DOM, months other than June |
| 2020 | `calendar/index_07.html` | Same form as above. Links to monthly pages exist only for June–November, not March–May (opening postponed) | Parent elements in the DOM |
| 2024 | `calendar/index_04.html` | Game links are of the form `s2024040201097.html`. From `中 4 - 3 巨` (Vantelin Dome) and `広 0 - 1 中` (Mazda), the first team was confirmed as home | Parent elements in the DOM |
| 2024 | `calendar/index_10.html` | Official games have links. CS appears as `CS ファーストS[神 1 - 3 デ]` and the Japan Series as `日本シリーズ[デ 3 - 5 ソ]`, without official game links | hrefs on the CS and Japan Series side |
| 2024 | `games/schedule_04_detail.html` | Ties are `2 - 2`, cancellations `中止`. Score links are `/scores/2024/0402/d-g-01/` | — |
| 2025 | `calendar/index_06.html` | Same form as above | Parent elements in the DOM, months other than June |

The 2014–2025 checks were done on 2026-10-03, one page per year.

Dates are taken from the game link URL (`s{year}{MMDD}…`). In WebFetch's summaries, there were cases where the calendar date and the URL date disagreed (June 2023). Dates are not inferred from cell position.

#### Expected game counts (known values for judging without querying npb.jp)

Official games per team. Cancelled games are made up, so if nothing is missed every team matches this value.
`npb_calendar.check()` checks against this table, and the `observe` and `inspect` steps display and record it.

| Year | Games |
|---|---|
| 2012–2014 | 144 |
| 2015–2019 | 143 |
| 2020 | 120 (shortened season due to the postponed opening; the Central League held no CS) |
| 2021–2025 | 143 |

#### Origin of test fixtures

`blueprobe/tests/fixtures/npb_calendar_sample.html` was **synthesized** from the WebFetch observations above (April and October 2024); it is not raw HTML.
Once raw HTML is fetched, add one page per representative month to the fixtures and move structural checks there (markdown: DOM_FIRST_WITH_THIN_CORPUS).

#### Record contract (observed and derived values)

Each line of `games.jsonl` holds the source text and the result of reading it side by side.

| Kind | Column | Contents |
|---|---|---|
| Observed | `raw_text` | The link text itself (before normalization) |
| Observed | `href`, `source_url` | The game link and the page it appeared on |
| Derived | `key` | Game ID (from the URL) |
| Derived | `date` | Date (from the game ID, not from cell position) |
| Derived | `home`, `away`, `hs`, `as` | Abbreviations and runs as read |
| Derived | `normalized` | Whether normalization changed the text (comparable with `raw_text`) |

The normalization (NUL → U+FFFD, NFKC, collapsing whitespace) is recorded in the dataset's `.manifest.json`.

## npb_game_linescore

### npb_game_linescore: per-game line scores (R H E)

#### Source

The game links in the schedule (`npb_calendar`) observations, `https://npb.jp/bis/{year}/games/s{game ID}.html`. One page per game. Only team records are read (policy of not reading individual records).

#### Confirmed shape

One 2024 game was checked with WebFetch (2026-10-05). The line score has 2 rows (visitor, home); two-character team names are written with a space between (`中 日`), and Giants is `読売` (Yomiuri). The last 3 cells are R (runs), H (hits), E (errors). Errors per inning, or which player made them, are not on the page.

#### Volume and fetching

About 860 pages per year. At 3-second intervals per page, about 45 minutes. All 14 years would be about 12,000 pages and about 10 hours, so as decided with the user, only 2025 is fetched first (`linescore_years` in `pipeline.toml`). Years are expanded after the shape and cross-checks pass.

#### First fetch (2026-10-05, 2025, 858 pages)

- The 858 pages were fetched once and saved (858 HTTP requests; after that, reread from the saved pages)
- Only 84 games were readable. In addition, player stat rows (pitcher name rows, etc.) were put into unknown en masse as "line-score-shaped but with an unknown team name" (32,370)
- Player rows are not read by policy, so it was fixed not to put them into unknown either. For unreadable pages, only the position of the team name cell and the number of cells per row are kept in counts to check the shape

#### Rereads (from saved pages, without going to the source)

| Run | Games read | Clue | Fix |
|---|---|---|---|
| 1 | 84 | 32,370 player rows in unknown | Don't read or keep player rows |
| 2 | 84 | 404 pages with one team name row, 370 with none | Keep the leading name of line-score-shaped rows as candidates |
| 3 | 84 | 北海道日本ハム, 千葉ロッテ, 埼玉西武, 広島東洋, 東京ヤクルト | Add as observed official names |
| 4 | 460 | 東北楽天, 横浜DeNA, 福岡ソフトバンク | Add likewise |
| 5 | **858 (all games)** | 0 unknown | Switch to `--strict` and go to measure |

In line scores, team names were written as abbreviations with a space between for two-character teams (`中日`, `読売`, `阪神`), and as official names for the others (`広島東洋`, `横浜DeNA`, etc.).

#### Parsing contract

1. Rows whose last 3 cells are integers are treated as line score rows, and the team name in the first cell (spaces removed) is compared by full match with known notations (`読売` is the Giants)
2. Player rows (pitching and batting stats) are not read, and are put in neither unknown nor counts (individual records are not handled). For unreadable pages, only shape clues (position of the team name cell, number of cells per row) are kept in counts
3. If a page doesn't have exactly 2 rows (2 teams) starting with a team name and ending with R, H, E, that page isn't read
4. Cross-check (to be done in SakAnalytics): R must match the runs in the schedule observations

#### Handling in the pipeline

Initially the shape was checked with `preview_linescore` (without `--strict`); once all games were readable it switched to `inspect_linescore` (`--strict`) and passed to `linescore_join`.

## npb_schedule_current

### npb_schedule_current: this season's schedule and results (season in progress)

#### Source

`https://npb.jp/games/{year}/schedule_{month}_detail.html` (March–November). 1 page = 1 month, games of all 12 teams.

Past years' schedules (`npb_calendar`, `/bis/{year}/calendar/index_{month}.html`) haven't been created yet for this season. For 2026 all 9 pages were 404 (pipeline run on 2026-10-06).

#### Confirmed shape

September 2026 was checked with WebFetch (2026-10-06). WebFetch converts the page to prose, so the tag order isn't visible. What was visible:

- 1 game = `巨人 [4 - 3](https://npb.jp/scores/2026/0901/g-db-20/) DeNA`. The link text is only the score
- Link target `/scores/{year}/{MMDD}/{home}-{visitor}-{number}/`. The first code matched the team written first (home) (all 6 games)
- Codes: g, s, db, d, t, c (Central), h, f, b, e, l, m (Pacific). The same codes as `npb_calendar`'s records

Teams are read from the URL codes, not from the team names in the text. The record shape (other than key) is the same as `npb_calendar`, so SakAnalytics can read the two joined (list both in `--games`; it stops if the same key appears).

#### Not accepted

| Category | Contents |
|---|---|
| `scheduled:<month>` | A game link without a result (no digits, or `- （球場）18:00` "- (stadium) 18:00") |
| `cancelled` | `中止` (cancelled), `ノーゲーム` (no game) |
| `non_regular` | Score form but not a game link |
| `non_regular:オールスター` | Code is cl or pl (All-Star) |
| unknown | Unknown team codes, or digits that aren't in score form (in-progress scores, etc.) |

Whether CS and the Japan Series appear in the same link form is unconfirmed. `check()` returns ok=False if a team has more than 143 games, a team has 2 games on the same day, or a pairing exceeds the official count (25 within a league, 3 interleague). Since the season is in progress, falling short of 143 is normal.

##### Notations seen on real pages (preview_2026, 2026-10-06)

First preview: 9 pages, 854 games accepted, 41 cancelled, 20 unknown. The 12 teams' game counts were 140–143 (7 teams had finished 143). Chunichi was 60–81–2 (wins–losses–ties), matching the external report (C26).
The 20 unknowns were of two forms (added as observed notations, then switched to `--strict`):

- Games before results: link text of the form `- （ZOZOマリン）18:00` (with spaces and line breaks) → `scheduled:<month>`
- All-Star: link target codes `cl-pl` and `pl-cl` → `non_regular:オールスター`

#### Usage commitments

- Used only for the 2026 provisional figures (R74). Not included in the main body (2013–2025)
- R18: brought into the main body after all teams finish 143 games. At that time, a person checks the pages after the official games (CS may appear)
- For pages of a season in progress, QueRyu checks for updates (If-Modified-Since). Provenance stays in the ledger (`outputs/fetched/npb_schedule_current.jsonl`)
- First check the shape with preview (without `--strict`). Switch to `--strict` after seeing the real pages' notation

## npb_team_batting

### npb_team_batting: team batting stats

#### Source

`https://npb.jp/bis/{year}/stats/tmb_c.html` (Central League), `tmb_p.html` (Pacific League). 1 page = 1 year, 1 league, 6 teams. 28 pages for 2012–2025.

#### Confirmed shape

First, the headings and one row were checked with WebFetch (2026-10-04). WebFetch converts the page to prose, so spaces inside cells weren't visible.
Then, checking the actually fetched pages (28 pages, 2012–2025) with `--strict` showed that **2012–2024 headings had spaces inside words** (`打 率`, `試 合`). 2025 has none.
Because of this, the 2012–2024 tables couldn't be read and it stopped before measuring. Headings were fixed to be compared after removing spaces.
The second check after the fix showed that **in 2012–2024, two-character team names are also written with a space between the characters** (`中 日`, `巨 人`, `広 島`, `阪 神`, `楽 天`, `西 武`).
Names of 3 or more characters (`ヤクルト`, `DeNA`, `ソフトバンク`, etc.) have no space. For team names, only the form of two characters with one space between is closed up when reading.

| Year | League | Headings | Difference |
|---|---|---|---|
| 2012 | Pacific | チーム, 打率, 試合, 打席, 打数, 得点, 安打, 二塁打, 三塁打, 本塁打, 塁打, 打点, 盗塁, 盗塁刺, 犠打, 犠飛, 四球, 故意四, 死球, 三振, 併殺打, 長打率, 出塁率 | `故意四` (intentional walks) |
| 2018 | Central | Same as above | `故意四` |
| 2024 | Central | Same as above | `故意四球` |

Team names use the same notation as `npb_calendar.TEAM_NAME` (`中日`, `DeNA`, `ロッテ`, etc.).

#### Parsing contract

1. The row whose first cell is `チーム` (team) is the heading row. Headings are normalized, spaces inside words removed, then compared by full match with known names. Alternative notations (`故意四球` / `故意四`) map to the same column
2. Rows with the same number of cells as the headings are read as one team each. Team names must fully match a known notation. Only the two-characters-with-a-space form (`中 日`) is closed up before comparison. Values must fully match an integer (0–99999) or a rate (the `.256` form)
3. Unknown headings, unknown team names, teams from the other league, and values of the wrong shape go into `unknown`. If there is an unknown heading, that table isn't read (column positions aren't guessed)
4. Cross-check (SakAnalytics' `batting_join`): games and runs must match the calendar-derived values, and recomputed batting average, slugging, and on-base percentage must match the page's values at the displayed digits. Stops if they don't match

#### Handling data

Source pages and per-team-per-year observations (at-bats, home runs, etc.) are kept only in `data/`, not in git.
`outputs/season.jsonl` contains only rates computed here (`bat_*`) and differences from other teams' mean in the same year and league (`bat_d_*`).

## npb_team_fielding

### npb_team_fielding: team fielding stats

#### Source

`https://npb.jp/bis/{year}/stats/tmf_c.html` (Central League), `tmf_p.html` (Pacific League). 1 page = 1 year, 1 league, 6 teams. 28 pages for 2012–2025. Team records (within the policy of not using individual records).

#### Confirmed shape

The 2025 and 2018 Central League pages were checked with WebFetch (2026-10-05). WebFetch converts the page to prose, so spaces and line breaks inside cells aren't visible accurately.

| Heading | Column |
|---|---|
| チーム (team) | (team name) |
| 守備率 (fielding pct) | `fpct` |
| 試合 (games) | `g` |
| 守備機会 (total chances) | `tc` |
| 刺殺 (putouts) | `po` |
| 補殺 (assists) | `a` |
| 失策 (errors) | `e` |
| 併殺 (double plays; spans 2 columns, lower row `参加` "participated" and `球団` "team") | `dp_part`, `dp` |
| 捕逸 (passed balls) | `pb` |

In 2018, as with batting, there are spaces inside heading words and two-character team names (`失 策`, `中 日`).

##### Other notations seen on real pages (preview_fielding, all 28 pages)

In the first preview, the table couldn't be read on any of the 28 pages, and it stopped on unknown notations (it didn't silently skip them):

- 2012–2024: `守機備会` (a cell with `守備／機会` set in two lines reads in this order once spaces are removed) → mapped to `tc`
- 2025: `併殺・参加`, `併殺・球団` (separate cells rather than a spanning heading) → mapped to `dp_part`, `dp`
- The 2012–2024 `併殺` (a heading spanning 2 columns plus a lower row) was readable from the first run

#### Parsing contract

Same as batting ([npb_team_batting](#npb_team_batting)). In addition, if a heading spans 2 or more columns horizontally, the next row is read as the lower headings and compared by the name joined after the parent's name (`併殺参加`). If the lower row can't be read, it goes into unknown and column positions aren't guessed.

#### Handling in the pipeline

Initially the shape was checked with `preview_fielding` (without `--strict`). In the second run, all 12 teams × 14 years (2012–2025) were readable and unknown notations reached 0, so it switched to `inspect_fielding` (`--strict`) and passes to SakAnalytics' `fielding_join`. Cross-check: games match the calendar-derived values, total chances = putouts + assists + errors, and recomputed fielding pct matches the page's value at the displayed digits. Stops if they don't match.

`outputs/season.jsonl` contains only rates (`fld_fpct`, `fld_e_g`, `fld_dp_g`, `fld_pb_g`, `fld_a_po`) and differences from other teams (`fld_d_*`), not the raw counts.
