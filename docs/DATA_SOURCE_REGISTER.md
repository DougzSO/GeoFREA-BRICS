# GeoFREA-BRICS — registro inicial de fontes abertas para atualização e validação

**Objetivo:** identificar fontes que podem completar comparações nacionais, validar localização/capacidade de usinas e apoiar a interpretação de mercado. A inclusão de qualquer fonte no pipeline exige registrar release, URL exata de download, data de acesso, licença, hash, unidade e transformação em manifesto.

## 1. Fontes prioritárias

| Fonte | Cobertura/conteúdo | Uso recomendado | Limitação/cuidado | URL |
|---|---|---|---|---|
| Global Energy Monitor — Global Integrated Power Tracker (GIPT) | Dataset integrado de instalações/unidades térmicas e renováveis; campos de capacidade, status, combustível, ano, aposentadoria e geolocalização; release informado: setembro/2026 | Cross-check de unidades térmicas, renováveis, coordenadas, status e capacidade; F5/F8 e validação espacial | Não é totalmente independente se a mesma release/registro já alimenta o GEM usado no GFB. Cobertura tem limites por tecnologia: carvão ≥30 MW; óleo/gás geralmente ≥50 MW; solar operacional >1 MW; eólica ≥10 MW. Alguns pontos são aproximados; registrar `location accuracy`. Verificar termos/licença do arquivo baixado | https://globalenergymonitor.org/projects/global-integrated-power-tracker/ |
| Ember — Yearly Electricity Data | Mais de 200 geografias; geração, capacidade, emissões, importação e demanda; página indica atualização em 17/11/2026 | Comparação de demanda/capacidade/geração entre BRA/RUS/IND/CHN/ZAF; sanity checks nacionais e contexto de F3/F6 | Dados agregados nacionais, não valida geração individual por planta. Há revisões frequentes; congelar CSV/release e informar ano de referência. Licença CC BY 4.0 informada na página | https://ember-energy.org/data/yearly-electricity-data/ |
| IRENASTAT — Renewable Capacity and Generation | Estatísticas de capacidade e geração renovável por país, tecnologia/subtecnologia, desde 2000 | Segunda fonte para capacidade solar/eólica instalada e evolução anual; comparação com Ember e estatísticas nacionais | Confirmar data/release do download e definições AC/DC, capacidade líquida/bruta e ano. Ferramenta de download indicada como atualizada em 31/07/2025 | https://www.irena.org/Data/Downloads/Tools |
| CCEE — Dados de geração / Dados Abertos | Geração do SIN, capacidade instalada, dados de usinas/agentes; geração horária por mês em `GERACAO_HORARIA` | Validação de geração de unidades brasileiras; série por usina, comparação com GEM/ONS e C15 | Dados mensais/horários têm defasagem de consolidação; histórico Jan/2018–Fev/2024 tem ZIP de cerca de 500 MB segundo a página. Checar identificação de agente/usina e cobertura | https://www.ccee.org.br/dados-e-analises/dados-geracao |

## 2. Uso recomendado por pergunta científica

### Demanda, geração e capacidade instalada (R2.2)

1. Usar Ember Yearly como base comum para os cinco países, mantendo um ano comum para a comparação principal (recalcular inicialmente 2023 para responder diretamente ao comentário; preparar atualização posterior apenas se a cobertura for completa).
2. Cruzar capacidades solar/eólica com IRENASTAT e, quando disponível, estatística oficial nacional.
3. Criar tabela longa com `country`, `year`, `metric`, `technology`, `value`, `unit`, `source`, `release`, `url`, `access_date`, `notes`.
4. Investigar divergências sem escolher silenciosamente o maior/menor valor. Diferenciar MWac, MWdc/MWp, capacidade líquida/bruta e capacidade operacional versus pipeline.
5. Calcular `potential/demand` e `potential/installed capacity` com ano, unidade e definição claramente visíveis.

**Estado (G23, 2026-12-03):** itens 1, 3 e 5 executados para 2023 com o arquivo Ember já baixado (DL-05, hash em `DATA_MANIFEST.md`), saída `outputs/g23_harmonized_2023/` da raiz de dados (D-71, L-63). Itens 2 e 4 parciais: sem IRENASTAT ou estatística nacional (sem aquisição autorizada); divergências entre capacidade do modelo (referência 2025), Ember 2023 e GEM registradas, sem reconciliar; base DC/AC e cobertura eólica (offshore) declaradas.

**Reprodutibilidade (G34b, 2026-12-07):** o gerador da comparação de 2023 está em `scripts/validation/g23_harmonized/`, com um recorte inalterado do arquivo DL-05 (cinco países, 2023; CC BY 4.0, atribuição à Ember; URL, data de acesso e SHA-256 ao lado).

**Validação externa (G23, 2026-12-03):** fontes obtidas por código, com manifesto fora do repositório (URL, release, hash SHA-256, licença): IRENASTAT (tabela 2026 H2), EPE BEN 2024, NEA (comunicado de 2024-01-26), MNRE via PIB (31.12.2023), SO UPS (relatório 2023), Ember release de 2026-12-01 e sua metodologia. Indisponíveis: Stats SA (bloqueio anti-bot), DMRE, CEA (404); não adquiridos: NBS, ANEEL, BEN completo e metodologia do IRENA. Classificação conforme D-72, limitações em L-64; ferramenta em `scripts/validation/g23_external_validation/`.

### Validação espacial e de usinas (R4.5)

1. Usar inventário GEM/GIPT para cross-check de localização e status, mas reconhecer que não é validação independente caso os mesmos registros já sejam input do modelo.
2. Procurar fontes nacionais para subconjuntos independentes: CCEE/ONS no Brasil; CEA/NEA ou operadores nacionais para Índia/China; SO UPS para Rússia; Eskom/DMRE para África do Sul.
3. Normalizar IDs, país, combustível, capacidade, ano de operação, coordenadas e precisão de localização.
4. Definir previamente tolerância espacial e regra de correspondência entre nomes/plantas/unidades.
5. Publicar cobertura de validação por país e tecnologia; não generalizar a evidência brasileira aos cinco países.

### Dados de geração/performance

- Brasil: CCEE/ONS podem apoiar validação por usina, dependendo da granularidade e associação de identificadores.
- Outros países: priorizar dados públicos oficiais de geração anual/mensal por usina; quando só houver dados nacionais, limitar a validação ao agregado nacional.
- Sempre separar geração observada de fator de capacidade estimado do recurso; registrar indisponibilidade, curtailment, perfil de despacho e diferenças entre capacidade AC/DC.

## 3. Dados existentes que não devem ser baixados novamente sem necessidade

O diagnóstico do GFB já registra uso de GEM para frota de usinas, Ember para fatores/estatísticas, HydroLAKES, WDPA, GWA/GSA e dados de fronteiras/infraestrutura. Antes de baixar versões novas:

- consultar `manifests/` e `docs/DATA_MANIFEST.md`;
- verificar a release e data de acesso;
- comparar hash e schema;
- decidir se a atualização altera comparabilidade ou somente complementa validação;
- armazenar nova release sem sobrescrever a anterior.

## 4. Downloads e licenças

- Ember informa CC BY 4.0 na página de dados anuais; guardar a atribuição e a metodologia.
- GEM recomenda citar “Global Integrated Power Tracker, Global Energy Monitor, September 2026 release”; verificar a licença/termos apresentados na página de download do workbook antes de redistribuir ou publicar dados derivados.
- IRENA: conferir as condições de reutilização da planilha/ferramenta e citar versão e data.
- CCEE: guardar a URL exata do dataset no portal Dados Abertos e conferir termos de reutilização e timestamp de extração.

Não baixar dados para o repositório Git. Utilizar o fluxo de aquisição/manifesto do GFB, mantendo dados em `GFB_DATA_ROOT`.
