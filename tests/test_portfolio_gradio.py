"""Local integration with trusted sibling checkouts on Linux (same Python minor).

From their parent directory, with Playwright Chromium installed or AOI_CHROME set:

    export AOI_PORTFOLIO="$PWD/portfolio" AOI_STAGE="$(mktemp -d)"
    (cd portfolio && uv run --locked --only-group preview python scripts/project_pages.py --stage "$AOI_STAGE")
    (cd pswb && uv sync --locked --group gradio)
    packages=$(portfolio/.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
    PYTHONPATH="$packages:$PWD/pswb" pswb/.venv/bin/python aoi/tests/test_portfolio_gradio.py

The Gradio fragment uses the science note. The public editor opens its own
default manuscript. This checks native disclosure and leaves the Worker offline.
"""
import os
from pathlib import Path
import subprocess
import unittest


@unittest.skipUnless(os.getenv("AOI_PORTFOLIO"), "requires the local Portfolio preview")
class PortfolioGradio(unittest.TestCase):
    def test_manuscript_and_editor(self):
        import btk
        from btklib.page_text import page_text
        from playwright.sync_api import expect, sync_playwright
        from tools.dom_lab import build_demo

        root = Path(os.environ["AOI_PORTFOLIO"])
        stage = Path(os.environ["AOI_STAGE"])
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
                            page.goto(url, wait_until="domcontentloaded")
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


if __name__ == "__main__":
    unittest.main()
