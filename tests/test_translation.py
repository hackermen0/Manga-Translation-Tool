import os
import shutil
import subprocess
import sys

import pytest

from translation import translate
from translation.translate import build_system_prompt


@pytest.mark.parametrize("folder", ["Backend/translation", "Backend", "."])
def test_the_key_file_is_found_when_the_server_reloads(tmp_path, folder):
    # Reloading servers are started with `python -c`, which changes where dotenv looks.
    module = tmp_path / "Backend" / "translation" / "translate.py"
    server = tmp_path / "Backend" / "Server"
    module.parent.mkdir(parents=True)
    server.mkdir()
    shutil.copy(translate.__file__, module)
    (tmp_path / folder / ".env").write_text("GEMINI_API_KEY=from-file\n", encoding="utf-8")
    code = "import sys, os; sys.path.insert(0, sys.argv[1]); import translate; print(os.environ['GEMINI_API_KEY'])"
    env = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}
    run = subprocess.run(
        [sys.executable, "-c", code, str(module.parent)],
        cwd=server, env=env, capture_output=True, text=True,
    )
    assert run.stdout.strip() == "from-file", run.stderr


def test_glossary_terms_reach_the_prompt():
    prompt = build_system_prompt([{"source": "竜児", "target": "Ryuuji"}])
    assert '4. STRICTLY adhere to this terminology glossary mapping: {"竜児": "Ryuuji"}' in prompt
    assert "7. Return ONLY valid JSON" in prompt


def test_sound_effects_ask_for_sound_words_only_when_there_are_any():
    assert "is_sfx" not in build_system_prompt()
    prompt = build_system_prompt([{"source": "竜児", "target": "Ryuuji"}], has_sfx=True)
    assert "is_sfx" in prompt and "竜児" in prompt and "8. Return ONLY valid JSON" in prompt


def test_no_glossary_means_no_glossary_rule():
    prompt = build_system_prompt([])
    assert "glossary" not in prompt
    assert "6. Return ONLY valid JSON" in prompt
