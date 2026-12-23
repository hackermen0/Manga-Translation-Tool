from translation.translate import build_system_prompt


def test_glossary_terms_reach_the_prompt():
    prompt = build_system_prompt([{"source": "竜児", "target": "Ryuuji"}])
    assert '4. STRICTLY adhere to this terminology glossary mapping: {"竜児": "Ryuuji"}' in prompt
    assert "7. Return ONLY valid JSON" in prompt


def test_no_glossary_means_no_glossary_rule():
    prompt = build_system_prompt([])
    assert "glossary" not in prompt
    assert "6. Return ONLY valid JSON" in prompt
