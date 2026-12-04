# Roteiro da apresentação — Lab05 (OWASP ZAP × Nuclei)

Roteiro para a apresentação de **até 10 minutos** guiada pelo
[dashboard publicado](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/)
(também acessível localmente em `lab05/dashboard/index.html`, gerado por `python -m lab05`).

O tempo-alvo das falas é **8min30s**, deixando **1min30s** de folga para transições, abertura de
gráficos e eventual ajuste de ritmo. Embora as falas estejam divididas em três blocos — alinhados aos
papéis da proposta — **qualquer integrante deve dominar todas as seções**, especialmente os pontos
metodológicos que não saem direto de um gráfico.

---

## Fio da história (mapa completo)

| Tempo | Bloco | Responsável | Ponto da narrativa | Onde no dashboard |
|---|---|---|---|---|
| 0:00 – 1:15 | 1 | Integrante A | Problema, objeto vs. alvo e os 3 critérios | [Seção 1 — Pergunta e desenho](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#pergunta) |
| 1:15 – 2:45 | 2 | Integrante A | GQM, hipóteses, desenho pareado e ética | [Seção 1 — H₀/H₁](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#pergunta) e [KPIs em "Em resumo"](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#resumo) |
| 2:45 – 4:15 | 3 | Integrante B | Superfície do alvo e pentest manual (referência) | [Seção 1 — Tabela de 9 provas](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#pergunta) |
| 4:15 – 5:30 | 4 | Integrante B | Coleta reproduzível (ZAP, Nuclei) e decisões metodológicas | [Seção 2 — G1 e triagem](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#descritiva) |
| 5:30 – 7:00 | 5 | Integrante C | Resultados: precisão, cobertura, concordância e tempo | [Seções 3, 4 e 5 — G2, G3 e G4](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#precisao-cobertura) |
| 7:00 – 8:30 | 6 | Integrante C | McNemar, ressalva de poder, ameaças e conclusão | [Seções 6 e 7 — G5 e validade](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#mcnemar) |

---

## Integrante A — Problema, desenho do experimento e ética (2min45s)

### 1. Problema, objeto vs. alvo e os 3 critérios (0:00 – 1:15)

**Onde mostrar:** [Seção 1 — Pergunta, desenho do experimento e superfície do alvo](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#pergunta).

- **Pergunta principal:** quando rodam contra uma API real, o **OWASP ZAP** e o **Nuclei** concordam
  nas falhas que apontam, e com que confiabilidade cada um acerta?
- **Ponto que não sai do gráfico — por que a ferramenta é o objeto e o VocabKids é só o alvo:**
  o Lab05 exige avaliar software *real, em operação e de alto impacto*. O VocabKids está na App Store
  (`br.com.vocabkids.vocabkids`, versão `1.0.3+16`, backend FastAPI ativo), mas por ser recém-lançado
  não teria alto impacto sozinho. Ao tornar **ZAP** (6,2 milhões de inicializações/mês segundo a
  telemetria OWASP) e **Nuclei** (33,5 mil estrelas no GitHub em dez. 2026, mais de 100 mil profissionais) o
  **objeto** e o VocabKids apenas o **alvo**, atendemos os três critérios com rigor — e ainda
  mitigamos o conflito de interesse de um integrante ser o dono do app, já que não estamos dando uma
  “nota” ao VocabKids, e sim avaliando os scanners.

### 2. GQM, hipóteses, desenho pareado e ética (1:15 – 2:45)

**Onde mostrar:** [Seção 1 — Bloco H₀/H₁](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#pergunta) e os cards de KPI do [bloco "Em resumo"](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#resumo).

- **Métricas (GQM):** concordância (Jaccard e kappa de Cohen), confiabilidade (precisão `VP/(VP+FP)`
  para evitar a Lei de Goodhart de contar alertas crus), cobertura no OWASP API Security Top 10 (2023)
  e custo em tempo de varredura.
- **Ponto que não sai do gráfico — por que o desenho pareado habilita o McNemar:**
  cada ferramenta enfrenta exatamente o **mesmo conjunto de falhas confirmadas** pelo pentest manual
  sobre o mesmo alvo fixo, com resposta binária (*detectou* / *não detectou*). Como as observações
  são pareadas sobre as mesmas falhas, o teste adequado para comparar taxas de detecção é o **teste
  de McNemar** (H₀: não há diferença na taxa de detecção; H₁: há diferença).
- **Ética e LGPD/ECA Digital:** o teste é autorizado porque o app pertence ao grupo, mas **nunca**
  encosta em produção. Tudo rodou numa cópia local isolada (`vocabkids_pentest`, sem rede externa,
  segredos gerados na hora, apenas seeds de demonstração e contas de teste), sem expor nenhum dado
  real de crianças.

---

## Integrante B — Superfície do alvo, pentest manual e coleta (2min45s)

### 3. Superfície do alvo e pentest manual de referência (2:45 – 4:15)

**Onde mostrar:** [Seção 1 — Tabela de referência manual (9 provas)](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#pergunta).

- O alvo expõe **29 rotas** (32 operações HTTP) no `openapi.json`, cobrindo identidade, sessão,
  trilha, passaporte, redações, assinatura e área do responsável.
- Sem referência manual não dá para separar verdadeiro positivo de falso positivo. Rodamos **9 provas
  diretas** com `httpx` e leitura de código cobrindo `API1`, `API2`, `API4`, `API5`, `API6` e `API8`,
  registrando tanto o que falhou quanto o que segurou:
  - **2 vulnerabilidades confirmadas:**
    1. `HEADERS` (**API8**, baixa): ausência de `HSTS`, `X-Content-Type-Options`, `X-Frame-Options` e `CSP`.
    2. `WEBHOOK-TEMPO` (**API2**, baixa): comparação do segredo do webhook do RevenueCat com `!=` em
       vez de `hmac.compare_digest` (tempo não constante, verificada no código + prova HTTP 401).
  - **7 controles que seguraram:** injeção SQL (SQLAlchemy parametrizado), JWT forjado (`alg=none` e
    assinatura errada retornando 401), BOLA (404), BFLA (403), CORS restrito, gate de assinatura no
    backend e rate limit no login (429 apareceu sob força bruta).

### 4. Coleta automatizada e decisões metodológicas (4:15 – 5:30)

**Onde mostrar:** [Seção 2 — G1 (Achados distintos e triagem)](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#descritiva).

- As duas ferramentas rodaram por **Docker com imagens fixas** (`zaproxy:2.16.1` via `zap-api-scan.py`
  no OpenAPI; `nuclei:v3.11.1` sobre as 30 URLs do mesmo OpenAPI), normalizadas no mesmo formato e
  triadas contra a referência em `triagem.csv`.
- **Duas decisões de metodologia importantes (documentadas no README):**
  1. **Rate limit desligado só na fase dos scanners:** com ele ligado, o alvo devolvia `429` e o ZAP
     gerava 11 falsos positivos artificiais. A referência manual rodou com rate limit *ligado*; os
     scanners rodaram com ele *desligado* para medir detecção de vulnerabilidade, não reação a 429.
  2. **Recorte de templates do Nuclei:** usamos `misconfiguration`, `exposures` e `miscellaneous`
     com `-c 10 -rate-limit 40` e `-no-mhe`. Os 11.586 templates completos são em maioria CVEs de
     produtos específicos (WordPress, painéis) e saturam o worker único do `uvicorn`.
- **No G1 e na tabela de triagem:** contar achados crus enganaria (Lei de Goodhart): foram **110
  ocorrências brutas no ZAP** (96 só de HTTP 4xx) e **302 no Nuclei** (300 repetições de cabeçalhos
  ausentes). Colapsando por `(categoria, nome)`: **ZAP = 6 distintos (2 VP / 4 FP)** e **Nuclei = 3
  distintos (1 VP / 2 FP)**.

---

## Integrante C — Resultados, McNemar, ressalva de poder, ameaças e conclusão (3min00s)

### 5. Precisão, cobertura, concordância e tempo (5:30 – 7:00)

**Onde mostrar:**
- [Seção 3 — G2 (Precisão e cobertura OWASP)](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#precisao-cobertura)
- [Seção 4 — G3 (Jaccard e kappa)](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#concordancia)
- [Seção 5 — G4 (Tempo de varredura)](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#tempo)

- **G2 — Precisão e cobertura:** empate exato. Ambos tiveram **33,3% de precisão** (`2/6` no ZAP,
  `1/3` no Nuclei), **50,0% de detecção** (`1/2` falhas confirmadas) e cobertura de **1/10 categorias
  do OWASP API Top 10** (`API8` apenas). Nenhum pegou `WEBHOOK-TEMPO` (`API2`), porque é uma falha de
  implementação invisível a scanner caixa-preta.
- **G3 — Concordância:** na chave literal `(categoria, nome)`, **Jaccard = 0,000** e **kappa de Cohen
  = −0,571** (`s11 = 0` em `n = 11`). Mas **atenção ao contraste:** no nível das 2 falhas confirmadas,
  a concordância foi **100%** (ambas pegaram `HEADERS` e ambas perderam `WEBHOOK-TEMPO`). Os índices
  caem porque o ZAP separa cabeçalhos em 2 alertas específicos, o Nuclei agrupa num só template, e os
  falsos positivos de cada ferramenta são completamente disjuntos.
- **G4 — Tempo de varredura:** aqui está o abismo prático. O ZAP terminou em **10,52 s**; o Nuclei
  levou **54 min 35 s (`3.275,09 s`)** — **311,3× mais lento** para entregar exatamente o mesmo único
  acerto real.

### 6. McNemar, ressalva de poder, ameaças e conclusão (7:00 – 8:30)

**Onde mostrar:**
- [Seção 6 — G5 (McNemar e curva de p-valor mínimo)](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#mcnemar)
- [Seção 7 — Impacto, limites e conclusão](https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/#validade-conclusao)

- **G5 — McNemar e a ressalva de poder (ponto que não sai sozinho do p-valor):**
  na matriz 2×2 temos `a = 1`, `d = 1` e **zero pares discordantes (`b = 0, c = 0`)**, logo
  `p = 1,0000` (binomial exato bicaudal), razão de chances indefinida e diferença de proporções
  `0,0 p.p.`. Mas o gráfico à direita do G5 mostra o limite matemático: com `n = 2` falhas confirmadas,
  **mesmo no caso mais extremo possível (`b = 2, c = 0`), o menor p-valor seria `0,50`**. Seriam
  necessários pelo menos **`b + c ≥ 6` pares discordantes** para poder rejeitar H₀ a 5%. Logo,
  `p = 1,0000` **não prova equivalência** — apoiamos a conclusão na descritiva, no efeito nulo
  observado e no custo de tempo.
- **Ameaças à validade (Seção 7):**
  - *Conclusão:* baixo poder com `n = 2` → mitigado com tamanho do efeito, piso de p-valor e descritiva.
  - *Interna:* sensibilidade a configuração/templates/rate limit → mitigado fixando imagens Docker,
    lista de URLs do OpenAPI e documentando o recorte.
  - *Construto:* alertas crus não medem segurança → mitigado com colapso de duplicados, precisão e
    triagem revisável.
  - *Externa:* um único backend FastAPI → declarado como indício, não generalização universal.
  - *Conflito de interesse:* dono do app no grupo → mitigado porque o objeto são os scanners, com
    evidências HTTP/código versionadas.
- **Conclusão e impacto prático:** para o desenvolvedor que mantém a API, o **OWASP ZAP** vence com
  folga no custo-benefício para rodar em CI/CD (**10,5 s** vs. **54 min**), desde que haja triagem
  (dois terços dos alertas são FP) e combinação com **revisão manual/testes autenticados**, que são o
  único caminho para cobrir falhas de lógica, implementação e controle de acesso entre contas.

---

## Perguntas prováveis da banca (Q&A rápido)

1. **Por que o estudo fica entre experimental e quase-experimental?**
   Controlamos o tratamento (ferramenta) e o ambiente (cópia local isolada e versões fixas), mas o
   conjunto de falhas reais do alvo não foi sorteado nem injetado — é o que existe na versão `1.0.3+16`.
2. **Por que o kappa deu negativo (−0,571) se as duas ferramentas pegaram a mesma falha?**
   O motor calcula Jaccard e kappa sobre chaves literais `(categoria, nome)` + chaves da referência
   (`n = 11`). Como o ZAP e o Nuclei não compartilham nenhum nome de alerta (`s11 = 0`), a concordância
   observada (`p_o = 2/11 = 0,1818`) fica abaixo do esperado ao acaso (`p_e = 0,4793`), gerando kappa
   negativo — o que evidencia a necessidade de triagem semântica.
3. **Desligar o rate limit não enviesa a comparação?**
   Não para as duas falhas confirmadas (`HEADERS` e `WEBHOOK-TEMPO`), que independem de rate limit.
   Mantê-lo ligado gerava ruído artificial (`429`) que contaminava a medição de detecção. A eficácia
   do rate limit foi verificada separadamente na referência manual (`RL-LOGIN`).
4. **E se o alvo tivesse mais falhas confirmadas?**
   Para o teste de McNemar atingir poder útil a `α = 0,05`, seria preciso um alvo (ou suíte de APIs)
   que produzisse ao menos 6 pares discordantes entre os scanners.

---

## Plano e registro do ensaio cronometrado

O roteiro aloca **8min30s** de fala para os três integrantes, com **1min30s** de margem de segurança
dentro do limite de **10 minutos**. Use a tabela abaixo durante o ensaio com o grupo para registrar os
tempos reais e cortar qualquer bloco que estoure o teto.

| Integrante | Blocos | Seções do dashboard | Tempo-alvo | Tempo cronometrado | Dentro do limite? |
|---|---|---|---:|---|---|
| A | 1–2 (Problema, objeto/alvo, GQM, desenho pareado, ética) | Seção 1 | 2min45s | A registrar no ensaio com o grupo | A verificar |
| B | 3–4 (Superfície, pentest manual, coleta, G1/triagem) | Seções 1 e 2 | 2min45s | A registrar no ensaio com o grupo | A verificar |
| C | 5–6 (G2, G3, G4, McNemar/G5, poder, ameaças, conclusão) | Seções 3–7 | 3min00s | A registrar no ensaio com o grupo | A verificar |
| Transições e abertura de gráficos | — | — | Até 1min30s | A registrar no ensaio com o grupo | A verificar |
| **Total** | **6 blocos** | **Seções 1–7** | **Até 10min00s** | **A registrar no ensaio com o grupo** | **A verificar** |

**Registro pendente:** os valores da coluna *Tempo-alvo* representam a alocação planejada do roteiro,
não uma medição real. Antes da apresentação final, o trio deve executar um ensaio cronometrado
completo abrindo o dashboard publicado e preencher os tempos medidos.
