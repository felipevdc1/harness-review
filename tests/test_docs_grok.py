"""Pins the Grok second opinion's docs against segunda_opiniao.py, so the two can never drift apart.

- every flag of ``grok/segunda_opiniao.py`` (read by AST, never from a list kept here) appears in
  ``grok/README.md`` as a whole flag and has a row in its ``## Glossary`` table;
- SKILL.md names ``grok/segunda_opiniao.py`` and never tells the model to print the key;
- every "sends nothing anywhere" line of README.md (and its pt-BR twin in README.pt-BR.md)
  carries the Grok exception on the same line.

The rulers are the ones ``test_docs.py`` uses, and each is validated both ways before it is
trusted (a known-bad copy in memory is flagged, the real doc is quiet). No doc is ever written to.
"""
from __future__ import annotations

from pathlib import Path

from test_docs import da_fonte, flags_faltando, glossario

RAIZ = Path(__file__).resolve().parents[1]
SKILL_DIR = RAIZ / "skills" / "harness-review"
SCRIPT = SKILL_DIR / "grok" / "segunda_opiniao.py"
GROK_README = SKILL_DIR / "grok" / "README.md"
SKILL = SKILL_DIR / "SKILL.md"
README_EN = RAIZ / "README.md"
README_PT = RAIZ / "README.pt-BR.md"

FLAGS = ["--chave-arquivo", "--modelo", "--esforco", "--titulo", "--anexa", "--max-segundos"]
FRASE_EN = "sends nothing anywhere"
FRASE_PT = "não manda nada para lugar nenhum"
# Built by concatenation so this file never holds the forbidden string itself.
ECO_DA_CHAVE = "echo " + '"' + "$" + "XAI_API_KEY" + '"'


def _ler(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _flags() -> list[str]:
    return da_fonte(_ler(SCRIPT))[1]


def linhas_sem_grok(doc: str, frase: str) -> list[str]:
    """Lines holding ``frase`` with no ``Grok`` on the same line."""
    return [l for l in doc.splitlines() if frase in l and "Grok" not in l]


# ---------------------------------------------------------------- the flags


def test_o_script_tem_exatamente_as_6_flags():
    """Guard against a ruler that finds nothing and passes vacuously."""
    assert _flags() == FLAGS


def test_readme_do_grok_tem_toda_flag_e_toda_linha_do_glossario():
    doc = _ler(GROK_README)
    assert flags_faltando(_flags(), doc) == []
    assert set(_flags()) - glossario(doc) == set()


def test_regua_das_flags_ambos_os_lados():
    doc = _ler(GROK_README)
    ruim = doc.replace("--max-segundos", "--max-seg")
    assert ruim != doc, "the replace hit nothing: the test would prove nothing"
    assert flags_faltando(_flags(), ruim) == ["--max-segundos"]
    assert set(_flags()) - glossario(ruim) == {"--max-segundos"}
    assert flags_faltando(_flags(), doc) == []


def test_regua_do_glossario_acusa_linha_faltando():
    doc = _ler(GROK_README)
    ruim = doc.replace("| `--anexa` |", "| --anexa |")
    assert ruim != doc, "the replace hit nothing: the test would prove nothing"
    assert set(_flags()) - glossario(ruim) == {"--anexa"}


# ---------------------------------------------------------------- SKILL.md


def test_skill_nomeia_o_script_e_nunca_imprime_a_chave():
    doc = _ler(SKILL)
    assert "grok/segunda_opiniao.py" in doc
    assert ECO_DA_CHAVE not in doc


def test_regua_do_eco_ambos_os_lados():
    doc = _ler(SKILL)
    ruim = doc + "\nrun `" + ECO_DA_CHAVE + "` to check\n"
    assert ECO_DA_CHAVE in ruim
    assert ECO_DA_CHAVE not in doc
    assert "$XAI_API_KEY" in ECO_DA_CHAVE and ECO_DA_CHAVE.startswith("echo ")


# ---------------------------------------------------------------- the two READMEs


def test_readme_en_toda_frase_tem_o_grok():
    doc = _ler(README_EN)
    assert FRASE_EN in doc, "the phrase is gone: the check would pass vacuously"
    assert linhas_sem_grok(doc, FRASE_EN) == []


def test_readme_pt_toda_frase_tem_o_grok():
    doc = _ler(README_PT)
    assert FRASE_PT in doc, "the phrase is gone: the check would pass vacuously"
    assert linhas_sem_grok(doc, FRASE_PT) == []


def test_regua_da_frase_ambos_os_lados():
    for caminho, frase in ((README_EN, FRASE_EN), (README_PT, FRASE_PT)):
        doc = _ler(caminho)
        ruim = doc + "\n- It " + frase + ".\n"
        assert linhas_sem_grok(ruim, frase) == ["- It " + frase + "."]
        assert linhas_sem_grok(doc, frase) == []
