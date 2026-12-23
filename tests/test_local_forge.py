"""🧪 hub tests (the former local_forge.py, now the hub section of nagoyaction.py; from olnm) — `python -m unittest discover`.

The forge binary is the stand-in tests/fixtures/fake_forgejo.py. FailurePaths (at the end) checks that
failure paths never announce a completed startup or commit an unapplied dial.
"""
import contextlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock


from nagoyalib import load_cli_args


ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="olnm-"))
sys.path.insert(0, str(ROOT))
# 🏠 OLNM_HOME / DIAL_FILE は import 時に読むので、他のテストが先に import した nagoyaction とは別の実体を読む
with mock.patch.dict(os.environ, OLNM_HOME=str(TMP / "home"), DIAL_FILE=str(TMP / "dial")):
    _spec = importlib.util.spec_from_file_location("forge_subject", ROOT / "nagoyaction.py")
    olnm = importlib.util.module_from_spec(_spec)
    sys.modules[_spec.name] = olnm  # dataclass は自分のモジュールを sys.modules から引く（3.11・3.12）
    _spec.loader.exec_module(olnm)
PORT = 3777


def git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, text=True, capture_output=True, check=True).stdout.strip()


def reset_forge():
    olnm.hub_down()
    shutil.rmtree(olnm.FORGE, ignore_errors=True)
    olnm.DIAL_FILE.unlink(missing_ok=True)


class HubBase(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=str(TMP / "gitconfig"))
        patcher.start()
        self.addCleanup(patcher.stop)
        reset_forge()
        olnm.BIN.parent.mkdir(parents=True)
        shutil.copy(ROOT / "tests" / "fixtures" / "fake_forgejo.py", olnm.BIN); olnm.BIN.chmod(0o755)
        self.wt = TMP / "wt"; shutil.rmtree(self.wt, ignore_errors=True); self.wt.mkdir()
        git("init", "-q", "-b", "main", cwd=self.wt)
        (self.wt / "a").write_text("a"); git("add", ".", cwd=self.wt)
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", cwd=self.wt)

    def tearDown(self):
        olnm.hub_down()


class TestHubInit(HubBase):
    def test_init_writes_ini_token_dial_and_git_auth(self):
        st = olnm.hub_init(port=PORT, password="pw")
        ini = olnm.INI.read_text()
        for line in (f"HTTP_PORT = {PORT}", "HTTP_ADDR = 127.0.0.1", "DISABLE_SSH = true", "OFFLINE_MODE = true", "DB_TYPE = sqlite3"):
            self.assertIn(line, ini)
        self.assertTrue(st["token"].startswith("fake-token"))
        self.assertEqual(oct(olnm.FSTATE.stat().st_mode)[-3:], "600")
        self.assertEqual(olnm.read_dial(), 1)
        self.assertIn("Authorization: Basic", git("config", "--global", f"http.http://localhost:{PORT}/.extraHeader", cwd=TMP))

    def test_up_down_idempotent(self):
        olnm.hub_init(port=PORT, password="pw")
        pid = olnm.hub_up(); self.assertTrue(olnm._running())
        self.assertEqual(olnm.hub_up(), pid)
        olnm.hub_down(); self.assertFalse(olnm._running())

    def test_install_from_carried_file_checks_sidecar(self):
        src = TMP / "forgejo-9.9.9-linux-amd64"; src.write_bytes(b"binary")
        side = TMP / "forgejo-9.9.9-linux-amd64.sha256"
        side.write_text("deadbeef  x\n")
        with self.assertRaises(SystemExit):
            olnm.hub_install(src=str(src))
        side.write_text(olnm._sha256(src) + "  x\n")
        olnm.hub_install(src=str(src)); self.assertEqual(olnm.BIN.read_bytes(), b"binary")


    def test_bundle_flavor_urls_and_sha_check(self):
        seen = []
        def fake_fetch(url, dest=None, timeout=0):
            seen.append(url)
            data = b"bin" if not url.endswith(".sha256") else (olnm.hashlib.sha256(b"bin").hexdigest() + "  x\n").encode()
            if dest:
                dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(data)
            return data
        with mock.patch.object(olnm, "_fetch", fake_fetch):
            path = olnm.hub_bundle(str(TMP / "carry"), version="1.2.3", flavor="gitea")
        self.assertEqual(seen[0], "https://github.com/go-gitea/gitea/releases/download/v1.2.3/gitea-1.2.3-linux-amd64")
        self.assertEqual(path.name, "gitea-1.2.3-linux-amd64")
        self.assertTrue((TMP / "carry" / "nagoyaction.py").exists())
        with mock.patch.object(olnm, "_fetch", lambda url, dest=None, timeout=0: b"bin" if not url.endswith(".sha256") else b"bad  x"):
            with self.assertRaises(SystemExit):
                olnm.hub_bundle(str(TMP / "carry2"), version="1.2.3")


    def test_latest_falls_back_to_verified(self):
        def blocked(*a, **k):
            raise olnm.urllib.error.URLError("blocked")
        with mock.patch.object(olnm, "_fetch", blocked), mock.patch.object(olnm, "_open", blocked):
            self.assertEqual(olnm._latest_version("gitea"), olnm.VERIFIED["gitea"])
            with self.assertRaises(SystemExit):
                olnm._latest_version("forgejo")

    def test_ini_pins_public_url(self):
        olnm.hub_init(port=PORT, password="pw")
        self.assertIn("PUBLIC_URL_DETECTION = legacy", olnm.INI.read_text())


class TestHub(HubBase):
    def setUp(self):
        super().setUp(); olnm.hub_init(port=PORT, password="pw"); olnm.hub_up()

    def test_repo_add_creates_forge_repo_and_remotes(self):
        olnm.hub_repo_add(str(self.wt), github="me/wt")
        self.assertEqual(set(git("remote", cwd=self.wt).split()), {"origin", "local", "bare", "github"})
        self.assertEqual([r["name"] for r in olnm.hub_api("GET", "/user/repos")], ["wt"])
        olnm.hub_repo_add(str(self.wt), github="me/wt")
        self.assertEqual(len(olnm.hub_api("GET", "/user/repos")), 1)

    def test_dial_moves_origin_and_forge(self):
        olnm.hub_repo_add(str(self.wt), github="me/wt")
        origin = lambda: git("remote", "get-url", "origin", cwd=self.wt)
        olnm.dial(0); self.assertEqual(origin(), str(olnm.BARE / "wt.git")); self.assertFalse(olnm._running())
        olnm.dial(1); self.assertIn(f"localhost:{PORT}/admin/wt.git", origin()); self.assertTrue(olnm._running())
        olnm.dial(3); self.assertEqual(origin(), "https://github.com/me/wt.git")
        self.assertEqual(olnm.read_dial(), 3)

    @mock.patch.object(olnm, "_github_token", return_value="ghtok")
    def test_dial2_push_mirror_once(self, _tok):
        olnm.hub_repo_add(str(self.wt), github="me/wt")
        olnm.dial(2); olnm.dial(2)
        mirrors = olnm.hub_api("GET", "/repos/admin/wt/push_mirrors")
        self.assertEqual(len(mirrors), 1)
        self.assertEqual(mirrors[0]["remote_address"], "https://github.com/me/wt.git")

    def test_labels_and_issues(self):
        olnm.hub_repo_add(str(self.wt))
        olnm.hub_labels(str(self.wt)); olnm.hub_labels(str(self.wt))
        names = [l["name"] for l in olnm.hub_api("GET", "/repos/admin/wt/labels")]
        self.assertIn("bug", names); self.assertEqual(len(names), len(set(names)))
        it = olnm.hub_issue_new("crash", labels=["bug", "nope"], path=str(self.wt))
        self.assertEqual([l["name"] for l in it["labels"]], ["bug"])
        self.assertEqual([i["title"] for i in olnm.hub_issue_ls(str(self.wt))], ["crash"])

    def test_pr_waits_for_branch_then_opens(self):
        olnm.hub_repo_add(str(self.wt))
        git("switch", "-qc", "fix", cwd=self.wt)
        bare = olnm.BARE / "wt.git"
        git("remote", "set-url", "local", str(bare), cwd=self.wt)  # fake forge has no git transport; push lands in bare
        pr = olnm.hub_pr_new("fix crash", path=str(self.wt))
        self.assertEqual((pr["number"], pr["head"]["ref"], pr["base"]["ref"]), (1, "fix", "main"))
        self.assertEqual([p["title"] for p in olnm.hub_pr_ls(str(self.wt))], ["fix crash"])

    def test_sync_bare_and_skip_github_below_dial2(self):
        olnm.hub_repo_add(str(self.wt), github="me/wt")
        res = olnm.hub_sync()
        self.assertTrue(res["wt:bare"]); self.assertNotIn("wt:github", res)
        self.assertEqual(git("--git-dir", str(olnm.BARE / "wt.git"), "rev-parse", "main", cwd=TMP), git("rev-parse", "main", cwd=self.wt))

    def test_bad_token(self):
        with self.assertRaises(SystemExit) as e:
            olnm.hub_api("GET", "/user/repos", token="wrong")
        self.assertIn("401", str(e.exception))


class TestDialNames(unittest.TestCase):
    """🎛️ People type names; the shared dial file keeps the digit (olnm reads the same file)."""

    def setUp(self):
        reset_forge()

    def test_names_digits_and_rejects(self):
        for given, level in (("offline", 0), ("Local", 1), (" mirror ", 2), ("github", 3), ("2", 2), (0, 0)):
            with self.subTest(given=given):
                self.assertEqual(olnm.dial_level(given), level)
        for bad in ("4", "mirorr", "", True, 7):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                olnm.dial_level(bad)

    def test_dial_by_name_stores_digit_and_shows_name_first(self):
        self.assertEqual(olnm.dial("mirror"), 2)
        self.assertEqual(olnm.DIAL_FILE.read_text().strip(), "2")
        self.assertEqual(olnm.dial_label(2), "🔁 mirror (2)")
        with self.assertRaises(SystemExit) as e:
            olnm.dial("mirorr")
        self.assertIn("offline, local, mirror, github", str(e.exception))
        self.assertEqual(olnm.read_dial(), 2)  # a rejected name changes nothing


_cli_args = load_cli_args()


def nagoyaction(*argv, home):
    # run_cli decodes stdout/stderr as UTF-8 and these tests read the dial emoji: make the child emit UTF-8.
    env = _cli_args.build_env({"OLNM_HOME": str(home), "DIAL_FILE": str(home / "dial"), "PYTHONIOENCODING": "utf-8"})
    result = _cli_args.run_cli(ROOT / "nagoyaction.py", *argv, env=env, timeout=60)
    assert not result.timed_out, result.stderr  # a hang past 60 s still fails the test
    return result


class TestNagoyactionHub(unittest.TestCase):
    """🏠 nagoyaction.py hub … hands every argument to the hub section (exit codes included)."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="nagoyaction-hub-"))
        self.addCleanup(shutil.rmtree, self.home, True)

    def test_dial_and_status_through_nagoyaction(self):
        self.assertIn("🔁 mirror (2)", nagoyaction("hub", "dial", "mirror", home=self.home).stdout)
        self.assertEqual((self.home / "dial").read_text().strip(), "2")
        shown = nagoyaction("hub", "dial", home=self.home)
        self.assertEqual(shown.returncode, 0)
        self.assertIn("🔁 mirror (2)", shown.stdout)
        self.assertIn("🔁 mirror (2) | ⚪ down", nagoyaction("hub", "status", home=self.home).stdout)
        # 📤 --format json|toon: the data status / dial / repo ls return, without the 📋 lines
        status = json.loads(nagoyaction("hub", "status", "--format", "json", home=self.home).stdout)
        self.assertEqual((status["dial"], bool(status["pid"]), status["repos"]), (2, False, {}))
        from nagoyalib import load_json_structure
        toon = load_json_structure()
        for argv, expected in ((("status",), status), (("dial",), 2), (("repo", "ls"), {})):
            shown = nagoyaction("hub", *argv, "--format", "toon", home=self.home)
            self.assertEqual((shown.returncode, toon.parse_toon(shown.stdout)), (0, expected), shown.stderr)

    def test_help_and_typos_reach_hub(self):
        helped = nagoyaction("hub", "dial", "--help", home=self.home)
        self.assertEqual(helped.returncode, 0)
        self.assertIn("usage: nagoyaction hub dial", helped.stdout)
        self.assertNotIn("hub hub", helped.stdout)  # the hub parser's internal "hub" stays hidden
        typo = nagoyaction("hub", "dial", "mirorr", home=self.home)
        self.assertEqual(typo.returncode, 2)
        self.assertIn("invalid choice: 'mirorr'", typo.stderr)
        if sys.version_info >= (3, 14):
            self.assertIn("maybe you meant 'mirror'?", typo.stderr)
        self.assertFalse((self.home / "dial").exists())

    def test_python_callable_by_name(self):
        code = ("import os, sys; sys.path.insert(0, sys.argv[1]); import nagoyaction;"
                " sys.exit(nagoyaction.hub('dial', 'local'))")
        env = _cli_args.build_env({"OLNM_HOME": str(self.home), "DIAL_FILE": str(self.home / "dial")})
        run = _cli_args.run_command(_cli_args.Command((sys.executable, "-c", code, str(ROOT))), env=env, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual((self.home / "dial").read_text().strip(), "1")


# ──── failure paths: a separate module instance, so patches never touch `olnm` above ────

spec = importlib.util.spec_from_file_location("forge_failure_subject", ROOT / "nagoyaction.py")
f = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = f
spec.loader.exec_module(f)


class FailurePaths(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for name, path in {"LOG": root / "log", "PID": root / "pid",
                           "FSTATE": root / "state", "DIAL_FILE": root / "dial"}.items():
            patch = mock.patch.object(f, name, path)
            patch.start()
            self.addCleanup(patch.stop)
        self.child = mock.Mock(pid=123456)
        self.child.poll.return_value = None
        for name, value in {"_running": 0, "hub_port": 3000}.items():
            patch = mock.patch.object(f, name, return_value=value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(f.subprocess, "Popen", return_value=self.child)
        patch.start()
        self.addCleanup(patch.stop)

    def test_timeout_fails_cli_and_reaps_only_own_child(self):
        with mock.patch.object(f, "_fetch", side_effect=f.urllib.error.URLError("offline")), \
             mock.patch.object(f.time, "sleep"), mock.patch.object(f.os, "kill") as kill:
            with self.assertRaisesRegex(SystemExit, "timed out"):
                f.local_forge_main(["up"])
        self.child.terminate.assert_called_once()
        self.child.wait.assert_called_once_with(timeout=5)
        kill.assert_not_called()
        self.assertFalse(f.PID.exists())

    def test_early_exit_does_not_accept_other_server_health(self):
        self.child.poll.return_value = 1
        with mock.patch.object(f, "_fetch") as fetch:
            with self.assertRaisesRegex(SystemExit, "exited"):
                f.hub_up()
        fetch.assert_not_called()
        self.child.terminate.assert_not_called()
        self.assertFalse(f.PID.exists())

    def test_child_exit_during_health_check_is_failure(self):
        self.child.poll.side_effect = [None, 1, 1]
        with mock.patch.object(f, "_fetch", return_value=b"healthy"):
            with self.assertRaisesRegex(SystemExit, "exited"):
                f.hub_up()
        self.child.terminate.assert_not_called()

    def test_success_keeps_child_and_pid(self):
        with mock.patch.object(f, "_fetch", return_value=b"healthy"):
            self.assertEqual(f.hub_up(), self.child.pid)
        self.child.terminate.assert_not_called()
        self.assertEqual(f.PID.read_text(), str(self.child.pid))

    def test_replaced_pid_is_not_removed_or_signalled(self):
        def failed(*a, **kw):
            f.PID.write_text("987654")
            raise OSError("injected startup failure")
        with mock.patch.object(f, "_fetch", side_effect=failed), mock.patch.object(f.os, "kill") as kill:
            with self.assertRaises(OSError):
                f.hub_up()
        self.assertEqual(f.PID.read_text(), "987654")
        kill.assert_not_called()
        self.child.terminate.assert_called_once()

    def test_unresponsive_child_is_killed_and_reaped(self):
        self.child.wait.side_effect = [f.subprocess.TimeoutExpired("forge", 5), 0]
        with mock.patch.object(f, "_fetch", side_effect=RuntimeError("failure")):
            with self.assertRaises(RuntimeError):
                f.hub_up()
        self.child.kill.assert_called_once()
        self.assertEqual(self.child.wait.call_count, 2)

    def test_apply_failure_does_not_commit_dial_or_claim_success(self):
        f.FSTATE.write_text("{}")
        f.DIAL_FILE.write_text("3\n")
        output, errors = io.StringIO(), io.StringIO()
        with mock.patch.object(f, "_hub_apply", side_effect=SystemExit("apply failed")), \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            with self.assertRaises(SystemExit):
                f.dial(1)
        self.assertEqual(f.DIAL_FILE.read_text(), "3\n")
        self.assertNotIn("→", output.getvalue())
        self.assertIn("not automatically rolled back", errors.getvalue())

    def test_success_commits_dial_after_apply(self):
        f.FSTATE.write_text("{}")
        f.DIAL_FILE.write_text("3\n")
        def apply(level):
            self.assertEqual(level, 1)
            self.assertEqual(f.DIAL_FILE.read_text(), "3\n")
        with mock.patch.object(f, "_hub_apply", side_effect=apply):
            self.assertEqual(f.dial(1), 1)
        self.assertEqual(f.DIAL_FILE.read_text(), "1\n")

    def test_failed_cleanup_preserves_pid_and_original_error(self):
        self.child.terminate.side_effect = PermissionError("not allowed")
        with mock.patch.object(f, "_fetch", side_effect=RuntimeError("original failure")):
            with self.assertRaisesRegex(RuntimeError, "original failure"):
                f.hub_up()
        self.assertEqual(f.PID.read_text(), str(self.child.pid))
        self.child.kill.assert_not_called()
