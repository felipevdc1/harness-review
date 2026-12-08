"""grok/segunda_opiniao.py through the real command line, against a local recorder that stands
in for the xAI Responses API. Never the real API, never a real key.

Every run goes through ``Cena.roda``, which also runs the invariant sweep (plan case 17): the
fake key never appears in stdout, stderr or any file the script created or modified.
Case numbers follow the plan (plans/2026-12-08-harness-review-grok.md, Task 1.1); there is no
case 7 there.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

PACOTE = Path(__file__).resolve().parents[1] / "skills" / "harness-review"
SCRIPT = PACOTE / "grok" / "segunda_opiniao.py"
PRIMEIRA_LINHA_METODO = (PACOTE / "METHOD.md").read_text(encoding="utf-8").splitlines()[0]

# Built by concatenation so no scanner reads this file as holding real secrets.
CHAVE = "xai-" + "A" * 40
TEXTO_GROK = "1. The report cites 12 runs without its ruler (row 3).\n2. Nothing else."
TITULO_PADRAO = "Second opinion (Grok)"
RELATORIO = "# Review\n\nFinding: the digest runs a model where code would do.\n"
LINHA_MODELO = re.compile(
    r"^Model: (?P<modelo>.+) · Date: \d{4}-\d{2}-\d{2} \d{2}:\d{2} · "
    r"Tokens: in (?P<ent>.+), out (?P<sai>.+) \(reasoning (?P<rac>.+)\) · Cost: (?P<custo>.+)$")
LINHA_ENVIO = "Sent: only this report and the method; store=false."


def corpo_ok(textos=(TEXTO_GROK,), **mudancas) -> dict:
    """The real shape seen on 08/12: a reasoning item first, then the message item(s)."""
    corpo = {
        "id": "resp_teste",
        "object": "response",
        "model": "grok-4.7",
        "status": "completed",
        "output": [{"type": "reasoning", "id": "rs_1", "summary": []}] + [
            {"type": "message", "role": "assistant", "status": "completed",
             "content": [{"type": "output_text", "text": t, "annotations": []}]}
            for t in textos],
        "usage": {"input_tokens": 5000, "output_tokens": 900,
                  "output_tokens_details": {"reasoning_tokens": 700},
                  "cost_in_usd_ticks": 10560000},
    }
    corpo.update(mudancas)
    return corpo


# ---------------------------------------------------------------- the recorder


class _Atende(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (http.server's name)
        bruto = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            corpo = json.loads(bruto.decode("utf-8"))
        except ValueError:
            corpo = None
        gravador = self.server.gravador
        gravador.pedidos.append({
            "caminho": self.path,
            "cabecalhos": {k.lower(): v for k, v in self.headers.items()},
            "corpo": corpo,
            "bruto": bruto,
        })
        status, dados, espera = gravador.resposta
        if espera:
            time.sleep(espera)
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)
        except OSError:  # the client gave up (timeout case)
            pass

    def log_message(self, *args):
        pass


class _Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


class Gravador:
    """Records every request; replies with the canned answer set by ``responde``."""

    def __init__(self):
        self.pedidos: list = []
        self.responde(200, corpo_ok())
        self._srv = _Servidor(("127.0.0.1", 0), _Atende)
        self._srv.gravador = self
        self.url = f"http://127.0.0.1:{self._srv.server_address[1]}/v1/responses"
        self._fio = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._fio.start()

    def responde(self, status: int = 200, corpo=None, espera: float = 0.0) -> None:
        if isinstance(corpo, (dict, list)):
            dados = json.dumps(corpo).encode("utf-8")
        elif isinstance(corpo, str):
            dados = corpo.encode("utf-8")
        else:
            dados = corpo or b""
        self.resposta = (status, dados, espera)

    def fecha(self) -> None:
        self._srv.shutdown()
        self._srv.server_close()


# ---------------------------------------------------------------- the sweep (case 17)


def _foto(raiz: Path) -> dict:
    return {p: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in raiz.rglob("*") if p.is_file()}


def confere_sem_chave(r: subprocess.CompletedProcess, antes: dict, depois: dict,
                      chave: str) -> None:
    """Case 17: the key is absent from stdout, stderr and every created or modified file.
    Files that held the key on purpose (a key file, case 6's report) are inputs the script
    never changes, so comparing hashes leaves them out by path."""
    alvo = chave.encode("utf-8")
    assert alvo not in r.stdout, "key in stdout"
    assert alvo not in r.stderr, "key in stderr"
    for caminho, h in depois.items():
        if antes.get(caminho) != h:
            assert alvo not in caminho.read_bytes(), f"key in {caminho}"


class Cena:
    def __init__(self, raiz: Path, grok: Gravador):
        self.raiz = raiz
        self.grok = grok
        self.pasta = raiz / "relatorios"
        self.pasta.mkdir()

    def relatorio(self, conteudo=RELATORIO, nome: str = "review.md") -> Path:
        p = self.pasta / nome
        if isinstance(conteudo, bytes):
            p.write_bytes(conteudo)
        else:
            p.write_bytes(conteudo.encode("utf-8"))
        return p

    def arquivo_chave(self, valor: str = CHAVE, nome: str = "xai.env") -> Path:
        p = self.raiz / "segredos" / nome
        p.parent.mkdir(exist_ok=True)
        p.write_text(f'OTHER=1\nXAI_API_KEY="{valor}"\n', encoding="utf-8")
        return p

    def roda(self, relatorio, *args: str, chave_env: str | None = CHAVE,
             url: str | None = None, chave_varrida: str = CHAVE,
             **env: str) -> subprocess.CompletedProcess:
        ambiente = dict(os.environ)
        ambiente.pop("XAI_API_KEY", None)
        ambiente["HARNESS_REVIEW_GROK_URL"] = url if url is not None else self.grok.url
        if chave_env is not None:
            ambiente["XAI_API_KEY"] = chave_env
        ambiente.update(env)
        antes = _foto(self.raiz)
        r = subprocess.run([sys.executable, "-B", str(SCRIPT), str(relatorio), *args],
                           capture_output=True, env=ambiente, timeout=60)
        confere_sem_chave(r, antes, _foto(self.raiz), chave_varrida)
        return r


@pytest.fixture
def grok():
    g = Gravador()
    yield g
    g.fecha()


@pytest.fixture
def cena(tmp_path, grok, monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.delenv("HARNESS_REVIEW_GROK_URL", raising=False)
    return Cena(tmp_path, grok)


def out(r) -> str:
    return r.stdout.decode("utf-8")


def err(r) -> str:
    return r.stderr.decode("utf-8", errors="replace")


def tudo(r) -> str:
    return out(r) + err(r)


def hash_de(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def linha_modelo(r) -> re.Match:
    linhas = out(r).splitlines()
    m = LINHA_MODELO.match(linhas[1])
    assert m, linhas[1]
    return m


# ---------------------------------------------------------------- 1 and 18: success, the ruler


def test_01_sucesso_com_variavel_de_ambiente(cena):
    rel = cena.relatorio()
    r = cena.roda(rel)
    assert r.returncode == 0, err(r)
    texto = out(r)
    linhas = texto.splitlines()
    assert linhas[0] == f"## {TITULO_PADRAO}"
    m = linha_modelo(r)
    assert m["modelo"] == "grok-4.7"
    assert (m["ent"], m["sai"], m["rac"]) == ("5000", "900", "700")
    assert m["custo"] == "US$ 0.0011"
    assert linhas[2] == LINHA_ENVIO
    assert linhas[3] == ""
    assert TEXTO_GROK in texto
    assert texto.endswith("\n")
    # case 18 rides here too: the recorder saw exactly this one request
    assert len(cena.grok.pedidos) == 1
    pedido = cena.grok.pedidos[0]
    assert pedido["caminho"] == "/v1/responses"
    corpo = pedido["corpo"]
    assert corpo["store"] is False
    assert corpo["model"] == "grok-4.7"
    assert corpo["max_output_tokens"] == 32000
    assert corpo["reasoning"] == {"effort": "high"}
    assert PRIMEIRA_LINHA_METODO in corpo["instructions"]
    assert corpo["input"] == RELATORIO
    assert pedido["cabecalhos"]["authorization"] == f"Bearer {CHAVE}"
    assert pedido["cabecalhos"]["content-type"].startswith("application/json")
    assert pedido["cabecalhos"]["user-agent"].startswith("harness-review/")


def test_18_gravador_ve_pedidos(grok):
    """Ruler both ways: every zero-request assert below would pass vacuously if the recorder
    could not see a request; it sees one sent straight to it."""
    assert grok.pedidos == []
    pedido = urllib.request.Request(grok.url, data=b'{"a": 1}', method="POST",
                                    headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=10) as resposta:
        assert resposta.status == 200
    assert len(grok.pedidos) == 1
    assert grok.pedidos[0]["corpo"] == {"a": 1}


def test_01b_modelo_e_esforco_seguem_as_opcoes(cena):
    r = cena.roda(cena.relatorio(), "--modelo", "grok-outro", "--esforco", "low")
    assert r.returncode == 0, err(r)
    corpo = cena.grok.pedidos[0]["corpo"]
    assert corpo["model"] == "grok-outro"
    assert corpo["reasoning"] == {"effort": "low"}


# ---------------------------------------------------------------- 2: key from the file


def test_02_chave_do_arquivo_entre_aspas(cena):
    arq = cena.arquivo_chave()
    r = cena.roda(cena.relatorio(), "--chave-arquivo", str(arq), chave_env=None)
    assert r.returncode == 0, err(r)
    assert cena.grok.pedidos[0]["cabecalhos"]["authorization"] == f"Bearer {CHAVE}"


def test_02b_variavel_em_branco_cai_no_arquivo(cena):
    arq = cena.arquivo_chave()
    r = cena.roda(cena.relatorio(), "--chave-arquivo", str(arq), chave_env="  ")
    assert r.returncode == 0, err(r)
    assert cena.grok.pedidos[0]["cabecalhos"]["authorization"] == f"Bearer {CHAVE}"


# ---------------------------------------------------------------- 3: --anexa


@pytest.mark.parametrize("antigo", [
    RELATORIO.encode("utf-8"),                      # ends with \n
    RELATORIO.rstrip("\n").encode("utf-8"),         # no final \n
    RELATORIO.replace("\n", "\r\n").encode("utf-8"),  # CRLF lines
], ids=["com_quebra_final", "sem_quebra_final", "crlf"])
def test_03_anexa_o_bloco_ao_relatorio(cena, antigo):
    rel = cena.relatorio(antigo)
    r = cena.roda(rel, "--anexa")
    assert r.returncode == 0, err(r)
    bloco = r.stdout
    assert bloco.startswith(f"## {TITULO_PADRAO}\n".encode("utf-8"))
    assert bloco.endswith(b"\n")
    meio = b"" if antigo.endswith(b"\n") else b"\n"
    assert rel.read_bytes() == antigo + meio + b"\n" + bloco
    # CRLF is kept as is in what is sent
    assert cena.grok.pedidos[0]["corpo"]["input"] == antigo.decode("utf-8")


def test_03b_sem_anexa_relatorio_intacto(cena):
    rel = cena.relatorio(RELATORIO.replace("\n", "\r\n"))
    antes = hash_de(rel)
    r = cena.roda(rel)
    assert r.returncode == 0, err(r)
    assert hash_de(rel) == antes


# ---------------------------------------------------------------- 4, 5, 5b: refusals of use


def test_04_sem_chave_nenhuma(cena):
    rel = cena.relatorio()
    antes = hash_de(rel)
    r = cena.roda(rel, "--anexa", chave_env=None)
    assert r.returncode == 1, tudo(r)
    assert cena.grok.pedidos == []
    assert hash_de(rel) == antes
    assert "Traceback" not in err(r)


def test_04b_arquivo_de_chave_inexistente(cena):
    r = cena.roda(cena.relatorio(), "--chave-arquivo", str(cena.raiz / "nao-existe.env"),
                  chave_env=None)
    assert r.returncode == 1, tudo(r)
    assert cena.grok.pedidos == []
    assert "Traceback" not in err(r)


def test_05_relatorio_ausente(cena):
    r = cena.roda(cena.pasta / "nao-existe.md")
    assert r.returncode == 1, tudo(r)
    assert cena.grok.pedidos == []
    assert "Traceback" not in err(r)


def test_05_relatorio_vazio(cena):
    r = cena.roda(cena.relatorio(""))
    assert r.returncode == 1, tudo(r)
    assert cena.grok.pedidos == []


@pytest.mark.parametrize("extra", [["--nao-existe"], ["--esforco", "wrong"]],
                         ids=["opcao_desconhecida", "esforco_invalido"])
def test_05b_argumentos_errados_saem_com_2(cena, extra):
    r = cena.roda(cena.relatorio(), *extra)
    assert r.returncode == 2, tudo(r)
    assert cena.grok.pedidos == []


# ---------------------------------------------------------------- 6, 6b: the refusal for secrets


SEGREDOS = {
    "sk": "sk-" + "b" * 30,
    "bloco_privado": "-----BEGIN " + "PRIVATE KEY-----",
    "github_pat": "github_pat_" + "C1d2" * 7 + "ef",
    "a_propria_chave": CHAVE,
}


@pytest.mark.parametrize("nome", sorted(SEGREDOS))
def test_06_recusa_relatorio_com_segredo(cena, nome):
    segredo = SEGREDOS[nome]
    rel = cena.relatorio(f"# Review\n\nLine with {segredo} inside.\n")
    antes = hash_de(rel)
    r = cena.roda(rel, "--anexa")
    assert r.returncode == 4, tudo(r)
    assert cena.grok.pedidos == []
    assert segredo not in err(r) and segredo not in out(r)
    assert hash_de(rel) == antes


def test_06_recusa_quando_o_valor_da_chave_esta_no_relatorio(cena):
    """A key outside every named pattern still refuses when its value is in the report
    (the contract's last check before the request)."""
    outra = "Zq9" * 10
    rel = cena.relatorio(f"# Review\n\nPasted by mistake: {outra}\n")
    r = cena.roda(rel, chave_env=outra, chave_varrida=outra)
    assert r.returncode == 4, tudo(r)
    assert cena.grok.pedidos == []
    assert outra not in tudo(r)


def test_06b_sem_falso_positivo(cena):
    rel = cena.relatorio("# Review\n\ntask-lanes-are-worktrees-per-pane-and-more\n")
    r = cena.roda(rel)
    assert r.returncode == 0, tudo(r)
    assert len(cena.grok.pedidos) == 1


# ---------------------------------------------------------------- 8: the home folder


def test_08_pasta_pessoal_vira_til(cena):
    casa = os.environ["HOME"]  # the conftest's tmp HOME, which the subprocess inherits
    rel = cena.relatorio(f"# Review\n\nRead {casa}/x and nothing else.\n")
    r = cena.roda(rel)
    assert r.returncode == 0, err(r)
    enviado = cena.grok.pedidos[0]["corpo"]["input"]
    assert "~/x" in enviado
    assert casa not in enviado


# ---------------------------------------------------------------- 9: URL override


def test_09_url_fora_do_loopback_recusada(cena):
    r = cena.roda(cena.relatorio(), url="http://example.com/")
    assert r.returncode == 1, tudo(r)
    assert cena.grok.pedidos == []


# ---------------------------------------------------------------- 10: HTTP error


@pytest.mark.parametrize("corpo", [
    {"error": "Incorrect API key"},
    {"error": {"message": "Incorrect API key", "type": "invalid_request_error"}},
], ids=["erro_texto", "erro_objeto"])
def test_10_http_401(cena, corpo):
    cena.grok.responde(401, corpo)
    rel = cena.relatorio()
    antes = hash_de(rel)
    r = cena.roda(rel, "--anexa")
    assert r.returncode == 3, tudo(r)
    assert "401" in err(r)
    assert "Incorrect API key" in err(r)
    assert hash_de(rel) == antes


# ---------------------------------------------------------------- 11: answer shapes


def test_11_so_raciocinio_e_resposta_vazia(cena):
    cena.grok.responde(200, corpo_ok(textos=()))
    rel = cena.relatorio()
    antes = hash_de(rel)
    r = cena.roda(rel, "--anexa")
    assert r.returncode == 3, tudo(r)
    assert "resposta vazia" in tudo(r)
    assert hash_de(rel) == antes


def test_11_resposta_incompleta(cena):
    cena.grok.responde(200, corpo_ok(status="incomplete",
                                     incomplete_details={"reason": "max_output_tokens"}))
    rel = cena.relatorio()
    antes = hash_de(rel)
    r = cena.roda(rel, "--anexa")
    assert r.returncode == 3, tudo(r)
    assert "resposta incompleta" in tudo(r)
    assert "max_output_tokens" in tudo(r)
    assert hash_de(rel) == antes


def test_11_corpo_que_nao_e_json(cena):
    cena.grok.responde(200, b"<html>gateway</html>")
    rel = cena.relatorio()
    antes = hash_de(rel)
    r = cena.roda(rel, "--anexa")
    assert r.returncode == 3, tudo(r)
    assert "Traceback" not in err(r)
    assert hash_de(rel) == antes


def test_11_tipos_errados_no_json(cena):
    cena.grok.responde(200, corpo_ok(output="not a list"))
    r = cena.roda(cena.relatorio())
    assert r.returncode == 3, tudo(r)
    assert "Traceback" not in err(r)


def test_11_sem_uso_informa_que_nao_foi_informado(cena):
    corpo = corpo_ok()
    del corpo["usage"]
    cena.grok.responde(200, corpo)
    r = cena.roda(cena.relatorio())
    assert r.returncode == 0, err(r)
    m = linha_modelo(r)
    for campo in ("ent", "sai", "rac", "custo"):
        assert "not informed" in m[campo], campo
    assert "US$ 0." not in out(r)


def test_11_custo_zero_nao_e_nao_informado(cena):
    corpo = corpo_ok()
    corpo["usage"]["cost_in_usd_ticks"] = 0
    cena.grok.responde(200, corpo)
    r = cena.roda(cena.relatorio())
    assert r.returncode == 0, err(r)
    assert linha_modelo(r)["custo"] == "US$ 0.0000"
    assert "not informed" not in out(r)


def test_11_raciocinio_ausente_vira_zero(cena):
    corpo = corpo_ok()
    del corpo["usage"]["output_tokens_details"]
    cena.grok.responde(200, corpo)
    r = cena.roda(cena.relatorio())
    assert r.returncode == 0, err(r)
    assert linha_modelo(r)["rac"] == "0"


# ---------------------------------------------------------------- 12: timeout


def test_12_sem_resposta_no_prazo(cena):
    cena.grok.responde(200, corpo_ok(), espera=4)
    rel = cena.relatorio()
    antes = hash_de(rel)
    inicio = time.monotonic()
    r = cena.roda(rel, "--anexa", "--max-segundos", "1")
    assert time.monotonic() - inicio < 4
    assert r.returncode == 3, tudo(r)
    assert "sem resposta" in tudo(r)
    assert "Traceback" not in err(r)
    assert hash_de(rel) == antes


# ---------------------------------------------------------------- 13: two message items


def test_13_duas_mensagens_juntadas_em_ordem(cena):
    cena.grok.responde(200, corpo_ok(textos=("first part", "second part")))
    r = cena.roda(cena.relatorio())
    assert r.returncode == 0, err(r)
    assert "first part\nsecond part" in out(r)


# ---------------------------------------------------------------- 14: invalid key character


def test_14_chave_com_espaco_no_meio(cena):
    metade = "xai-" + "D" * 20
    ruim = metade + " " + "E" * 20
    arq = cena.arquivo_chave(ruim)
    r = cena.roda(cena.relatorio(), "--chave-arquivo", str(arq), chave_env=None,
                  chave_varrida=ruim)
    assert r.returncode == 1, tudo(r)
    assert "chave com caractere inválido" in tudo(r)
    assert cena.grok.pedidos == []
    assert metade not in tudo(r) and "E" * 20 not in tudo(r)


# ---------------------------------------------------------------- 15: encoding


def test_15_acentos_e_emoji_com_saida_cp1252(cena):
    texto = "Atenção: a decisão não cita a régua 🚀"
    cena.grok.responde(200, corpo_ok(textos=(texto,)))
    rel = cena.relatorio()
    r = cena.roda(rel, "--anexa", PYTHONIOENCODING="cp1252")
    assert r.returncode == 0, err(r)
    assert "Traceback" not in err(r)
    assert texto in out(r)
    assert texto in rel.read_text(encoding="utf-8")


# ---------------------------------------------------------------- 16: --titulo


def _sem_data(texto: str) -> str:
    return re.sub(r"Date: \d{4}-\d{2}-\d{2} \d{2}:\d{2}", "Date: D", texto)


def test_16_titulo_muda_so_o_cabecalho(cena):
    padrao = cena.roda(cena.relatorio(nome="a.md"))
    outro = cena.roda(cena.relatorio(nome="b.md"), "--titulo", "Segunda opinião (Grok)")
    assert padrao.returncode == 0 and outro.returncode == 0, err(outro)
    la = _sem_data(out(padrao)).splitlines()
    lb = _sem_data(out(outro)).splitlines()
    assert la[0] == f"## {TITULO_PADRAO}"
    assert lb[0] == "## Segunda opinião (Grok)"
    assert la[1:] == lb[1:]


# ---------------------------------------------------------------- 17: the invariant sweep


def test_17_varredura_pega_vazamento():
    """Ruler both ways for the sweep itself: a leak in stderr or in a changed file fails it,
    a clean run passes."""
    limpo = subprocess.CompletedProcess([], 0, b"ok\n", b"")
    confere_sem_chave(limpo, {}, {}, CHAVE)
    vazou = subprocess.CompletedProcess([], 3, b"", f"bad {CHAVE}\n".encode("utf-8"))
    with pytest.raises(AssertionError):
        confere_sem_chave(vazou, {}, {}, CHAVE)


def test_17_varredura_pega_arquivo_alterado(tmp_path):
    arq = tmp_path / "r.md"
    arq.write_text("x\n", encoding="utf-8")
    antes = _foto(tmp_path)
    arq.write_text(f"x\n{CHAVE}\n", encoding="utf-8")
    limpo = subprocess.CompletedProcess([], 0, b"", b"")
    with pytest.raises(AssertionError):
        confere_sem_chave(limpo, antes, _foto(tmp_path), CHAVE)


def test_17_chave_ecoada_pelo_servidor_nunca_aparece(cena):
    """The server echoes the key in an error and in its answer; every path redacts it
    (Cena.roda sweeps stdout, stderr and the appended report)."""
    arq = cena.arquivo_chave()
    rel = cena.relatorio()
    cena.grok.responde(401, {"error": {"message": f"Incorrect API key: {CHAVE}"}})
    r = cena.roda(rel, "--anexa", "--chave-arquivo", str(arq))
    assert r.returncode == 3, tudo(r)
    cena.grok.responde(200, corpo_ok(textos=(f"You sent {CHAVE} by mistake.",)))
    r = cena.roda(rel, "--anexa", "--chave-arquivo", str(arq))
    assert r.returncode == 0, err(r)
    assert CHAVE not in rel.read_text(encoding="utf-8")
