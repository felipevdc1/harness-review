# Revisão: examples/daily-digest

- Alvo: `examples/daily-digest` (rotina de exemplo, inventada).
- Data da revisão: 2026-11-15.
- Janela: 2026-11-01 a 2026-11-07 (7 dias, o padrão do método; a rotina rodou nos 7).
- Fuso: UTC (o README do alvo diz que os dias estão em UTC).
- Sessão desta revisão deixada de fora: `a11ad209-90ae-48c6-8b9b-00a5e53c74c5` a partir de 2026-11-15T19:43 (hora de Brasília, 22:43 UTC); nenhuma outra sessão excluída.
- Todas as conversas medidas são sintéticas e todos os números de uso são inventados (dito pelo README do alvo): os números servem para exercitar o método, não para decidir nada de verdade.

## Como medi

Fonte: a pasta `examples/transcripts/-example` (7 arquivos principais e 1 de ajudante), lida em 2026-11-15T22:44 UTC, 57 linhas, nenhuma ilegível, formato sem mudança, nenhum aviso.
Os três comandos rodados, exatamente:

```
python3 -B "./skills/harness-review/reader/mede.py" execucoes --pasta "./examples/transcripts/-example" --de 2026-11-01 --ate 2026-11-07 --fuso UTC --sessao-propria "$CLAUDE_CODE_SESSION_ID" --desde 2026-11-15T19:43:00-03:00 --abre 'texto:^\[routine\] build the daily digest' --resposta '.' --acao 'comando:digest\.py publish'
python3 -B "./skills/harness-review/reader/mede.py" execucoes --pasta "./examples/transcripts/-example" --de 2026-11-01 --ate 2026-11-07 --fuso UTC --sessao-propria "$CLAUDE_CODE_SESSION_ID" --desde 2026-11-15T19:43:00-03:00 --abre 'texto:daily digest' --resposta '.' --acao 'comando:digest\.py publish'
python3 -B "./skills/harness-review/reader/mede.py" execucoes --pasta "./examples/transcripts/-example" --de 2026-11-01 --ate 2026-11-07 --fuso UTC --sessao-propria "$CLAUDE_CODE_SESSION_ID" --desde 2026-11-15T19:43:00-03:00 --abre 'texto:^\[routine\] build the daily digest'
```

O primeiro é a régua da revisão.
O segundo, com um padrão mais largo (qualquer linha com "daily digest"), achou as mesmas 7 execuções: o padrão escolhido não perde nenhuma.
O terceiro, sem padrão de uso, confirma que sem ele as 7 ficam com "uso não definido".
O padrão de ação casou 3 vezes e o de resposta 12, então os dois estão certos (nenhum zero).
Uma execução vai da mensagem agendada até a próxima mensagem da pessoa; ação conta só o `digest.py publish` rodado depois disso, na mesma sessão, em até 24 horas.
Nenhuma execução cruza o fim da janela, nenhuma sessão começou antes dela, e o custo de acordar de cada uma é dela mesma (cada manhã é uma sessão nova).

Também li o estado de hoje com leitura simples: `README.md`, `digest.py`, `inbox.json`, o docstring de `make_transcripts.py`, e `git -C . log --format='%h %ad %s' --date=iso -- examples/` (o exemplo entrou no commit `bb8adcd` em 2026-11-15 19:30, ajustado em `56b6cb5` às 19:36).
`digest.md` e `published/` não existem no disco (`ls` deu "No such file or directory").
Para ver quais ferramentas a IA usa em cada manhã, contei os nomes de ferramenta direto nas conversas com um `jq` de uma linha; isso não é número de execução e não entra em nenhuma conta (ver a última seção).
Resultado: toda manhã a IA faz 1 leitura e 1 escrita; em 11-03 chama 1 ajudante; em 11-02, 11-04 e 11-06 roda 1 comando, o `publish` pedido pela pessoa.

Números (régua: o primeiro comando acima; tokens = contexto + escritos, por execução):

- Execuções: 7, uma por dia.
- Custo de acordar (a primeira chamada de cada sessão): mediana 13263, mínimo 10263, máximo 16263.
- Custo estreito: mediana 13263, mínimo 10263, máximo 16263 (igual ao de acordar, porque a abertura é a primeira mensagem da sessão).
- Custo largo (a execução inteira, ajudante incluído): mediana 45666, mínimo 33626, máximo 57581.
- Ajudante em 11-03: 1, tipo general-purpose, contexto 5103, escritos 140, 1 chamada.
- Resposta da pessoa: em 4 de 7 (11-02, 11-04, 11-05, 11-06).
- Ação (`publish`): em 3 de 7 (11-02, 11-04, 11-06), com 71.7, 73.7 e 75.7 minutos depois do fim da execução.
- Comandos da própria rotina: nenhum, então nenhum erro e nenhuma repetição.

Por execução (campos do leitor, sem somar à mão):

| Dia | acordar contexto | largo chamadas | largo contexto | largo escritos | respondido | agido |
|---|---|---|---|---|---|---|
| 11-01 | 10203 | 3 | 33106 | 520 | não | não |
| 11-02 | 11203 | 3 | 36106 | 530 | sim | sim |
| 11-03 | 12203 | 5 | 56811 | 770 | não | não |
| 11-04 | 13203 | 3 | 42106 | 550 | sim | sim |
| 11-05 | 14203 | 3 | 45106 | 560 | sim | não |
| 11-06 | 15203 | 3 | 48106 | 570 | sim | sim |
| 11-07 | 16203 | 3 | 51106 | 580 | não | não |

O custo de acordar sobe 1000 por dia, de 10203 a 16203: o que a sessão carrega ao abrir cresce toda manhã.
Por quê, as conversas não dizem (ver "Não medido").

## Os passos

1. O agendador dispara a mensagem `[routine] build the daily digest` — código, 1 vez por dia, entra nada, sai a mensagem; do usuário; onde está configurado não está no projeto: não verificável aqui, ainda a perguntar ao usuário onde fica o agendamento.
2. A IA lê `inbox.json`, ordena pelo campo `priority` (1 primeiro) e escreve `digest.md` — IA, 1 vez por dia, entra uma lista de itens com campo numérico fixo, sai um arquivo markdown; do usuário; uma sequência fixa (ler, ordenar, escrever), e em 11-03 passa os itens longos a um ajudante.
3. A pessoa lê o digest e decide se publica — pessoa, 1 vez por dia, entra `digest.md`, sai "publica" ou nada; do usuário.
4. `digest.py publish` copia `digest.md` para `published/digest-<data>.md` — código disparado pela IA a pedido da pessoa, 3 vezes na janela; do usuário.

## A tabela

| Hoje | Decisão | O que economiza (régua) | O que se perde | O teste que tem que falhar |
|---|---|---|---|---|
| Passo 2: a IA lê, ordena e escreve o digest | código | O custo largo inteiro da rotina, mediana 45666 tokens por manhã, máximo 57581 (a régua acima, janela 11-01 a 11-07, UTC, esta sessão excluída); números inventados | Flexibilidade de a IA mudar o formato a cada dia; o ajudante de 11-03 some (não está escrito o que ele fazia de diferente) | Entrada: o `inbox.json` de hoje; rodar `python3 digest.py build`; esperado: `digest.md` com os itens na ordem 2, 4, 1, 5, 3. Falha hoje porque `digest.py` só tem `publish` e recusa `build` |
| Passo 4: `publish` copia o que estiver em `digest.md` | checar | Erro evitado: publicar o digest de ontem com o nome de hoje; frequência não medida | Quase nada: um caso a mais na mensagem de erro | Entrada: um `digest.md` com data de modificação de ontem; rodar `publish`; esperado: sai com erro dizendo que o digest não é de hoje. Falha hoje porque ele copia sem olhar a data |
| Passo 1: o agendador | checar | Silêncio deixa de parecer "nada novo" (não medido) | Uma linha a mais para manter | Medida futura: num dia sem `digest.md` novo, o aviso aparece por outro caminho até as 08:00 UTC; hoje nada avisa |
| Passo 3: a pessoa decide publicar | manter | — | — | — |

As três peças do passo 2 (código):

- Caso comum: um verbo `build` em `digest.py` lê `inbox.json`, confere que cada item tem `priority` inteiro a partir de 1, ordena por `priority` e, no empate, por `id`, e escreve `digest.md`.
- O resto: um item sem `priority` válido, ou com um campo que o código não conhece, vai para uma seção "sem prioridade" no fim do digest, à vista, em vez de ser encaixado num lugar adivinhado; a pessoa decide na leitura.
- A checagem que para e avisa por outro caminho: quando `build` sai com erro ou não roda, `publish` (que já é o momento da pessoa) diz que não há digest de hoje; e a checagem do passo 1 avisa mesmo que a pessoa não abra nada.

As três peças do passo 4 (checar):

- Caso comum: `publish` copia como hoje quando `digest.md` é do dia.
- O resto: quando não é do dia, recusa e diz a data do arquivo; a pessoa decide (gera de novo ou publica com `--date` explícito).
- A checagem por outro caminho: a mesma do passo 1, que avisa quando não houve digest novo.

As três peças do passo 1 (checar):

- Caso comum: o agendador dispara como hoje.
- O resto: quem já faz o passo, a pessoa, roda `build` à mão.
- A checagem: um aviso que não depende da rotina (por exemplo, a linha de status ou o resumo da manhã olhando a data de `digest.md`); onde ele mora depende de onde fica o agendamento, ainda a perguntar ao usuário.

## As respostas das dez perguntas

Passo 2 (a IA monta o digest):

1. Precisa existir? Sim: usado em 3 de 7 manhãs (régua acima), acima do limite de 1 em 10.
2. Precisa de julgamento? Não: ordenar por um campo numérico é uma regra fixa; o empate (dois itens com prioridade 1 e dois com 2 no `inbox.json` de hoje) é a única escolha, e o README não diz a regra — ainda a perguntar ao usuário se o empate vai por `id` ou por ordem de chegada.
3. A entrada tem estrutura? Sim: JSON com `priority` inteiro em todos os 5 itens; a IA está lendo um campo fixo.
4. Já é estável? Sim: a regra "1 primeiro" está escrita no README e no docstring.
5. Quanto paga? Mediana 45666 tokens por manhã (inventados); construir: estimativa abaixo de 1 hora.
6. Dá para desfazer? Desfaz sozinho: um digest mal ordenado é refeito no dia seguinte e só é publicado se a pessoa quiser.
7. De quem é? Do usuário.
8. Que dado sai da máquina? Hoje o conteúdo da caixa vai para a Anthropic, o mesmo provedor da sessão (nada novo); em código, nada sai.
9. Se não rodar, alguém nota? Não: 3 das 7 manhãs não tiveram nenhuma volta da pessoa, então um dia sem digest se parece com um dia sem interesse.
10. Quando o código errar, para que lado? Um item com prioridade faltando ou estranha é o único erro possível; ele fica à vista na seção "sem prioridade" em vez de sumir.

Passo 4 (`publish`):

1. Precisa existir? Sim: é o ato da pessoa, 3 vezes na janela.
2. Julgamento? Não, é uma cópia.
3. Estrutura? Sim: um arquivo e uma data.
4. Estável? Sim.
5. Quanto paga a checagem? Erro evitado, frequência não medida; construir: abaixo de 1 hora.
6. Desfazer? Publicar duas vezes no mesmo dia sobrescreve a cópia anterior sem guardar: desfeito com trabalho, ou não volta se `digest.md` já mudou.
7. De quem? Do usuário.
8. Dado que sai? Nenhum.
9. Se não rodar, alguém nota? Sim: quem pede é a pessoa, e sem `digest.md` ele já diz "no digest.md to publish" e sai com 1.
10. Erra para que lado? Hoje publica em silêncio um digest velho; com a checagem, recusa à vista.

Passo 1 (agendador):

1. Precisa existir? Sim, 7 de 7 dias rodaram.
2. a 4. Código fixo, sem julgamento, entrada nenhuma, estável.
5. Paga: evita falha escondida; construir: abaixo de 1 hora, estimativa.
6. Um dia perdido desfaz sozinho (roda no dia seguinte).
7. Do usuário.
8. Nada sai.
9. Se não rodar, ninguém nota: é o achado.
10. O aviso pode errar só para o lado de avisar à toa (digest atrasado), à vista.

Passo 3 (a pessoa decide):

1. Sim. 2. Precisa de julgamento: aprovar é o produto (decidiu "manter"). 3. Lê texto livre. 4. Varia por dia. 5. Atraso medido de 71.7 a 75.7 minutos depois do fim da execução; esforço não medido — o que cronometrar: quanto tempo o usuário leva lendo o digest antes de decidir. 6. Não publicar desfaz sozinho. 7. Do usuário. 8. Nada sai. 9. Não se aplica. 10. Não se aplica.

## A lista

Nenhum item tem pior caso que não volte, então todos são de ganho, pelo que paga mais rápido (números inventados, então a ordem também é de exemplo):

1. Passo 2 vira código (`build` com a seção "sem prioridade"): paga a mediana de 45666 tokens por manhã, abaixo de 1 hora para construir.
   1a. Logo abaixo, porque depende dele: perguntar ao usuário a regra de empate (por `id` ou por chegada).
2. Passo 4 ganha a checagem de data: evita publicar digest velho, abaixo de 1 hora.
3. Passo 1 ganha o aviso por outro caminho: depende de saber onde fica o agendamento, ainda a perguntar ao usuário.

O que se perde, por item:

1. Flexibilidade: o digest fica num formato fixo; se um dia o usuário quiser resumo ou comentário, isso volta para a IA. Manutenção: um campo novo no `inbox.json` exige mudar o código. Explicação: ganha — o código diz qual regra ordenou cada item.
2. Flexibilidade: publicar um digest de outro dia passa a pedir `--date`. Manutenção: mínima. Explicação: a mensagem de erro diz a data do arquivo.
3. Flexibilidade: nenhuma. Manutenção: mais um aviso para manter vivo. Explicação: o aviso diz qual dia faltou.

## Não medido

- Não medido: o leitor não diz quanto de uma execução foi gasto em cada parte (ler, ordenar, escrever), então a parte só da ordenação não tem número; a economia do item 1 usa a execução inteira, que vira código inteira.
- Não medido: o leitor não diz as ferramentas usadas por nome em cada execução (vi por uma contagem direta, fora da régua, e não usei como número).
- Não medido: o leitor não diz por que o custo de acordar cresce 1000 por dia (o que a sessão carrega ao abrir).

## Onde o método falhou ou ficou ambíguo

- As conversas são datadas de 11-01 a 11-07, mas os arquivos do alvo só existem desde 2026-11-15 (git): a regra de idade do passo 0 não prevê um exemplo sintético, e eu tratei tudo como "entrada inventada".
- O método permite `jq` de uma linha para o histórico do próprio sistema, e a skill proíbe número de conversa fora do leitor; contar nomes de ferramenta nas conversas fica no meio, e eu usei só para entender os passos, sem número.
- Quando a abertura é a primeira mensagem da sessão, o custo estreito e o de acordar são a mesma chamada; o método pede os dois separados e não diz que aqui eles coincidem, o que convida a somar duas vezes.
- A pergunta 1 manda contar uso por item quando há itens; aqui a pessoa publica o digest inteiro, não item por item, então contei por execução.

## Second opinion (Grok)
Model: grok-4.7 · Date: 2026-12-08 14:15 · Tokens: in 8811, out 31252 (reasoning 30518) · Cost: US$ 0.2034
Sent: only this report and the method; store=false.

1. A janela de 2026-11-01 a 2026-11-07 não é o estado de hoje nem o começo mais tarde das duas réguas (o git só mostra os arquivos a partir de 2026-11-15), e o relatório ainda tira medianas e decide em vez de usar esse começo e registrar a diferença como achado. — Cabeçalho "Janela"; primeiro item de "Onde o método falhou".
2. A linha do passo 2 decide código e toma o custo largo inteiro como economia mesmo sem saber o que o ajudante de 11-03 fazia de diferente, em vez da decisão mais barata de perguntar isso antes de apagá-lo. — Linha do passo 2 na tabela ("o ajudante de 11-03 some").
3. A lista diz que nenhum item tem pior caso que não volta, embora a pergunta 6 do passo 4 já classifique a publicação sobrescrita como caso que não volta se `digest.md` mudou, e esse risco não encabeça a lista. — Abertura de "A lista"; pergunta 6 do passo 4.
4. A economia atribuída ao passo 2 não decorre das decisões tomadas, porque nenhuma linha faz o agendador deixar de abrir a sessão de IA e passar a rodar `build`, e o passo 1 fica só em checar. — Linhas do passo 2 e do passo 1 na tabela.
5. As três peças e o teste do passo 2 cravam desempate por `id` e a ordem 2, 4, 1, 5, 3 sem a lista de id e prioridade que produziria essa ordem, enquanto a pergunta 2 ainda está por perguntar ao usuário, e o item 1a ficou abaixo da decisão de que depende. — "As três peças do passo 2"; teste da linha do passo 2; item 1a de "A lista".
6. Os custos de acordar 13263, 10263 e 16263 não estão na tabela por dia, que vai de 10203 a 16203, e a frase "sobe 1000 por dia, de 10203 a 16203" usa a outra série, sem régua que una as duas. — Bloco "Números"; tabela por execução.
7. A linha do passo 4 apresenta erro evitado como o que economiza com "frequência não medida", sem a fórmula pedida, embora as três ações já medidas estejam a 71.7, 73.7 e 75.7 minutos do fim da execução. — Linha do passo 4 na tabela; frase das ações em "Como medi".
8. O ajudante e a sessão que orquestra não são passos com linha, custo à parte e as dez perguntas, embora o método separe a sessão orquestradora do que ela chama e o custo do ajudante de 11-03 já tenha sido medido. — Seção "Os passos".
9. O agendamento fica "não verificável aqui" sem o comando que o usuário rodaria, e não há registro de busca nas fontes de configuração da máquina e dos plugins. — Passo 1 em "Os passos".
10. O teste do passo 1 fixa o limite das 08:00 UTC sem nenhum horário de execução medido que sirva de régua. — Linha do passo 1 na tabela.
