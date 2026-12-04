# Lab05: Pentest no VocabKids — ZAP x Nuclei

Medimos o quanto o **OWASP ZAP** e o **Nuclei** concordam entre si e acertam ao rodar contra um app
real. As ferramentas são o objeto de pesquisa; o VocabKids (backend FastAPI) é só o alvo, atacado
numa cópia local e isolada. A referência de acerto é um pentest manual do grupo, e cada ferramenta
é comparada com essa referência sobre o mesmo alvo.

- **Proposta:** `Proposta_Lab05_Pentest_VocabKids.pdf`
- **Board:** https://github.com/users/RafaelMouraG/projects/14
- **Dashboard publicado:** https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/
- **Análise e ameaças à validade:** [`analise.md`](analise.md)
- **Relatório completo (PDF / LaTeX):** [`relatorio/Relatorio_Lab05.pdf`](relatorio/Relatorio_Lab05.pdf) ([fonte LaTeX](relatorio/relatorio.tex))
- **Roteiro da apresentação:** [`apresentacao.md`](apresentacao.md)

> **Ética e autorização.** O app é do grupo e um dos integrantes é o dono, então o teste é
> autorizado. Mesmo assim, tudo roda numa cópia local e isolada (banco `vocabkids_pentest`, sem
> rede externa), nunca na produção que atende crianças. Nenhum dado real é tocado: só o seed de
> demonstração e contas de teste. Nenhum sistema de terceiros é atingido.

## Como rodar

Precisa de `docker`, `psql`, `uv` e do repositório do VocabKids ao lado deste. Da raiz do repo:

```bash
# 1. sobe o alvo local (banco isolado, migrations, seeds, uvicorn, salva o openapi.json)
VOCABKIDS_BACKEND=../VocabKids/backend bash lab05/coleta/subir_alvo.sh

# 2. coleta: pentest manual (referência), ZAP e Nuclei
python -m lab05.coleta.pentest_manual
python -m lab05.coleta.zap
python -m lab05.coleta.nuclei

# 3. cruza tudo e gera resultados.csv + resumo.json + triagem.csv
python -m lab05.analise.metricas

# 4. regenera a análise (analise.md), as figuras do relatório e o dashboard (dashboard/index.html)
python -m lab05.analise.analise
python -m lab05.analise.graficos_relatorio
python -m lab05
```

Os passos do item 4 não precisam do Docker nem do backend rodando: consomem apenas os dados
versionados em `lab05/data/`.

O enunciado e os segredos (`.env`) nunca entram no git.

## Superfície de ataque

Lida do código do backend e do `data/openapi.json` (29 rotas sob `/v1`). Cada área vira alvo do
pentest manual e das ferramentas, mapeada no OWASP API Security Top 10 (2023).

| Área do backend | O que é testado | OWASP API |
|---|---|---|
| Login e token (JWT HS256) | Forjar token, `alg=none`, assinatura errada | API2 |
| Perfil de criança / resumo do responsável | Trocar id para ler dados de outra conta (BOLA) | API1 |
| Rotas de responsável | Token de aluno em rota de responsável (BFLA) | API5 |
| Gate de assinatura (`POST /v1/sessoes`) | Passar dos 2 lotes grátis sem assinar | API6 |
| Rate limit (janela fixa de 60s, em memória) | Força bruta no login, virada da janela | API4 |
| Webhook do RevenueCat | Segredo comparado com `!=` (tempo não constante) | API2 |
| CORS e cabeçalhos HTTP | Origem não autorizada, cabeçalhos de segurança ausentes | API8 |
| Campos de texto (nome, apelido) | Injeção de SQL | API8 |

## O que cada coleta gera

| Coleta | Comando | Saída |
|---|---|---|
| Pentest manual (referência) | `python -m lab05.coleta.pentest_manual` | `data/referencia_manual.json` |
| OWASP ZAP (Docker, varredura de API) | `python -m lab05.coleta.zap` | `data/zap/`, `data/achados_zap.json` |
| Nuclei (Docker, templates) | `python -m lab05.coleta.nuclei` | `data/nuclei/`, `data/achados_nuclei.json` |
| Métricas e cruzamento | `python -m lab05.analise.metricas` | `data/resultados.csv`, `data/resumo.json`, `data/triagem.csv` |

Os três conjuntos usam o mesmo formato de achado (`ferramenta`, `rota`, `categoria_owasp`, `nome`,
`severidade`). A referência manual guarda ainda `confirmada` e a `evidencia`. O veredito de cada
achado sai da resposta real do alvo ou, quando a falha é de tempo e não aparece numa resposta só, do
código; nada é inventado.

## Métricas (GQM)

- **Precisão** por ferramenta = VP / (VP + FP), com a triagem contra a referência (`data/triagem.csv`).
- **Cobertura** = categorias do OWASP API Top 10 com ao menos um VP.
- **Concordância** entre as duas ferramentas: índice de Jaccard e kappa de Cohen.
- **Teste de hipótese:** McNemar sobre a detecção pareada das falhas confirmadas, com tamanho do
  efeito (razão de chances). Com poucas falhas confirmadas o teste tem pouco poder, então a conclusão
  se apoia na descritiva e no tamanho do efeito, não só no valor de p.

## Pastas

| Pasta / Arquivo | O que guarda |
|---|---|
| `coleta/` | Subida do alvo e as três coletas (manual, ZAP, Nuclei) |
| `analise/` | Motor de métricas (`metricas.py`), análise (`analise.py`) e figuras do relatório (`graficos_relatorio.py`) |
| `dashboard/` | Gerador do dashboard Plotly em página única (`pagina.py`, acionado por `python -m lab05`) |
| `relatorio/` | Relatório completo em PDF (`Relatorio_Lab05.pdf`), fonte LaTeX (`relatorio.tex`) e figuras PNG |
| `data/` | `openapi.json`, achados, referência, triagem e resultados |
| `analise.md` | Leitura dos resultados, ressalva de poder, ameaças à validade e impacto |
| `apresentacao.md` | Roteiro da apresentação de 10 minutos com mapa do dashboard e tabela de ensaio |
| `tests/` | Testes do motor, da análise e do dashboard, com `pytest lab05/tests` |

## Decisões de metodologia

- **Rate limit desligado na fase de varredura.** O alvo tem limite de requisições (janela fixa). Com
  ele ligado, as ferramentas tomam `429` e enchem o relatório de ruído (o ZAP gerou 11 achados falsos
  só disso). A referência manual foi coletada com o rate limit **ligado** (por isso a prova de força
  bruta no login consta como controle que segurou); ZAP e Nuclei rodam com ele **desligado**, para
  medir detecção de falha, não a reação ao limite. As duas vulnerabilidades confirmadas (cabeçalhos
  ausentes e webhook sem tempo constante) independem do rate limit.
- **Nuclei recortado por família de template** (`misconfiguration`, `exposures`, `miscellaneous`), não
  os 11586 templates completos. O conjunto completo é majoritariamente CVE de produtos específicos
  (WordPress, painéis, etc.), ruído na superfície de uma API, e contra o alvo de um worker só ele nem
  fecha (satura o backend, timeouts, varredura abortada). O recorte é o apples-to-apples com a
  varredura de API do ZAP. Concorrência estrangulada (`-c 10 -rate-limit 40`) e `-no-mhe` para o
  Nuclei não desistir do host por alguns templates lentos.

## Limites

Um único alvo e uma configuração de cada ferramenta: o resultado é indício, não prova, para outras
APIs. O recorte de templates do Nuclei favorece a comparação justa, mas significa que CVEs de
produtos fora do escopo não são testados. O conflito de interesse (um integrante é dono do app) é
mitigado porque o que se mede são as ferramentas, não a nota de segurança do VocabKids.
