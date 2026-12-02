"""Stdlib temporary compression, strict restore and standard tar interoperability."""
import hashlib
import io
import random
import tarfile
import tempfile
import unittest
import zlib
from pathlib import Path

from queryu import CacheIntegrityError, archive, temporary_compressed, _spell


class TemporaryTests(unittest.TestCase):
    def test_round_trip_rollover_and_repeat(self):
        with tempfile.TemporaryDirectory() as directory:
            rng = random.Random(108)
            with temporary_compressed(spool_limit=1024, directory=directory) as cache:
                digest = hashlib.sha256()
                for _ in range(128):
                    block = rng.randbytes(65536)
                    cache.write(block)
                    digest.update(block)
                self.assertEqual(cache.size, 8 << 20)
                self.assertEqual(cache.sha256, digest.hexdigest())
                self.assertTrue(cache._stream._rolled)
                for _ in range(2):
                    with cache.restore() as raw:
                        self.assertEqual(hashlib.file_digest(raw, "sha256").hexdigest(), cache.sha256)
                    self.assertTrue(raw.closed)
                with self.assertRaises(ValueError):
                    cache.write(b"late")
            self.assertTrue(cache._stream.closed)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_empty_ram_and_disk(self):
        for limit in (1024, 0):
            with temporary_compressed(spool_limit=limit, max_bytes=0) as cache:
                self.assertEqual(cache.size, 0)
                if limit:
                    self.assertFalse(cache._stream._rolled)
                with cache.restore() as raw:
                    self.assertEqual(raw.read(), b"")

    def test_tamper(self):
        for corrupt in (lambda b: b[:-1], lambda b: b + b"x",
                        lambda b: zlib.compress(b"z" * 100), lambda b: zlib.compress(b"z" * 101),
                        lambda b: b + zlib.compress(b"")):
            with temporary_compressed() as cache:
                cache.write(b"a" * 100)
                cache._seal()
                stream = cache._stream
                stream.seek(0)
                damaged = corrupt(stream.read())
                stream.seek(0)
                stream.write(damaged)
                stream.truncate()
                with self.assertRaises(CacheIntegrityError):
                    with cache.restore():
                        self.fail("corrupt bytes exposed")

    def test_limit_and_exception_cleanup(self):
        with self.assertRaisesRegex(ValueError, "max_bytes"):
            with temporary_compressed(max_bytes=2) as cache:
                cache.write(b"abc")
        self.assertTrue(cache._stream.closed)
        with self.assertRaises(RuntimeError):
            with temporary_compressed(spool_limit=0) as cache:
                cache.write(b"abc")
                with cache.restore() as raw:
                    raise RuntimeError("consumer error")
        self.assertTrue(raw.closed)
        self.assertTrue(cache._stream.closed)

    def test_streaming_tar(self):
        with temporary_compressed(spool_limit=1024) as cache:
            with tarfile.open(fileobj=cache, mode="w|") as tar:
                for name, data in [("x", b"abc"), ("y", b"\x00\xff")]:
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
            with cache.restore() as raw, tarfile.open(fileobj=raw, mode="r:") as tar:
                self.assertEqual(tar.extractfile("x").read(), b"abc")
                self.assertEqual(tar.extractfile("y").read(), b"\x00\xff")

    def test_archive_temporary_matches_ordinary_tar(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            (source / "x").write_bytes(b"\x00\xff" * 5000)
            (source / "y").write_bytes(b"another member")
            ordinary = root / "out.tar"
            report = archive.pack(source, ordinary)
            with archive.temporary(source, spool_limit=128, directory=root) as payload:
                self.assertEqual(payload.sha256, report["sha256"])
                with payload.restore() as raw:
                    self.assertEqual(raw.read(), ordinary.read_bytes())
            self.assertFalse((source / "out.tar").exists())
            with self.assertRaisesRegex(ValueError, "inside"):
                with archive.temporary(source, directory=source):
                    self.fail("self-inclusion allowed")

    def test_cccc_existing_api(self):
        content = b"ACGT\n" * 1000
        with temporary_compressed() as payload:
            payload.write(content)
            for kinds in (64, 128, 4096):
                self.assertEqual(zlib.decompress(_spell().unspell(payload.spell(kinds), kinds)), content)


if __name__ == "__main__":
    unittest.main()
