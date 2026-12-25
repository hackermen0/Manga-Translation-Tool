"""Translation settings, and keeping the API key on this computer."""

import json
import os

import pytest

import dependencies
from translation import settings

URL = "/api/settings/translation"
KEY = "AIza-test-key-0123456789-wxyz"
ENV_KEY = "AIza-env-key-0123456789-abcd"


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    folder = tmp_path / "Backend" / "translation"
    folder.mkdir(parents=True)
    monkeypatch.setattr(settings, "PROJECT", tmp_path)
    monkeypatch.setattr(settings, "ENV_FOLDERS", [folder, folder.parent, tmp_path])
    (folder / ".env").write_text(f"GEMINI_API_KEY={ENV_KEY}\n", encoding="utf-8")


def test_a_saved_key_is_used_but_never_shown(client):
    assert client.get(URL).json()["saved_key"] is None
    replies = [
        client.put(f"{URL}/key", json={"api_key": f"  {KEY}\n"}),
        client.put(URL, json={"model": "gemini-4-neon", "send_image": True}),
        client.get(URL),
    ]
    assert all(r.status_code == 200 and KEY not in r.text for r in replies)
    assert replies[-1].json()["saved_key"] == {"ending": "wxyz"}
    assert settings.active_key() == KEY  # kept when the other settings change

    assert client.delete(f"{URL}/key").json()["saved_key"] is None
    assert settings.active_key() == ""
    assert settings.load().model == "gemini-4-neon"


def test_the_env_key_is_shown_as_in_use_until_one_is_saved(client, env_file):
    reply = client.get(URL)
    assert reply.json()["env_key"] == {
        "ending": "abcd", "place": "Backend/translation/.env", "can_delete": True,
    }
    assert ENV_KEY not in reply.text
    assert settings.active_key() == ENV_KEY
    assert settings.KEY_NAME not in os.environ  # child processes would inherit it

    client.put(f"{URL}/key", json={"api_key": KEY})
    assert settings.active_key() == KEY
    client.delete(f"{URL}/key")
    assert settings.active_key() == ENV_KEY


def test_deleting_the_env_key_leaves_the_rest_of_the_file(client, env_file, tmp_path):
    file = tmp_path / "Backend" / "translation" / ".env"
    file.write_text(f"# mine\nOTHER=1\nGEMINI_API_KEY='{ENV_KEY}'\nLAST=2\n", encoding="utf-8")
    client.put(f"{URL}/key", json={"api_key": KEY})

    reply = client.delete(f"{URL}/env-key")
    assert reply.status_code == 200 and reply.json()["env_key"] is None
    assert file.read_text(encoding="utf-8") == "# mine\nOTHER=1\nLAST=2\n"
    assert settings.active_key() == KEY  # the saved key is a separate one
    assert client.delete(f"{URL}/env-key").status_code == 200  # nothing left to delete


def test_a_system_variable_cannot_be_deleted_here(client, monkeypatch):
    monkeypatch.setenv(settings.KEY_NAME, ENV_KEY)
    assert client.get(URL).json()["env_key"]["can_delete"] is False
    reply = client.delete(f"{URL}/env-key")
    assert reply.status_code == 400 and "system settings" in reply.json()["detail"]
    assert settings.active_key() == ENV_KEY


def test_the_key_is_kept_out_of_the_project_and_chapters(client, workspace, monkeypatch):
    client.put(f"{URL}/key", json={"api_key": KEY})
    assert KEY not in workspace.read_text(encoding="utf-8")
    monkeypatch.delenv("BUBBLEWRIGHT_CONFIG_DIR")
    assert settings.PROJECT not in settings.settings_file().parents


@pytest.mark.parametrize("path, body", [
    ("/key", {"api_key": " "}),
    ("/key", {"api_key": "two words that are not a key"}),
    ("", {"model": "../evil", "send_image": False}),
    ("", {"model": "", "send_image": False}),
])
def test_nonsense_is_refused(client, path, body):
    assert client.put(URL + path, json=body).status_code == 400
    assert settings.load() == settings.TranslationSettings()


def test_a_damaged_settings_file_means_defaults(client):
    path = settings.settings_file()
    path.parent.mkdir(parents=True)
    for text in ("{", "[]", json.dumps({"model": 3, "send_image": "yes"})):
        path.write_text(text, encoding="utf-8")
        assert settings.load() == settings.TranslationSettings()


def test_other_websites_are_refused(client):
    for headers in (
        {"origin": "https://evil.example"},
        {"origin": "https://localhost.evil.example"},
        {"origin": "null"},
    ):
        assert client.put(f"{URL}/key", json={"api_key": KEY}, headers=headers).status_code == 403
        assert client.post("/api/workspace/x/page/1/translate", headers=headers).status_code == 403
    # A site that points its own address at this computer.
    assert client.get(URL, headers={"host": "evil.example"}).status_code == 400
    assert settings.active_key() == ""


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5199", "app://manga"])
def test_the_editor_is_allowed(client, origin):
    reply = client.get(URL, headers={"origin": origin})
    assert reply.status_code == 200
    assert reply.headers["access-control-allow-origin"] == origin


def test_testing_a_key_reports_what_happened(client, stub_model, monkeypatch):
    class Translator:
        def check(self):
            pass

    stub_model("get_manga_translator", Translator())
    assert client.post(f"{URL}/test").json()["ok"] is True

    def refuse(self):
        raise RuntimeError("Gemini did not accept the API key.")

    monkeypatch.setattr(Translator, "check", refuse)
    assert client.post(f"{URL}/test").json() == {
        "ok": False, "message": "Gemini did not accept the API key.",
    }


def test_the_chosen_key_and_model_reach_the_translator(client, monkeypatch):
    from translation import translate

    monkeypatch.setattr(translate, "MangaTranslationEngine", lambda *chosen: chosen)
    client.put(f"{URL}/key", json={"api_key": KEY})
    client.put(URL, json={"model": "gemini-4-carbon", "send_image": False, "half_price": False})
    assert dependencies.get_manga_translator() == (KEY, "gemini-4-carbon", False)
