# Second opinion by Grok

This folder holds an optional, opt-in second opinion on a finished harness review.
After the report is written, `segunda_opiniao.py` sends it to Grok (xAI's Responses API) with the package's `METHOD.md` as the reviewer's instructions, and Grok's critique comes back as a separate, clearly labelled section with its ruler: model, date, tokens and cost.
The review is otherwise graded only by the model that wrote it; a second model that did not write it finds weak decisions, numbers without their ruler and missing steps that self-review misses.
It runs only when a Grok key is set; with no key, nothing happens and nothing is sent.
Standard library only (`urllib`); no package to install.

The flags are in Portuguese on purpose, like the reader's; the [Glossary](#glossary) at the end gives each one's meaning in English.
Error messages on stderr are Portuguese too, one plain line each.

## What is sent, and what never is

Sent, in one request:

- the finished report, read as UTF-8, with your home folder replaced by `~` before sending;
- the bundled `METHOD.md` (public, part of this package), after a fixed reviewer prompt, as the request's instructions.

Never sent:

- the target's files, code, transcripts or anything else on the machine;
- any other file: `METHOD.md` is always the bundled one, and there is no flag to send another.

Before anything is sent, the report is checked for secrets (API keys, private keys, tokens); if one is found, the script refuses with exit 4 and sends nothing.
The refusal names the kind of secret, never the matched text.

Every request carries `store: false`.
xAI stores responses for 30 days by default; `store: false` turns that storage off.
The provider's docs do not state whether API inputs are used for training; `store: false` is the one control the API offers.

## The command

From inside the skill:

```
python3 -B "${CLAUDE_SKILL_DIR}/grok/segunda_opiniao.py" <relatorio.md> [--chave-arquivo <file>] [--modelo grok-4.7] [--esforco low|medium|high|xhigh] [--titulo "Second opinion (Grok)"] [--anexa] [--max-segundos 600]
```

From a clone of the package, `python3 -B skills/harness-review/grok/segunda_opiniao.py …`; on Windows, `python` instead of `python3`.
The positional `<relatorio.md>` is the finished report to review.

With exit 0 the script prints one block to stdout, and with `--anexa` also appends the same block to the report (after one blank line):

```
## <titulo>
Model: <model> · Date: <local YYYY-MM-DD HH:MM> · Tokens: in <n>, out <n> (reasoning <n>) · Cost: US$ <cost, 4 decimals | not informed>
Sent: only this report and the method; store=false.

<Grok's text verbatim>
```

Grok's text is written by code, verbatim; the model running the review never retypes it, so no point can be edited or dropped on the way.
Without `--anexa`, the report is untouched; on every failure, the report is untouched too.

## Exit codes

| code | meaning |
|---|---|
| 0 | done: block printed (and appended with `--anexa`) |
| 1 | wrong use: report missing or empty; no key; key with an invalid character; URL override to a non-loopback host |
| 2 | wrong arguments (argparse's own exit) |
| 3 | Grok failed: HTTP error, timeout, connection, incomplete or empty answer, unexpected error |
| 4 | refused: a secret (API key, private key, token) in the report; nothing was sent |

## The order of checks

The checks run in this fixed order, and nothing is sent until all of them pass:

1. Python older than 3.9 stops with a plain message.
2. The arguments are parsed (wrong ones: exit 2).
3. The report is read (missing or empty: exit 1).
4. The report text is checked for secrets (found: exit 4).
5. A URL override, if set, must point to a loopback host (else exit 1).
6. The key is loaded (none: exit 1).
7. The key may hold only printable characters without spaces (else exit 1, `chave com caractere inválido`; the value is never printed).
8. The key's own value inside the report is a secret too (exit 4).
9. The request is sent.

The key never appears in stdout, stderr or the report, on any path.
No other file is written.

## The key and the one test variable

- `XAI_API_KEY`: the key.
  Taken from the environment when set and not blank; otherwise from the file given with `--chave-arquivo`, its line `XAI_API_KEY=<value>` (spaces and one pair of quotes stripped).
  Never type the key into a command line; keep it in a file only your user can read.
- `HARNESS_REVIEW_GROK_URL`: the one test-only variable, which points the script at a local fake server instead of `https://api.x.ai/v1/responses`.
  It is accepted only when its host is `127.0.0.1`, `localhost` or `::1`; any other host is exit 1, so it can never redirect the report elsewhere.

### How to get a key

Create an API key in the xAI console and put it in a file as `XAI_API_KEY=<value>`, for example `~/.config/xai/.env`, readable only by you.
It must be an API key from the console, not a key for an editor integration.

## Cost

Measured on 2026-12-08 on the bundled example review (about 14 KB) plus the method: `Model: grok-4.7 · Tokens: in 8811, out 31252 (reasoning 30518) · Cost: US$ 0.2034`, answered in 260 s.
Nearly all of the output is reasoning at the default effort `high`; `--esforco medium` or `low` costs less.
The visible-output cap is 64000 tokens, because reasoning counts against it and used 30518 here.

## Why it lives outside `reader/`

The reader is model-free and network-free, and a package test asserts that no reader module imports a network library.
This script calls the network on purpose, so it lives in its own folder and that guarantee about the reader stays true.

## Glossary

| Name | Meaning |
|---|---|
| `<relatorio.md>` | the finished report to review, positional ("report") |
| `--chave-arquivo` | the file holding the line `XAI_API_KEY=<value>`, used when the environment has no key ("key file") |
| `--modelo` | the Grok model to ask, default `grok-4.7` ("model") |
| `--esforco` | the reasoning effort, `low`, `medium`, `high` (default) or `xhigh` ("effort") |
| `--titulo` | the heading of the appended section, default `Second opinion (Grok)` ("title") |
| `--anexa` | also append the block to the report; without it the report is untouched ("append") |
| `--max-segundos` | seconds to wait for Grok's answer, default 600 ("max seconds") |
