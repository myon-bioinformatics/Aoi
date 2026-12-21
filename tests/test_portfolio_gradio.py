"""Local integration with trusted sibling checkouts on Linux (same Python minor).

From their parent directory, with Playwright Chromium installed or AOI_CHROME set:

    export AOI_PORTFOLIO="$PWD/portfolio" AOI_STAGE="$(mktemp -d)"
    (cd portfolio && uv run --locked --only-group preview python scripts/project_pages.py --stage "$AOI_STAGE")
    (cd pswb && uv sync --locked --group gradio)
    packages=$(portfolio/.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
    PYTHONPATH="$packages:$PWD/pswb" pswb/.venv/bin/python aoi/tests/test_portfolio_gradio.py

The Gradio fragment uses the science note. The public editor opens its own
default manuscript. This checks native disclosure and leaves the Worker offline.
After a Portfolio, PSWB or BTK update, rebuild the staged site and rerun with the
actual updated checkouts. The boot test also checks delay, missing runtime and reload.
"""
import os
from pathlib import Path
import subprocess
import time
import unittest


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


@unittest.skipUnless(os.getenv("AOI_PORTFOLIO"), "requires the local Portfolio preview")
class PortfolioGradio(unittest.TestCase):
    def test_manuscript_and_editor(self):
        import btk
        from btklib.page_text import page_text
        from playwright.sync_api import expect, sync_playwright
        from tools.dom_lab import build_demo

        root = Path(os.environ["AOI_PORTFOLIO"])
        stage = Path(os.environ["AOI_STAGE"])
        self.assertTrue((stage / "tools/index.html").is_file(), f"Build the Portfolio stage first: {stage}")
        fragment = subprocess.check_output([
            str(root / ".venv/bin/python"), "-c",
            "from tools import rich_markdown as r\n"
            "print(r.render_fragment(r.read('docs/fluidized-filter.md'), "
            "build_time={}, heading_ids=True), end='')",
        ], cwd=root, encoding="utf-8", env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
        self.assertNotIn("language-toon", fragment)
        demo = build_demo(fragment)
        self.addCleanup(demo.close)
        _, url, _ = demo.launch(server_name="127.0.0.1", share=False, inbrowser=False,
                                prevent_thread_lock=True)
        with btk.serve_static(stage) as site, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("AOI_CHROME"))
            for width in (320, 1280):
                for theme in ("light", "dark"):
                    with self.subTest(width=width, theme=theme):
                        page = browser.new_page(viewport={"width": width, "height": 900},
                                                color_scheme=theme, service_workers="block")
                        try:
                            page.route("**/*", lambda route: route.continue_()
                                       if route.request.url.startswith((url, site.rstrip("/") + "/"))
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
                            toggle.press("Enter")
                            expect(source).to_be_hidden()
                        finally:
                            page.close()
            browser.close()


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
