from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from streamlit.testing.v1 import AppTest

from comparison_state import workspace, remember_version, choose_version, preview_identity
from comparison_player.player import player_html


def audio(data=b"audio", **kwargs):
    return {"data": data, "filename": "track.mp3", "mime": "audio/mpeg",
            "source": "generated", "prompt": "No speech", **kwargs}


def test_versions_survive_new_generation_and_deduplicate_reruns():
    state = workspace({}, "one")
    first = remember_version(state, audio(generation_id="first"))
    second = remember_version(state, audio(b"other", generation_id="second", parent_version=1))
    assert remember_version(state, audio(generation_id="first")) == first
    assert len(state["versions"]) == 2
    assert state["versions"][second]["parent_version_id"] == 1
    choose_version(state, first)
    assert state["selected"] == first
    with pytest.raises(ValueError):
        choose_version(state, "missing")


def test_project_switch_drops_private_media_and_choice():
    session = {}
    old = workspace(session, "one")
    choose_version(old, remember_version(old, audio()))
    new = workspace(session, "two")
    assert new["versions"] == {}
    assert new["selected"] is None
    assert workspace(session, "two") is new


def test_preview_cache_changes_for_audio_video_or_length():
    base = preview_identity(b"film", audio(), 10)
    assert base != preview_identity(b"film", audio(b"changed"), 10)
    assert base != preview_identity(b"new film", audio(), 10)
    assert base != preview_identity(b"film", audio(), 8)


def test_player_supports_four_versions_and_escapes_labels():
    markup = player_html({x: b"video" for x in "ABCD"},
                         {x: "</script><script>alert(1)</script>" for x in "ABCD"})
    for x in "ABCD":
        assert f'Play with {x}</button>' in markup
    assert "</script><script>alert(1)" not in markup
    assert "autoplay" not in markup


def test_choice_rechecks_ownership_before_project_update():
    import comparison_ui as ui
    with patch.object(ui, "save_audio", return_value="saved-id") as save, \
            patch.object(ui, "get_project", side_effect=RuntimeError("denied")), \
            patch.object(ui, "_clients") as clients:
        with pytest.raises(RuntimeError):
            ui.save_choice("session", "project", audio())
        save.assert_called_once()
        clients.assert_not_called()


def test_choice_uses_shared_storage_record():
    import comparison_ui as ui
    db = Mock()
    with patch.object(ui, "save_audio", return_value="saved-id") as save, \
            patch.object(ui, "get_project", return_value={"id": "project"}), \
            patch.object(ui, "_clients", return_value=(None, db)):
        assert ui.save_choice("session", "project", audio(name="Quiet version")) == "saved-id"
        assert save.call_args.kwargs["prompt"] == "No speech"
        db.collection.return_value.document.return_value.update.assert_called_once_with(
            {"preferred_media_id": "saved-id", "preferred_version_name": "Quiet version"})


def comparison_app():
    return AppTest.from_string('''
import streamlit as st
from comparison_ui import show_comparison
show_comparison({"id": "offline-project", "title": "Test project"})
''', default_timeout=30)


def test_ui_demo_selection_reruns_and_export_without_generation():
    at = comparison_app().run()
    assert not at.exception
    at.button(key="comparison_demo").click().run()
    assert not at.exception
    assert len(at.session_state["comparison_workspace"]["versions"]) == 2
    assert len(at.multiselect(key="comparison_tray").value) == 2
    choice = next(r for r in at.radio if r.label == "Which soundtrack fits best?")
    choice.set_value(next(iter(at.session_state["comparison_workspace"]["versions"]))).run()
    assert not at.exception
    assert at.session_state["comparison_workspace"]["selected"]
    at.button(key="comparison_demo").click().run()
    assert not at.exception
    assert len(at.session_state["comparison_workspace"]["versions"]) == 2


def test_ui_library_failure_is_recoverable():
    with patch("comparison_ui.list_media", side_effect=[RuntimeError("offline"), []]) as library:
        at = comparison_app()
        at.session_state["firebase_session"] = "offline"
        at.run()
        assert not at.exception
        assert any("could not be loaded" in warning.value for warning in at.warning)
        at.button(key="comparison_load_library").click().run()
        assert not at.exception
        assert library.call_count == 2
        assert not any("could not be loaded" in warning.value for warning in at.warning)
        assert at.session_state["_comparison_library_index"] == {"project_id": "offline-project", "records": []}


def test_preview_build_is_explicit_and_reused_on_rerun():
    with patch("comparison_ui.probe_video_metadata", return_value={"duration": 10, "has_audio": True}), \
            patch("comparison_ui.create_preview", return_value=b"preview") as build, \
            patch("comparison_ui.render_player") as render, \
            patch("mvp.audio.start_audio_generation") as generate:
        at = comparison_app().run()
        at.button(key="comparison_demo").click().run()
        build.assert_not_called()
        next(b for b in at.button if b.label == "Combine soundtracks with video").click().run()
        assert not at.exception
        assert build.call_count == 2
        at.run()
        assert build.call_count == 2
        next(b for b in at.button if b.label == "Combine soundtracks with video").click().run()
        assert build.call_count == 2
        generate.assert_not_called()
        assert render.call_args.args[0] == {"A": b"preview", "B": b"preview"}


@pytest.mark.parametrize("multiple", [False, True])
def test_saved_library_uses_owner_checked_load_and_reopens_choice(multiple):
    record = {**audio(), "id": "saved-id", "kind": "audio", "project_id": "offline-project"}
    library = [record, {**record, "id": "other-id", "data": b"other"}] if multiple else [record]
    records = {item['id']: item for item in library}
    with patch("comparison_ui.list_media", return_value=library), \
            patch("comparison_ui.load_media", side_effect=lambda session, pid, mid: records[mid]) as load, \
            patch("comparison_ui.autosave_media"):
        at = comparison_app()
        at.session_state["firebase_session"] = "verified-session"
        at.run()
        assert not at.exception
        assert not any(w.key == "comparison_library_selection" for w in at.multiselect)
        if multiple:
            assert len(at.multiselect(key="comparison_tray").value) == 2
        else:
            assert not any(w.key == "comparison_tray" for w in at.multiselect)
        # Records already containing bytes do not need another Storage read.
        load.assert_not_called()
        assert len(at.session_state["comparison_workspace"]["versions"]) == len(library)
