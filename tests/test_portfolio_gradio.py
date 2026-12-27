"""Local integration with trusted sibling checkouts on Linux (same Python minor).

From their parent directory, with Playwright Chromium installed or AOI_CHROME set:

    export AOI_PORTFOLIO="$PWD/portfolio" AOI_STAGE="$(mktemp -d)"
    (cd portfolio && uv run --locked --only-group preview python scripts/project_pages.py --stage "$AOI_STAGE")
    (cd pswb && uv sync --locked --group gradio)
    packages=$(portfolio/.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
    # Use the reviewed BTK checkout (including its canonical saved DOM fixtures).
    PYTHONPATH="$PWD/btk:$packages:$PWD/pswb" pswb/.venv/bin/python aoi/tests/test_portfolio_gradio.py

The Gradio code-fragment check is migrated from PSWB and reads BTK’s canonical
saved DOM fixtures directly, without copying the observations. Set AOI_GRADIO_EVIDENCE to record
the actual DOM, visible text and BTK extraction, including failed comparisons.
The Gradio fragment uses the science note. The public editor opens its own
default manuscript. Set AOI_PORTFOLIO_LIVE=1 to edit the same manuscript through
the real Worker, compare it with the native render and check malformed TOON
recovery. The existing Portfolio appearance and chart-operation tests then
run on the same stage; use STUDIO_CLIPBOARD_EVIDENCE to keep their evidence.
For an offline runtime, set AOI_PYODIDE_MIRROR to the extracted pinned Pyodide
npm package directory (including package.json); only a temporary stage is
rewritten, following the Portfolio runtime version. The default leaves the
Worker offline.
After a Portfolio, PSWB or BTK update, rebuild the staged site and rerun with the
actual updated checkouts. The boot test also checks delay, missing runtime and reload.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from xml.etree import ElementTree


def open_preview(page, url, *, mount_ms=8000, reload=False):
    from playwright.sync_api import TimeoutError

    navigation = page.reload if reload else lambda **kw: page.goto(url, **kw)
    response = navigation(wait_until="domcontentloaded", timeout=12000)
    if response is None or not response.ok:
        raise AssertionError(f"Gradio preview did not load (HTTP {response.status if response else 'none'})")
    try:
        page.locator("#dom-lab").wait_for(state="visible", timeout=mount_ms)
    except TimeoutError as error:
        raise AssertionError(f"Gradio preview did not mount within {mount_ms} ms") from error


def portfolio_python(root, code):
    return subprocess.check_output([
        str(root / ".venv/bin/python"), "-c", code,
    ], cwd=root, encoding="utf-8", env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})


def _rewrite_staged_runtime(stage, runtime, replacement):
    """Only the disposable HTML stage is rewritten, including lazy view pages."""
    touched = []
    for path in sorted((stage / "tools").rglob("*.html")):
        text = path.read_text(encoding="utf-8")
        if runtime in text:
            path.write_text(text.replace(runtime, replacement), encoding="utf-8")
            touched.append(path.relative_to(stage).as_posix())
    if not touched:
        raise ValueError("Runtime URL not present in staged Portfolio")
    return touched


def _unitcalc_source_receipt(owner, pinned, delivered_sha):
    """Prove the staged consumer's immutable source, not a moving checkout."""
    import hashlib
    import re

    commit = pinned["commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("invalid unitcalc pin")
    source = "research/unitcalc.py"
    # The existing canonical lane explicitly checks out full Aoi history.
    # A stale consumer can be audited without treating different bytes as equal.
    subprocess.run(["git", "merge-base", "--is-ancestor", commit, "HEAD"],
                   cwd=owner, check=True, timeout=30)
    origin = subprocess.check_output(["git", "show", f"{commit}:{source}"],
                                     cwd=owner, timeout=30)
    blob = subprocess.check_output(["git", "rev-parse", f"{commit}:{source}"],
                                   cwd=owner, text=True, timeout=30).strip()
    if blob != pinned["blob_sha"] or hashlib.sha256(origin).hexdigest() != delivered_sha:
        raise AssertionError("delivered unitcalc differs from the pinned canonical source")
    current = (owner / source).read_bytes()
    current_sha = hashlib.sha256(current).hexdigest()
    return {"current_unitcalc_sha256": current_sha,
            "unitcalc_matches_current_checkout": delivered_sha == current_sha}


class StagedRuntimeTests(unittest.TestCase):
    def test_unitcalc_receipt_separates_exact_pin_from_current_provider(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temporary:
            owner = Path(temporary)
            git = lambda *args: subprocess.check_output(
                ["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", *args],
                cwd=owner, stderr=subprocess.DEVNULL, timeout=30).strip().decode()
            git("init")
            source = owner / "research/unitcalc.py"
            source.parent.mkdir()
            source.write_bytes(b"old\n")
            git("add", "research/unitcalc.py")
            git("commit", "-m", "old source")
            pin = {"commit": git("rev-parse", "HEAD"), "blob_sha": git("rev-parse", "HEAD:research/unitcalc.py")}
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertTrue(_unitcalc_source_receipt(owner, pin, digest)["unitcalc_matches_current_checkout"])
            source.write_bytes(b"new\n")
            git("add", "research/unitcalc.py")
            git("commit", "-m", "new source")
            receipt = _unitcalc_source_receipt(owner, pin, digest)
            self.assertFalse(receipt["unitcalc_matches_current_checkout"])
            self.assertEqual(receipt["current_unitcalc_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
            with self.assertRaises(AssertionError):
                _unitcalc_source_receipt(owner, pin, receipt["current_unitcalc_sha256"])
            with self.assertRaises(AssertionError):
                _unitcalc_source_receipt(owner, {**pin, "blob_sha": "0" * 40}, digest)

    def test_rewrites_shell_and_lazy_views_without_touching_other_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            stage = Path(temporary)
            runtime = "https://cdn.example.invalid/pyodide/"
            replacement = "http://127.0.0.1:1234/assets/pyodide/"
            for name, text in (("tools/index.html", runtime),
                               ("tools/views/better-than-word.html", runtime + "pyodide.mjs"),
                               ("tools/views/unchanged.html", "no runtime"),
                               ("tools/source.json", runtime)):
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            self.assertEqual(_rewrite_staged_runtime(stage, runtime, replacement),
                             ["tools/index.html", "tools/views/better-than-word.html"])
            self.assertEqual((stage / "tools/views/better-than-word.html").read_text(), replacement + "pyodide.mjs")
            self.assertEqual((stage / "tools/views/unchanged.html").read_text(), "no runtime")
            self.assertEqual((stage / "tools/source.json").read_text(), runtime)
            with self.assertRaises(ValueError):
                _rewrite_staged_runtime(stage, runtime, replacement)


@contextmanager
def served_portfolio(root, stage, *, live):
    import btk

    mirror = os.getenv("AOI_PYODIDE_MIRROR") if live else None
    runtime = portfolio_python(root, 'from scripts.chat import RUNTIME; print(RUNTIME["pyodide"])').strip() if live else None
    with tempfile.TemporaryDirectory(prefix="aoi-portfolio-") as temporary:
        if mirror:
            mirror = Path(mirror).resolve()
            package = json.loads((mirror / "package.json").read_text(encoding="utf-8"))
            if package["name"] != "pyodide" or not runtime.endswith("/pyodide@" + package["version"] + "/"):
                raise ValueError("Pyodide mirror does not match Portfolio's runtime")
            target = Path(temporary) / "stage"
            shutil.copytree(stage, target)
            assets = target / "assets/pyodide"
            assets.parent.mkdir(parents=True, exist_ok=True)
            assets.symlink_to(mirror, target_is_directory=True)
            stage = target
        with btk.serve_static(stage) as site:
            if mirror:
                replacement = site + "/assets/pyodide/"
                _rewrite_staged_runtime(stage, runtime, replacement)
                runtime = replacement
            yield site, runtime


def _build_dom_lab_demo(fragment, *, css=""):
    from html import escape
    import gradio as gr
    from pysaiyanweboo import render_document

    document = render_document(trusted_html=fragment, css=css, title="Local DOM lab")
    iframe = (
        '<iframe id="dom-lab" title="Local DOM fixture" sandbox="" srcdoc="'
        + escape(document, quote=True)
        + '" style="width:100%;height:28rem"></iframe>'
    )
    with gr.Blocks(analytics_enabled=False) as demo:
        gr.HTML(iframe)
    return demo


def _audit_reviewed_equation_projection(probe, unitcalc, html, records):
    """Observe the existing HTML tree; do not infer rendered visibility from markup."""
    tree = probe.HtmlTree(html)
    assert not tree.duplicate_attributes
    sections = tree.css('section[data-equation-review=verified]')
    assert len(sections) == len(records)
    assert not tree.css('[data-equation-review=rejected]')
    assert not tree.css('details[data-example=true][open]')
    examples = tree.css('section.reviewed-equation > details[data-example=true]')
    assert len(examples) == sum(len(row['examples']) for row in records)
    for section, row in zip(sections, records):
        children = list(section.iter())
        assert children[0].tag == 'h4' and children[0].text() == row['title']
        assert children[1].text() == '成立条件：' + row['condition']
        assert children[2].tag == 'div' and list(children[2].iter())[0].tag == 'math'
        assert list(children[5].iter())[0].attributes['href'] == row['source']
        defs = list(children[3].iter())
        assert len(defs) == len(row['symbols'])
        math = children[2]
        def inside(term, scope):
            while term.parent is not None:
                term = term.parent
                if term is scope:
                    return True
            return False
        def exact_numbers(scope, expression):
            expected = [unitcalc.F(token) for kind, token in unitcalc.tokenize(expression) if kind == 'n']
            drawn = [unitcalc.F(term.text()) for term in tree.css('section.reviewed-equation mn') if inside(term, scope)]
            assert drawn == expected
        # Independently compare the exact Aoi token values to the MathML
        # number nodes of this formula, not to example or sibling numbers.
        _, _, cases = unitcalc.review_equation(row)
        exact_numbers(math, row['equation'])
        for i, (definition, symbol) in enumerate(zip(defs, row['symbols'])):
            declared = list(definition.iter())[0]
            assert declared.text() == symbol['symbol']
            assert f'eq-symbol-{i}' in declared.attributes['class'].split()
            # BlueProbe observes the MathML descendant using its existing tree.
            terms = tree.css(f'section.reviewed-equation mi.eq-symbol-{i}')
            assert any(inside(term, math) and term.text() == symbol['symbol'] for term in terms)
        cards = [child for child in children if child.tag == 'details']
        assert len(cards) == len(row['examples'])
        for card, (example, expression, _) in zip(cards, (case for case in cases if case[0] is not None)):
            exact_numbers(card, expression)
            summary, premise, *_ = card.iter()
            assert summary.tag == 'summary' and example['label'] in summary.text()
            assert premise.tag == 'p' and premise.text() == '前提：' + example['premise']
            assert card.attributes.get('data-example') == 'true' and 'open' not in card.attributes
    return len(sections), len(examples)


@unittest.skipUnless(os.getenv("AOI_PORTFOLIO"), "requires the local Portfolio preview")
class PortfolioGradio(unittest.TestCase):
    def test_checked_formula_workshop_contracts(self):
        """Check the real three workshop projections before publishing.

        The consumer may still be on the previous release; the explicit
        AOI_CHECKED_EQUATIONS=1 staging gate makes absence a hard failure.
        """
        root = Path(os.environ["AOI_PORTFOLIO"])
        required = os.getenv("AOI_CHECKED_EQUATIONS") == "1"
        document = root / "docs/chemistry-physics-formulas.md"
        if not document.is_file() or "checked-equation" not in document.read_text(encoding="utf-8"):
            if required or os.getenv("AOI_CHECKED_EQUATION_FIXTURE") == "1":
                self.fail("checked-equation candidate is missing from the Portfolio checkout")
            self.skipTest("Portfolio has not integrated the reviewed-equation provider yet")
        code = r"""
import json, re, hashlib, os
from pathlib import Path
from scripts import unit_studio
from tools import rich_markdown as rich
import pysaiyanweboo as ui

# The real document library renders the preset and retains its original.
candidate = rich.preset_documents()["docs/chemistry-physics-formulas.md"]
document = rich.render_fragment(candidate, build_time={}, heading_ids=True)
assert document.count('data-equation-review="verified"') == 21
assert document.count('data-example="true"') == 31
assert 'data-equation-review="rejected"' not in document
assert "25 ℃" not in re.sub(r'<details[^>]*>.*?</details>', '', document, flags=re.S)
assert "273.15" in document and "298.15" in document
assert '<mi class="eq-symbol eq-symbol-0">T</mi>' in document

# The actual simulation library renders its existing heat-pump note, with
# the general heat balance/COP visible and illustrative values closed.
simulation = rich.simulation_library_html()
note = next(r for key,label,r in rich.simulation_cases() if key=="heat-pump")
sim = rich.render_fragment(note, build_time={})
assert 'data-library-case="heat-pump"' in simulation
assert sim.count('data-equation-review="verified"') == 2
assert sim.count('data-example="true"') == 4
assert "5°C" not in sim and "65°C" not in sim
assert "2000 W" not in re.sub(r'<details[^>]*>.*?</details>','',sim,flags=re.S)
assert 'data-equation-review="rejected"' not in sim
assert 'heat-pump' in simulation

# Real calculator panel uses reviewed click-to-calculate examples and the
# very same canonical unitcalc bytes, including a deliberate negative case.
made = unit_studio.unit_panel(ui)
calculator = made['tools/#unit-studio']
assert '<details data-example="true">' in calculator
base_scroll_ids = ("thin-lens-imaging", "arrhenius-ramp")
bernoulli_id = "bernoulli-streamline"
scroll_ids = (*base_scroll_ids, bernoulli_id)
scrolls = {key: source for key, _, source in rich.simulation_cases() if key in scroll_ids}
assert set(scrolls) in (set(), set(base_scroll_ids), set(scroll_ids))
if os.environ.get("AOI_SCIENCE_SCROLLS") == "1":
    assert set(base_scroll_ids) <= set(scrolls), "science scroll candidate missing"
if os.environ.get("AOI_BERNOULLI_SCROLL") == "1":
    assert set(scrolls) == set(scroll_ids), "Bernoulli candidate missing"
calculator_count = 10 + len(scrolls)
assert calculator.count('data-example-kind=') == calculator_count
assert 'data-example-kind="rejected"' in calculator
assert 'placeholder="単位つきの式・等式を入力"' in calculator
shared = json.loads(made[unit_studio.SOURCES])["unitcalc.py"]
assert shared == Path("vendor/unitcalc.py").read_text(encoding="utf-8")
assert rich._equation_unitcalc().answer("6 kWh -> W")["ok"] is False
assert rich._equation_unitcalc().answer("1 kWh = 3.6e6 J")["equal"] is True
fences = lambda source: re.findall(r'^```toon\n(.*?)^```$', source, re.M | re.S)
checked = lambda source: [(body, rich._toon_codec().decode(body)["checked-equation"])
                          for body in fences(source) if body.startswith('"checked-equation":')]
unit_source = rich.read("docs/site.md#unit-studio")
unit_body = rich._app_fences(unit_source, "unit-studio")[0][2]
extras = {}
scroll_counts = {"thin-lens-imaging": (2, 6), "arrhenius-ramp": (2, 4),
                 "bernoulli-streamline": (1, 3)}
for key, text in scrolls.items():
    assert f'data-library-case="{key}" hidden' in simulation
    drawn = rich.render_fragment(text, build_time={})
    equations, examples = scroll_counts[key]
    assert drawn.count('data-equation-review="verified"') == equations
    assert drawn.count('data-example="true"') == examples
    extras[key] = [drawn, checked(text)]
if scrolls:
    for label, expression, expected in (
        ("薄レンズの像距離", "1/(1/(0.1 m)-1/(0.3 m)) -> m", "3/20"),
        ("一次反応の外部温度", "290 K+0.8 K/s*10 s -> K", "298"),
    ):
        assert label in calculator
        answer = rich._equation_unitcalc().answer(expression)
        assert answer["ok"] and answer["exact"] and answer["mid"] == expected
    assert not rich._equation_unitcalc().answer("1/(1/(0.1 m)-1/(0.1 m)) -> m")["ok"]
if bernoulli_id in scrolls:
    assert "流線の静圧差" in calculator
    answer = rich._equation_unitcalc().answer("(1000 kg/m^3)*((2 m/s)^2-(1 m/s)^2)/2 -> Pa")
    assert answer["ok"] and answer["exact"] and answer["mid"] == "1500"
print(json.dumps({"document_equations":21,"document_examples":31,"simulation_equations":2,
                  "simulation_examples":4,"calculator_examples":calculator_count,
                  "scroll_counts": {key: scroll_counts[key] for key in scrolls},
                  "unitcalc_sha256":hashlib.sha256(shared.encode()).hexdigest(),
                  "projections": {"document": [document, checked(candidate)],
                                  "simulation": [sim, checked(note)],
                                  "calculator": [calculator, unit_body, rich.app_data(unit_source, "unit-studio")], **extras}}))
"""
        result = json.loads(portfolio_python(root, code))
        self.assertEqual(result["document_equations"],21)
        self.assertEqual(result["simulation_equations"],2)
        self.assertEqual(result["calculator_examples"], 10 + len(result["scroll_counts"]))
        from aoi_paths import load_cli_args
        import hashlib
        owner = Path(__file__).resolve().parents[1]
        load = load_cli_args().load_vendored
        probe = load("aoi_formula_blueprobe", owner / "blueprobe/blueprobe.py")
        codec = load("aoi_formula_toon", owner / "blueprobe/vendor/ironlib/json_structure.py")
        unitcalc = load("aoi_formula_audit_unitcalc", owner / "research/unitcalc.py")
        projections = result.pop("projections")
        observations = {}
        for name in ("document", "simulation", *result["scroll_counts"]):
            html, fences = projections[name]
            records = []
            for raw, rendered_record in fences:
                decoded = codec.parse_json_or_toon(raw)["checked-equation"]
                self.assertEqual(decoded, rendered_record)
                records.append(decoded)
            self.assertEqual(_audit_reviewed_equation_projection(probe, unitcalc, html, records),
                             (tuple(result["scroll_counts"][name]) if name in result["scroll_counts"]
                              else (result[f"{name}_equations"], result[f"{name}_examples"])))
            if name == "bernoulli-streamline":
                from copy import deepcopy
                row, = records
                expected = ("1500", "6000", "0")
                for example, drop in zip(row["examples"], expected, strict=True):
                    values = example["values"]
                    pressure = unitcalc.answer(f'({values["p"]} Pa - {values["q"]} Pa) -> Pa')
                    dynamic = unitcalc.answer(
                        f'({values["r"]} kg/m^3)*(({values["v"]} m/s)^2-({values["u"]} m/s)^2)/2 -> Pa')
                    self.assertTrue(pressure["exact"] and dynamic["exact"])
                    self.assertEqual(pressure["mid"], drop)
                    self.assertEqual(dynamic["mid"], drop)
                bad_coefficient = deepcopy(row)
                bad_coefficient["equation"] = row["equation"].replace("/2", "")
                bad_density = deepcopy(row)
                bad_density["examples"][-1]["values"]["r"] = "0"
                for bad in (bad_coefficient, bad_density):
                    with self.assertRaises(ValueError):
                        unitcalc.review_equation(bad)
            # The audit must fail for an accidentally expanded card or missing premise.
            for broken in (html.replace('data-example="true"', 'data-example="true" open', 1),
                           html.replace('前提：</strong>', '説明：</strong>', 1)):
                with self.assertRaises(AssertionError):
                    _audit_reviewed_equation_projection(probe, unitcalc, broken, records)
            import re
            start = html.index('class="reviewed-equation"')
            altered, count = re.subn(r"<mn>([^<]+)</mn>", lambda match: f"<mn>{unitcalc.F(match[1]) + 1}</mn>", html[start:], count=1)
            altered = html[:start] + altered
            self.assertEqual(count, 1)
            with self.assertRaises(AssertionError):
                _audit_reviewed_equation_projection(probe, unitcalc, altered, records)
            observations[name] = {"html_sha256": hashlib.sha256(html.encode()).hexdigest(),
                                  "toon_records": len(records)}
        html, raw, rendered_data = projections["calculator"]
        decoded = codec.parse_json_or_toon(raw)
        self.assertEqual(decoded, rendered_data)
        tree = probe.HtmlTree(html)
        self.assertFalse(tree.duplicate_attributes)
        self.assertFalse(tree.css('details[data-example=true][open]'))
        field = tree.css_first('#unit-studio-expr')
        self.assertNotIn("value", field.attributes)
        cards = tree.css('details[data-example=true] article[data-example-kind]')
        self.assertEqual(len(cards), len(decoded['examples']))
        for card, row in zip(cards, decoded['examples']):
            label, premise, button = card.iter()
            self.assertEqual(label.text(), row['label'])
            self.assertEqual(premise.text(), row['premise'])
            self.assertEqual(button.attributes['data-unit-studio-fill'], row['expression'])
        observations['calculator'] = {"html_sha256": hashlib.sha256(html.encode()).hexdigest(),
                                      "toon_records": len(cards)}
        # The official BlueProbe capture CLI accepts a TOON original and emits a
        # TOON report. Match the exact static source against its JSON counterpart.
        with tempfile.TemporaryDirectory() as temp:
            for name in observations:
                html = projections[name][0]
                capture = {"schema": "html-snapshot/1", "html": html}
                capture_toon = Path(temp) / 'capture.toon'
                capture_json = Path(temp) / 'capture.json'
                capture_toon.write_text(codec.dump_toon(capture), encoding="utf-8")
                capture_json.write_text(json.dumps(capture, ensure_ascii=False), encoding="utf-8")
                command = [sys.executable, str(owner / 'blueprobe/blueprobe.py'), 'content']
                observed_toon = subprocess.check_output(command + [str(capture_toon), '--format', 'toon'], encoding="utf-8")
                observed_json = subprocess.check_output(command + [str(capture_json), '--format', 'json'], encoding="utf-8")
                observed = codec.parse_json_or_toon(observed_toon)
                self.assertEqual(observed, json.loads(observed_json))
                self.assertEqual(observed['source_sha256'], observations[name]['html_sha256'])
                self.assertTrue(observed['complete'])
                self.assertEqual(observed['omitted_records'], 0)
                observations[name]['blueprobe_records'] = len(observed['records'])
        result["blueprobe"] = observations
        lock = json.loads((root / "vendor.lock.json").read_text(encoding="utf-8"))
        pinned, = [row for row in lock["files"] if row["destination"] == "vendor/unitcalc.py"]
        self.assertEqual((pinned["repository"], pinned["source"]),
                         ("myon-bioinformatics/Aoi", "research/unitcalc.py"))
        self.assertEqual(pinned["sha256"], result["unitcalc_sha256"])
        result["unitcalc_source_commit"] = pinned["commit"]
        if required:
            # Digest and blob of the immutable consumer source must agree.
            # The current Aoi calculator has already independently audited
            # every projection above; additionally record source advancement.
            result.update(_unitcalc_source_receipt(owner, pinned, result["unitcalc_sha256"]))
        if os.getenv("AOI_GRADIO_EVIDENCE"):
            output = Path(os.environ["AOI_GRADIO_EVIDENCE"]).with_name("checked-equation-workshops.json")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")

    def test_checked_equation_authoring_preserves_operator_scope(self):
        """Exact arithmetic is insufficient if a MathML operator changes scope."""
        root = Path(os.environ["AOI_PORTFOLIO"])
        document = root / "docs/chemistry-physics-formulas.md"
        if not document.is_file() or "checked-equation" not in document.read_text(encoding="utf-8"):
            if os.getenv("AOI_CHECKED_EQUATION_FIXTURE") == "1" or os.getenv("AOI_CHECKED_EQUATIONS") == "1":
                self.fail("checked-equation candidate is missing from the Portfolio checkout")
            self.skipTest("Portfolio has not integrated reviewed equations yet")
        code = r"""
import json
from tools import rich_markdown as rich
cases = ("2^-3=0.125", "2^+3=8", "2* (3+4)=14", "2^-(2+1)=0.125",
         "(2+3)*4=20", "(-2)^2=4", "2^(-3)=0.125", "2*3+4=10")
record = {"title":"検算", "condition":"無次元の厳密等式", "source":"https://www.bipm.org/en/publications/si-brochure",
          "symbols":[], "examples":[]}
results = {}
for expression in cases:
    value = dict(record, equation=expression)
    rich._equation_review(value)  # exact arithmetic + dimensions must pass
    original = rich.toon_fence("checked-equation", value)
    results[expression] = rich.render_fragment(original, build_time={})
print(json.dumps(results))
"""
        from aoi_paths import load_cli_args
        owner = Path(__file__).resolve().parents[1]
        probe = load_cli_args().load_vendored("aoi_formula_blueprobe", owner / "blueprobe/blueprobe.py")
        results = json.loads(portfolio_python(root, code))
        for expression, html in results.items():
            with self.subTest(expression=expression):
                tree = probe.HtmlTree(html)
                # If the renderer cannot preserve scope, fail closed instead.
                if tree.css('[data-equation-review=rejected]'):
                    self.assertFalse(tree.css('math'))
                    continue
                self.assertEqual(len(tree.css('[data-equation-review=verified] math')), 1)
                if expression in ("2^-3=0.125", "2^+3=8", "2^-(2+1)=0.125", "2^(-3)=0.125"):
                    sup, = tree.css('msup')
                    base, exponent = sup.iter()
                    self.assertEqual(base.text(), "2")
                    sign = "+" if "+3" in expression else "−"
                    self.assertEqual(exponent.text()[0], sign)
                    self.assertIn("3" if "2+1" not in expression else "(2+1)", exponent.text())
                if expression in ("2* (3+4)=14", "(2+3)*4=20", "(-2)^2=4"):
                    formula, = tree.css('math')
                    self.assertIn({"2* (3+4)=14":"(3+4)","(2+3)*4=20":"(2+3)","(-2)^2=4":"(−2)"}[expression], formula.text())

    def test_exam_speed_conversion_matches_exact_aoi_reference(self):
        """A dimensional match alone cannot validate a numerical conversion coefficient."""
        import re
        from aoi_paths import load_cli_args

        root = Path(os.environ["AOI_PORTFOLIO"])
        owner = Path(__file__).resolve().parents[1]
        uc = load_cli_args().load_vendored("aoi_exam_unitcalc", owner / "research/unitcalc.py")
        document = root / "docs/civil-service-exam-formulas.md"
        lines = re.findall(r"^\x60\x60\x60toon\n([^\n]+)\n\x60\x60\x60$", document.read_text(encoding="utf-8"), re.M)
        rows = [line for line in lines if line.startswith('"時速"*')]
        self.assertEqual(len(rows), 1, "the reviewed speed conversion must be present once")
        line, = rows
        reg = uc.Reg()

        def compare(source, speed):
            reference = uc.run(f"({speed}) m/s -> km/h", reg)[1]
            self.assertTrue(reference["exact"])
            expression = (source.replace('"時速"', f'({reference["mid"]})')
                          .replace('"秒速"', f"({speed})").replace("~~", "")
                          .replace('"km/h"', "(1*km/h)").replace('"m/s"', "(1*m/s)"))
            self.assertNotIn('"', expression, "unbound formula item")
            return uc.run(expression, reg)[1]["equal"]

        left, right = line.split(" = ")
        wrong = f"{left} = ({right})*2"
        for speed in ("0", "1", "10", "25/9"):
            with self.subTest(speed=speed):
                self.assertIs(compare(line, speed), True)
                if speed != "0":
                    self.assertIs(compare(wrong, speed), False)
                    if "*3.6*" in line:
                        self.assertIs(compare(line.replace("*3.6*", "*4.6*"), speed), False)

    def test_exam_concentration_percentage_values_round_trip(self):
        """Displayed percent is a label; the bound numeric value uses exactly one factor of 100."""
        import re
        from aoi_paths import load_cli_args

        root = Path(os.environ["AOI_PORTFOLIO"])
        owner = Path(__file__).resolve().parents[1]
        uc = load_cli_args().load_vendored("aoi_exam_percent_unitcalc", owner / "research/unitcalc.py")
        source = (root / "docs/civil-service-exam-formulas.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\x60\x60\x60toon\n([^\n]+)\n\x60\x60\x60$", source, re.M)
        reg = uc.Reg()

        def row(prefix):
            matches = [line for line in rows if line.startswith(prefix)]
            self.assertEqual(len(matches), 1, prefix)
            return matches[0]

        def exact(formula, values):
            expression = formula.replace("~~", "").replace('"g"', "(1*g)")
            for key, value in values.items():
                expression = expression.replace(f'"{key}"', f"({value})")
            self.assertNotIn('"', expression, "unbound formula item or numerical percent inside the equation")
            return uc.run(expression, reg)[1]["equal"]

        forward = row('"濃度の百分率値" =')
        inverse = row('"食塩"*"g" = "食塩水"')
        total = row('"食塩水"*"g" = "食塩"')
        self.assertIs(uc.run("5 pct = 5 g/(100 g)*100", reg)[1]["equal"], False)
        for salt, mass, percent in ((5, 100, "5"), (3, 40, "15/2"), (0, 10, "0")):
            values = {"食塩": salt, "食塩水": mass, "濃度の百分率値": percent}
            with self.subTest(salt=salt, mass=mass):
                self.assertIs(exact(forward, values), True)
                self.assertIs(exact(inverse, values), True)
                if salt:
                    self.assertIs(exact(total, values), True)
                    self.assertIs(exact(forward.replace("*100", "*100*100"), values), False)
                    self.assertIs(exact(forward.replace("*100", ""), values), False)
                    self.assertIs(exact(inverse.replace("/100", "/100/100"), values), False)
                    self.assertIs(exact(inverse.replace("/100", ""), values), False)
        for formula, values in (
            (forward, {"食塩": 0, "食塩水": 0, "濃度の百分率値": 0}),
            (total, {"食塩": 0, "食塩水": 10, "濃度の百分率値": 0}),
        ):
            with self.assertRaisesRegex(uc.CalcError, "0 で割る"):
                exact(formula, values)
        self.assertIs(exact(row('"混ぜた濃度の百分率値" ='),
                            {"混ぜた濃度の百分率値": "40/7", "食塩の和": 8, "全体の和": 140}), True)
        self.assertIs(exact(row('"前の食塩水"*'),
                            {"前の食塩水": 100, "前の濃度の百分率値": 5,
                             "あとの食塩水": 200, "あとの濃度の百分率値": "5/2"}), True)

    def test_saved_code_fragments(self):
        import btk
        from btklib.page_text import page_text
        from playwright.sync_api import expect, sync_playwright
        build_demo = _build_dom_lab_demo

        # The historical observations in PSWB are byte-identical to BTK's
        # canonical fixtures. Keep the actual Gradio rendering comparison here.
        fixtures = Path(btk.__file__).resolve().parent / "fixtures/page_text"
        alpine = json.loads((fixtures / "alpine-code-dom.json").read_text(encoding="utf-8"))
        deno = json.loads((fixtures / "deno-doc-dom.json").read_text(encoding="utf-8"))["samples"][0]
        samples = [("alpine", alpine["html"], alpine["visible_text"], False),
                   ("deno", deno["dom_html"], deno["inner_text"], False),
                   ("whitespace", "<pre><code>日本語 &amp; text\n\n  x  \n</code></pre>", "日本語 & text\n\n  x  \n", False)]
        media = json.loads((fixtures / "media-doc-dom-survey.json").read_text(encoding="utf-8"))
        samples.extend((item["name"], item["fragment_html"], item["fragment_inner_text"], False)
                       for item in media if item["name"] in ("ffmpeg", "pillow"))
        codes = json.loads((fixtures / "media-code-dom.json").read_text(encoding="utf-8"))["samples"]
        samples.extend((item["id"], item["pre_outer_html"], item["code_inner_text"], True) for item in codes)
        self.assertEqual({item[0] for item in samples},
                         {"alpine", "deno", "whitespace", "ffmpeg", "pillow", "tonejs", "remotion"})
        fragment = "".join(f'<section id="sample-{i}">{html}</section>'
                           for i, (_, html, _, _) in enumerate(samples))
        demo = build_demo(fragment, css="pre { white-space: pre; }")
        self.addCleanup(demo.close)
        evidence = []
        try:
            _, url, _ = demo.launch(server_name="127.0.0.1", share=False, inbrowser=False,
                                    prevent_thread_lock=True)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
                try:
                    page = browser.new_page(service_workers="block")
                    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url) else route.abort())
                    open_preview(page, url)
                    expect(page.locator("#dom-lab")).to_have_attribute("sandbox", "")
                    frame = page.frame_locator("#dom-lab")
                    for i, (name, _, expected, code_context) in enumerate(samples):
                        with self.subTest(fixture=name):
                            selector = "pre code" if code_context else "pre"
                            pre = frame.locator(f"#sample-{i} {selector}")
                            expect(pre).to_be_visible()
                            visible = pre.inner_text()
                            dom = pre.evaluate("el => el.outerHTML")
                            # Restore the observed pre context for a selected code element.
                            source = "<pre>" + dom + "</pre>" if code_context else dom
                            extracted = page_text(source)["text"]
                            evidence.append(dict(name=name, html=dom, expected=expected, visible=visible,
                                                 extracted=extracted, modeled_pre_context=code_context))
                            self.assertEqual(visible, expected)
                            self.assertEqual(extracted, expected)
                finally:
                    browser.close()
        finally:
            if os.getenv("AOI_GRADIO_EVIDENCE"):
                output = Path(os.environ["AOI_GRADIO_EVIDENCE"])
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @unittest.skipUnless(os.getenv("AOI_FACE_PROVIDER"), "requires the reviewed shared header provider")
    def test_ascii_artist_cell_font_through_shared_markdown_and_css(self):
        """The font option belongs to ASCII Artist and survives TOON and PSWB's normal renderer."""
        import btk
        from playwright.sync_api import sync_playwright

        root = Path(__file__).resolve().parents[1]
        provider = Path(os.environ["AOI_FACE_PROVIDER"]).resolve()
        ascii_root = Path(os.environ["AOI_ASCII_FONT_PROVIDER"]).resolve()
        clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        build = r"""
import hashlib, sys
from pathlib import Path
root, provider, ascii_root, output = map(Path, sys.argv[1:])
assert hashlib.sha256((ascii_root / "ascii_artist.py").read_bytes()).hexdigest() == "0dac10f6a28722e227d126f829ee4e93082315af635ec362a1c68c591fa83b3a"
sys.path[:0] = [str(ascii_root), str(provider), str(root / "vendor")]
import ascii_artist as aa, markdown, toon_format, pysaiyanweboo as ui
from pswlib.render_market import fence_renderers
assert Path(aa.__file__).resolve() == ascii_root / "ascii_artist.py"
spec = aa.make_figure("text-art", art="table", style="single",
                      headers=["長い日本語ヘッダー", "測定値（小）"],
                      rows=[["A", "1"], ["日本語", "2"], ["🖼画像", "3"], ["é", "🇯🇵"]])
fixed = aa.make_figure("text-art", **dict(spec["data"], font="cell-mono"))
assert aa.figure_text(spec) == aa.figure_text(fixed)
def fence(record):
    value = {"text-art": record["data"]}
    body = toon_format.dumps(value)
    assert toon_format.loads(body, strict=True) == value
    return "```toon\n" + body + "\n```\n"
source = fence(spec) + "\n" + fence(fixed)
fragment = markdown.markdown_to_html(source, fence_renderers=fence_renderers(
    markdown=markdown, ascii_artist=aa, toon=toon_format, blocks=False))
assert 'width:2ch' in fragment and fragment.count('aa-text-art') == 2
(output / "index.html").write_text(ui.render_document(fragment, title="Font", theme="auto",
    css=ui.core_css("auto"), trusted_html=fragment), encoding="utf-8")
"""
        with tempfile.TemporaryDirectory(prefix="aoi-cell-font-") as temporary:
            subprocess.run([sys.executable, "-S", "-c", build, str(root), str(provider),
                            str(ascii_root), temporary], env=clean_env, timeout=30, check=True)
            with btk.serve_static(Path(temporary)) as origin, sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
                try:
                    for width in (320, 1280):
                        for theme in ("light", "dark"):
                            with self.subTest(width=width, theme=theme):
                                page = browser.new_page(viewport={"width": width, "height": 900},
                                                        color_scheme=theme, service_workers="block")
                                try:
                                    page.goto(origin + "/index.html")
                                    normal, fixed = page.locator(".aa-text-art pre").all()
                                    self.assertEqual(normal.text_content(), fixed.text_content())
                                    result = fixed.evaluate(r"""pre => {
                                        const ends = [];
                                        let end = null;
                                        for (const node of pre.childNodes) {
                                            if (node.nodeType === 3 && node.textContent.includes("\n")) {
                                                if (end) ends.push(end.getBoundingClientRect().right);
                                                end = null;
                                            } else if (node.nodeType === 1) end = node;
                                        }
                                        if (end) ends.push(end.getBoundingClientRect().right);
                                        const range = document.createRange();
                                        range.selectNodeContents(pre);
                                        getSelection().removeAllRanges();
                                        getSelection().addRange(range);
                                        return {ends, copy: getSelection().toString(),
                                            text: pre.textContent, overflow: document.documentElement.scrollWidth > innerWidth};
                                    }""")
                                    self.assertEqual(len(result["ends"]), 8)
                                    self.assertLessEqual(max(result["ends"]) - min(result["ends"]), 1)
                                    self.assertEqual(result["copy"], result["text"])
                                    self.assertFalse(result["overflow"])
                                finally:
                                    page.close()
                finally:
                    browser.close()

    def test_shared_header_flat_solid_across_pages(self):
        """Exercise the real provider before Portfolio adopts it; keep Gradio host unchanged."""
        import btk
        from playwright.sync_api import expect, sync_playwright

        provider = Path(os.environ["AOI_FACE_PROVIDER"]).resolve()
        self.assertTrue((provider / "pysaiyanweboo.py").is_file())
        clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        code = (
            "from pysaiyanweboo import add_back_nav, page_document\n"
            "from pathlib import Path\n"
            "import sys\n"
            "out = Path(sys.argv[1])\n"
            "for file, title in (('index.html', '一'), ('two.html', '二')):\n"
            "    spec = {'schema': 'pswb-page/1', 'title': title, 'theme': 'auto', "
            "'description': '共通ヘッダー検証', 'blocks': [{'type': 'heading', 'text': title}]}\n"
            "    (out / file).write_text(add_back_nav(page_document(spec), "
            "'myon-bioinformatics/Aoi', chrome=True), encoding='utf-8')\n"
        )
        with tempfile.TemporaryDirectory(prefix="aoi-shared-face-") as temporary:
            subprocess.run([sys.executable, "-S", "-c", code, temporary], cwd=provider,
                           env=clean_env, timeout=30, check=True)
            with btk.serve_static(temporary) as origin, sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
                try:
                    for width in (320, 1280):
                        for theme in ("light", "dark"):
                            with self.subTest(width=width, theme=theme):
                                page = browser.new_page(viewport={"width": width, "height": 900},
                                                        color_scheme=theme, service_workers="block")
                                try:
                                    page.goto(origin + "/index.html")
                                    page.wait_for_selector(".ui-chrome[data-js]")
                                    gaze = page.locator(".ui-chrome .ui-gaze")
                                    expect(gaze).to_have_count(1)
                                    expect(gaze).to_be_visible()
                                    expect(gaze.locator(".ui-face-eyes")).to_have_count(1)
                                    solid = gaze.locator(".ui-gaze-solid")
                                    expect(solid).to_be_hidden()
                                    page.click('.ui-chrome [data-menu="settings"] > summary')
                                    row = page.locator(".ui-chrome [data-chrome-face]")
                                    style = row.locator("[data-chrome-face-style]")
                                    expect(style).to_be_visible()
                                    expect(style).to_have_value("flat")
                                    style.select_option("solid")
                                    expect(solid).to_be_visible()
                                    row.get_by_label("部位", exact=True).select_option("head")
                                    row.get_by_label("部位の色").fill("#ffa500")
                                    light = solid.locator(".ui-face-light > :first-child")
                                    self.assertEqual(light.evaluate("e => getComputedStyle(e).fill"), "rgb(255, 165, 0)")
                                    self.assertEqual(page.evaluate('localStorage.getItem("pswb-face-style")'), "solid")
                                    page.goto(origin + "/two.html")
                                    page.wait_for_selector(".ui-chrome[data-js]")
                                    expect(solid).to_be_visible()
                                    self.assertEqual(light.evaluate("e => getComputedStyle(e).fill"), "rgb(255, 165, 0)")
                                    page.click('.ui-chrome [data-menu="settings"] > summary')
                                    expect(style).to_have_value("solid")
                                    style.select_option("flat")
                                    expect(solid).to_be_hidden()
                                    head = gaze.locator("svg > .ui-face-head")
                                    self.assertEqual(head.evaluate("e => getComputedStyle(e).fill"), "rgb(255, 165, 0)")
                                    self.assertIsNone(page.evaluate('localStorage.getItem("pswb-face-style")'))
                                    row.get_by_role("button", name="すべて既定に").click()
                                    self.assertEqual(head.evaluate("e => getComputedStyle(e).fill"), "rgb(253, 230, 138)")
                                    page.reload()
                                    page.wait_for_selector(".ui-chrome[data-js]")
                                    expect(solid).to_be_hidden()
                                    expect(gaze).to_be_visible()
                                finally:
                                    page.close()
                finally:
                    browser.close()

    @unittest.skipUnless(os.getenv("AOI_FACE_PROVIDER"), "requires the reviewed PSWB provider")
    def test_coordinate_reference_against_independent_spherical_geometry(self):
        """Use the actual PSWB module in Chromium before adopting it in Portfolio."""
        import math
        import btk
        from playwright.sync_api import expect, sync_playwright

        provider = Path(os.environ["AOI_FACE_PROVIDER"]).resolve()
        self.assertTrue((provider / "pswlib/coordinate_route.py").is_file())
        clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        code = r"""
import pathlib, sys
import pysaiyanweboo as ui
out=pathlib.Path(sys.argv[1])
points=[{"id":"a","label":"始点","lat":0,"lon":0},{"id":"b","label":"終点","lat":0,"lon":1},
        {"id":"p","label":"公開駅","lat":.001,"lon":.5},{"id":"outside","label":"範囲外","lat":.02,"lon":.5}]
spec={"id":"reference","point":{"lat":0,"lon":0,"label":"始点"},"end":{"lat":0,"lon":1,"label":"終点"},
      "places":points,"landmarks":["p","outside"],"radius":350}
(out/"index.html").write_text(ui.render_document(trusted_html=ui.coordinate_route_html(spec),
    scripts=("./js/coordinate-route.js",),css=ui.bundled_css()+ui.coordinate_route_css()),encoding="utf-8")
# The same catalogue, but the older coordinate selector uses the endpoint as its initial point.
# Its exact HTML must select b before binding; no Portfolio string repair is needed.
(out/"initial.html").write_text(ui.component_document("coordinates", {
    "id":"initial", "point":spec["end"], "places":points}), encoding="utf-8")
for name in ("coordinates.js","coordinate-route.js"):
    path=out/"js"/name
    path.parent.mkdir(exist_ok=True)
    path.write_text(ui.js_source(name),encoding="utf-8")
"""
        radius = 6371008.8

        def bearing(p, q):
            lat1, lon1, lat2, lon2 = map(math.radians, [*p, *q])
            return math.atan2(math.sin(lon2-lon1)*math.cos(lat2),
                              math.cos(lat1)*math.sin(lat2)-math.sin(lat1)*math.cos(lat2)*math.cos(lon2-lon1))

        def angular(p, q):
            lat1, lon1, lat2, lon2 = map(math.radians, [*p, *q])
            h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
            return 2*math.asin(math.sqrt(max(0,min(1,h))))

        cases = [
            ((0,0),(0,1),(.01,.5)),
            ((0,0),(0,1),(-.01,.5)),
            ((35.681236,139.767125),(35.6663,139.7583),(35.6751,139.7631)),
            ((0,179),(0,-179),(.01,180)),
            ((51.5,-.12),(48.86,2.35),(50.1,1.1)),
            ((-33.86,151.21),(-34.42,150.89),(-34.12,151.0)),
        ]
        expected = []
        for a,b,p in cases:
            ab, ap, delta = bearing(a,b), bearing(a,p), angular(a,p)
            expected.append({"distance_m":radius*angular(a,b),
                             "bearing":math.degrees(ab)%360,
                             "reverse":math.degrees(bearing(b,a))%360,
                             "cross_m":-radius*math.asin(math.sin(delta)*math.sin(ap-ab)),
                             "along_m":radius*math.atan2(math.sin(delta)*math.cos(ap-ab),math.cos(delta))})
        with tempfile.TemporaryDirectory(prefix="aoi-coordinate-reference-") as temporary:
            subprocess.run([sys.executable, "-S", "-c", code, temporary], cwd=provider,
                           env=clean_env, timeout=30, check=True)
            with btk.serve_static(temporary) as origin, sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
                try:
                    for width, theme in ((320,"dark"), (1280,"light")):
                        with self.subTest(width=width, theme=theme):
                            without_script=browser.new_page(viewport={"width":width,"height":900},
                                                             color_scheme=theme, java_script_enabled=False)
                            try:
                                without_script.goto(origin+"/initial.html")
                                self.assertEqual(without_script.locator("[data-place]").input_value(), "b")
                                self.assertEqual(without_script.locator("[data-place] option[selected]").count(), 1)
                            finally:
                                without_script.close()
                            page=browser.new_page(viewport={"width":width,"height":900},
                                                  color_scheme=theme, service_workers="block")
                            try:
                                errors, external = [], []
                                page.on("pageerror", lambda error: errors.append(str(error)))
                                page.on("request", lambda request: external.append(request.url)
                                        if not request.url.startswith(origin) else None)
                                page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin)
                                           else route.abort())
                                page.goto(origin+"/initial.html")
                                page.wait_for_selector("#initial[data-js]")
                                self.assertEqual(page.locator("[data-place]").input_value(),"b")
                                page.locator("[data-place]").select_option("p")
                                self.assertEqual(page.locator("[data-lat]").input_value(),"0.001000")
                                self.assertEqual(page.locator("[data-lon]").input_value(),"0.500000")
                                page.goto(origin+"/index.html")
                                expect(page.locator("[data-route-result]")).to_be_visible()
                                observed=page.evaluate("""async cases=>{
                                  const {referenceLine,referenceOffset}=await import('./js/coordinate-route.js');
                                  const point=([lat,lon])=>({lat,lon});
                                  return cases.map(([a,b,p])=>({...referenceLine(point(a),point(b)),...referenceOffset(point(a),point(b),point(p))}))
                                }""", cases)
                                for got,want in zip(observed,expected,strict=True):
                                    for field,value in want.items():
                                        self.assertTrue(math.isclose(got[field], value, rel_tol=1e-10, abs_tol=1e-6),
                                                        (field,got[field],value))
                                expect(page.locator("[data-route-marker]")).to_have_count(3)
                                expect(page.locator("[data-route-landmarks] li")).to_contain_text("公開駅")
                                page.locator("[data-route-pick]").select_option("p")
                                expect(page.locator("[data-observation-line]")).to_have_count(1)
                                expect(page.locator("[data-route-observation]")).to_contain_text("111.2 m / Left")
                                page.locator("[data-route-swap]").click()
                                page.locator("[data-route-pick]").select_option("p")
                                expect(page.locator("[data-route-observation]")).to_contain_text("111.2 m / Right")
                                page.locator("[data-route-start]").fill("0,180")
                                page.locator("[data-route-end]").fill("0,0")
                                page.locator("[data-route-show]").click()
                                expect(page.locator("[data-route-result]")).to_be_hidden()
                                expect(page.locator("[data-route-marker]")).to_have_count(0)
                                self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                                self.assertEqual(errors, [])
                                self.assertEqual(external, [])
                            finally:
                                page.close()
                finally:
                    browser.close()

    @unittest.skipUnless(os.getenv("AOI_FACE_PROVIDER"), "requires the reviewed PSWB provider")
    def test_rotor_replay_pauses_when_warm_joined_view_is_parked(self):
        """Aoi's real TOON record and PSWB's own native player/router, not a second clock."""
        import base64
        import btk
        from playwright.sync_api import expect, sync_playwright
        from aoi_paths import load_cli_args

        root = Path(__file__).resolve().parents[1]
        provider = Path(os.environ["AOI_FACE_PROVIDER"]).resolve()
        codec = load_cli_args().load_vendored("aoi_rotor_ui_toon", root / "vendor/json_structure.py")
        record = codec.parse_toon((root / "research/rotor_replay.md").read_text(encoding="utf-8").split("```toon\n", 1)[1].split("\n```", 1)[0])
        clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        code = r"""
from pathlib import Path
import json, sys
import pysaiyanweboo as ui
from pswlib.rotor_replay import rotor_replay_html
out = Path(sys.argv[1])
record = json.loads((out / "rotor.json").read_text())
child = ui.render_document(trusted_html=rotor_replay_html(record=record))
parts = ui.component_parts("views", [{"source":"tools/#rotation", "document":child, "framed":False}])
(out/"index.html").write_text(ui.render_document(trusted_html=parts["html"],
    css=ui.bundled_css()+parts["css"], scripts=("./views.js",)), encoding="utf-8")
(out/"views.js").write_text(parts["js"], encoding="utf-8")
"""
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNoaGgAAAMEAYFL09IQAAAAAElFTkSuQmCC")
        with tempfile.TemporaryDirectory(prefix="aoi-rotor-joined-") as temporary:
            (Path(temporary)/"rotor.json").write_text(json.dumps(record), encoding="utf-8")
            subprocess.run([sys.executable, "-S", "-c", code, temporary], cwd=provider,
                           env=clean_env, timeout=30, check=True)
            with btk.serve_static(temporary) as origin, sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
                try:
                    for width in (320, 1280):
                        for theme in ("light", "dark"):
                            with self.subTest(width=width, theme=theme):
                                page = browser.new_page(viewport={"width":width,"height":900},
                                                        color_scheme=theme, service_workers="block")
                                try:
                                    errors = []
                                    page.on("pageerror", lambda error: errors.append(str(error)))
                                    page.goto(origin+"/index.html#rotation")
                                    demo = page.locator("#rotor-replay")
                                    expect(demo).to_be_visible()
                                    page.evaluate("location.hash='home'")
                                    page.wait_for_function("uiViews.current==='home'")
                                    page.evaluate("location.hash='rotation'")
                                    expect(demo).to_be_visible()
                                    demo.locator("[data-rotor-appearance]").evaluate("e=>e.open=true")
                                    demo.locator("[data-rotor-file]").set_input_files(
                                        {"name":"sample.png","mimeType":"image/png","buffer":png})
                                    image=demo.locator("[data-rotor-image]")
                                    expect(image).to_be_visible()
                                    uri=image.get_attribute("src")
                                    play=demo.locator("[data-rotor-play]")
                                    play.click()
                                    demo.locator("[data-rotor-art]").evaluate("""e=>{
                                        const a=e.getAnimations()[0];window.rotorNative=a;
                                        a.playbackRate=0.01;a.currentTime=1000;
                                    }""")
                                    self.assertEqual(page.evaluate("rotorNative.playState"), "running")
                                    page.evaluate("location.hash='home'")
                                    page.wait_for_function("uiViews.current==='home'")
                                    page.wait_for_function("rotorNative.playState==='paused'",timeout=5000)
                                    self.assertEqual(page.evaluate("rotorNative.currentTime"),1000)
                                    page.evaluate("location.hash='rotation'")
                                    expect(demo).to_be_visible()
                                    expect(demo).to_have_attribute("data-rotor-sample","20")
                                    expect(play).to_have_attribute("aria-pressed","false")
                                    expect(image).to_have_attribute("src",uri)
                                    self.assertTrue(demo.locator("[data-rotor-art]").evaluate("e=>e.getAnimations()[0]===rotorNative"))
                                    play.click()
                                    self.assertEqual(page.evaluate("rotorNative.playState"),"running")
                                    play.click()
                                    self.assertEqual(errors, [])
                                finally:
                                    page.close()
                finally:
                    browser.close()

    @unittest.skipUnless(os.getenv("AOI_FACE_PROVIDER"), "requires the reviewed PSWB provider")
    def test_stick_scene_geometry_and_native_preview(self):
        """Five schematic scenes, independent angle checks and native preview operations."""
        import hashlib
        import math
        import btk
        from playwright.sync_api import expect, sync_playwright
        from aoi_paths import load_cli_args

        root = Path(__file__).resolve().parents[1]
        provider = Path(os.environ["AOI_FACE_PROVIDER"]).resolve()
        owner = Path(os.environ["AOI_PORTFOLIO"]).resolve()
        source = root / "research/stick_scene_replay.md"
        codec = load_cli_args().load_vendored("aoi_stick_scene_toon", root / "vendor/json_structure.py")
        record = codec.parse_toon(source.read_text(encoding="utf-8").split("```toon\n", 1)[1].split("\n```", 1)[0])
        self.assertEqual(codec.parse_toon(codec.dump_toon(record)), record)
        frames = record["preview"]["frames"]
        self.assertEqual(len(frames), 5)
        expected = [(-14.0, 166.0), (0.0, 166.0), (26.6, -153.4), (0.0, -26.6)]
        starts = [((0, 3), (4, 2)), ((0, 3), (4, 2)),
                  ((0, 2), (2, 3)), ((0, 2), (-2, 3))]
        for frame, angles, origins in zip(frames[:4], expected, starts):
            rays = [e for e in frame["screen"]["spatial"]["elements"] if "→" in e["name"]]
            self.assertEqual(len(rays), 2)
            for ray, degrees, origin in zip(rays, angles, origins):
                a, b = ray["points"]
                self.assertEqual(tuple(a), origin)
                self.assertEqual(round(math.degrees(math.atan2(b[1]-a[1], b[0]-a[0])), 1), degrees)
                self.assertTrue(ray["name"].endswith(f"{degrees:.1f}°"))
        self.assertEqual([e["name"] for e in frames[4]["screen"]["spatial"]["elements"][-5:]],
                         ["視覚：眼", "聴覚：耳", "嗅覚：鼻", "味覚：舌（口内）", "触覚：皮膚（手の例）"])
        with tempfile.TemporaryDirectory(prefix="aoi-stick-scene-") as temporary:
            path = Path(temporary) / "index.html"
            code = rf"""
from pathlib import Path
import hashlib, html, json, re, sys
from urllib.parse import unquote
from xml.etree import ElementTree as ET
sys.path.insert(0, {str(provider)!r})
import pysaiyanweboo as ui
import ascii_artist as aa
from pswlib import interactive_preview, render_market as market
from tools import rich_markdown as rich
from pswlib.interactive_preview import preview_html
assert hashlib.sha256(Path(interactive_preview.__file__).read_bytes()).hexdigest() == {hashlib.sha256((provider / 'pswlib/interactive_preview.py').read_bytes()).hexdigest()!r}
frames = {frames!r}
drawer = rich._dragowing()
for f in frames:
    spatial = f['screen']['spatial']
    spec = drawer.spatial_figure(**spatial)
    assert len(spec['data']) == len(spatial['elements'])
    # Both reviewed Drawer projections are real SVG: the pinned fixture
    # uses a percent-escaped data image, later releases use inline SVG.
    figure = drawer.figure_fence_html(json.dumps({{'kind':'spatial','args':spatial}}))
    inline = re.search(r'<svg\b.*?</svg>', figure, re.S)
    encoded = re.search(r'src="data:image/svg\+xml,([^"]+)"', figure)
    assert (inline is not None) != (encoded is not None)
    svg = ET.fromstring(inline[0] if inline else unquote(html.unescape(encoded[1])))
    assert svg.tag == '{{http://www.w3.org/2000/svg}}svg' and svg.get('viewBox')
    assert len(list(svg.iter('{{http://www.w3.org/2000/svg}}path'))) + len(list(svg.iter('{{http://www.w3.org/2000/svg}}polyline'))) > 0
try:
    drawer.spatial_figure(elements=[{{'type':'line','points':[[0,0], 'missing-anchor']}}])
except ValueError:
    pass
else:
    raise AssertionError('missing anchor not rejected')
h = rich.render_fragment(Path({str(source)!r}).read_text(encoding='utf-8'), build_time={{}})
child = ui.render_document(trusted_html=h, css=ui.bundled_css()+market.fragment_css(h,ascii_artist=aa))
parts=ui.component_parts('views',[{{'source':'tools/#pixel-toy','document':child,'framed':False}}])
out=Path({str(path)!r})
out.write_text(ui.render_document(trusted_html=parts['html'],css=ui.bundled_css()+parts['css'],scripts=('./views.js',)),encoding='utf-8')
(out.parent/'views.js').write_text(parts['js'],encoding='utf-8')
"""
            portfolio_python(owner, code)
            with btk.serve_static(temporary) as origin, sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
                try:
                    for width in (320, 1280):
                        for theme in ("light", "dark"):
                            with self.subTest(width=width, theme=theme):
                                page = browser.new_page(viewport={"width": width, "height": 900}, color_scheme=theme)
                                errors = []
                                page.on("pageerror", lambda e: errors.append(str(e)))
                                try:
                                    page.goto(origin + "/index.html#pixel-toy")
                                    page.locator("html").evaluate("(e,t)=>e.dataset.theme=t", "github-like" if theme == "light" else "terminal")
                                    demo = page.locator(".ui-preview")
                                    expect(demo).to_be_visible()
                                    expect(demo.locator("fieldset")).to_be_enabled()
                                    choice = demo.locator("[data-choice]")
                                    for i, frame in enumerate(frames):
                                        choice.select_option(str(i))
                                        expect(demo.locator("[data-status]")).to_have_text(frame["label"])
                                        expect(demo.locator("[data-frame]:visible")).to_have_count(1)
                                        svg = demo.locator("[data-frame]:visible :is(svg, img[src^='data:image/svg+xml,'])").first
                                        expect(svg).to_be_visible()
                                        self.assertGreater(svg.bounding_box()["width"], 100)
                                        self.assertTrue(svg.evaluate("(e) => e.tagName.toLowerCase() === 'svg' || (e.complete && e.naturalWidth > 100)"))
                                    demo.locator("[data-export]").click()
                                    expect(demo.locator("[data-spell-status]")).to_have_text("保存済み")
                                    demo.locator('[data-action="reset"]').click()
                                    expect(choice).to_have_value("0")
                                    demo.locator("[data-import]").click()
                                    expect(choice).to_have_value("4")
                                    page.evaluate("location.hash='home'")
                                    page.wait_for_function("uiViews.current==='home'")
                                    page.evaluate("location.hash='pixel-toy'")
                                    expect(demo).to_be_visible()
                                    expect(choice).to_have_value("4")
                                    demo.locator("[data-spell]").fill("broken")
                                    demo.locator("[data-import]").click()
                                    expect(demo.locator("[data-spell-status]")).to_have_text("復活の呪文が違います")
                                    expect(choice).to_have_value("4")
                                    self.assertEqual(errors, [])
                                    if os.getenv("AOI_STICK_EVIDENCE"):
                                        demo.screenshot(path=str(Path(os.environ["AOI_STICK_EVIDENCE"]) / f"stick-{width}-{theme}.png"))
                                finally:
                                    page.close()
                finally:
                    browser.close()

    def test_manuscript_and_editor(self):
        from btklib.page_text import page_text
        from playwright.sync_api import expect, sync_playwright
        from tools.dom_lab import build_demo

        root = Path(os.environ["AOI_PORTFOLIO"])
        stage = Path(os.environ["AOI_STAGE"])
        self.assertTrue((stage / "tools/index.html").is_file(), f"Build the Portfolio stage first: {stage}")
        manuscript = (root / "docs/fluidized-filter.md").read_text(encoding="utf-8")
        fragment = portfolio_python(root,
                                    "from tools import rich_markdown as r\n"
                                    "print(r.render_fragment(r.read('docs/fluidized-filter.md'), "
                                    "build_time={}, heading_ids=True), end='')")
        live = os.getenv("AOI_PORTFOLIO_LIVE") == "1"
        self.assertNotIn("language-toon", fragment)
        demo = build_demo(fragment)
        self.addCleanup(demo.close)
        _, url, _ = demo.launch(server_name="127.0.0.1", share=False, inbrowser=False,
                                prevent_thread_lock=True)
        with served_portfolio(root, stage, live=live) as (site, runtime), sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
            for width in (320, 1280):
                for theme in ("light", "dark"):
                    with self.subTest(width=width, theme=theme):
                        page = browser.new_page(viewport={"width": width, "height": 900},
                                                color_scheme=theme, service_workers="block")
                        try:
                            page.route("**/*", lambda route: route.continue_()
                                       if route.request.url.startswith((url, site.rstrip("/") + "/") + ((runtime,) if runtime else ()))
                                       else route.abort())
                            open_preview(page, url)
                            host = page.locator("#dom-lab")
                            expect(host).to_have_attribute("sandbox", "")
                            self.assertIn(fragment, host.get_attribute("srcdoc"))
                            frame = page.frame_locator("#dom-lab")
                            for selector in ("h1", "table", "math", ".dragowing-figure", ".ascii-artist-checklist"):
                                expect(frame.locator(selector).first).to_be_visible()
                            heading = frame.locator("h1").first.inner_text()
                            self.assertTrue(heading.strip())
                            self.assertIn(heading, page_text(fragment)["text"])
                            page.goto(site.rstrip("/") + "/tools/#better-than-word", wait_until="domcontentloaded")
                            toggle = page.locator("#rich-markdown-workspace > details > summary")
                            source = page.locator("#rich-markdown-source")
                            expect(source).to_be_hidden()
                            toggle.click(timeout=8000)
                            expect(source).to_be_visible()
                            self.assertTrue(source.input_value().strip())
                            if live:
                                source.fill(manuscript)
                                preview = page.frame_locator("#rich-markdown-live")
                                article = preview.locator("#rich-markdown-document")
                                expect(article.locator("h1")).to_have_text(heading, timeout=90000)
                                for selector in ("table", "math", ".dragowing-figure", ".ascii-artist-checklist"):
                                    expect(article.locator(selector).first).to_be_visible()
                                self.assertEqual(page_text(article.inner_html())["text"], page_text(fragment)["text"])
                                # An incomplete fence must remain visible as source and be recoverable.
                                malformed = manuscript + "\n```toon\nseries:\n  x[2]: 1\n```\n"
                                source.fill(malformed)
                                expect(article.locator(".rich-fence-error").last).to_be_visible(timeout=60000)
                                source.fill(manuscript + "\n## Aoi recovery\n")
                                expect(article.get_by_role("heading", name="Aoi recovery")).to_be_visible(timeout=60000)
                                expect(article.locator(".rich-fence-error")).to_have_count(0)
                                source.fill(manuscript)
                                expect(article.get_by_role("heading", name="Aoi recovery")).to_have_count(0)
                                self.assertEqual(page_text(article.inner_html())["text"], page_text(fragment)["text"])
                            toggle.press("Enter")
                            expect(source).to_be_hidden()
                        finally:
                            page.close()
            browser.close()


    @unittest.skipUnless(os.getenv("AOI_PORTFOLIO_LIVE") == "1", "requires the real Portfolio Worker")
    def test_provider_editor_and_chart_operations(self):
        root = Path(os.environ["AOI_PORTFOLIO"])
        stage = Path(os.environ["AOI_STAGE"])
        # Portfolio owns these fine-grained checks, Aoi delegates to the exact checkout.
        tests = (
            "test_rich_markdown_live_esm_appearance",
            "test_rich_markdown_line_chart_time_moves_by_scrolling_its_strip",
            "test_spectral_readouts_are_local_and_independent",
            "test_molecule_viewer_loads_3dmol_on_demand_and_turns_the_atoms",
        )
        # Once a reviewed Portfolio revision includes the new contracts,
        # require its real Chromium operations in this same Aoi lane.
        # A pinned older fixture does not silently pretend to have them.
        document = root / "docs/chemistry-physics-formulas.md"
        if document.is_file() and "checked-equation" in document.read_text(encoding="utf-8"):
            tests += ("test_reviewed_equations_across_three_workshops",)
        # MAKIMONO owns the pinned renderer. Check the real delivered bytes before handing it to the existing browser test.
        import hashlib
        module = stage / "tools/vendor/3dmol.mjs"
        receipt = json.loads(module.with_name("3dmol.build.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256(module.read_bytes()).hexdigest(), receipt["module"]["sha256"])
        self.assertEqual(receipt["module"]["bytes"], module.stat().st_size)
        with served_portfolio(root, stage, live=True) as (site, _), tempfile.TemporaryDirectory() as temporary:
            report = Path(temporary) / "junit.xml"
            env = {**os.environ, "STUDIO_ORIGIN": site}
            env.setdefault("STUDIO_CLIPBOARD_EVIDENCE", temporary)
            if os.getenv("AOI_CHROME"):
                env["STUDIO_CHROME"] = os.environ["AOI_CHROME"]
            subprocess.run([sys.executable, "-m", "pytest", "-q", "-rs",
                            "--junitxml", str(report), *["tests/studio_routes_browser.py::" + test for test in tests]],
                           cwd=root, env=env, timeout=480, check=True)
            cases = ElementTree.parse(report).findall(".//testcase")
            self.assertTrue(cases, "Portfolio reported no executed tests")
            for test in tests:
                self.assertTrue(any(case.attrib["name"].startswith(test) for case in cases), test)
            self.assertFalse(any(case.find("skipped") is not None for case in cases), "Portfolio operation test was skipped")
            for width in (320, 1280):
                self.assertTrue(any(case.attrib["name"] == f"test_molecule_viewer_loads_3dmol_on_demand_and_turns_the_atoms[{width}]"
                                    for case in cases), f"missing molecule PNG case at {width}px")


    def test_preview_startup_under_script_delay_failure_and_reload(self):
        from playwright.sync_api import expect, sync_playwright
        from tools.dom_lab import build_demo

        demo = build_demo("<h1>Gradio boot check</h1>")
        self.addCleanup(demo.close)
        _, url, _ = demo.launch(server_name="127.0.0.1", share=False, inbrowser=False,
                                prevent_thread_lock=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
            try:
                for delay in (0.05, 0.25, 0.75):
                    with self.subTest(delay=delay), browser.new_context(service_workers="block") as context:
                        page = context.new_page()
                        mode = "delay"
                        delayed, blocked = [], []

                        def startup(route):
                            request = route.request
                            if not request.url.startswith(url):
                                route.abort()
                            elif request.resource_type == "script" and mode == "block":
                                blocked.append(request.url)
                                route.abort()
                            elif request.resource_type == "script" and mode == "delay" and not delayed:
                                delayed.append(request.url)
                                time.sleep(delay)  # Delay only one actual app script, never the whole request set.
                                route.continue_()
                            else:
                                route.continue_()

                        page.route("**/*", startup)
                        open_preview(page, url)
                        self.assertTrue(delayed, "no local app script was delayed")
                        frame = page.frame_locator("#dom-lab")
                        expect(frame.get_by_role("heading", name="Gradio boot check")).to_be_visible()

                        mode = "block"
                        with self.assertRaisesRegex(AssertionError, "did not mount within 1200 ms"):
                            open_preview(page, url, mount_ms=1200, reload=True)
                        self.assertTrue(blocked, "no local app script was blocked")

                        mode = "pass"
                        open_preview(page, url, reload=True)
                        expect(frame.get_by_role("heading", name="Gradio boot check")).to_be_visible()
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
