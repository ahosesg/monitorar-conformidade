# Protocolo Técnico de Verificação de Conformidade de Dados de Qualidade do Ar (Versão 1.0)

**Produto Técnico-Tecnológico (Mestrado Profissional em Gestão Ambiental, Instituto Federal de Educação, Ciência e Tecnologia de Pernambuco, IFPE, campus Recife)**  
**Autor:** André Henrique Oliveira Santos  
**Orientação:** Prof. Dr. Anselmo Cesar Vasconcelos Bezerra  
**Data:** Dezembro de 2026

---

## 1. Finalidade, escopo e fundamentação legal

Este protocolo estabelece critérios objetivos e um fluxo de avaliação rápida para que órgãos ambientais integrantes do Sistema Nacional do Meio Ambiente (Sisnama), a exemplo da Agência Estadual de Meio Ambiente (CPRH) em Pernambuco, verifiquem a conformidade técnica dos dados de monitoramento da qualidade do ar antes, durante ou depois da sua integração ao Sistema Nacional de Gestão da Qualidade do Ar (MonitorAr).

O instrumento responde diretamente às obrigações estabelecidas no marco legal federal vigente:
1. **Lei nº 14.850/2024 (Política Nacional de Qualidade do Ar):** determina a integração ao MonitorAr das redes sob competência estadual observando o Guia Técnico (art. 7º, § 2º) e torna obrigatória a integração das estações operadas em atendimento a condicionantes de licenciamento ambiental (art. 8º, parágrafo único).
2. **Resolução do Conselho Nacional do Meio Ambiente (CONAMA) nº 506/2024:** fixa os Padrões Nacionais de Qualidade do Ar (Anexo I) e determina a divulgação pública em tempo real do Índice de Qualidade do Ar (IQAr) segundo o Anexo II e o Guia Técnico a partir de 1º de janeiro de 2026 (art. 8º, § 2º).
3. **Resolução CONAMA nº 513/2026:** reforça a integração das redes de licenciamento ao MonitorAr (art. 15, § 1º) e incumbe o Ministério do Meio Ambiente e Mudança do Clima (MMA) de definir especificações de interoperabilidade e instância permanente de diálogo técnico sobre padronização e consistência dos dados (art. 15, §§ 3º e 4º).
4. **Resolução CONAMA nº 518/2026:** institui no MonitorAr o sistema nacional de alertas para episódios críticos de poluição do ar (art. 6º).

O protocolo aplica-se aos **seis poluentes que compõem o IQAr**: material particulado 10 (MP10), material particulado 2,5 (MP2,5), ozônio (O3), monóxido de carbono (CO), dióxido de nitrogênio (NO2) e dióxido de enxofre (SO2), provenientes de estações próprias do órgão ambiental, de empreendimentos em licenciamento ambiental ou de operadores terceirizados.

---

## 2. Evidência empírica que fundamenta os critérios (Auditoria MonitorAr 2022 a 2025)

A auditoria nacional conduzida sobre 14.571.073 registros publicados no MonitorAr entre 2022 e 2025 (9.276.995 registros nos seis poluentes do IQAr, distribuídos em 2.312 séries anuais por estação e poluente em 13 estados) demonstrou por que uma triagem automatizada antes e depois da transmissão é indispensável:

* **Assimetria do controle de qualidade:** o sistema bloqueou automaticamente 99,96% das leituras negativas (111.493 registros marcados como `IN`), descartando inclusive 45.173 leituras na banda de ruído esperado próximo ao zero (`−3,0` a `0,0 µg/m³`; COELHO et al., 2026; JIANG et al., 2023), mas permitiu a publicação como válidos (`VA`) de 13.352 códigos extremos recorrentes (`985`, `1000` e `4985 µg/m³`), 28 valores acima de `9.999 µg/m³` e 141.408 horas de sensores travados por 24 horas ou mais.
* **Defeitos estruturais de transmissão:** 100% dos registros de São Paulo vieram sem concentração; 159 de 161 séries do Espírito Santo trouxeram o valor do IQAr no campo de concentração; 193 estações apresentaram inconsistências de Unidade da Federação (UF) ou coordenadas geográficas (178 com deslocamento de coordenadas entre anos); e 95.865 descrições de flags apresentaram corrupção de codificação.
* **Impacto na comunicação pública de risco (IQAr):** de 8.536.886 horas com IQAr publicado, 2.781.598 (32,6%) ficaram sem base válida de concentração após depuração e 34.383 horas mudaram de faixa de risco à saúde (N1 a N5), incluindo 61,7% das horas divulgadas como `N5 Péssima` que não se sustentaram após a remoção de defeitos.
* **Impacto nas médias regulatórias:** a remoção dos defeitos reduziu em 38,1% as ultrapassagens de curto prazo (de 2.052 para 1.271 dias) e alterou o enquadramento anual frente à Resolução CONAMA nº 506/2024 em 6 séries elegíveis pelo Quadro 16 (com distorções de até −84,3% em MP10).

---

## 3. Matriz de Avaliação Rápida de Conformidade (Semáforo Operacional)

Cada série (estação × poluente × período) é avaliada contra **10 critérios objetivos e auxiliares**, recebendo classificação automática em três níveis: **CONFORME (Verde)**, **ATENÇÃO (Amarelo)** ou **NÃO CONFORME (Vermelho)**.

| Código | Dimensão | Critério verificado | Verde (Conforme) | Amarelo (Atenção) | Vermelho (Não Conforme) | Ação recomendada ao órgão ambiental |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **R1** | Estrutura | Preenchimento de `nu_concentracao` | ≤ 5% ausente | > 5% e < 95% ausente | ≥ 95% ausente | Notificar operador para envio da concentração bruta/validada |
| **R2** | Estrutura | Separação entre concentração e IQAr | < 95% pares idênticos | Não aplicável | ≥ 95% dos pares com `nu_concentracao == nu_iqar` | Bloquear aceite e corrigir mapeamento de campos no envio automatizado |
| **R3** | Estrutura | Coerência de unidade (CO em ppm; demais em µg/m³) | Faixa compatível | Revisão pontual | Mediana incompatível com a unidade legal | Exigir confirmação de conversão de unidade (CONAMA 506, art. 3º, § 4º) |
| **R4** | Integridade | Duplicatas exatas (`R4a`) e conflitos de valor (`R4b`) | 0 conflitos | Apenas duplicatas exatas | ≥ 1 conflito na mesma chave estação-poluente-hora | Solicitar retificação dos carimbos duplicados com valores divergentes |
| **R5** | Validação | Códigos de validação (`st_situacao`, `cd_flag`, `ds_flag`) | Preenchidos, codificação íntegra e documentados | `cd_flag` vazio ou `ds_flag` corrompido | Ausência total de status de validação | Exigir tabela de códigos de validação e padronização de caracteres (UTF-8) |
| **R6** | Metadados | UF, município, coordenadas e carimbo horário | UF e coordenadas válidas e estáveis | Carimbo `HH:30` não documentado ou divergência cadastral | UF vazia ou coordenada fora do território/estação | Atualizar cadastro da estação no MonitorAr e padronizar fuso/hora |
| **R7** | Completude | Representatividade temporal (Quadro 16, Guia 2026) | Atinge ≥ 16 h/dia e ≥ 50% dos dias em cada quadrimestre | Abaixo do Quadro 16 (divulgar com ressalva) | Não aplicável como bloqueio de transmissão | Registrar ressalva de não representatividade regulatória no parecer |
| **R8** | IQAr | Reprodutibilidade do IQAr (±1 ponto na tabela vigente) | ≥ 95% das horas reproduzíveis | 80% a 94,9% | < 80% das horas reproduzíveis | Auditar janela móvel (1 h, 8 h, 24 h), arredondamento e tabela vigente |
| **A1** | Metrologia | Leituras negativas em MP (`−3,0 µg/m³`) e gases (`0`) | Sem `< −3,0` como `VA` e critério de ruído documentado | Descarte automático de `[−3,0, 0,0)` sem documentação | Valores `< −3,0 µg/m³` aceitos como `VA` | Adotar banda de `−3,0 µg/m³` (COELHO et al., 2026) com conversão a zero na divulgação |
| **A2/A3** | Plausibilidade | Códigos sentinela/extremos recorrentes (`A2`) e travamentos ≥ 24 h (`A3`) | 0 erros `A2` e 0 h travadas `A3` | Travamentos ≥ 24 h abaixo de 5% das horas | ≥ 1 sentinela/extremo recorrente como `VA` ou travamento ≥ 5% | Exigir laudo/logbook de manutenção e retificação dos dados no MonitorAr |

---

## 4. Fluxo operacional para órgãos ambientais no licenciamento (aplicação CPRH e Sisnama)

Para conferir rapidamente os dados de estações operadas por empreendimentos licenciados ou por terceiros, o técnico do órgão ambiental conta com **duas modalidades integradas** no repositório aberto [`ahosesg/monitorar-conformidade`](https://github.com/ahosesg/monitorar-conformidade), com paridade matemática validada:

* **Modalidade 1 — Aplicativo Web no navegador (GitHub Pages):** disponível em `https://ahosesg.github.io/monitorar-conformidade/`, aceita planilhas `.csv`, `.xlsx`, `.xls` ou pacotes `.zip` do MonitorAr por arraste e solte, executa integralmente no navegador do técnico (sem envio de dados a servidores externos) e gera **Relatório Técnico em PDF** (A4 paisagem, pronto para anexação ao processo SEI) e planilha `.csv`.
* **Modalidade 2 — Google Colab e Script Python (processamento em lote):** notebook pronto (`notebooks/verificador_rapido_monitorar.ipynb`) e script de linha de comando (`scripts/verificador_rapido_monitorar.py`, com motor DuckDB) indicados para arquivos nacionais anuais completos ou integração a rotinas automatizadas de órgãos estaduais.

Em qualquer das duas modalidades, a triagem ocorre em quatro etapas simples:

1. **Recepção do arquivo:** solicitar ao empreendedor (ou baixar do MonitorAr) o arquivo `.csv`, `.xlsx` ou `.zip` no padrão de campos do MonitorAr (ou com mapeamento equivalente de estação, data/hora, poluente, concentração, IQAr e status de validação).
2. **Triagem automatizada:** abrir o **Aplicativo Web** (ou o **Notebook Google Colab / script Python**), selecionar a tabela do IQAr vigente (`2020` para séries até 2025; `2026` a partir de 1º de janeiro de 2026) e executar a verificação.
3. **Leitura do semáforo:**
   * **Verde (CONFORME):** dados aptos para integração/acompanhamento regular e uso em relatórios anuais (se elegíveis pelo Quadro 16).
   * **Amarelo (ATENÇÃO):** integração possível com ressalva técnica registrada no processo de licenciamento e prazo para saneamento de metadados ou completude.
   * **Vermelho (NÃO CONFORME):** emissão direta de notificação técnica ao empreendedor/operador anexando o relatório em PDF, listando exatamente os códigos de defeito (`R1`, `R2`, `R4b`, `R8`, `A2` ou `A3`) a corrigir antes da validação definitiva.
4. **Arquivamento auditável:** anexar o relatório técnico em **PDF** (ou HTML no modo Python/Colab) e a planilha de triagem (`triagem_conformidade.csv`) ao processo administrativo de licenciamento como memória de cálculo reproduzível.

---

## 5. Requisitos mínimos de publicação e interoperabilidade (subsídio ao art. 15 da CONAMA nº 513/2026)

Com base na auditoria nacional de 2022 a 2025 e na literatura internacional de dados abertos de qualidade do ar (BOWDALO et al., 2024; ROSALES et al., 2025; U.S. EPA, 2017, 2021), recomendam-se oito requisitos mínimos para a regulamentação de interoperabilidade do MonitorAr:

1. **Separação obrigatória de campos na ingestão:** rejeitar transmissões que repliquem o valor do IQAr no campo `nu_concentracao` ou omitam `nu_concentracao` em séries com `nu_iqar` preenchido.
2. **Metadado explícito da versão da tabela do IQAr:** incluir coluna identificando a tabela aplicada em cada registro (Guia 2020 ou CONAMA 506/Guia 2026) e padronizar o arredondamento final do índice para número inteiro (Guia 2026, p. 62).
3. **Dicionário público unificado de códigos de validação:** publicar tabela oficial definindo todos os valores de `st_situacao`, `st_situacao_iqar` e `cd_flag`, garantindo codificação de caracteres (UTF-8) íntegra em `ds_flag` e estabilidade do nome da coluna entre anos.
4. **Padronização de carimbo temporal e fuso horário:** exigir declaração explícita da convenção horária (início, fim ou centro de hora `:30`) e do fuso (Tempo Universal Coordenado, UTC, ou horário oficial de Brasília).
5. **Trava de integridade cadastral:** impedir alteração silenciosa de `sg_uf`, `nu_latitude` e `nu_longitude` de uma estação existente sem registro de versionamento cadastral.
6. **Critério metrológico documentado para leituras negativas:** revisar o corte rígido em `0,0` (`IN`) à luz da incerteza expandida dos analisadores contínuos (`−3,0 µg/m³` para MP10 e MP2,5, com conversão a zero na divulgação pública; COELHO et al., 2026).
7. **Triagem automática da cauda superior:** sinalizar ou impedir a marcação como `VA` de códigos sentinela clássicos (`≤ −999` ou `≥ 9999`) e de valores extremos repetidos acima do teto N5 do Guia Técnico sem confirmação do operador.
8. **Alerta de persistência de sensor:** acionar sinalização automática (nível preliminar de revisão, Guia Técnico 2026, Seção 6.4.2) quando uma série permanecer constante por 24 horas consecutivas ou mais.

---

## 6. Ficha sucinta de apreciação técnica institucional (órgãos do Sisnama)

*Instrumento opcional e breve (5 questões objetivas) para apreciação da aplicabilidade do protocolo por técnicos da CPRH ou de outro órgão ambiental estadual:*

1. Os 10 critérios da Matriz de Avaliação Rápida cobrem os principais problemas encontrados no recebimento de dados de estações próprias ou de licenciamento? (Sim / Parcialmente / Não; observações)
2. A classificação em semáforo (Conforme / Atenção / Não Conforme) e os limiares adotados são adequados à rotina de análise técnica do órgão?
3. O relatório em PDF gerado pelo aplicativo web (e os arquivos HTML/CSV no modo Python/Colab) é claro para subsidiar pareceres e notificações a empreendedores?
4. O uso combinado do aplicativo web no navegador (sem envio de dados a servidores) e do notebook Google Colab/script Python é viável no ambiente de tecnologia da informação (TI) do órgão?
5. Quais ajustes ou critérios adicionais tornariam o protocolo mais útil para a rotina estadual e para a integração ao MonitorAr?

---

## Referências principais

* BOWDALO, D. et al. GHOST: a globally harmonised dataset of surface atmospheric composition measurements. *Earth System Science Data*, v. 16, p. 4417–4454, 2024. DOI: 10.5194/essd-16-4417-2024.
* BRASIL. Lei nº 14.850, de 2 de maio de 2024 (Política Nacional de Qualidade do Ar).
* BRASIL. CONAMA. Resoluções nº 506/2024, nº 513/2026 e nº 518/2026.
* BRASIL. MMA. Guia Técnico para o Monitoramento e Avaliação da Qualidade do Ar (1ª ed., 2020; Atualização 2026, 2ª ed.) e Relatório Anual de Acompanhamento da Qualidade do Ar 2025 (2026).
* COELHO, K. S. et al. Negative readings in continuous particulate matter monitoring: measurement uncertainty assessment and data validation threshold definition. *Air Pollution Conference Brazil / CMAS South America*, 2026.
* JIANG, N. et al. On thresholds for controlling negative particle (PM2.5) readings in air quality reporting. *Environmental Monitoring and Assessment*, v. 195, n. 10, p. 1187, 2023. DOI: 10.1007/s10661-023-11750-4.
* ROSALES, C. M. F. et al. Open Air Quality Data Platforms for Environmental Health Research and Action. *Current Environmental Health Reports*, 2025. DOI: 10.1007/s40572-025-00487-6.
* UNITED STATES ENVIRONMENTAL PROTECTION AGENCY (U.S. EPA). *Quality Assurance Handbook for Air Pollution Measurement Systems, Vol. II* (2017) e *Best Practices for Review and Validation of Ambient Air Monitoring Data* (2021).
