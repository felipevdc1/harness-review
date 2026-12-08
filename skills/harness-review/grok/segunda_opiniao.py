"""segunda_opiniao.py — a second opinion by Grok on a finished harness review.

What is sent: the finished report (the user's home folder replaced by ``~``) as the input,
and the bundled METHOD.md, behind a fixed reviewer prompt, as the instructions.
What is never sent: the target's files, any other file, or a report holding a secret
(API key, private key, token) — that report is refused (exit 4) before any request.
Every request carries ``store: false`` so xAI does not keep the response.

Exit codes: 0 done (block printed; appended with ``--anexa``) · 1 wrong use (report
missing or empty, no key, key with an invalid character, URL override to a non-loopback
host) · 2 argparse (wrong arguments) · 3 Grok failed (HTTP error, timeout, connection,
incomplete or empty answer, unexpected error) · 4 refused (a secret in the report).

The key value never appears in stdout, stderr or the report. No file other than the
report (with ``--anexa``) is written. Standard library only.
"""

from __future__ import annotations

import sys

MINIMO = (3, 9)
if sys.version_info < MINIMO:  # before anything else is read
    sys.stderr.write(f"a segunda opinião precisa de Python {MINIMO[0]}.{MINIMO[1]} ou mais novo "
                     f"(este é {sys.version_info[0]}.{sys.version_info[1]}).\n")
    sys.exit(1)

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import socket  # noqa: E402
import urllib.error  # noqa: E402
import urllib.parse  # noqa: E402
import urllib.request  # noqa: E402
from datetime import datetime  # noqa: E402
from pathlib import Path  # noqa: E402

AQUI = Path(__file__).resolve()
METODO = AQUI.parents[1] / "METHOD.md"
PLUGIN = AQUI.parents[3] / ".claude-plugin" / "plugin.json"
ENDERECO = "https://api.x.ai/v1/responses"
HOSTS_LOCAIS = {"127.0.0.1", "localhost", "::1"}
MAX_SAIDA = 64000

PROMPT = (
    "You are a second reviewer of a harness review written by another model. "
    "The method that review follows is below. "
    "Find where the report breaks the method, decides without evidence, cites a number "
    "without its ruler, misses a step, or misses a cheaper decision. "
    "List at most 10 points, most serious first, each one sentence plus the line or row "
    "of the report it refers to. "
    "Write in the same language as the report. "
    'Say "nothing to add" if there is nothing. '
    "Never invent numbers."
)

_BORDA = r"(?<![A-Za-z0-9_-])"
SEGREDOS = [
    ("chave da xAI", re.compile(_BORDA + r"xai-[A-Za-z0-9_-]{20,}")),
    ("chave sk-", re.compile(_BORDA + r"sk-[A-Za-z0-9]{20,}")),
    ("chave da AWS", re.compile(_BORDA + r"AKIA[0-9A-Z]{16}")),
    ("chave privada", re.compile(_BORDA + r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("token do GitHub", re.compile(_BORDA + r"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("token do GitHub", re.compile(_BORDA + r"github_pat_[A-Za-z0-9_]{20,}")),
    ("token do Slack", re.compile(_BORDA + r"xox[baprs]-[A-Za-z0-9-]{10,}")),
]
CHAVE_VALIDA = re.compile(r"^[\x21-\x7e]+$")


class _Falha(Exception):
    """A plain sentence for stderr and its exit code."""

    def __init__(self, codigo: int, frase: str) -> None:
        super().__init__(frase)
        self.codigo = codigo
        self.frase = frase


def _redige(texto: str, chave: str | None) -> str:
    if chave:
        texto = texto.replace(chave, "[chave omitida]")
    return texto


def _escreve(fluxo, texto: str, chave: str | None) -> None:
    fluxo.buffer.write(_redige(texto, chave).encode("utf-8"))
    fluxo.flush()


def _positivo(texto: str) -> float:
    try:
        valor = float(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"precisa de um número de segundos (veio {texto!r})")
    if not valor > 0:
        raise argparse.ArgumentTypeError(f"precisa ser maior que zero (veio {texto!r})")
    return valor


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="segunda_opiniao.py", description=__doc__.splitlines()[0])
    p.add_argument("relatorio", help="o relatório terminado (.md)")
    p.add_argument("--chave-arquivo", help="arquivo com a linha XAI_API_KEY=<chave> "
                   "(usado quando XAI_API_KEY não está no ambiente)")
    p.add_argument("--modelo", default="grok-4.7", help="modelo do Grok (padrão grok-4.7)")
    p.add_argument("--esforco", default="high", choices=["low", "medium", "high", "xhigh"],
                   help="esforço de raciocínio (padrão high)")
    p.add_argument("--titulo", default="Second opinion (Grok)",
                   help='título da seção (padrão "Second opinion (Grok)")')
    p.add_argument("--anexa", action="store_true", help="acrescenta a seção ao fim do relatório")
    p.add_argument("--max-segundos", type=_positivo, default=600,
                   help="tempo máximo de espera pela resposta (padrão 600)")
    return p


def _le_relatorio(caminho: Path) -> str:
    try:
        dados = caminho.read_bytes()
    except FileNotFoundError:
        raise _Falha(1, f"relatório não encontrado: {caminho}") from None
    except IsADirectoryError:
        raise _Falha(1, f"o relatório é uma pasta: {caminho}") from None
    try:
        texto = dados.decode("utf-8")
    except UnicodeDecodeError:
        raise _Falha(1, f"o relatório não está em UTF-8: {caminho}") from None
    if not texto.strip():
        raise _Falha(1, f"relatório vazio: {caminho}")
    return texto


def _confere_segredos(texto: str) -> None:
    for nome, padrao in SEGREDOS:
        if padrao.search(texto):
            raise _Falha(4, f"recusado: o relatório tem um segredo ({nome}); nada foi enviado.")


def _endereco() -> str:
    outro = os.environ.get("HARNESS_REVIEW_GROK_URL")
    if outro is None or not outro.strip():
        return ENDERECO
    partes = urllib.parse.urlparse(outro.strip())
    if partes.scheme not in ("http", "https") or partes.hostname not in HOSTS_LOCAIS:
        raise _Falha(1, "HARNESS_REVIEW_GROK_URL só aceita 127.0.0.1, localhost ou ::1.")
    return outro.strip()


def _chave(arquivo: str | None) -> str:
    do_ambiente = os.environ.get("XAI_API_KEY")
    if do_ambiente is not None and do_ambiente.strip():
        chave = do_ambiente.strip()
    else:
        chave = ""
        if arquivo:
            try:
                linhas = Path(arquivo).read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                linhas = []
            for linha in linhas:
                nome, igual, valor = linha.partition("=")
                if igual and nome.strip() == "XAI_API_KEY":
                    valor = valor.strip()
                    if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
                        valor = valor[1:-1]
                    chave = valor
                    break
        if not chave:
            raise _Falha(1, "sem chave do Grok: defina XAI_API_KEY ou use --chave-arquivo.")
    if not CHAVE_VALIDA.match(chave):
        raise _Falha(1, "chave com caractere inválido.")
    return chave


def _versao() -> str:
    try:
        versao = json.loads(PLUGIN.read_text(encoding="utf-8"))["version"]
    except Exception:
        return "dev"
    return versao if isinstance(versao, str) and versao.strip() else "dev"


def _sem_casa(texto: str) -> str:
    casa = str(Path.home())
    if len(casa) > 1:
        texto = texto.replace(casa, "~")
    return texto


def _e_timeout(erro: BaseException) -> bool:
    return isinstance(erro, (socket.timeout, TimeoutError))


def _pede(endereco: str, chave: str, corpo: dict, segundos: float) -> dict:
    pedido = urllib.request.Request(
        endereco,
        data=json.dumps(corpo, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {chave}",
            "Content-Type": "application/json",
            "User-Agent": f"harness-review/{_versao()}",
        },
    )
    espera = f"{segundos:g}"
    try:
        with urllib.request.urlopen(pedido, timeout=segundos) as resposta:
            bruto = resposta.read()
    except urllib.error.HTTPError as erro:
        frase = f"Grok respondeu HTTP {erro.code}"
        try:
            dados = json.loads(erro.read().decode("utf-8"))
        except Exception:
            dados = None
        mensagem = None
        if isinstance(dados, dict):
            e = dados.get("error")
            if isinstance(e, str):
                mensagem = e
            elif isinstance(e, dict) and isinstance(e.get("message"), str):
                mensagem = e["message"]
        if mensagem:
            frase += f": {mensagem[:300]}"
        raise _Falha(3, frase) from None
    except urllib.error.URLError as erro:
        if _e_timeout(erro.reason):
            raise _Falha(3, f"sem resposta do Grok em {espera} s") from None
        raise _Falha(3, "falha de conexão") from None
    except (socket.timeout, TimeoutError):
        raise _Falha(3, f"sem resposta do Grok em {espera} s") from None
    except OSError:
        raise _Falha(3, "falha de conexão") from None
    try:
        dados = json.loads(bruto.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise _Falha(3, "resposta do Grok não é JSON") from None
    if not isinstance(dados, dict):
        raise _Falha(3, "resposta do Grok em formato inesperado")
    return dados


def _inteiro(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def _le_resposta(dados: dict, modelo_pedido: str) -> tuple[str, str, str, str, str, str]:
    inesperado = _Falha(3, "resposta do Grok em formato inesperado")
    status = dados.get("status")
    if status != "completed":
        detalhes = dados.get("incomplete_details")
        razao = detalhes.get("reason") if isinstance(detalhes, dict) else None
        raise _Falha(3, f"resposta incompleta do Grok: {razao or status}")
    saida = dados.get("output")
    if not isinstance(saida, list):
        raise inesperado
    partes = []
    for item in saida:
        if not isinstance(item, dict):
            raise inesperado
        if item.get("type") != "message":
            continue
        conteudo = item.get("content")
        if not isinstance(conteudo, list):
            raise inesperado
        for parte in conteudo:
            if not isinstance(parte, dict):
                raise inesperado
            if parte.get("type") == "output_text":
                texto = parte.get("text")
                if not isinstance(texto, str):
                    raise inesperado
                partes.append(texto)
    texto = "\n".join(partes)
    if not texto.strip():
        raise _Falha(3, "resposta vazia do Grok")
    modelo = dados.get("model", modelo_pedido)
    if not isinstance(modelo, str):
        raise inesperado
    nao = "not informed"
    uso = dados.get("usage")
    if uso is None:
        return texto, modelo, nao, nao, nao, nao
    if not isinstance(uso, dict):
        raise inesperado

    def numero(valor: object) -> str:
        if valor is None:
            return nao
        if not _inteiro(valor):
            raise inesperado
        return str(valor)

    detalhes = uso.get("output_tokens_details")
    if detalhes is None:
        raciocinio: object = 0
    elif isinstance(detalhes, dict):
        raciocinio = detalhes.get("reasoning_tokens", 0)
    else:
        raise inesperado
    ticks = uso.get("cost_in_usd_ticks")
    if ticks is None:
        custo = nao
    elif _inteiro(ticks) or isinstance(ticks, float):
        custo = f"US$ {ticks / 1e10:.4f}"
    else:
        raise inesperado
    return (texto, modelo, numero(uso.get("input_tokens")), numero(uso.get("output_tokens")),
            numero(raciocinio), custo)


def _bloco(titulo: str, texto: str, modelo: str, entrada: str, saida: str, raciocinio: str,
           custo: str) -> str:
    data = datetime.now().strftime("%Y-%m-%d %H:%M")
    bloco = (f"## {titulo}\n"
             f"Model: {modelo} · Date: {data} · Tokens: in {entrada}, out {saida} "
             f"(reasoning {raciocinio}) · Cost: {custo}\n"
             "Sent: only this report and the method; store=false.\n"
             "\n"
             f"{texto}")
    if not bloco.endswith("\n"):
        bloco += "\n"
    return bloco


def _roda(argv: list[str] | None) -> int:
    a = _parser().parse_args(argv)
    chave: str | None = None
    try:
        caminho = Path(a.relatorio)
        relatorio = _le_relatorio(caminho)
        _confere_segredos(relatorio)
        endereco = _endereco()
        chave = _chave(a.chave_arquivo)
        if chave in relatorio:
            raise _Falha(4, "recusado: o relatório tem um segredo (a própria chave); "
                            "nada foi enviado.")
        corpo = {
            "model": a.modelo,
            "instructions": PROMPT + "\n\n" + METODO.read_text(encoding="utf-8"),
            "input": _sem_casa(relatorio),
            "store": False,
            "reasoning": {"effort": a.esforco},
            "max_output_tokens": MAX_SAIDA,
        }
        dados = _pede(endereco, chave, corpo, a.max_segundos)
        bloco = _redige(_bloco(a.titulo, *_le_resposta(dados, a.modelo)), chave)
        if a.anexa:
            acrescimo = ("" if relatorio.endswith("\n") else "\n") + "\n" + bloco
            with open(caminho, "ab") as arquivo:
                arquivo.write(acrescimo.encode("utf-8"))
        _escreve(sys.stdout, bloco, chave)
        return 0
    except _Falha as falha:
        _escreve(sys.stderr, falha.frase + "\n", chave)
        return falha.codigo


def main(argv: list[str] | None = None) -> int:
    try:
        return _roda(argv)
    except Exception as erro:  # one line, no message, no traceback
        sys.stderr.buffer.write(f"erro inesperado: {type(erro).__name__}\n".encode("utf-8"))
        sys.stderr.flush()
        return 3


if __name__ == "__main__":
    sys.exit(main())
