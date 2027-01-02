"""Offline checks for the opt-in browser-runtime research entry point."""
import base64
import hashlib
import io
from pathlib import Path
import tarfile
import tempfile
import unittest

from research import browser_runtime_benchmark as bench


def receipt(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class BrowserRuntimeBenchmarkTest(unittest.TestCase):
    def test_exact_source_and_runtime_receipts(self):
        self.assertEqual(len(bench.SOURCES), 15)
        self.assertEqual(sum(row["bytes"] for row in bench.SOURCES), 639258)
        self.assertEqual(len({row["path"] for row in bench.SOURCES}), 15)
        for row in bench.SOURCES + bench.RUST_DEMO + bench.PSWB:
            self.assertRegex(row["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(row["bytes"], 0)
        self.assertEqual(set(bench.PACKAGES), {"pyodide", "micropython", "brython"})
        self.assertEqual(bench.PACKAGES["pyodide"]["version"], "314.0.8")

    def test_changed_asset_is_not_accepted(self):
        good = b"owned fixture"
        self.assertEqual(bench.verify_bytes(good, receipt(good)), good)
        with self.assertRaises(ValueError):
            bench.verify_bytes(good[:-1], receipt(good))
        with self.assertRaises(ValueError):
            bench.verify_bytes(b"other fixture", receipt(good))

    def test_package_whitelist_and_checksum(self):
        original = b"original"
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as writer:
            for path, data in (("package/runtime.js", original), ("package/unneeded.js", b"skip")):
                member = tarfile.TarInfo(path)
                member.size = len(data)
                writer.addfile(member, io.BytesIO(data))
        raw = archive.getvalue()
        spec = {"tar_bytes": len(raw), "tar_sha256": hashlib.sha256(raw).hexdigest(),
                "dist_integrity": "sha512-" + base64.b64encode(hashlib.sha512(raw).digest()).decode(),
                "files": [{"path": "runtime.js", **receipt(original)}]}
        self.assertEqual(bench.package_files(raw, spec), {"runtime.js": original})
        with self.assertRaises(ValueError):
            bench.package_files(raw, {**spec, "dist_integrity": "invalid"})
        with self.assertRaises(ValueError):
            bench.package_files(raw, {**spec, "files": [{"path": "missing.js", **receipt(original)}]})

    def test_no_output_overwrite_or_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bench.write_once(root, "one/two", b"exact")
            bench.write_once(root, "one/two", b"exact")
            with self.assertRaises(ValueError):
                bench.write_once(root, "one/two", b"changed")
            with self.assertRaises(ValueError):
                bench.write_once(root, "../elsewhere", b"blocked")
            self.assertEqual((root / "one/two").read_bytes(), b"exact")

    def test_partial_or_failed_workload_is_not_a_pass(self):
        self.assertEqual(set(bench.compare(bench.GOLDEN_RESULTS).values()), {"match"})
        one = {"numeric_builtin": bench.GOLDEN_RESULTS["numeric_builtin"],
               "canonical_compression": {"status": "error"}}
        result = bench.compare(one)
        self.assertEqual(result["numeric_builtin"], "match")
        self.assertTrue(all(status == "unsupported_or_mismatch" for key, status in result.items()
                            if key != "numeric_builtin"))
        with self.assertRaises(ValueError):
            bench.compare(None)

    def test_direct_requires_all_raw_golden_contexts(self):
        contexts = [dict(mode=mode, run=i, status="ok",
                         result={"runs": [{"results": bench.GOLDEN_RESULTS}] * 6})
                    for mode in ("index.html", "strict.html") for i in range(3)]
        self.assertTrue(bench.direct_exact({"results": contexts}))
        self.assertFalse(bench.direct_exact({"results": contexts[:-1]}))
        self.assertFalse(bench.direct_exact({"results": contexts[:-1] + [contexts[0]]}))
        failed = {**contexts[-1], "result": {"runs": [{"results": {}}] * 6}}
        self.assertFalse(bench.direct_exact({"results": contexts[:-1] + [failed]}))


if __name__ == "__main__":
    unittest.main()
