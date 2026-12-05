# Reviewer response matrix — RENE-D-26-07749 / GeoFREA-BRICS

**Base:** decisão editorial e comentários de Reviewer #2 e Reviewer #4 fornecidos pelo autor; situação do GFB em 25/11/2026.
**Regra:** “implementado” não significa automaticamente “respondido”. A resposta só pode ser marcada como **fechada** quando houver evidência no texto, código/relatório, resultado ou fonte independente.

Status usados:
- **Encaminhado:** existe decisão ou módulo novo, mas falta demonstrar/validar/apresentar.
- **Pendente:** não há evidência suficiente.
- **Fechado conceitualmente:** o escopo ou a metodologia nova remove a questão, mas falta refletir adequadamente no manuscrito.
- **Fechado com evidência:** reservado para quando houver auditoria e artefato verificável.

## A. Editor-in-Chief — requisitos editoriais

| ID | Exigência | Ação obrigatória | Evidência/artefato | Status |
|---|---|---|---|---|
| E1 | Manuscrito 4.000–6.000 palavras; versão anterior >15.000 | Reescrever e hierarquizar; mover método/resultado secundário para repositório ou SMF | Contagem de palavras + manuscrito final | Pendente |
| E2 | Numeração sequencial de páginas e linhas | Ativar numeração contínua no LaTeX e conferir PDF | PDF final com páginas/linhas | Pendente |
| E3 | Eliminar citation lumps de 3+ referências sem justificativa | Auditar toda citação múltipla; caracterizar individualmente cada estudo ou reduzir | Auditoria de citações | Pendente |
| E4 | Reduzir referências para 30–50 | Selecionar cerca de 40 referências essenciais e recentes | Bibliografia final | Pendente |
| E5 | Máximo de quatro autocitações | Contar e revisar a lista | Checklist de autocitações | Pendente |
| E6 | SMF até 2.000 palavras, até 10 referências novas e uma autocitação; tudo citado no texto principal | Preparar suplemento enxuto e referenciar cada tabela/figura/anexo no texto | SMF + cross-reference audit | Pendente |
| E7 | Aprovação prévia do Editor-in-Chief para ressubmissão | Solicitar autorização e mencioná-la na cover letter | Resposta/convite formal do EiC | Pendente |

## B. Reviewer #2

| ID | Crítica | Trabalho já existente no GFB | O que fazer / evidência requerida | Status |
|---|---|---|---|---|
| R2.1 | Potencial técnico abaixo/próximo da capacidade instalada; China wind 92 GW versus 440 GW instalados; potencial foi condicionado por C*>tau; rho e land-use factor não reportados | D-40 separa TOPSIS de potencial; C11 calcula potencial por tabelas e MC; frações por classe e densidade de potência estão em parâmetros | Confirmar que C11 usa toda área elegível dentro do limiar mínimo de recurso e não `C*>tau`; publicar rho, frações utilizáveis, área elegível e capacidade por país/tecnologia; reconferir CHN wind e a versão temporal dos 440 GW; explicar potencial técnico versus adicional/instalado (G32b 2026-12-03: `SANITY_C9.md` atualizado com a rodada G32; potencial técnico baixo/instalado ≥ 1 nos dez pares, CHN eólica 12x; rho e instalado nas chaves de `manuscript_numbers.json`; a versão temporal dos 440 GW e a redação da resposta seguem pendentes) | Encaminhado |
| R2.2 | Demanda e capacidade instaladas comparadas incorretamente; narrativa de cobertura e “exceeds” inválida; Table 4 precisa NEA/IRENA | `manuscript_numbers.json` tem indicador de capacidade instalada; Ember foi usado para referências/CF; ainda há lacuna de cruzamento sistemático | Construir tabela nacional com demanda/consumo, geração e capacidade solar/eólica/total para um ano comum (recalcular primeiro para 2023, ano da crítica; atualização recente em análise separada); fonte por célula; recalcular razões potencial/demanda e potencial/capacidade; eliminar afirmações antigas sem suporte | `DONE_WITH_SCOPE_LIMITATION` (G23, 2026-12-03): tabela 2023 e razões com P5-P50-P95 condicionais ao denominador fixo (D-71, L-63); validação externa complementar com IRENASTAT, EPE, NEA, MNRE e SO UPS (D-72, L-64; cobertura desigual, demanda só BRA, ZAF só IRENASTAT, não é validação integral); afirmações antigas de cobertura a eliminar na redação (G28) |
| R2.3 | WACC sem declarar real/nominal, pré/pós-tax, moeda; Rússia e risco; technology risk | D-44: WACC real, pós-imposto, USD; 10 entradas país × tecnologia; vida útil por tecnologia | Apresentar tabela transparente de WACC por país × tecnologia, origem, conversão Fisher, base tributária/moeda e faixa; verificar fonte faltante em uma entrada; reavaliar/explicar Rússia e retirar rótulo “elevated” se contraditório; declarar limitações de risco país/risco tecnológico | Encaminhado |
| R2.4 | Biomassa não pode ser calculada como área × densidade de potência | D-01 remove biomassa do escopo do novo GFB | Garantir que biomassa não aparece como tecnologia avaliada, mapa, benchmark ou afirmação de resultado; explicar mudança de escopo na resposta | Fechado conceitualmente |
| R2.5 | Exclusões repetidas como critérios; colinearidade de rede, rodovia e usinas; matriz de correlação e possível fusão | D-31–D-35: exclusões atuam em `f_avail`; TOPSIS com quatro critérios; D-29 mantém separados pares sem |rho|≥0,8 | Publicar matriz Spearman por país e tecnologia no SMF; demonstrar variação residual dos critérios dentro da área elegível; não reintroduzir proximidade a usinas como critério AHP; justificar rede e rodovia separadas com base na matriz | Encaminhado |
| R2.6 | Sorteio único aplicado a países/tecnologias pode preservar rankings artificialmente; afirmação de hierarquia de custo contraditória | D-17 streams independentes por país/tecnologia; C14 testa independência; D-49 pareia draws entre potencial, LCOE e benchmark para incerteza conjunta | Diferenciar independência entre análises/country-tech da correlação intencional por índice dentro de draws conjuntos; mostrar diagnóstico rank-correlation dos streams; revisar Tabela 5 e remover “hierarquia preservada nos cinco países”; reportar diferenças de ordenação por país | Encaminhado |
| R2.7 | Dirichlet não pode ser CR-constrained; concentração não reportada; baixa estabilidade; capacidades com falsa precisão | C10 perturba log-ratios das matrizes par-a-par, impõe reciprocidade e rejeita CR>0,10; gera probabilidades de zona | Explicar procedimento matemático corretamente; apresentar limites P10/P90, taxa de aceitação e número de matrizes; publicar P(top25%) para todos os países (rasters BRA/ZAF não retidos precisam regenerar); arredondar capacidades e reportar IC/percentis | Encaminhado |
| R2.8 | Benchmarks de 50/70 USD/MWh versus benchmarks nacionais; tabela mistura tarifas renováveis e térmicas; coal India 168; substituição de existente deve usar custo evitável/SRMC; LCOE variável precisa ajuste de valor | D-47–D-52; nível A versus nível B; SRMC e GFC; capture rates 1,00/0,85/0,70; custo de substituição | Auditar cada entrada de benchmark e unidade; corrigir carvão Índia; separar LCOE nova térmica, SRMC e GFC nas tabelas; comparar unidade existente com custo de continuidade/evitável; descrever capture-rate adjustment como aproximação, não VALCOE completo | Encaminhado |
| R2.9 | Reforma NDRC/NEA 2025 e curtailment recente na China; referência de curtailment 2023 desatualizada | D-45 inclui capture-rate adjustment; não há evidência suficiente de curtailment provincial atualizado no diagnóstico | Adicionar fonte primária atualizada e série provincial de curtailment, caso disponível e compatível; revisar discussão chinesa; não transformar capture rate em modelo horário de mercado; registrar ausência de despacho/curtailment explícito como limitação | Parcial / pendente de fonte |
| R2.10 | Citações não sustentam afirmações; auditoria bibliográfica | `docs/ECONOMIC_SOURCES.md`, `PARAMETER_SOURCES.md` e manifests existem | Auditoria claim→citation para todas as afirmações quantitativas e regulatórias; remover/alterar referências inadequadas; confirmar DOI, ano, tabela e página | Pendente |

## C. Reviewer #4

| ID | Crítica | Trabalho já existente no GFB | O que fazer / evidência requerida | Status |
|---|---|---|---|---|
| R4.1 | Resultados espaciais principalmente em tabelas; mapas importantes precisam estar no texto principal | D-53 e `docs/FIGURE_PLAN.md` já definem F1–F8; mapas C8/C12 existem; F2 estava sem P(top25%) retido para BRA/ZAF (superado, D-70 item 5: o raster existe para os dez pares país-tecnologia; G32b 2026-12-03; figura ainda não revisada) | Executar novamente outputs necessários; escolher 4–6 figuras principais para o texto; priorizar F2/F4/F5 e curvas de F3/F6; publicar escalas, projeções e legends comparáveis | Encaminhado |
| R4.2 | 0,01° não equivale a 1 km²; área varia por latitude, particularmente Rússia | Diagnóstico paralelo confirma WGS84, latitude autálica e ponderação por área (D-16) | Substituir “~1 km²” por resolução angular; explicar área geodésica; testar soma da grade e polígono para os cinco países, em especial Rússia; publicar tolerância e resultados | Quase fechado no código; texto/teste RUS pendentes |
| R4.3 | Pesos AHP sem consulta nacional; justificar pesos por tecnologia e uso igual entre países | YAML por tecnologia; literatura compilada; C10 propaga incerteza; OQ-25 closed: n=2 accepted for wind-grid literature (D-10/L-19); missing sources remain an explicit evidence limitation | Explicar que pesos são transferidos por tecnologia e mantidos constantes entre países para comparabilidade, não por elicitação local; reportar suporte bibliográfico, CR e incerteza; discutir ausência de consulta nacional; fechar OQ-25 ou declarar limitação | Encaminhado |
| R4.4 | Como CAPEX/OPEX variam espacialmente? Quanto LCOE vem de recurso versus economia? Vida útil/WACC pouco claros | C12 usa recurso e distância à rede por bins; parâmetros econômicos variam por país/tecnologia; WACC e vida útil documentados; D-56 prevê decomposição | Declarar que CAPEX/OPEX são parâmetros país×tecnologia (não pixel-local) enquanto CF/distância variam espacialmente; reportar tabela de parâmetros; completar decomposição da variância espacial do LCOE (recurso, conexão, economia e interação) | Encaminhado |
| R4.5 | Validação baseada em benchmarks e sobreposição não é independente; usar dados reais de usinas, capacidade, investimento e desempenho | C11 tem sanity checks; C12 compara bins versus pixels em ZAF; C13 tem check de aproximação; C13b incorpora custos observados BRA e validação limitada IND | Construir C15 com dados observados independentes: capacidade/geração nacional, plantas geolocalizadas, geração real/fator de capacidade em casos disponíveis, custos comparáveis e correspondência de unidades térmicas; distinguir validação parcial de países sem dados | ADDRESSED WITH SCOPE LIMITATION |

## D. Lacunas técnicas adicionais encontradas no diagnóstico paralelo

| ID | Lacuna | Ação | Status |
|---|---|---|---|
| A1 | `ceiling_lopez_style_gw` = 10× central | Rastrear fórmula/unidades e teste; não usar antes de entender | Pendente |
| A2 | Central BRA solar ≠ P50 MC | Verificar diferenças de definição e assimetria; escrever explicação | Pendente |
| A3 | Nota de CVU BRA em `economics.yaml` desatualizada | Atualizar comentário e fonte para CCEE, após confirmar o campo | Pendente |
| A4 | Premissas AUTHOR_ASSUMPTION não consolidadas | Listar POI baixo, carvão ZAF mine-mouth EUA, eficiência gás steam analog, O&M EUA em LIMITATIONS/SM | Pendente |
| A5 | Uma entrada WACC sem IRENACOC23 | Identificar entrada e adicionar fonte alternativa ou justificativa | Pendente |
| A6 | Falta teste Rússia da área | Teste geodésico país inteiro com shapefile de referência | Pendente |
| A7 | `manuscript_numbers.json` desatualizado | Regenerar só no C16, após outputs finais | Planejado |
| A8 | OQ-03 matriz de correlação e OQ-25 cobertura bibliográfica | Atualizar registro e decidir se é limitação ou fechamento | CLOSED |

## E. Regra para fechar cada linha

Antes de mudar o status para **Fechado com evidência**, registrar:

1. caminho do arquivo/relatório;
2. comando utilizado ou commit correspondente;
3. dado/fonte e data de acesso;
4. resultado numérico ou teste que sustenta a resposta;
5. onde a correção aparece no manuscrito (seção, figura, tabela ou suplemento).

Uma resposta ao revisor sem artefato verificável não deve ser marcada como concluída.

## F. Classificação por situação e evidência (G32b, 2026-12-03)

Disposição (G32b, 2026-12-03): `TECHNICAL_MATRIX_RECONCILED; RESPONSE_DRAFT_DEFERRED_TO_G22_G28`. Atualização de classificação apenas: nenhuma linha acima mudou de status e nenhuma foi marcada como **Fechado com evidência** (regra da seção E). Categorias: **T** = tecnicamente atendido ou com evidência técnica em mãos; **S** = superado por decisão metodológica; **M** = exige redação final do manuscrito; **G** = depende de fase posterior (G22, G23, G24–G26, G27, G28, G29, G34–G35) ou de evento externo.

| ID | Categoria | Evidência atual | O que falta / fase responsável |
|---|---|---|---|
| E1–E6 | M | nenhuma ainda (manuscrito final inexistente) | redação e auditoria final; G35 e autor |
| E7 | G (externo) | minuta ao EiC preparada e não enviada (EI-07); a autorização é declaração do autor, sem documento conferido | resposta formal do EiC |
| R2.1 | T parcial + M | `SANITY_C9.md` (G32): potencial técnico baixo/instalado ≥ 1 nos dez pares; rho, área e instalado nas chaves de `manuscript_numbers.json` | versão temporal dos 440 GW (a tabela usa Ember 2025: CHN eólica 640,6 GW); texto da resposta |
| R2.2 | G | Ember 2023 tem geração, capacidade e demanda dos cinco países (S5 seção 9) | harmonização 2023, G23 (executada 2026-12-03) |
| R2.3 | T parcial | D-44 (WACC real, pós-imposto, USD); parâmetros em config | G22 (2026-12-03): `DONE_WITH_DOCUMENTED_PROVENANCE`; tabela de WACC extraída (10 linhas, ordenadas); A5 decidido (wind RUS mantido em 0,0591, dois pontos de dado) |
| R2.4 | S | D-01 (biomassa fora do escopo) | confirmar ausência no texto final, M |
| R2.5 | T parcial | D-29 a D-35 | G22 (2026-12-03): `DONE`; 60 pares, máximo 0,6615, nenhum >= 0,8; D-29 atualizado (quatro critérios); redação em M |
| R2.6 | T parcial | `sobol.independence.max_abs_rank_correlation` 0,047 (chave G32); D-17, D-49 | G22 (2026-12-03): `DONE`; 40 streams, 5.000 sorteios, 0,0472, passed; o teste cobre a independência entre streams, não entre parâmetros de um stream; redação da Tabela 5 em M |
| R2.7 | T parcial | `uncertainty_<ISO>.json`: 150 matrizes aceitas por par, aceitação 0,90 a 1,00, convergência nos dez pares; P(top25%) existe para os dez pares (D-70 item 5); larguras top-25% de 0,47% a 2,39% | G22 (2026-12-03): `ADDRESSED_WITH_SCOPE_LIMITATION`; aceitação e P05-P95 extraídos; P10/P90 não foram armazenados (L-61). Redação: "AHP-derived weights are reported using the 5th, 50th (median), and 95th percentiles across the 150 accepted matrices for each country–technology pair. The 10th and 90th percentiles were not retained in the original computational outputs and are therefore not reported."; arredondamento das capacidades, M |
| R2.8 | S + M | D-47 a D-52, D-58, D-70 (nível (a) sem carbono como referência) | auditoria de cada benchmark e texto, G27 e M |
| R2.9 | G (fonte) | nenhuma série de curtailment atualizada | fonte primária nova; limitação a registrar |
| R2.10 | M | `ECONOMIC_SOURCES.md`, `PARAMETER_SOURCES.md` | auditoria claim a citação, G34 e M |
| R4.1 | G | raster P(top25%) existe para os dez pares (D-70); F1 e F7 preservadas | ajuste das figuras, G28 |
| R4.2 | T no código + G | D-16 (latitude autálica, área ponderada) | G22 (2026-12-03): `DONE`; área 16.925.923 km2, diferença geodésica 5,8e-06; texto em M |
| R4.3 | M | pesos por tecnologia, constantes entre países; CR e incerteza do C10 | redação; OQ-25 closed (n=2 accepted for wind grid; D-10/L-19) |
| R4.4 | G | D-56 está PROPOSED; parâmetros de custo por país e tecnologia | G22 (2026-12-03): `ADDRESSED_WITH_SCOPE_LIMITATION`; D-56 APPROVED só para o desenho executado (G32S4); resposta como decomposição de variância (recurso versus economia, L-62), não como composição de custo em USD/MWh; redação encaminhada a G28/A7 |
| R4.5 | G | C15 parcial: crosswalk ONS-SIGA 317 de 349 por normalização restrita (diagnóstico, não validação) | G24 a G26 |
| A1 | G | definição em `SANITY_C9.md` (frações utilizáveis de 1,0; razão 10,0x nas dez linhas solares) | G22 (2026-12-03): VERIFICADO (teto = 10,0x o central nas cinco linhas solares; teto eólico n/a) |
| A2 | G | G32: BRA solar central 12.350 GW contra P50 11.048 GW (a diferença persiste) | G22 (2026-12-03): EXPLICADO (P50 da área 214.067 km2, -16,8% contra o central; rho assimétrico compensa em parte) |
| A3 | aberto | comentário de CVU em `config/economics.yaml` ainda diz "Pending: the ANEEL CVU table and the CCEE documents" (linhas 606 e 663) | alterar config só após decisão sobre o congelamento (G33) |
| A4 | aberto | | consolidar em LIMITATIONS e SMF, G31 |
| A5 | aberto | | G22 (2026-12-03): identificada (`wind_onshore.RUS`); mantida em 0,0591 por decisão do autor; IRENA 2023 (6,3% nominal) só como benchmark externo |
| A6 | G | | G22 (2026-12-03): diagnóstico existente (`harmonization_RUS.json`) confirma a área geodésica; `DONE` |
| A7 | planejado | `manuscript_numbers.json` regenerado na S5 da G32 (11.476 chaves, 43 com fonte nova) | regeneração final só no C16 |
| A8 | aberto | OQ-03 aberta; OQ-25 | decidir entre limitação e fechamento |

## 2026-12-05 R4.5 AND A8 AMENDMENT

**R4.5 ? addressed with scope limitation, not full independent validation.** State the C15 evidence accurately: 0/349 literal ONS-SIGA CEG matches; 317/349 suffix-normalized candidates are diagnostic only; supplementary sources are uneven and partly non-comparable. Do not characterize this as completed plant-level or full national validation.

**A8 ? OQ-03 closed by D-29.** The 60-pair weighted Spearman assessment has maximum |rho| = 0.6615 and no pair at or above 0.8. OQ-25 is closed: the author accepted n=2 for wind-grid literature (D-10/L-19).

<!-- status-projections:begin -->
## Automatically projected states from STATUS.md

| ID | State | Current owner note |
|---|---|---|
| C15 | CLOSED WITH SCOPE LIMITATION | 0/349 literal ONS-SIGA exact matches; 317/349 normalized candidates are diagnostic only. |
| OQ-03 | CLOSED - D-29 | 60 weighted-Spearman pairs; maximum absolute rho 0.6615; none reaches 0.8. |
| OQ-08 | CLOSED WITH SCOPE LIMITATION | C15 is limited validation, not full independent national validation. |
| OQ-25 | CLOSED - N=2 ACCEPTED FOR WIND GRID | Owner accepted two eligible full-text studies on 2026-12-01 (D-10/L-19); reopen only if an eligible missing source is supplied. |
| OQ-50 | CLOSED WITH AUTHOR-APPROVED DEVIATION - D-69 | ZAF onshore wind at capture 0.70 in G32-S4 only: 2.725793627% against unchanged 2% tolerance; not a PASS. The near-threshold median capacity makes an approximately 2.2 GW absolute method difference relatively large, although only about 0.15% of 1,464.3 GW technical capacity. |
<!-- status-projections:end -->
