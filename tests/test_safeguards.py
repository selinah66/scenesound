"""Offline tests for safe configuration resolution, API safeguards, and Offline Demo isolation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError
from streamlit.testing.v1 import AppTest

from mvp.audio import StableAudioError
from mvp.safeguards import (
    evaluate_live_access,
    evaluate_llm_access,
    get_bool_config,
    get_config_value,
    get_live_quota_path,
    get_llm_quota_path,
    get_quota_snapshot,
    record_live_generation,
    reserve_live_access,
    reserve_llm_access,
)


class ConfigHelperTests(unittest.TestCase):
    def test_reads_railway_env_vars_without_secrets_toml(self):
        broken_secrets = Mock()
        broken_secrets.get.side_effect = StreamlitSecretNotFoundError("No secrets found")
        with patch.dict(
            os.environ,
            {
                "STABILITY_API_KEY": "  sk-test-env  ",
                "LIVE_GENERATION_ENABLED": "true",
            },
            clear=False,
        ), patch.object(st, "secrets", broken_secrets):
            self.assertEqual(get_config_value("STABILITY_API_KEY"), "sk-test-env")
            self.assertTrue(get_bool_config("LIVE_GENERATION_ENABLED", default=False))
            self.assertEqual(get_config_value("MISSING_KEY", "fallback"), "fallback")
            self.assertFalse(get_bool_config("MISSING_BOOL", default=False))

    def test_falls_back_to_streamlit_secrets_when_env_unset(self):
        clean_env = {k: v for k, v in os.environ.items() if k != "INVITE_PASSCODE"}
        fake_secrets = Mock()
        fake_secrets.get.return_value = "team-pass"
        with patch.dict(os.environ, clean_env, clear=True), patch.object(
            st, "secrets", fake_secrets
        ):
            self.assertEqual(get_config_value("INVITE_PASSCODE"), "team-pass")


class SafeguardTests(unittest.TestCase):
    def test_live_access_enforces_passcode_session_cap_global_cap_and_cooldown(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            quota_path = Path(tmpdir) / "live_quota.json"

            ok, _ = evaluate_live_access(
                live_enabled=False,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                quota_path=quota_path,
            )
            self.assertFalse(ok)

            ok, _ = evaluate_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="secret-code",
                entered_passcode="wrong-code",
                session_count=0,
                quota_path=quota_path,
            )
            self.assertFalse(ok)

            ok, _ = evaluate_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="secret-code",
                entered_passcode="secret-code",
                session_count=0,
                quota_path=quota_path,
            )
            self.assertTrue(ok)

            ok, _ = evaluate_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=5,
                max_session_generations=5,
                quota_path=quota_path,
            )
            self.assertFalse(ok)

            record_live_generation(quota_path=quota_path, now=100.0)
            ok, reason = evaluate_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                cooldown_seconds=5,
                quota_path=quota_path,
                now=102.0,
            )
            self.assertFalse(ok)
            self.assertIn("wait", reason.lower())

            ok, reason = evaluate_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                global_generation_cap=1,
                cooldown_seconds=5,
                quota_path=quota_path,
                now=120.0,
            )
            self.assertFalse(ok)
            self.assertIn("budget cap", reason.lower())

    def test_llm_access_enforces_live_flag_passcode_and_caps(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            llm_quota = Path(tmpdir) / "llm_quota.json"

            ok, _ = evaluate_llm_access(
                live_enabled=False,
                has_api_key=True,
                invite_passcode="code",
                entered_passcode="code",
                session_count=0,
                quota_path=llm_quota,
            )
            self.assertFalse(ok)

            ok, _ = evaluate_llm_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="code",
                entered_passcode="bad",
                session_count=0,
                quota_path=llm_quota,
            )
            self.assertFalse(ok)

            ok, _ = evaluate_llm_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="code",
                entered_passcode="code",
                session_count=0,
                quota_path=llm_quota,
            )
            self.assertTrue(ok)


class OfflineModeIsolationTests(unittest.TestCase):
    def test_offline_demo_never_calls_external_apis_even_with_keys_and_no_secrets_file(self):
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        broken_secrets = Mock()
        broken_secrets.get.side_effect = StreamlitSecretNotFoundError("No secrets found")
        with patch.dict(
            os.environ,
            {
                "LIVE_GENERATION_ENABLED": "true",
                "STABILITY_API_KEY": "sk-dummy-key",
                "GEMINI_API_KEY": "gemini-dummy-key",
            },
            clear=False,
        ), patch.object(st, "secrets", broken_secrets), patch(
            "mvp.audio.start_audio_generation",
            side_effect=AssertionError("Stability AI must not be called in Offline Demo"),
        ), patch(
            "mvp.refinement.interpret_feedback_with_llm",
            side_effect=AssertionError("Gemini must not be called in Offline Demo"),
        ):
            at = AppTest.from_file(app_path)
            at.run(timeout=15)
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["generation_mode"], "Offline Demo")

            at.button(key="gen_initial").click().run(timeout=15)
            self.assertFalse(at.exception)

            at.text_area(key="refinement_instruction").set_value("Make rain softer").run(timeout=15)
            at.button(key="interpret_btn").click().run(timeout=15)
            self.assertFalse(at.exception)
            self.assertEqual(
                at.session_state["pending_refinement"]["interpreter_mode"],
                "rule_based",
            )

            at.button(key="gen_refine_btn").click().run(timeout=15)
            self.assertFalse(at.exception)
            self.assertEqual(len(at.session_state["audio_versions"]), 2)


class PersistentQuotaAndRailwayTests(unittest.TestCase):
    def test_persistent_quota_dir_survives_simulated_restart_for_audio_and_llm(self):
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(
            os.environ, {"QUOTA_STORAGE_DIR": tmpdir}, clear=False
        ):
            live_path = get_live_quota_path()
            llm_path = get_llm_quota_path()
            self.assertEqual(live_path, Path(tmpdir) / "live_usage_quota.json")
            self.assertEqual(llm_path, Path(tmpdir) / "llm_usage_quota.json")

            ok1, _ = reserve_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                global_generation_cap=2,
                cooldown_seconds=0,
                now=100.0,
            )
            self.assertTrue(ok1)

            ok_llm, _ = reserve_llm_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                global_interpretation_cap=2,
                cooldown_seconds=0,
                now=100.0,
            )
            self.assertTrue(ok_llm)

            # Simulate app restart: fresh session_count=0 still sees persisted counts
            self.assertEqual(get_quota_snapshot(live_path)["total_generations"], 1)
            self.assertEqual(get_quota_snapshot(llm_path)["total_generations"], 1)

            ok2, _ = reserve_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                global_generation_cap=2,
                cooldown_seconds=0,
                now=101.0,
            )
            self.assertTrue(ok2)

            ok3, reason = reserve_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                global_generation_cap=2,
                cooldown_seconds=0,
                now=102.0,
            )
            self.assertFalse(ok3)
            self.assertIn("budget cap", reason.lower())

    def test_concurrent_reservations_cannot_exceed_global_cap(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            quota_path = Path(tmpdir) / "concurrent_quota.json"

            def try_reserve(_):
                allowed, _ = reserve_live_access(
                    live_enabled=True,
                    has_api_key=True,
                    invite_passcode="",
                    entered_passcode="",
                    session_count=0,
                    global_generation_cap=3,
                    cooldown_seconds=0,
                    quota_path=quota_path,
                    now=200.0,
                )
                return allowed

            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(try_reserve, range(10)))

            self.assertEqual(sum(1 for r in results if r), 3)
            self.assertEqual(get_quota_snapshot(quota_path)["total_generations"], 3)

    def test_corrupt_or_unwritable_quota_storage_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            corrupt_path = Path(tmpdir) / "corrupt.json"
            corrupt_path.write_text("{not valid json", encoding="utf-8")

            ok_live, _ = reserve_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                quota_path=corrupt_path,
            )
            self.assertFalse(ok_live)

            ok_llm, _ = reserve_llm_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                quota_path=corrupt_path,
            )
            self.assertFalse(ok_llm)

            # File used as parent directory -> OSError -> fail closed
            blocker_file = Path(tmpdir) / "not_a_dir"
            blocker_file.write_text("x", encoding="utf-8")
            unwritable_path = blocker_file / "quota.json"

            ok_unwritable, _ = reserve_live_access(
                live_enabled=True,
                has_api_key=True,
                invite_passcode="",
                entered_passcode="",
                session_count=0,
                quota_path=unwritable_path,
            )
            self.assertFalse(ok_unwritable)

    def test_uncertain_live_api_failure_keeps_reserved_slot_and_railway_files_exist(self):
        repo_root = Path(__file__).resolve().parents[1]
        railway_toml = (repo_root / "railway.toml").read_text(encoding="utf-8")
        procfile = (repo_root / "Procfile").read_text(encoding="utf-8")
        st_config = (repo_root / ".streamlit" / "config.toml").read_text(encoding="utf-8")

        self.assertIn("${PORT:-8502}", railway_toml)
        self.assertIn("0.0.0.0", railway_toml)
        self.assertIn("/_stcore/health", railway_toml)
        self.assertIn("--server.headless true", procfile)
        self.assertIn('base = "dark"', st_config)

        empty_secrets = Mock()
        empty_secrets.get.return_value = None
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(
            os.environ,
            {
                "QUOTA_STORAGE_DIR": tmpdir,
                "LIVE_GENERATION_ENABLED": "true",
                "STABILITY_API_KEY": "sk-dummy",
                "INVITE_PASSCODE": "",
            },
            clear=False,
        ), patch.object(st, "secrets", empty_secrets), patch(
            "mvp.audio.start_audio_generation",
            side_effect=StableAudioError("Submission connection failed or timed out."),
        ):
            at = AppTest.from_file(str(repo_root / "app.py"))
            at.run(timeout=15)
            at.sidebar.radio(key="generation_mode").set_value("Live Stable Audio").run(timeout=15)
            at.button(key="gen_initial").click().run(timeout=15)
            self.assertFalse(at.exception)
            # Slot was conservatively reserved before the uncertain failure
            self.assertEqual(get_quota_snapshot(get_live_quota_path())["total_generations"], 1)

    def test_mocked_live_v1_and_v2_polling_flow_without_api_credits(self):
        repo_root = Path(__file__).resolve().parents[1]
        job_v1 = "a" * 64
        job_v2 = "b" * 64
        empty_secrets = Mock()
        empty_secrets.get.return_value = None
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict(
            os.environ,
            {
                "QUOTA_STORAGE_DIR": tmpdir,
                "LIVE_GENERATION_ENABLED": "true",
                "STABILITY_API_KEY": "sk-dummy",
                "INVITE_PASSCODE": "team-code",
            },
            clear=False,
        ), patch.object(st, "secrets", empty_secrets), patch(
            "mvp.audio.start_audio_generation",
            side_effect=[job_v1, job_v2],
        ), patch(
            "mvp.audio.fetch_audio_result",
            side_effect=[None, b"ID3-live-v1", b"ID3-live-v2"],
        ):
            at = AppTest.from_file(str(repo_root / "app.py"))
            at.run(timeout=15)
            at.sidebar.radio(key="generation_mode").set_value("Live Stable Audio").run(timeout=15)
            at.sidebar.text_input(key="entered_passcode").set_value("team-code").run(timeout=15)

            # Submit v1 -> pending -> Check status (None) -> Check status (completed)
            at.button(key="gen_initial").click().run(timeout=15)
            self.assertEqual(at.session_state["stable_audio_job_id"], job_v1)
            at.button(key="poll_check").click().run(timeout=15)
            self.assertEqual(at.session_state["stable_audio_job_id"], job_v1)
            at.button(key="poll_check").click().run(timeout=15)
            self.assertFalse(at.exception)
            self.assertEqual(len(at.session_state["audio_versions"]), 1)
            self.assertEqual(at.session_state["audio_versions"][0]["source"], "generated")

            # Refine to v2 (avoid cooldown by setting last_request_ts back or letting cooldown=5s pass via patch)
            quota_file = get_live_quota_path()
            quota_file.write_text('{"total_generations": 1, "last_request_ts": 1.0}', encoding="utf-8")

            at.text_area(key="refinement_instruction").set_value("More cinematic").run(timeout=15)
            at.button(key="interpret_btn").click().run(timeout=15)
            at.button(key="gen_refine_btn").click().run(timeout=15)
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["stable_audio_job_id"], job_v2)

            # Exactly one poll_check button rendered while v1 exists
            self.assertEqual(len([b for b in at.button if b.key == "poll_check"]), 1)
            at.button(key="poll_check").click().run(timeout=15)
            self.assertFalse(at.exception)
            self.assertEqual(len(at.session_state["audio_versions"]), 2)
            v2 = at.session_state["audio_versions"][1]
            self.assertEqual(v2["parent_version"], 1)
            self.assertEqual(v2["source"], "generated")
            self.assertEqual(get_quota_snapshot(quota_file)["total_generations"], 2)


if __name__ == "__main__":
    unittest.main()
