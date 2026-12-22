"""Tests for pythlib.locale_propositions."""


from pythlib.locale_propositions import (
    evaluate_locale_propositions,
    generate_locale_propositions,
)
import pytest


class TestLocalePropositions:
    def test_deduplicates_and_orders_static_before_browser(self) -> None:
        targets = [
            {"id": "world-en", "kind": "browser", "action": "select_lang:en"},
            {"id": "home-en", "kind": "static", "route": "/en/"},
            {"id": "home-en-dup", "kind": "static", "route": "/en/"},
        ]
        props = generate_locale_propositions(targets)
        assert [p["kind"] for p in props] == ["static", "browser"]
        assert [p["target_id"] for p in props] == ["home-en", "world-en"]

    def test_same_route_preserves_distinct_actions_and_viewports(self) -> None:
        targets = [
            {"id": "open-small", "kind": "browser", "route": "/tools/", "action": "open", "viewport": [320, 640]},
            {"id": "open-large", "kind": "browser", "route": "/tools/", "action": "open", "viewport": [1280, 800]},
            {"id": "export-small", "kind": "browser", "route": "/tools/", "action": "export", "viewport": [320, 640]},
        ]
        def observe(prop):
            scope = prop["scope"]
            return ["untranslated export"] if scope["action"] == "export" else []

        report = evaluate_locale_propositions(targets, run_browser=observe)
        assert report["verdict"] == "Rejected"
        assert report["steps_run"] == 3
        assert [p["scope"]["viewport"][0] for p in report["propositions"]] == [320, 1280, 320]

    def test_short_circuits_on_static_failure_before_launching_browser(self) -> None:
        calls: list[str] = []

        def run_static(prop):
            calls.append(prop["target_id"])
            return [{"kind": "text", "text": "未翻訳"}]

        def run_browser(prop):
            calls.append(prop["target_id"])
            return []

        report = evaluate_locale_propositions(
            [
                {"id": "world-en", "kind": "browser", "action": "select_lang:en"},
                {"id": "home-en", "kind": "static", "route": "/en/"},
            ],
            run_static=run_static,
            run_browser=run_browser,
        )
        assert report["verdict"] == "Rejected"
        assert report["steps_run"] == 1
        assert report["steps_total"] == 2
        assert calls == ["home-en"]
        assert report["propositions"][0]["verdict"] is False
        assert report["propositions"][1]["verdict"] is None

    def test_missing_runner_produces_inconclusive_three_valued_verdict(self) -> None:
        report = evaluate_locale_propositions(
            [
                {"id": "home-en", "kind": "static", "route": "/en/"},
                {"id": "world-en", "kind": "browser", "action": "select_lang:en"},
            ],
            run_static=lambda _p: [],
            run_browser=None,
        )
        assert report["verdict"] == "Inconclusive"
        assert report["steps_run"] == 1
        assert report["propositions"][0]["verdict"] is True
        assert report["propositions"][1]["verdict"] is None

    def test_duplicate_id_cannot_hide_a_distinct_scope(self, subtests) -> None:
        for second in (
            {"id": "same", "kind": "browser", "action": "open:en"},
            {"id": " same ", "kind": "static", "route": "/other/"},
            {"id": "same", "kind": "static", "route": "/en/"},
        ):
            with subtests.test(second=second), pytest.raises(ValueError, match="duplicate target id"):
                generate_locale_propositions([
                    {"id": "same", "kind": "static", "route": "/en/"},
                    second,
                ])

    def test_missing_observation_is_not_clean_and_does_not_stop_other_checks(self, subtests) -> None:
        targets = [
            {"id": "home", "kind": "static", "route": "/en/"},
            {"id": "world", "kind": "browser", "action": "select_lang:en"},
        ]
        for observed, verdict in (([], "Inconclusive"), ([{"text": "未翻訳"}], "Rejected")):
            with subtests.test(verdict=verdict):
                report = evaluate_locale_propositions(
                    targets, run_static=lambda _: None, run_browser=lambda _: observed,
                )
                assert report["verdict"] == verdict
                assert report["steps_run"] == 2
                assert report["propositions"][0]["findings"] is None
                assert report["propositions"][0]["verdict"] is None
                assert not report["propositions"][0]["skipped"]

    def test_invalid_empty_observations_do_not_pass(self, subtests) -> None:
        targets = [{"id": "home", "kind": "static", "route": "/en/"}]
        for invalid in ("", b"", bytearray(), {}, set(), False, 0):
            with subtests.test(invalid=invalid), pytest.raises(ValueError, match="invalid findings"):
                evaluate_locale_propositions(targets, run_static=lambda _: invalid)
        for invalid in (True, 12, [], {"name": "home"}):
            with subtests.test(invalid=invalid), pytest.raises(ValueError):
                generate_locale_propositions([{"id": invalid, "kind": "static", "route": "/en/"}])

    def test_generated_scope_is_independent_of_input(self) -> None:
        target = {"id": "home", "kind": "browser", "route": "/en/", "viewport": [320, 568]}
        prop = generate_locale_propositions([target])[0]
        target["viewport"][0] = 1280
        assert prop["scope"]["viewport"] == [320, 568]

    def test_runner_cannot_rewrite_declared_observation_scope(self) -> None:
        target = {"id": "home", "kind": "browser", "route": "/en/", "viewport": [320, 568]}

        def observe(prop):
            prop["scope"]["viewport"][0] = 1280
            prop["id"] = "replacement"
            return []

        with pytest.raises(ValueError, match="runner changed declared proposition"):
            evaluate_locale_propositions([target], run_browser=observe)
        assert target["viewport"] == [320, 568]

    def test_later_observation_cannot_overwrite_previous_findings(self) -> None:
        targets = [
            {"id": "first", "kind": "static", "route": "/first/"},
            {"id": "second", "kind": "static", "route": "/second/"},
        ]
        shared = [{"text": "original"}]

        def observe(prop):
            if prop["target_id"] == "second":
                shared[0]["text"] = "changed"
                return []
            return shared

        report = evaluate_locale_propositions(targets, run_static=observe, stop_on_failure=False)
        assert report["propositions"][0]["findings"] == [{"text": "original"}]
        assert report["steps_run"] == 2
        assert report["verdict"] == "Rejected"

    def test_all_clean_is_supported(self) -> None:
        report = evaluate_locale_propositions(
            [
                {"id": "home-en", "kind": "static", "route": "/en/"},
                {"id": "world-en", "kind": "browser", "action": "select_lang:en"},
            ],
            run_static=lambda _p: [],
            run_browser=lambda _p: [],
        )
        assert report["verdict"] == "Supported"
        assert report["steps_run"] == 2
