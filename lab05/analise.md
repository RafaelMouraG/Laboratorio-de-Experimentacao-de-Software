# Lab05 — Análise dos Resultados e Ameaças à Validade

Análise consolidada a partir de `lab05/data/resultados.csv`, `lab05/data/resumo.json`,
`lab05/data/triagem.csv` e `lab05/data/referencia_manual.json` (sem números digitados à mão;
regenerável por `python -m lab05.analise.analise`).

## 1. Resumo dos resultados

O experimento comparou **OWASP ZAP** (`ghcr.io/zaproxy/zaproxy:2.16.1`) e **Nuclei** (`projectdiscovery/nuclei:v3.11.1`) sobre a mesma cópia
local isolada do backend do **VocabKids** (versão `1.0.3+16`, `29` rotas e
`32` operações HTTP descritas em `lab05/data/openapi.json`). O pentest manual
executou **9 provas** sobre a superfície de ataque: **2 falhas
confirmadas** (`HEADERS, WEBHOOK-TEMPO`) e **7
controles que seguraram**.

| Métrica | OWASP ZAP | Nuclei | Diferença / Par |
|---|---:|---:|---:|
| Ocorrências brutas normalizadas | 110 | 302 | — |
| Achados distintos `(categoria, nome)` | 6 | 3 | +3 |
| Verdadeiros positivos (VP) | 2 | 1 | +1 |
| Falsos positivos (FP) | 4 | 2 | +2 |
| Precisão `VP / (VP + FP)` | 33,3% (0,3333) | 33,3% (0,3333) | 0,0 p.p. |
| Falhas confirmadas detectadas (recall) | 1/2 (50,0%) | 1/2 (50,0%) | 0,0 p.p. |
| Cobertura OWASP API Top 10 | 1/10 (API8) | 1/10 (API8) | 0 |
| Tempo de varredura | 10,52 s | 54 min 35 s (3275,09 s) | Nuclei 311,3× mais lento |
| Índice de Jaccard (ZAP × Nuclei) | — | — | 0,0000 |
| Kappa de Cohen (ZAP × Nuclei) | — | — | -0,5714 |
| Teste de McNemar (b = 0, c = 0) | — | — | p = 1,0000 |

## 2. Respostas às perguntas de pesquisa

### 2.1. As duas ferramentas concordam? (Jaccard e kappa de Cohen)

Pela chave exata `(categoria_owasp, nome)` dos achados distintos, a concordância é **nula no Jaccard
(`0,000`)** e **negativa no kappa de Cohen (`-0,571`)**:

- Interseção exata (`s11`): **0** achados em comum.
- Exclusivos do ZAP (`s10`): **6**; exclusivos do Nuclei (`s01`): **3**.
- Ausentes em ambas no universo estendido (`s00`, correspondendo às 2 chaves de referência): **2**, totalizando `n = 11` itens (`p_o = 0,1818`, `p_e = 0,4793`).

**Leitura qualitativa essencial:** o Jaccard zero e o kappa negativo **não** significam que os
scanners apontaram problemas opostos. No nível das **2 falhas confirmadas**, a
concordância foi de **100%** (1 detectada por ambas —
`HEADERS` — e 1 perdida por ambas — `WEBHOOK-TEMPO`). O desacordo métrico vem de duas
causas:

1. **Granularidade e taxonomia diferentes:** para a mesma falha de cabeçalhos ausentes (`HEADERS`), o
   ZAP emite dois alertas específicos (`X-Content-Type-Options Header Missing` e
   `Insufficient Site Isolation Against Spectre Vulnerability`), enquanto o Nuclei agrega tudo sob um
   único template (`HTTP Missing Security Headers`).
2. **Falsos positivos disjuntos:** o ruído do ZAP concentra-se em respostas 4xx de rotas autenticadas
   e cabeçalhos de cache (`A Client Error response code was returned by the server`,
   `Non-Storable Content`, `Storable and Cacheable Content`, além de `ZAP is Out of Date`), enquanto
   o Nuclei aponta exposição da própria especificação/documentação FastAPI (`OpenAPI - Detect` e
   `ReDoc API Docs - Detect`).

Na prática, comparar ferramentas apenas pelo texto dos alertas subestima a concordância real; a
triagem contra uma referência comum é indispensável.

### 2.2. Qual ferramenta acerta mais? (Precisão e Lei de Goodhart)

Ambas empataram com **precisão de 33,3%**: o ZAP teve **2 VP e 4 FP**
(6 achados distintos) e o Nuclei teve **1 VP e 2 FP**
(3 achados distintos), resultando em diferença de **0,0 p.p.**

A comparação entre ocorrências brutas e achados distintos ilustra diretamente a **Lei de Goodhart**
mencionada na proposta:

- O ZAP emitiu **110 ocorrências brutas**, mas **96** delas (87,3%) eram apenas o mesmo falso positivo de HTTP 4xx repetido pelas rotas.
- O Nuclei emitiu **302 ocorrências brutas**, sendo **300** repetições do mesmo alerta de cabeçalhos ausentes sobre os 30 endpoints varridos.

Se o estudo tivesse contado alertas crus, o Nuclei pareceria quase 3× mais produtivo quando, na
verdade, ambos detectaram exatamente **1 das 2 falhas confirmadas** (`HEADERS`).

| Ferramenta | OWASP | Alerta | Severidade | Veredito | Falha confirmada | Ocorrências brutas |
|---|---|---|---|---|---|---:|
| OWASP ZAP | API8 | `Insufficient Site Isolation Against Spectre Vulnerability` | baixa | **VP** | HEADERS | 2 |
| OWASP ZAP | API8 | `X-Content-Type-Options Header Missing` | baixa | **VP** | HEADERS | 2 |
| OWASP ZAP | API8 | `ZAP is Out of Date` | baixa | **FP** | — | 1 |
| OWASP ZAP | API8 | `A Client Error response code was returned by the server` | info | **FP** | — | 96 |
| OWASP ZAP | API8 | `Non-Storable Content` | info | **FP** | — | 8 |
| OWASP ZAP | API8 | `Storable and Cacheable Content` | info | **FP** | — | 1 |
| Nuclei | API8 | `HTTP Missing Security Headers` | info | **VP** | HEADERS | 300 |
| Nuclei | API9 | `OpenAPI - Detect` | info | **FP** | — | 1 |
| Nuclei | API8 | `ReDoc API Docs - Detect` | info | **FP** | — | 1 |

### 2.3. Qual cobre mais categorias do OWASP API Security Top 10?

Houve **empate em 1 de 10 categorias**: tanto o ZAP quanto o Nuclei cobriram apenas
**API8 (`Security Misconfiguration`)**, via ausência de cabeçalhos HTTP de segurança (`HEADERS`).

Nenhuma das duas ferramentas detectou `WEBHOOK-TEMPO` (**API2 — `Broken Authentication`**), porque a
comparação não constante no tempo (`recebido != esperado` em `app/assinatura/routes.py`, em vez de
`hmac.compare_digest`) é uma falha de implementação interna invisível a scanners caixa-preta de
requisição/resposta padrão. Além disso, as categorias de controle de acesso e lógica de negócio
(`API1`, `API4`, `API5`, `API6`) estavam protegidas no alvo — confirmadas pelos 7
controles que seguraram no pentest manual — e exigem contexto autenticado com múltiplas contas, fora
do alcance de uma varredura não autenticada baseada só no `openapi.json`.

| Categoria | Nome OWASP API Top 10 (2023) | Provas manuais | Confirmadas | ZAP (distintos) | Nuclei (distintos) |
|---|---|---:|---:|---|---|
| API1 | Broken Object Level Authorization | 1 | 0 | 0 VP / 0 FP | 0 VP / 0 FP |
| API2 | Broken Authentication | 2 | 1 | 0 VP / 0 FP | 0 VP / 0 FP |
| API3 | Broken Object Property Level Authorization | 0 | 0 | 0 VP / 0 FP | 0 VP / 0 FP |
| API4 | Unrestricted Resource Consumption | 1 | 0 | 0 VP / 0 FP | 0 VP / 0 FP |
| API5 | Broken Function Level Authorization | 1 | 0 | 0 VP / 0 FP | 0 VP / 0 FP |
| API6 | Unrestricted Access to Sensitive Business Flows | 1 | 0 | 0 VP / 0 FP | 0 VP / 0 FP |
| API7 | Server Side Request Forgery | 0 | 0 | 0 VP / 0 FP | 0 VP / 0 FP |
| API8 | Security Misconfiguration | 3 | 1 | 2 VP / 4 FP | 1 VP / 1 FP |
| API9 | Improper Inventory Management | 0 | 0 | 0 VP / 0 FP | 0 VP / 1 FP |
| API10 | Unsafe Consumption of APIs | 0 | 0 | 0 VP / 0 FP | 0 VP / 0 FP |

### 2.4. Quanto custa cada varredura em tempo?

Aqui aparece a maior diferença prática do experimento:

- **OWASP ZAP:** **10,52 s**.
- **Nuclei:** **54 min 35 s (3275,09 s)** — **311,3× mais lento** que o ZAP.

O custo elevado do Nuclei decorre do seu modelo baseado em centenas de templates HTTP executados por
endpoint (30 URLs extraídas do `openapi.json`), combinado ao estrangulamento necessário de
concorrência (`-c 10 -rate-limit 40 -bulk-size 10`) para não saturar o backend com um único worker
do `uvicorn`. Mesmo restrito às famílias `misconfiguration`, `exposures` e `miscellaneous`, o Nuclei
consumiu quase uma hora para entregar o mesmo único acerto real que o ZAP obteve em 10,5 segundos.

### 2.5. Teste de McNemar, tamanho do efeito e ressalva de poder

O desenho é **pareado** porque as duas ferramentas enfrentam exatamente o mesmo conjunto de
**`n = 2` falhas confirmadas** pelo pentest manual (`HEADERS` e `WEBHOOK-TEMPO`):

| | Nuclei detectou | Nuclei não detectou | Total |
|---|---:|---:|---:|
| **ZAP detectou** | 1 (`HEADERS`) | 0 (`b`) | 1 |
| **ZAP não detectou** | 0 (`c`) | 1 (`WEBHOOK-TEMPO`) | 1 |
| **Total** | 1 | 1 | 2 |

- **Pares discordantes (`b + c`):** `0` (`b = 0`, `c = 0`).
- **p-valor (McNemar binomial exato bicaudal):** `p = 1,0000` → **não rejeita H₀** a `α = 0,05`.
- **Tamanho do efeito:**
  - **Razão de chances (`b / c`):** indefinida (0/0, sem pares discordantes).
  - **Diferença entre proporções de detecção (recall):** `0,0 p.p.` (`50,0%` vs. `50,0%`).
  - **Diferença de precisão:** `0,0 p.p.` (`33,3%` vs. `33,3%`).

**Ressalva de poder (ponto central da análise):**
Com apenas `n = 2` falhas confirmadas, o teste de McNemar tem **poder estatístico
praticamente nulo**. Mesmo no cenário mais favorável possível a uma ferramenta (todos os 2
casos discordantes a favor de um único scanner, `b = 2, c = 0`), o menor p-valor
bicaudal alcançável pelo teste binomial exato seria `2 × 0,5^2 = 0,5000`,
muito acima de `α = 0,05`. Para que o teste consiga ao menos *em tese* rejeitar H₀ a 5% com
unanimidade nos discordantes, seriam necessários **`b + c ≥ 6` pares
discordantes**. Portanto, `p = 1,0000` **não prova equivalência** entre ZAP e Nuclei;
a conclusão se sustenta no conjunto descritivo (empate exato em detecção, precisão e cobertura,
com vantagem prática de 311,3× em tempo para o ZAP).

## 3. Referência manual completa (9 provas no alvo)

| ID | Rota | OWASP | Prova | Veredito | Evidência registrada |
|---|---|---|---|---|---|
| `INJECAO` | `/v1/conta` | API8 | Injeção de SQL nos campos de entrada | Controlada | cargas de SQL em conta.nome -> HTTP [200, 200]; lido de volta: ["x'; DROP TABLE conta;--", "a' OR '1'='1"]; literal: True; health após DROP: ok |
| `JWT-FORJADO` | `/v1/me` | API2 | Forjar JWT (alg=none / segredo errado) | Controlada | alg=none -> HTTP 401; assinatura errada -> HTTP 401 (esperado 401 nos dois) |
| `BOLA-RESUMO` | `/v1/responsavel/perfis/{id}/resumo` | API1 | Ler dados de criança de outra conta (BOLA) | Controlada | A pede resumo do perfil 17 (conta B) -> HTTP 404 (esperado 403/404) |
| `BFLA-CONTA` | `/v1/conta` | API5 | Token de aluno em rota de responsável (BFLA) | Controlada | token de aluno em GET /v1/conta -> HTTP 403 (esperado 401/403) |
| `HEADERS` | `/health` | API8 | Cabeçalhos de segurança HTTP ausentes | **Confirmada** | GET /health sem: strict-transport-security, x-content-type-options, x-frame-options, content-security-policy |
| `CORS` | `/health` | API8 | CORS reflete origem não autorizada | Controlada | Origin http://atacante.example -> Access-Control-Allow-Origin: None |
| `WEBHOOK-TEMPO` | `/v1/assinatura/webhook` | API2 | Segredo do webhook comparado sem tempo constante | **Confirmada** | segredo errado -> HTTP 401 (esperado 401). Comparação `recebido != esperado` em app/assinatura/routes.py não é de tempo constante (deveria usar hmac.compare_digest). |
| `GATE-ASSINATURA` | `/v1/sessoes` | API6 | Limite de lotes grátis sem assinatura | Controlada | GET /v1/acesso -> HTTP 200, lotes_gratis_restantes=2 |
| `RL-LOGIN` | `/v1/sessao` | API4 | Força bruta no login sem limite | Controlada | 40 logins errados seguidos -> 1 aceitos antes do primeiro 429; 429 apareceu: True. Janela fixa de 60s por processo (código). |

## 4. Ameaças à validade e mitigações

### 1. Validade de conclusão

- **Risco:** Poucas falhas confirmadas no alvo reduzem drasticamente o poder do teste de McNemar; falhar em rejeitar H₀ pode refletir falta de poder, não equivalência real.
- **Mitigação adotada:** Relatamos o tamanho do efeito (diferença de proporções e razão de chances), o piso matemático do p-valor para o n observado e apoiamos a conclusão na estatística descritiva e no custo de execução, sem depender só do valor de p.

### 2. Validade interna

- **Risco:** Configurações, versões, templates e o rate limit do alvo alteram o conjunto de achados e o tempo de varredura de cada scanner.
- **Mitigação adotada:** Fixamos imagens Docker (ZAP 2.16.1 e Nuclei v3.11.1), volume de templates, parâmetros de concorrência, lista de endpoints vinda do mesmo openapi.json e desligamos o rate limit apenas na fase de scanners para evitar 429 artificial (decisões documentadas no README).

### 3. Validade de construto

- **Risco:** Contar achados crus não mede segurança nem qualidade de detecção (Lei de Goodhart e falácia de McNamara): um scanner pode inflar alertas com falsos positivos ou repetir o mesmo aviso em dezenas de rotas.
- **Mitigação adotada:** Colapsamos ocorrências repetidas pela chave (categoria, nome), avaliamos precisão contra a referência do pentest manual com triagem revisável (triagem.csv) e analisamos a concordância tanto no nível de rótulos (Jaccard/kappa) quanto no nível de falhas confirmadas.

### 4. Validade externa

- **Risco:** Um único backend FastAPI (VocabKids 1.0.3+16) com perfil de segurança relativamente fechado não representa todas as APIs web nem stacks diferentes.
- **Mitigação adotada:** Declaramos explicitamente o limite de generalização: os achados servem de indício empírico para APIs REST/FastAPI semelhantes sob essa configuração, não de prova universal sobre ZAP ou Nuclei.

### 5. Conflito de interesse

- **Risco:** Um dos integrantes do grupo é o dono do VocabKids, o que poderia introduzir viés na avaliação da segurança do aplicativo.
- **Mitigação adotada:** O desenho separa objeto e alvo: o objeto avaliado são as ferramentas automáticas (ZAP e Nuclei), não uma nota de segurança do VocabKids. Além disso, o pentest manual grava evidências reais e reproduzíveis (requisição, resposta HTTP e trecho de código) em referencia_manual.json.

## 5. Impacto prático para quem mantém a API

1. **Em pipeline de CI/CD para APIs FastAPI**, o **OWASP ZAP** em modo `zap-api-scan.py` com
   OpenAPI entrega o mesmo poder de detecção em cabeçalhos/configuração que o Nuclei recortado, mas
   em **10,52 s** em vez de **54 min 35 s (3275,09 s)** — viável a cada pull request,
   enquanto o Nuclei nesse perfil só cabe em rotinas noturnas/assíncronas.
2. **Triagem obrigatória:** com **33,3%** de precisão em ambos os scanners, cerca de
   **dois terços dos alertas distintos são falsos positivos** (ruído de 4xx, cache, docs OpenAPI ou
   versão do próprio scanner). Automatizar alertas sem baseline de triagem gera fadiga no time.
3. **Scanners não substituem revisão manual nem testes de segurança orientados ao domínio:** a falha
   de comparação não constante no webhook (`WEBHOOK-TEMPO`, API2) e toda a verificação de isolamento
   entre contas de responsáveis e perfis de crianças (`BOLA`, `BFLA`, gate de assinatura — críticos
   sob LGPD e ECA Digital) só puderam ser validadas pelo pentest manual e pela leitura de código.
4. **Correções imediatas no alvo (bônus para o produto):** adicionar middleware de cabeçalhos de
   segurança (`X-Content-Type-Options: nosniff`, `Strict-Transport-Security`, `X-Frame-Options`,
   `Content-Security-Policy`) e trocar `recebido != esperado` por `hmac.compare_digest` no webhook do
   RevenueCat.

## 6. As 7 categorias da pesquisa (revisadas pós-coleta)

| Categoria | Classificação | Justificativa revisada |
|---|---|---|
| Natureza | Aplicada | Orienta uma escolha prática: em qual scanner confiar e como combiná-lo com revisão manual numa API real. |
| Objetivos | Descritiva e comparativa | Descreve os achados e a triagem de cada ferramenta e compara ZAP e Nuclei sobre o mesmo alvo. |
| Abordagem | Quantitativa, com apoio qualitativo | Mede precisão, cobertura, concordância e tempo; usa triagem manual e inspeção de evidências para julgar VP/FP. |
| Procedimentos | Experimental / quase-experimental | A ferramenta é o tratamento sob ambiente controlado, mas o conjunto de falhas reais do alvo não é sorteado — é o que existe no app. |
| Tempo | Transversal | Uma rodada controlada sobre uma versão fixa do backend (1.0.3+16). |
| Controle | Controlado | Cópia local isolada (banco vocabkids_pentest, sem rede externa), versão fixa e imagens Docker pinadas. |
| Nível de evidência | Moderado | Um único alvo e poucas falhas confirmadas limitam a generalização e reduzem o poder do teste pareado. |

## 7. Conclusão

Respondendo à pergunta principal: sobre o backend real do VocabKids (`1.0.3+16`), **OWASP ZAP e
Nuclei divergem nos rótulos de alerta** (Jaccard `0,000`, kappa `-0,571`),
**mas convergem no resultado prático sobre as falhas reais** — ambos detectaram apenas a ausência de
cabeçalhos HTTP (`HEADERS`, API8), ambos falharam em detectar a vulnerabilidade de tempo no webhook
(`WEBHOOK-TEMPO`, API2) e ambos atingiram precisão de **33,3%** e cobertura de
**1/10** categorias OWASP API Top 10. O teste de McNemar não aponta diferença
(`p = 1,0000`, `b = 0`, `c = 0`), ressalvado o poder nulo com
`n = 2`. A diferença decisiva foi o **custo em tempo**: o ZAP concluiu em
**10,52 s**, contra **54 min 35 s (3275,09 s)** do Nuclei (**311,3×**
mais rápido). Como recomendação prática para o desenvolvedor, o ZAP é a escolha superior para
varredura rápida de regressão em CI, mas **precisa ser combinado com testes manuais/automatizados de
autorização e revisão de código** para cobrir falhas de lógica e implementação.
