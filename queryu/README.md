# QueRyu

🌐 [GitHub Pages](https://myon-bioinformatics.github.io/QueRyu/) · 🏠 [Portfolio](https://myon-bioinformatics.github.io/)

<p align="center">
  <img src="https://myon-bioinformatics.github.io/QueRyu/icon.png" alt="QueRyu icon" width="160" />
</p>

[Icon](https://myon-bioinformatics.github.io/QueRyu/icon.png) · [Favicon](https://myon-bioinformatics.github.io/QueRyu/favicon.png)

> Reproducible fetching builds reliable understanding.
>
> Polite web fetching with conditional-GET caching and provenance for building NPB baseball observation datasets (split out from Aoi/queryu).

![QueRyu](https://github.com/myon-bioinformatics/Aoi/raw/main/docs/images/queryu.webp)

*Concept image (a figure for sharing the idea; not the actual data or HTML structure)*

## Role in Aoi

**Fetching, caching, provenance and query-language execution.**

| Challenges | Approach | Outcomes & value |
|---|---|---|
| Choosing data sources is hard | 1. Cache and verify | Reproducible data |
| It is unclear when and where data came from | 2. Record provenance for every fetch | A clear fetch history |
| Large amounts of data are hard to manage | 3. Build observation datasets | Easy comparison and analysis |

Topics: datasets, fetch support, Cypher, SPARQL, automation

## グラフのクエリ言語（Cypher / SPARQL）

**QueRyuは問い合わせの生成・発行・取得を担当する。** グラフそのものの構築、部分抽出、回転、マスク、意地悪テスト、可視化は
[ONTO `knowledgegraph.py`](https://github.com/myon-bioinformatics/ONTO/blob/main/ontolib/knowledgegraph.py) を正本とする。
RDFの語彙・主語述語目的語・型付きリテラルの解釈はONTOの `ontology.py` が担当する。
汎用の期待リンクの欠落検査は [親の `tools/mottainai.py`](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/tools/mottainai.py) に集約した。

`queryulib/graph_query.py` は、既存のNeo4j/ArcadeDB用パラメータ付きCypherを生成し、明示された接続先で実行できる。
読み書きする値はRDFのN3字句文字列のままで、正規化・推論は行わない。保存先のスコープをクエリ文字列へ埋め込まず、
`$scope` と `$rows` をバインドする。SPARQL SELECTの評価も `sparql_select(graph, query)` で委譲できる。
標準ライブラリのみでCypherを**生成**でき、Neo4jへの接続には既存のオプション依存 `neo4j`、
SPARQLにはRDFを渡す呼び出し側の `rdflib` が必要。新しい常時依存やDBの自動起動はない。

```sh
# 生成のみ：ネットワーク無し
python -S queryu.py graph-query read example
printf '%s\n' '[{"subject":"<urn:s>","predicate":"<urn:p>","object":"<urn:o>"}]' | python -S queryu.py graph-query write example --rows -
python -S -m unittest discover -s tests -p 'test_graph_query.py'
```

```python
from queryulib import graph_query
statement, parameters = graph_query.cypher('scope', rows=None)
# graph_query.execute('neo4j', 'scope')  # 明示設定したDBに接続
# graph_query.sparql_select(rdf_graph, 'SELECT ?s WHERE { ?s ?p ?o }')
```

## 📦 汎用バイト列の取得・格納（PDB/mmCIFなど）

**QueRyuが取得・原本保存・SHA-256照合・取得履歴を担当**します。
新しい `PoliteFetcher.get_bytes()` と `Cache.put_bytes()` は、既存の
キャッシュ優先・条件付きGET・オフライン復元を再利用し、UTF-8への
暗黙変換を行いません。

```sh
python -S queryu.py blob https://files.rcsb.org/download/1CRN.cif --key pdb:1CRN:cif --group rcsb --cache .cache/queryu --out input.cif --media-type chemical/x-cif
```

分子構造の解析はSSIS、実験実行はNagoyActionに委譲します。
**CCCC（CaChereCyCle）は任意の公開用資産ストア**であり、
HTTPの取得・来歴管理を置き換えません。公開可能な小さな資産だけを
明示的に移すため、QueRyuからCCCCへの実行時依存は増やしていません。
[バイナリ取得・保存契約とテスト](docs/binary-acquisition.md)。

## 📬 仕事・結果の永続キュー

`queryulib/task_queue.py` provides a standalone, stdlib-only SQLite queue
for local task descriptors, priority/FIFO, claim leases, result receipts
and attempt history. QueRyu can use it independently; NagoyAction can
consume the same contract as an optional execution coordinator. No mandatory
cross-import or duplicate queue store. Native in-memory queues remain suitable
for short-lived work. The root `queryu.py` single-file contract is unchanged.

```python
from queryulib.task_queue import TaskQueue

queue = TaskQueue("work.db")
queue.enqueue("task-1", {"source": "verified-input-reference"}, priority=2)
for item in queue.claim("worker-1", lease_seconds=300):
    # The application (or NagoyAction) executes and verifies the task.
    # Record the actual outcome, never infer success from byte acquisition.
    # queue.finish(item["task_id"], item["token"], state="succeeded", result=receipt)
    pass
```

For dependent steps, enqueue the prerequisite first, then use
`queue.enqueue("next-step", {"source": "validated-result"}, depends_on=["task-1"])`.
Prerequisite IDs are immutable (up to 64 distinct existing IDs); self, unknown,
and changed dependencies are rejected. This creation-order rule precludes
cycles. Priority/FIFO applies only to pending tasks whose prerequisites have
all succeeded. The claim transaction checks eligibility atomically; failure,
interruption, cancellation, and leased prerequisites block subsequent claims.
`queue.dependencies("next-step")` returns current prerequisite IDs and states,
without payloads or tokens. Blocked tasks remain pending and may be cancelled
explicitly; no failure propagation or automatic retry occurs. Retry of a
prerequisite releases waiting tasks only after success. This is claim ordering,
not serialization of independent workers or external execution.

Version-1 local queue databases migrate transactionally to version 2 with
their tasks, receipts and live leases unchanged and no initial prerequisites.
Stop old workers before migration and use the updated provider; the version-1
reader rejects newer schemas, and a database guard rejects stale workers
that attempt to lease a blocked task. Keep the database private, including
task identity names.

Use a dedicated local SQLite file, not a shared network filesystem or public
artifact. Each operation uses a short transaction and independent connection.
A live lease token fences stale workers; renew explicitly before expiry.
`recover_expired()` marks interrupted attempts without retrying; inspect
side effects, stop/verify the former worker and explicitly call
`retry(..., expected_attempt=N)` only when replay is safe. Failure and
interruption retain prior attempts. A lease is not process liveness or
exactly-once side-effect execution. A wall-clock jump can affect leases.
No arbitrary code/pickle, automatic retry, scheduling daemon, queue deletion,
network persistence or cross-host transport. JSON descriptors/receipts are
bounded to 1 MiB each; keep larger verified bytes in the existing Cache.
Protect the database and tokens using local filesystem permissions.

Run the offline tests with
`python -S -m unittest discover -s tests -p test_task_queue.py -v`.
See the parent RFP for hosted GitHub Actions vs local queue boundaries.

## Overview

Handles fetching and building observation datasets. It keeps the load on sources low and always records when, from where, and with which code each page was fetched.

- **Cache and provenance**: saves fetched pages and appends one provenance line per fetch (URL, time, SHA-256, ETag, code version). 304s and 404s are also kept as "checked" records.
- **Care for sources**: cache first, conditional GETs, serial requests, and a default 3-second interval. `--plan` estimates counts and waiting time without fetching.
- **Observation datasets**: builds one-record-per-line JSONL and a manifest from a source's pages (a [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) source).
- **Queries** (`queryulib/ask.py`): turns Japanese questions into a fixed type and answers from results PythDRagoras has already judged ([docs/ask.md](docs/ask.md)).

This repository was split out from the [Aoi](https://github.com/myon-bioinformatics/Aoi) subproject [`queryu/`](https://github.com/myon-bioinformatics/Aoi/tree/main/queryu) (see "Relationship with Aoi" below).

## Installation and usage

### Single-file entry (experimental)

`queryu.py` is itself the complete stdlib-only acquisition cache and bundle CLI. Copy or download this exact source file; there is no generation step. It supports `--help` and the offline cache API without a checkout. To execute dataset commands, place `blueprobe.py` and the required source package alongside it; for example, copy BlueProbe's `probelib/` for `--source probelib.npb_calendar`. The source must implement both `pages(scope)` and `parse(html, url)`; BlueProbe's parser-only `html_source` cannot enumerate acquisition pages. `share` and `post` are included; optional emoji naming lives only in `queryulib/emoji.py` and is unavailable in the isolated single-file copy. The default freeze-list path is beside the source file. A standalone copy does not install a uv tool or include source modules; update it by copying a reviewed source revision. The opt-in spell codec uses the checkout's locked `vendor/cacherecycle.py` and `vendor/cli_args.py`; ordinary cache and plain bundle operations need neither. 📜 TOON (`--format toon` on `share`, `post`, `ask`, `suggest`, `graph-query`; TOON wherever a hand-fed JSON is read) goes through Ironmate's locked `vendor/json_structure.py` and its codec `vendor/toon_format/`; JSON needs neither.

```bash
python -S queryu.py --help
```

To inspect a source without fetching, place `blueprobe.py` and your source module beside `queryu.py`, then use:

```bash
python -S queryu.py --source your_source --years 2024 \
  --cache ./cache --plan --offline
```

Replace `your_source` with the qualified name of an available acquisition source module (e.g. `probelib.npb_calendar`). The command reports cache counts and missing pages; it does not fetch or create a dataset. Without BlueProbe the command exits 2 with a placement hint. Actual extraction and fetching need the corresponding source component and, when building a dataset, `--out`.

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/). `queryu.py` has no runtime dependencies. `queryulib/suggest.py`'s SVD index (float/binary modes) uses NumPy from the locked `suggest` group (`uv sync --group suggest`); lexical mode and the CLI stay standard-library only.
Extraction (`blueprobe`, `probelib.npb_calendar`, `probelib.npb_team_annual`) checks out [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) and passes it on `PYTHONPATH`. Aoi's `blueprobe/` is not used. QueRyu never looks for a sibling directory itself; inside Aoi, `python aoi.py queryu …` (or `import aoi`) puts Aoi's `blueprobe/` on the path.

```bash
git clone https://github.com/myon-bioinformatics/QueRyu.git
git clone https://github.com/myon-bioinformatics/BlueProbe.git
cd QueRyu
uv sync
PYTHONPATH=../BlueProbe uv run python queryu.py --help
```

With OLNM, keep the same explicit BlueProbe dependency (no automatic sibling discovery).
From the directory containing the trusted QueRyu and BlueProbe checkouts:

```bash
OLNM_CHECKOUTS="$PWD" PYTHONPATH="$PWD/BlueProbe" olnm queryu --source probelib.npb_calendar --years 2024 --cache ./cache --plan --offline
```

The main arguments of `queryu.py` are `--source`, `--years`, `--cache`, `--out`, `--wait`, `--offline`, `--plan`, and `--freeze`.

- `--cache` is optional. Without it, fetched pages are used for that run only and nothing is written (`--offline` needs `--cache`). The cache location is the caller's choice (Aoi's pipeline passes `data/raw/<source>`).
- `--month-key` takes a template that needs no shell quotes, such as `YYYY_MM` (YYYY = 4-digit year, MM = 2-digit month), or a regex with named `year` / `month` groups.

`queryulib/ask.py` takes the question as plain words, with no quotes, in any order with the options. Without a question it reads one question per line from standard input (a pipe or a FIFO) and answers them in order (`--json`: one JSON object per line). `--query -` reads the Query JSON from standard input.

```bash
python queryu.py ask P1 の判例は？ --results out
mkfifo q && python queryu.py ask --results out --format json < q &   # then: echo "P1 の判例は？" > q
``` An example of building a dataset is under "Datasets" below.

## Layout

| File | Contents |
|---|---|
| `queryu.py` | The main entry point (stdlib only). `Cache` (storage and provenance), `PoliteFetcher` (low-load fetching), `build()` (observation datasets), and the tools 🗃️ `share` · 📦 `blob` · 🧹 `post` (`python queryu.py <tool> …`, `queryu.<tool>.…()` from Python; its `sort_table` / `filter_table` / `arrange_table` · `arrange_text` · `repeat_text` sort, filter, put named rows in an asked order and open `( … )*N` repeats, e.g. a song's parts in playing order). `ask`, `suggest`, `graph-query` and `emoji` delegate lazily to specialists in a full checkout; this is the sole CLI entry |
| `queryulib/` | Sub-feature modules: `graph_query.py` (Cypher / SPARQL), `ask.py` (queries), `suggest.py` (proposition ID candidates for confirmation), `bank.py` (list of registered questions), `emoji.py` (optional CLDR/npm Unicode names) |
| `frozen_seasons.toon` | 📜 Manual freeze list of seasons that are not rechecked (TOON; `--frozen` also reads JSON) |
| `docs/ask.md` | Query spec |
| `tests/` | pytest, one file per purpose: `test_queryu.py` (📥 fetch, `--plan`, freeze, single file) · `test_queryu_cache.py` (🗃️ cache, `share`, urllib) · `test_queryu_ask.py` (`queryulib/ask.py`, `suggest.py`) · `test_queryu_emoji.py` (😀) · `test_queryu_post.py` (🧹) · `test_fleet.py` (🌐 shared checks through `vendor/fleet_check.py`: 🔒 lock, 📌 parent pins, ⏱️ benchmark guard, 🧾 CI receipts) · layout guards |

## Care for sources

- Pages already fetched are not refetched. For this year onward, years not on the freeze list are checked for updates. A conditional GET is used if a saved `Last-Modified` / `ETag` exists, otherwise an unconditional GET
- For calendar pages whose key is `year_month`, months after the run date are not fetched. Non-month keys such as `year_league` are used as-is
- To remove a season from rechecking, add it to `frozen_seasons.toon` with `--freeze YEAR`. The year is an integer from 1900 to 2100. Invalid input or a missing `--out` does not rewrite the freeze list. Finished years are not added by guessing from the date
- Nonexistent pages (404) are also recorded as "empty". In years subject to rechecking, 404s are rechecked too; frozen years are not refetched
- Serial, with a default 3-second interval. `--wait` is a finite number of seconds, 0 or more. 5xx responses are not saved
- `--offline` never goes to the network (it stops at pages not in the cache)
- `--plan` never goes to the network. It only counts cache provenance

### Observation (`--plan` counts)

| Label | What it counts |
|---|---|
| キャッシュ済み（再確認しない） (cached, not rechecked) | Has provenance, and that year is not subject to rechecking |
| 条件付きGET (conditional GET) | Provenance subject to rechecking has a non-empty `ETag` or `Last-Modified` |
| 再確認（条件なし） (recheck, unconditional) | Provenance subject to rechecking has neither update-check header |
| 新規 (new) | No provenance |
| 未来の月（取得しない） (future month, not fetched) | A `year_month` key for a month after the run date |
| オフラインで不足するページ (pages missing offline) | With `--offline --plan`, the number of pages without provenance |

The freeze list starts empty (`queryu/frozen_seasons.toon`).

### Interpretation (waiting time)

The online estimate is interval × max(0, conditional GET + recheck (unconditional) + new − 1) seconds. This comes from the fetch procedure, which does not wait before the first request. What is counted is the waiting time from adding those intervals.

`--offline --plan` uses saved pages even for years subject to rechecking, so the HTTP count is 0 and the waiting time is 0 seconds. "New" is the number of missing pages, not a claim that they will be fetched offline. Since it counts only provenance without validating bodies, the plan does not guarantee the cached bodies are sound.

## Provenance

One line per fetch is appended to the cache's `manifest.jsonl`. 304 (not modified) is also kept as a "checked" record.

```text
key, url, group, status, file, sha256, bytes, fetched_at, last_modified, etag, code_version
```

`code_version` is the git commit. If it can't be measured it stays `null` (not filled in by guessing).

## Datasets

`data/observations/<source>/<entity>.jsonl` (one record per line, unique by `key`) and the adjacent `.manifest.json` (source, range, normalization details, count not adopted, count unknown, SHA-256, code version).
Because it contains raw observations, `data/` is not committed to git.

```bash
PYTHONPATH=../BlueProbe uv run python queryu.py --source probelib.npb_calendar --years 2012-2025 \
  --cache data/raw/npb_calendar --out data/observations/npb_calendar/games.jsonl [--offline]
```

When running from Aoi's root, use `uv run python queryu/queryu.py ...`.

## Verifying saved bodies and history

The new `Cache.put()` saves bodies to `blobs/<sha256>.html.gz`. Identical bodies are
shared, but the per-fetch manifest line (URL, time, ETag, etc.) is kept every time.
After a temporary file is complete, it is published without overwriting an existing file, and then provenance is appended.
Updating the same key keeps the bodies earlier lines point to. Keys are not used as file names.
If an existing blob is corrupt, it is not repaired by re-saving; it stops with an error.
Automatic deletion, retention periods, and bulk migration of existing caches are not implemented.
Blobs left without provenance by an interruption are not deleted automatically either.

`Cache.body_bytes(entry)` checks the gzip-decompressed **original saved bytes** against both the
`sha256` and `bytes` already in the provenance. `Cache.body(entry)` then strictly decodes
UTF-8. Verification failures are not hidden by refetching, and it never goes to the network.
Absolute paths, parent-directory references, and symlinks outside the cache are rejected.
This is not a signature or authenticity guarantee against an attacker who can rewrite both files and provenance.

Old-format `<key>.html.gz` files and manifests are unchanged. Lines with a saved hash and length
that match the current body can be read as-is. Lines without, or with invalid, hash/length are explicitly rejected.
No new hash is created at read time to promote a line to "verified". Past bodies already overwritten under the
old scheme cannot be restored, and the corresponding old lines may fail verification.
Saves after the new scheme was introduced do not overwrite old files either. To use history, choose that fetch's
manifest line and pass it to `body()` or `snapshot()`.

`Cache.snapshot(entry)` converts to `html-snapshot/1` after verifying the original bytes.
`response_sha256` is the hash of the saved original bytes, and `content_sha256` the hash of the decoded HTML
re-encoded as UTF-8. Strict UTF-8 decoding is lossless, so both fields reuse the digest already verified by
`body_bytes()`; their meanings remain distinct.
The original `url` and `fetched_at` are carried over; if the fetch time is unknown it stays `null`.
The whole original line, including custom fields, is saved in `cache_entry` and not confused with filled-in provenance.
This alone does not prove the truth of the URL or fetch time, or the authenticity of the HTTP response.

Responsibilities: fetching, saved bodies, verification, and history are QueRyu's; extracting HTML structure and reading observed values are
[BlueProbe](https://github.com/myon-bioinformatics/BlueProbe)'s; aggregation and metric calculation are [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics)'s;
hypothesis evaluation is [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras)'s. Identity checks of the executor and source,
CI runners, and execution management of evidence are handled by [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction). This change adds no new runner or
execution attestation.

## Stdlib cache distribution

`queryu.py` is the single source of truth for `Cache`, `CacheIntegrityError`, SHA-256-verified gzip bodies, `html-snapshot/1`, and acquisition bundles. Run or copy the **same `queryu.py` source file** without a generated wrapper. The standalone cache uses only the standard library; no BlueProbe, NumPy, HTTP client or Aoi checkout is imported to read a snapshot.

`Cache` retains its existing optional git-version capture and timestamps. The internal `_Cache` variant retains `source_version=None` when provenance is unknown; no made-up version is inserted. The source tree continues to be imported into Aoi with non-squash subtree history. CaChereCyCle's independently pinned `cccc.py` (vendored as `vendor/cacherecycle.py`) owns spell/unspell and its store; it is not a replacement for acquisition receipts or verified saved HTML.

## Querying, handing over, and concurrently fetching the cache (`queryu.py share`)

A stdlib-only module on top of `queryu.Cache`. It hands fetched bodies, without refetching, to
the extraction side (BlueProbe, etc.), other checkouts, or other people.

- `query(cache, key=, url=, group=, status=, since=, until=, history=)`:
  filters manifest lines. `key` / `url` are globs (`cal:2024_*`), and `since` / `until`
  are a `fetched_at` range (inclusive at both ends). By default it returns the latest line per key. Combined with `until`
  it gives "the latest as of that time", and `history=True` returns the full fetch history.
- `export_bundle(cache, rows, path)` / `import_bundle(cache, path)`:
  packs verified gzip bodies and lines into a single `.tar` (`queryu-bundle/1`) for handover.
  - Bodies are verified on export. Existing files are not overwritten.
  - On import, every body's sha256 and byte count are re-verified. If there is any mismatch, path escape,
    or non-regular-file member, it fails without writing anything.
  - Existing blobs and lines with the same (key, sha256, fetched_at) are not added.
  - Imported lines keep their original provenance and carry `imported_from` (the bundle's SHA-256).
  - 📜 `spell=64|128|4096` (`--spell`): the same tar, deflated, as text (ふっかつのじゅもん: 64 hiragana, 128 kana + A–Z,
    4096 with kanji), to paste where only text goes. A small bundle's 10 KiB tar (mostly padding) is about 440 kanji.
    It is CaChereCyCle's `spell`, vendored (`vendor/cacherecycle.py`, `vendor.lock.json`); the bundle's SHA-256 is
    the tar's either way, and a spell that does not read back fails without writing anything. A kanji is 3 UTF-8 bytes:
    fewer characters, not fewer bytes.
- Generic archive and ephemeral compression are owned by [CaChereCyCle](https://github.com/myon-bioinformatics/CaChereCyCle): use its `archive_pack`, `archive_list`, `archive_get`, `temporary_compressed` and `temporary_tar`. QueRyu owns only acquisition receipts and `queryu-bundle/1`.
- `iter_snapshots(cache, rows)` / `aiter_snapshots(cache, rows, concurrency=4)`:
  supplies `html-snapshot/1` as a sync generator or an async iterator. The async version
  does verification and decompression in threads and keeps the input order.
- `fetch_many(cache, [(key, url, group), ...], client=, wait=3.0, max_hosts=4)`:
  fetches from several hosts concurrently.
  - Requests to the same host are sent one at a time in the given order, `wait` seconds apart,
    with the same care as `PoliteFetcher`.
  - Different hosts do not wait for each other.
  - 200 and 404 are saved with `Cache.put` (with provenance); other statuses are recorded without a body.
  - Exceptions are returned as `status: null` and `error`, and fetching from other hosts continues.
  - Writes to the manifest are done one at a time under a lock.

```bash
python queryu.py share --cache data/cache query --group npb_calendar --since 2026-01-01
python queryu.py share --cache data/cache export --key 'npb_calendar:2024_*' --out share.tar
python queryu.py share --cache other/cache import share.tar
python queryu.py share --cache data/cache export --key 'npb_calendar:2024_*' --out share.spell --spell 4096   # 📜
python queryu.py share --cache other/cache import share.spell --spell 4096
python queryu.py share --cache data/cache verify --group npb_calendar
python queryu.py share --cache data/cache --format toon query --group npb_calendar   # 📜 rows as one TOON table
python cccc.py archive pack data/ --out data.tar
python cccc.py archive list data.tar
python cccc.py archive get data.tar genome.fasta --out genome.fasta --max-bytes 1073741824
```

- `verify_cache(cache, entries=None)` / `verify`: for lines with a body (the full history by default), checks the gzip body against
  the recorded sha256 and byte count, and outputs `{"total", "verified", "corrupted", "errors"}` as JSON.
  `verify` accepts the same filters as query. The exit code is 0 if everything matches, 1 if there is even one mismatch,
  and 3 if there are no targets (with a note on stderr so a mistaken filter is noticed).

## 圧縮・可逆変換の使い分け

- [QueRyu](https://github.com/myon-bioinformatics/QueRyu): 取得・来歴・取得済み本文のSHA-256検証
- [CaChereCyCle (CCCC)](https://github.com/myon-bioinformatics/CaChereCyCle): 標準tar・一時DEFLATE・spell/unspell・公開資産ストア
- [TalkCompress](https://github.com/myon-bioinformatics/TalkCompress): 共有文法・変換手順・文字数/UTF-8/実トークン費用の比較
- [SciSeqInfSuites](https://github.com/myon-bioinformatics/SciSeqInfSuites): DNA/RNA/タンパク質の配列ビット詰め SQS1

- 通常tarは圧縮形式ではない。CCCCの archive_pack/list/get は標準tarの作成・一覧・個別抽出。来歴付き queryu-bundle/1 は share export/import。
- 一時的な計算データは temporary_compressed() で逐次DEFLATE。圧縮側・復元側とも既定8 MiBでRAMからファイルへ退避し、例外時も自動破棄。spool_limit=0 は初めからディスク、max_bytes は原本上限。
- restore() はSHA-256・長さ・zlib終端・余剰データを検査してから読み出し可能にする。size/sha256/compressed_size/restore/spell の初回アクセスで書き込みを終了する。
- CCCC spell は圧縮済みバイトを文字列へ変換する。現行CCCC APIは圧縮済みバイトと文字列を全量保持するため、巨大な呪文まで一定メモリではない。永続キャッシュ import_bundle() も全量保持が残る。同一tarバイトなら同じSHAだが created_at の異なるtarは別物。

## Ephemeral compressed cache (Python API)

Use CCCC's `temporary_compressed()` when data is produced or acquired during a calculation and does not need a persistent cache receipt. Write bytes as they arrive, or use `shutil.copyfileobj()` with a bounded buffer. No cache directory or manifest is created. Small compressed streams remain in RAM; the default 8 MiB spool threshold spills larger streams to a temporary file. Set `spool_limit=0` for disk-backed storage from the start; `max_bytes` optionally caps the original uncompressed size. Both the compressed store and the verified restore close automatically even on exceptions.

```python
from cccc import temporary_compressed, temporary_tar

with temporary_compressed(max_bytes=1 << 30) as data:
    for _ in range(1000):
        data.write(b'ACGT\n')
    print(data.size, data.compressed_size, data.sha256)
    with data.restore() as raw:
        first_line = raw.readline()
    # CCCC's byte-oriented spell API.
    spell = data.spell(4096)
```

`restore()` stages and verifies the complete original byte stream (SHA-256, byte count, complete zlib stream, no trailing data) before returning a seekable stream, and may be called repeatedly. Reading metadata or calling `restore()` or `spell()` seals the writer. Use sequentially; do not write after sealing. `temporary_tar(source)` reuses the regular tar member writer and compresses the tar as it is written; use `payload.restore()` with `tarfile.open(fileobj=raw, mode='r:')`. No intermediate uncompressed archive is created during packing. The restore is itself spooled, not kept entirely in RAM. CCCC's existing byte API still materializes the compressed input and spell text; no streaming spell codec or new dependency is added. These are ephemeral workspaces, not persistent acquisition receipts or a new archive format.

## Tests

Historical measurements: [Latest-only query retention](#latest-only-query-retention).

Cycle data (`cycles/`), blueprobe fixtures, and `nagoyaction/inbox` stay in Aoi. Tests check out the latest main of Aoi and BlueProbe and pass them in. CI resolves main's SHA with `git ls-remote` at run time and writes the resolved SHA to the job summary. To reproduce an old run, specify the ref in workflow_dispatch.

```sh
git clone https://github.com/myon-bioinformatics/Aoi.git ../Aoi
git clone https://github.com/myon-bioinformatics/BlueProbe.git ../BlueProbe
AOI_ROOT=../Aoi PYTHONPATH=../BlueProbe uv run --locked pytest -q
```

CI runs the suite on Python 3.12 and 3.15. PRs limited to
mapped cache tests or emoji inputs run the affected tests. Shared code and
unmapped changes, pushes to `main`, and scheduled runs use the full suite.
The parity workflow compares emoji lookup and an offline cache snapshot
on Python 3.12–3.14 against Python 3.15 by SHA-256. Development and the main
suite follow the newest Python 3.x, which is also the recommended version.

### Optional cache test environment

`cache-test` installs the existing locked pytest and its dependencies, without
NumPy. It is an opt-in development profile for one test file,
`tests/test_queryu_cache.py`. It holds, unchanged and under the same test names,
the tests of the five files measured below (`test_cache_core`, `test_cache_snapshots`,
`test_queryu_cache_share`, `test_urllib_client`, `test_query_retention`) and the
query-retention benchmark check.

Together they cover the standalone cache, original-byte verification and immutable
history, bundle round trips and rejection of unsafe/tampered input, synchronous
and asynchronous snapshots, parallel fake-client fetching, and urllib behavior
against a temporary loopback HTTP server. They do not fetch live source pages.

The default `dev` group adds the `suggest` group (real NumPy, for the SVD
index). Do not run the full suite in this small environment: the suggest index
tests need NumPy and fail with a clear `ModuleNotFoundError` without it.

#### Run the focused tests

Use Python 3.12+ and uv. Prepare the same real Aoi and BlueProbe source checkouts
as for the full tests in the main README. These are still required by the
existing conftest and import-origin guards, even for these focused files. The
profile reduces installed Python packages, not the source checkouts.

From the QueRyu root, in a POSIX shell:

```sh
cache_env="$PWD/build/cache-test/.venv"
UV_PROJECT_ENVIRONMENT="$cache_env" uv sync --locked --only-group cache-test

AOI_ROOT="$(cd ../Aoi && pwd)" \
PYTHONPATH="$(cd ../BlueProbe && pwd)" \
UV_PROJECT_ENVIRONMENT="$cache_env" \
  uv run --locked --no-sync python -m pytest -q tests/test_queryu_cache.py
```

The separate directory is inside ignored `build/`; it does not replace the
ordinary `.venv`. `--only-group cache-test` selects the small locked group;
`--no-sync` prevents the later test invocation from silently installing the
default `dev` group again. Do not disable conftest or plugin autoloading, or add
ignore/skip flags to make a wider suite pass.

Verify the absence of NumPy, if needed:

```sh
UV_PROJECT_ENVIRONMENT="$cache_env" uv run --locked --no-sync python -c \
  'import importlib.util; assert importlib.util.find_spec("numpy") is None'
```

For the full suite, use the existing README command with no
`UV_PROJECT_ENVIRONMENT` override. Its default environment retains NumPy and all
existing numerical comparisons. Dependency changes should update the normal
lock once, then rerun both profiles; do not maintain a second requirements lock.

#### Local comparison on 2026-11-04

Fixed inputs:

- QueRyu main `ac6ceebab09be3b4225d39a4d741544fc9731eea`, plus this profile's
  metadata changes. Product/test/conftest files were identical in both modes.
- Aoi `157c67ce8b6f49008ad1063f1727f433d7ce4ab3`.
- BlueProbe `2ea993aaa1416ff9006eba4ebe2fed6d0b49668e`.
- Linux x86_64, CPython 3.15.1, uv 0.13.5; pytest 9.1.1 in both modes.
- Three pairs, each with a new venv and its own empty uv cache. Execution order:
  full/cache, cache/full, full/cache. No failed installation or test samples.

| Measurement | Default dev | cache-test |
| --- | ---: | ---: |
| Installed distributions | 6 | 5 |
| Venv regular-file bytes before tests | 63,005,411 | 6,616,901 |
| Cache regular-file bytes after install | 62,978,042 | 6,589,084 |
| Install seconds, trials 1/2/3 | 4.600 / 3.300 / 3.561 | 3.674 / 3.497 / 13.105 |
| Install median seconds | 3.561 | 3.674 |
| Test process seconds, trials 1/2/3 | 3.263 / 3.240 / 3.220 | 3.490 / 3.323 / 3.192 |
| Test process median seconds | 3.240 | 3.323 |

The smaller environment saved 56,388,510 logical bytes (about 89.5%) in this
measurement. **Neither installation nor test execution became faster by the
median.** These are small local samples, not CI timing or a general performance
claim. Only the first install pair favored the smaller environment. The final small
environment took 13.105 seconds to install and was not retried. All samples are retained in [the historical measurement receipt](#historical-measurement-receipt).

Counts are installed distributions, not the number of lock records. The full
Python 3.15 environment has NumPy 2.5.4 in addition to pytest 9.1.1, iniconfig
2.3.1, packaging 26.3, pluggy 1.7.0 and Pygments 2.21.0. The smaller environment
has exactly those five pytest distributions. All eight existing third-party
lock records, including both NumPy versions, platform markers, sources and wheel
hashes, are unchanged. Only the QueRyu group metadata was added.

The size measure sums ordinary files without following symlinks. It excludes
the shared Python runtime, stdlib, source checkouts and generated test outputs.
Venv/cache can share hardlinks and must not be summed as physical disk savings.
OS/CDN cache and host load were not controlled; an independent 6.48-second full
suite validation overlapped the beginning of the first full installation. Python/source acquisition and
initial lock preparation are outside install timing. Test time includes the uv
and pytest process startup. `PYTHONDONTWRITEBYTECODE=1` was identical in both
measured modes. The profile does not claim container-level security isolation,
CPU/RAM quotas, system-LAPACK removal, or whole-host resource savings.

#### Verification

- All 56 selected tests passed in all six environments: 336 executions, zero
  skips. Collection IDs, all setup/call/teardown outcomes, rootdir, configuration
  path and external-plugin lists matched. No external pytest plugins were loaded
  in either mode; autoloading was not disabled. The same read-only observer was
  added to both measurement commands.
- A fixed-time synthetic cache workload produced nine byte-identical files in
  every environment, including the tar bundle, original/imported manifests,
  compressed bodies and JSON snapshots/query/verification results. The workload
  patched only the clock for reproducibility, not production cache logic.
  The complete `output.json` SHA-256 is
  `169963de3062e3850aba6182ecbb8b3e647ea1af6e1ea26c30533182dbc11c92`.
- `uv pip check --offline` passed in all six environments. The installed
  name/version sets were inspected, including NumPy's absence in cache-test.
- The full default suite with `QUERYU_EXPECT_BACKEND=lapack` passed all 201 tests,
  including the real NumPy comparison tests. An earlier local run without that
  variable had 199 passed and the existing backend-lane assertion skipped; no
  test or skip condition was changed to obtain the later result. The final current-main result above includes #33's newly merged regression.
- A deliberate attempt to collect the NumPy comparison file in cache-test failed
  with exit 2 and `ModuleNotFoundError: No module named 'numpy'`, confirming the
  profile's boundary rather than silently skipping the comparison.
- Python 3.12.15 also passed all 56 focused tests in the cache-test venv.
- `uv lock --check --offline` and `git diff --check` passed.

No hosted CI execution, Python 3.11/3.13/3.14 run, other OS run, or forced-pure
full-suite run was performed for this change. Existing CI remains responsible
for the complete supported matrix. The profile does not certify the numerical
workloads or all of QueRyu with NumPy removed.

Initial lock preparation with `uv lock --offline` failed because the cache did
not contain the Python-3.11 NumPy metadata. A normal online `uv lock` succeeded
without changing any existing third-party lock entry. This preparation failure
is not counted as an environment-install sample.

An earlier pass on main `4c59cb00ca2ba898573e4af95bc4a63492aa5eb9` had 55
focused tests and 200 full-suite tests passing. PR #33 merged while that work
was in progress. This record supersedes it: the current-main command includes
`test_query_retention.py`, and all six environments were freshly re-created
and remeasured. No existing test was removed.

#### Historical measurement receipt

All original measurement values, record order, nulls and types are retained
in the TOON below. This is the historical 2026-11-04 measurement, not a new run.
[Original JSON](https://github.com/myon-bioinformatics/QueRyu/blob/f255eb357a7a86243e293cdce74876efd6ff3130/docs/nano-cache-measurement.json)
is preserved at the fixed source revision. The existing fleet test freezes the
receipt SHA-256 to detect accidental loss or alteration.

~~~toon
schema: queryu-cache-profile-measurement/1
platform: Linux-6.18.57-x86_64-with-glibc2.41
source_commits:
  QueRyu: ac6ceebab09be3b4225d39a4d741544fc9731eea
  Aoi: 157c67ce8b6f49008ad1063f1727f433d7ce4ab3
  BlueProbe: 2ea993aaa1416ff9006eba4ebe2fed6d0b49668e
python: Python 3.15.1
uv: uv 0.13.5 (x86_64-unknown-linux-gnu)
selected_tests[5]: tests/test_cache_core.py,tests/test_cache_snapshots.py,tests/test_queryu_cache_share.py,tests/test_urllib_client.py,tests/test_query_retention.py
pyproject_sha256: cdc473ddd5a4a6b088c45d433158af1d3699f0007e011346626679719a201176
lock_sha256: bab479f9880c72954feecc4ae1393acc745d63f72ad53cc185d0847680564595
all_observations_identical: true
all_output_hashes_identical: true
medians[2:]{install_seconds,test_process_seconds,venv_regular_file_bytes_before_tests,cache_regular_file_bytes_after_install}:
  full: 3.5614968720037723,3.2402676260026055,63005411,62978042
  nano: 3.673732460003521,3.3230228060056106,6616901,6589084
collection_ids[56]: "tests/test_cache_core.py::test_cache_core_runs_alone_and_rejects_tampering","tests/test_cache_snapshots.py::test_each_acquisition_keeps_its_own_body_and_manifest","tests/test_cache_snapshots.py::test_identical_bodies_deduplicate_without_deduplicating_acquisitions","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[sha256-None]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[sha256-]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[sha256-gggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[sha256-000000000000000000000000000000000000000000000000000000000000000]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[sha256-00000000000000000000000000000000000000000000000000000000000000000]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[sha256-123]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[bytes-None]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[bytes--1]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[bytes-True]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[bytes-False]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[bytes-3.0]","tests/test_cache_snapshots.py::test_malformed_recorded_metadata_is_rejected[bytes-3]","tests/test_cache_snapshots.py::test_missing_legacy_metadata_cannot_be_backfilled_from_body[sha256]","tests/test_cache_snapshots.py::test_missing_legacy_metadata_cannot_be_backfilled_from_body[bytes]","tests/test_cache_snapshots.py::test_raw_integrity_checked_before_utf8_decode[\\xff\\xff\\xff\\xff\\xff\\xff\\xff\\xff\\xff\\xff-sha256]","tests/test_cache_snapshots.py::test_raw_integrity_checked_before_utf8_decode[\\xff-bytes]","tests/test_cache_snapshots.py::test_corrupt_existing_blob_is_never_repaired_or_recorded","tests/test_cache_snapshots.py::test_atomic_publish_loser_verifies_winning_blob","tests/test_cache_snapshots.py::test_atomic_publish_rejects_corrupt_racing_blob","tests/test_cache_snapshots.py::test_failed_publish_cleans_temporary_without_acquisition","tests/test_cache_snapshots.py::test_valid_legacy_survives_new_put_without_migration","tests/test_cache_snapshots.py::test_overwritten_legacy_fails_offline_without_network","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[../outside.gz]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[sub/../../outside.gz]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[/tmp/outside.gz]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[C:\\\\outside.gz]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[a\\\\..\\\\outside.gz]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[.]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[None]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[4]","tests/test_cache_snapshots.py::test_unsafe_paths_are_rejected[a\\x00b]","tests/test_cache_snapshots.py::test_symlink_escape_rejected_on_read_and_publication","tests/test_cache_snapshots.py::test_snapshot_keeps_unicode_and_complete_detached_provenance","tests/test_cache_snapshots.py::test_snapshot_unknown_acquisition_metadata_stays_unknown","tests/test_cache_snapshots.py::test_verified_non_utf8_body_is_available_only_as_bytes","tests/test_cache_snapshots.py::test_existing_dangling_blob_is_not_repaired","tests/test_cache_snapshots.py::test_hash_and_length_collision_still_checks_actual_bytes","tests/test_queryu_cache_share.py::test_query_filters_latest_and_history","tests/test_queryu_cache_share.py::test_bundle_round_trip_and_idempotent_import","tests/test_queryu_cache_share.py::test_bundle_tampering_is_rejected","tests/test_queryu_cache_share.py::test_async_snapshots_keep_order","tests/test_queryu_cache_share.py::test_fetch_many_parallel_hosts_serial_within_host","tests/test_queryu_cache_share.py::test_bundle_rejects_unsafe_members","tests/test_queryu_cache_share.py::test_cli_query_export_import","tests/test_queryu_cache_share.py::test_verify_cache_clean_and_corrupted","tests/test_urllib_client.py::test_status_body_and_case_insensitive_headers","tests/test_urllib_client.py::test_304_404_and_5xx_are_responses_not_exceptions","tests/test_urllib_client.py::test_redirect_is_followed","tests/test_urllib_client.py::test_polite_fetcher_with_real_urllib_conditional_get_and_cache","tests/test_urllib_client.py::test_response_text_and_headers_mapping","tests/test_query_retention.py::QueryRetentionTests::test_latest_order_filters_and_history"
pytest_external_plugins: []
output_sha256:
  bundle.tar: fce96a6822135a6fc04ac3c45b7a3c0dce1c8b3da9ac8de84d9b266fd67958f3
  "cache/blobs/0e930c34fc8ed8f6adfab6ca883e2f133e79c1ba057017c6b996955a5105ef0a.html.gz": 73d8f12c8309b2b4bfd6e4d39c3155b8420a68d0f2c9658758400bddda45e68d
  "cache/blobs/7427f667658f019533eb7847125f49cf50ec7741a150b463cbecf3b138e5d890.html.gz": e885cc85f990cbdd3b2eded4cec57d5c9724554a1299dbf1c2580b11382d2c90
  "cache/blobs/e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855.html.gz": ac73670af3abed54ac6fb4695131f4099be9fbe39d6076c5d0264a6bbdae9d83
  "cache/manifest.jsonl": d3eb7da8c530bd12ad6420370f2cefac669068d59e1b2e537d9fc4442701b61e
  "imported/blobs/0e930c34fc8ed8f6adfab6ca883e2f133e79c1ba057017c6b996955a5105ef0a.html.gz": 73d8f12c8309b2b4bfd6e4d39c3155b8420a68d0f2c9658758400bddda45e68d
  "imported/blobs/e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855.html.gz": ac73670af3abed54ac6fb4695131f4099be9fbe39d6076c5d0264a6bbdae9d83
  "imported/manifest.jsonl": 98f0995351d1c62d117226403fd4bed333bb10711c557c74d534108a75cb31b5
  output.json: 169963de3062e3850aba6182ecbb8b3e647ea1af6e1ea26c30533182dbc11c92
samples[6]:
  - trial: 1
    mode: full
    sync_command[5]: uv,sync,"--locked","--python",python3.15
    install_seconds: 4.60037189200375
    install_exitcode: 0
    packages[6]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: numpy,2.5.4
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    venv_regular_file_bytes_before_tests: 63005411
    cache_regular_file_bytes_after_install: 62978042
    test_process_seconds: 3.2627498529982404
    test_exitcode: 0
    output_exitcode: 0
    pip_check_exitcode: 0
    collected_tests: 56
    passed_phase_reports: 168
    skipped_tests: 0
  - trial: 1
    mode: nano
    sync_command[7]: uv,sync,"--locked","--python",python3.15,"--only-group",cache-test
    install_seconds: 3.673732460003521
    install_exitcode: 0
    packages[5]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    venv_regular_file_bytes_before_tests: 6616901
    cache_regular_file_bytes_after_install: 6589084
    test_process_seconds: 3.4899082029951387
    test_exitcode: 0
    output_exitcode: 0
    pip_check_exitcode: 0
    collected_tests: 56
    passed_phase_reports: 168
    skipped_tests: 0
  - trial: 2
    mode: nano
    sync_command[7]: uv,sync,"--locked","--python",python3.15,"--only-group",cache-test
    install_seconds: 3.4973264139989624
    install_exitcode: 0
    packages[5]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    venv_regular_file_bytes_before_tests: 6616901
    cache_regular_file_bytes_after_install: 6589084
    test_process_seconds: 3.3230228060056106
    test_exitcode: 0
    output_exitcode: 0
    pip_check_exitcode: 0
    collected_tests: 56
    passed_phase_reports: 168
    skipped_tests: 0
  - trial: 2
    mode: full
    sync_command[5]: uv,sync,"--locked","--python",python3.15
    install_seconds: 3.300161440994998
    install_exitcode: 0
    packages[6]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: numpy,2.5.4
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    venv_regular_file_bytes_before_tests: 63005411
    cache_regular_file_bytes_after_install: 62978042
    test_process_seconds: 3.2402676260026055
    test_exitcode: 0
    output_exitcode: 0
    pip_check_exitcode: 0
    collected_tests: 56
    passed_phase_reports: 168
    skipped_tests: 0
  - trial: 3
    mode: full
    sync_command[5]: uv,sync,"--locked","--python",python3.15
    install_seconds: 3.5614968720037723
    install_exitcode: 0
    packages[6]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: numpy,2.5.4
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    venv_regular_file_bytes_before_tests: 63005411
    cache_regular_file_bytes_after_install: 62978042
    test_process_seconds: 3.2197293839999475
    test_exitcode: 0
    output_exitcode: 0
    pip_check_exitcode: 0
    collected_tests: 56
    passed_phase_reports: 168
    skipped_tests: 0
  - trial: 3
    mode: nano
    sync_command[7]: uv,sync,"--locked","--python",python3.15,"--only-group",cache-test
    install_seconds: 13.104550031996041
    install_exitcode: 0
    packages[5]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    venv_regular_file_bytes_before_tests: 6616901
    cache_regular_file_bytes_after_install: 6589084
    test_process_seconds: 3.192375231999904
    test_exitcode: 0
    output_exitcode: 0
    pip_check_exitcode: 0
    collected_tests: 56
    passed_phase_reports: 168
    skipped_tests: 0
measurement_notes[9]: fresh venv and separate empty uv cache per sample,Python and source acquisition excluded,shared Python/stdlib and symlink targets excluded from regular-file bytes,venv/cache hardlinks may share physical storage; do not sum sizes,OS/CDN cache and host load uncontrolled; an independent 6.48-second full-suite validation overlapped the beginning of the first full install,same final source and root pytest configuration in both modes,PYTHONDONTWRITEBYTECODE=1 in both modes,"all six install/test samples retained, including the 13.105-second final nano install; no retries",initial offline lock preparation failed for uncached Python-3.11 NumPy metadata; online lock preparation succeeded without third-party lock changes
superseded_pass:
  source_commits:
    QueRyu: 4c59cb00ca2ba898573e4af95bc4a63492aa5eb9
    Aoi: 157c67ce8b6f49008ad1063f1727f433d7ce4ab3
    BlueProbe: 2ea993aaa1416ff9006eba4ebe2fed6d0b49668e
  selected_test_count: 55
  fresh_environments: 6
  full_default_suite_passed: 200
  superseded_reason: PR #33 merged after the original baseline; reran on current main and included its new cache query retention regression. Timing comparisons above use only current-main samples.
~~~

### Latest-only query retention

Latest-only cache queries retain the last matching row and its manifest position
per key rather than every matching history row. Sorting final positions preserves
manifest order after filtering. `history=True` keeps the original full-history
behavior. No dependencies or API changes. Source manifests are still fully parsed
by `_rows`; this is not a streaming parser or a bound on total process memory.

Run `python -m pytest -q tests/test_queryu_cache.py tests/test_fleet.py`.
The current cache-query regression checks latest order, glob/status filtering,
body-only behavior and full history. Full pytest runs in CI.

The retired `scripts/benchmark_query_retention.py` re-executed old code via `exec(git show <old SHA>)`. It and its synthetic baseline fixture are no longer dependencies.
[Historical receipt](#query-retention-measurement-toon):
CPython 3.12.14/Linux, 100000 synthetic parsed rows / 100 keys, three traced runs:
query-only temporary peak baseline 806776/806688/806688 bytes, current
14040/8608/8608 bytes. Input rows and parsing allocations excluded. Unique-key workloads can pay for tuples
and sorting; no general speedup, build-time improvement or total-RSS reduction
is claimed.

#### Query retention measurement (TOON)

Original [JSON receipt](https://github.com/myon-bioinformatics/QueRyu/blob/0e6dbba24d0c53fcdc17d39f03c8751c5b27da6d/docs/query-retention-measurement.json); historical values, frozen by CI SHA-256.

```toon
baseline_sha: 4c59cb00ca2ba898573e4af95bc4a63492aa5eb9
python: "3.12.14 (main, Aug 25 2026, 14:00:49) [Clang 22.1.3 ]"
rows: 100000
keys: 100
peak_bytes:
  baseline[3]: 806776,806688,806688
  current[3]: 14040,8608,8608
scope: query temporary allocations; manifest parsing and source rows excluded
```

## Relationship with Aoi

A repository split out from [Aoi](https://github.com/myon-bioinformatics/Aoi)'s [`queryu/`](https://github.com/myon-bioinformatics/Aoi/tree/main/queryu). Its direct parent is Aoi, and differences from `queryu/` are checked on the Aoi side.
The first `main` (`35a08024dc0040566068ba513074e3d8326897d4`) is `queryu/` from Aoi `85243d6d1285e3bf4667e1447308543c7d648ab7`, split out with its history (tree `c995b928f46b297025d9cddaeee3df04b322405b`).
It is registered in Aoi's [`child-heads.json`](https://github.com/myon-bioinformatics/Aoi/blob/main/child-heads.json) (the full procedure is in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md)).

- Cycle data (`cycles/`), blueprobe fixtures, and `nagoyaction/inbox` stay in Aoi. Tests check out Aoi and pass `AOI_ROOT=<Aoi root>`
- Aoi's layout (`AOI_ROOT`, cycle names, `pipeline.toml`) is not resolved in QueRyu. Aoi's `aoi_paths.py` resolves it and passes `--results`, `--cycle-dir`, `--teams`, and `--month-key`. The team table and the range of annual pages also live in Aoi
- Syncing with Aoi: Aoi does `git subtree add` once to connect the histories, and after that syncs via subtree. No vendor lock is used between Aoi and QueRyu (that Aoi's `queryu/aoi_paths.py` is the same blob as the top-level `aoi_paths.py` is checked on the Aoi side)
- This README starts from the same contents as Aoi's `queryu/README.md`. Links to documents inside Aoi are written as GitHub URLs so they open from either place

## Conditional acquisition of observations

`queryu.acquire_required(select, fetch, observations=None, max_requests=32)`
is a stdlib-only Python API for selecting and retrieving just the observations
needed by a consumer. The caller's selector returns ordered keys and runs
again after each observation. The source adapter returns an observed value
and source identity, or an unavailable reason and source identity (no value).
Keys are attempted at most once per scope. The return distinguishes an empty
selection, exhausted budget, and no new keys; an empty result is not evidence
that a remote record is absent. Cache/source verification remains with the
existing `Cache`, `PoliteFetcher` and provider-specific adapters.
The API does not implement logic, GitHub authentication, a workflow engine,
or a second persistent store; use the canonical proposition evaluator to
choose the requested keys. Reuse records only within a verified input scope.

## Related subprojects

Each subproject of the parent [Aoi](https://github.com/myon-bioinformatics/Aoi) is its own repository. They are listed with their location in Aoi (subtree). The list and registration details are in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md).

| Repository | Location in Aoi | Role |
|---|---|---|
| [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | [`blueprobe/`](https://github.com/myon-bioinformatics/Aoi/tree/main/blueprobe) | Observation and extraction (reads saved HTML/CSS/DOM and records what is there) |
| **QueRyu** (this repository) | [`queryu/`](https://github.com/myon-bioinformatics/Aoi/tree/main/queryu) | Fetching and building observation datasets (caches with provenance) |
| [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | [`sakanalytics/`](https://github.com/myon-bioinformatics/Aoi/tree/main/sakanalytics) | Metrics and statistics from observation data (team × season metrics, outlook for remaining games) |
| [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | [`pythdragoras/`](https://github.com/myon-bioinformatics/Aoi/tree/main/pythdragoras) | Verifying explanations (propositions, counterexamples, objections) |
| [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | [`nagoyaction/`](https://github.com/myon-bioinformatics/Aoi/tree/main/nagoyaction) | Pipeline execution and automation (the same definition locally and on GitHub Actions) |
| [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | [`dragowing/`](https://github.com/myon-bioinformatics/Aoi/tree/main/dragowing) | Figures and reports (Plotly.js HTML, the four-forms table) |

## Emoji names (Unicode data via npm, and an offline collection)

unicode.org is often unreachable from sandboxes and CI, but the npm registry is reachable.
`python queryu.py emoji` (from a full checkout; stdlib only) fetches `unicode-emoji-json`, which is unicode.org's emoji-test.txt (CLDR short names, groups, versions)
as JSON, from npm just once, and saves it in QueRyu's `Cache` with provenance.

```sh
python queryu.py emoji --cache data/raw/npm --names emoji_names.toon --use inventory.json   # fetch (first time only) + collect
python queryu.py emoji --cache data/raw/npm --offline --lookup "TEXT"                       # look up from the cache only
python queryu.py emoji --names emoji_names.toon --lookup "TEXT"                             # look up from the collected table only (no network or cache needed)
```

- The version is fixed as `name@x.y.z` (`latest` is not used). It gets the tarball from the registry's version metadata, confirms it is on the registry host and matches the sha512 `integrity`, and then saves it. `--offline` never goes to the network and stops if not yet fetched
- 📜 `emoji_names.toon` (`queryu.emoji-names/1`) is a committed TOON table (read by `parse_toon`, written by `dump_toon` from Ironmate's vendored `json_structure.py`) collecting the names of emoji actually used. Passing xprobe `--emoji` JSON (`xprobe.emoji-inventory.v1`) or an array of emoji to `--use` adds only what is missing. Existing entries are never removed or rewritten (hand-corrected names stay). The source (package, version, tarball SHA-256, fetch time) is kept in `sources`
- A Markdown+TOON icon registry is authored by its UI consumer. Pass its `{"icons":[{"id":"site.home","emoji":"🏠"},…]}` object, JSON or 📜 TOON, to `--use FILE` or pipe it into `--use -`; `queryulib.emoji.icon_identities()` projects it onto xprobe's Unicode emoji identities. Symbols and other non-emoji glyphs are reported separately, repeated glyphs are collected once, and duplicate concept IDs are refused. TOON is read by Ironmate's vendored `json_structure.py`; QueRyu has no parser of its own and does not copy the consumer's registry. The CLDR name table is the exchange for xprobe (`--emoji-names emoji_names.toon`) and Aoi.
- 🕸️ The table is also a knowledge graph: its `graph:` entry says once that a key is an emoji and its value the name. `python onto.py build emoji_names.toon --format turtle` (ONTO) writes it as Turtle, and ONTO's `join_graphs` puts the names on the same emoji of another table (TaxOntOy's moods)
- Keys are the form without U+FE0F (the vendored xprobe `emoji_identity`). If a variant with skin-tone or hair components is not in the table, it becomes the base emoji's name plus the component names (`thumbs up: medium skin tone`)
- The initial table was built from 287 kinds that appear in existing files of Flutter, BrowserTestKit (then browser-test-kit), PySaiyanWeBoo (then web-ui), markdown, gh_identity, the parent, BlueProbe, Aoi, and others (xprobe's tally of 5,934 files). The 1 item without a name (♭ U+266D, a symbol, not an emoji) was not added
- Saved body file names follow the existing `Cache.put` rule (`blobs/<sha256>.html.gz`). The contents are the tarball bytes, verified the same way as other saved bodies

## License

MIT License ([LICENSE](LICENSE)). Same contents as Aoi's `LICENSE`.

---

# Fetching for NPB (Japanese professional baseball)

The following describes the sources used in Aoi's research cycle (Chunichi and NPB data).

## Additional fetching of annual team stats

`--source probelib.npb_team_annual --years 2013-2026` fetches both leagues' per-year team tables.
For 2005 onward it also fetches all listed columns of detailed win-loss, batting, pitching, and fielding, kept separate from the per-year summary tables.
The main target and pass criteria are 2013–2026. Years before 2013 are optional reference material, kept apart from regular data.
Verification and copying of the annual cache's main target is NPB-specific, so it moved to Aoi's `annual_scope.py`.
The dataset manifest also records `source_code_sha256` of the source module itself used for parsing.
Range, verification, and re-runs are in [c001's fetch and synthetic verification record](https://github.com/myon-bioinformatics/Aoi/blob/main/cycles/c001-chunichi/annual-history-synthetic.md).

### Explicit research pattern compatibility

`pattern_postprocess` keeps BlueProbe's generic auto-detection unchanged. Explicit
`npb_calendar` / `npb_linescore` keys use the optional `npb_patterns` research
module (`probelib.npb_patterns`) when absent from the generic BlueProbe API. Put
BlueProbe's root on `PYTHONPATH` (or use Aoi's launcher). This does not register NPB patterns
globally. Key-only and key-plus-HTML inputs retain metadata-only selection; they do
not claim a matching DOM node. Older BlueProbe versions with these keys built in
continue to work without the optional module.


**Placement note (RFP):** verified acquisition, cache and plain tar remain in the
canonical copyable `queryu.py`. Emoji package/name lookup is opt-in and stays in
`queryulib/emoji.py`, even when its use becomes frequent. Its verified tarballs
still use the same QueRyu cache API. No new runtime dependency, duplicate cache
or compatibility alias is added. Changing a public boundary requires caller/CI
verification, not line-count thresholds.

## 取得とキュー履歴の構造図

`queryulib.diagram_records.acquisition_diagram_data(report)` は
`acquire_required()` が返す観測結果・試行順・未試行・停止理由を図にする。
停止は検証成功を意味せず、取得順は依存・真偽を示さない。
`queue_history_diagram_data(status, history)` は TaskQueue の既存
`status()` / `history()` の観測を図にする（同時点のスナップショットや
未観測の履歴は保証しない）。

```python
from queryulib.diagram_records import acquisition_diagram_data, queue_history_diagram_data
from ascii_artist import make_figure, figure_markdown

# report = acquire_required(...) で得た既存の記録
source = figure_markdown(make_figure("diagram", **acquisition_diagram_data(report)))
# queue は既存 TaskQueue、task_id は公開可能な ID
history = queue_history_diagram_data(queue.status(task_id), queue.history(task_id))
```

描画は呼出側が固定SHAで用意する ascii_artist に委譲する。値・取得先・
キューペイロード・結果・ワーカー・リーストークンは表示しない。
キー・ID自体の公開可否は呼出側の責任。最大62事実キー・62観測履歴を
超える場合は明示的に分割し、欠落や再試行を推測しない。

## 制度・規則の出典版追跡と再検証（`queryulib/source_edition.py`）

`queryulib/source_edition.py` は既存の `queryu.Cache` 来歴と
`read_json_or_toon` / `dump_json_or_toon` の上で、`(rule_id, edition)` 単位の
検証済み出典記録（`source-edition/1`）と変更時の再検証（fail-closed）を行う。

- `record_edition()` / `validate_edition_record()`: `Cache` の 200 応答と SHA-256 を検証して版ごとに記録
- `observe_source()`: 変化を `unchanged` / `revision_only` / `content_changed` / `unavailable` に分類
- `reverify_edition()` / `reverify_catalog()`: 基準日だけの更新と本文変更を区別し、呼出側の計算例と検証関数を通過するまで `estimate_allowed=False` に倒す（他年分の検証済み版は保持）
- `save_edition_catalog()` / `load_edition_catalog()`: JSON / TOON の読み書きと検証

HTML の本文抽出（例: `Aoi` の `application_source_watch`）・グラフ表現（`ONTO`）・
税額や条件の計算は QueRyu に複製せず、呼出側が `extract` と `verifier` で渡す。

```sh
python3 -S -m unittest discover -s tests -p "test_source_edition.py" -v
```

## Project artwork

`icon.png` is cropped directly from the user-supplied project artwork sheet (2026-10-23), with its colors and light background preserved. `favicon.png` is `icon.png` resampled to 64x64 px (a multiple of 8) with the same background colour (#fbfafa); it is not a redrawn or AI-generated replacement.

The root README previews the project icon and links to both PNG assets. A README cannot change GitHub’s browser-tab favicon.

♻️ The images themselves now live in [CaChereCyCle](https://github.com/myon-bioinformatics/CaChereCyCle) as `QueRyu.icon` / `QueRyu.favicon` (the same bytes; the sha256 here still match), and Pages publishes them as [`icon.png`](https://myon-bioinformatics.github.io/QueRyu/icon.png) / [`favicon.png`](https://myon-bioinformatics.github.io/QueRyu/favicon.png).
