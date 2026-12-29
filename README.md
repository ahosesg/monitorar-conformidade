# Verificador de Conformidade MonitorAr

[![Abrir Aplicativo Web](https://img.shields.io/badge/Aplicativo_Web-GitHub_Pages-0E5A8A?style=for-the-badge)](https://ahosesg.github.io/monitorar-conformidade/)
[![Abrir no Google Colab](https://img.shields.io/badge/Abrir_no-Google_Colab-F9AB00?style=for-the-badge&logo=googlecolab&logoColor=white)](https://colab.research.google.com/github/ahosesg/monitorar-conformidade/blob/main/notebooks/verificador_rapido_monitorar.ipynb)
[![Licença MIT](https://img.shields.io/badge/Licença-MIT-0F6E4A?style=for-the-badge)](./LICENSE)

Anexo operacional aberto do **Protocolo Técnico de Verificação de Conformidade de Dados de Qualidade do Ar (v1.0)**, desenvolvido no **Mestrado Profissional em Gestão Ambiental (MPGA / IFPE Recife)**, **Linha de Pesquisa 1: Gestão para Sustentabilidade**.

O projeto oferece **duas formas integradas de execução** com exatamente as mesmas regras matemáticas (validadas com 100% de paridade entre JavaScript e Python):

1. **Aplicativo Web no navegador (GitHub Pages):** https://ahosesg.github.io/monitorar-conformidade/  
   Arraste sua planilha (`.csv`, `.xlsx`, `.xls` ou `.zip` do MonitorAr), visualize o semáforo operacional (**Conforme**, **Atenção**, **Não Conforme**) e clique em **Exportar Relatório em PDF** (A4 paisagem, pronto para anexação em processos SEI/licenciamento) ou **Exportar CSV**. Todo o processamento ocorre **100% localmente no navegador**, sem envio de dados a servidores externos.
2. **Notebook Google Colab + Script Python local (DuckDB):**  
   Ideal para auditorias em lote de arquivos anuais completos do MonitorAr (centenas de megabytes e milhões de registros) ou integração a rotinas automatizadas de órgãos estaduais do Sisnama.
   - Executar sem instalação no Google Colab: [`notebooks/verificador_rapido_monitorar.ipynb`](https://colab.research.google.com/github/ahosesg/monitorar-conformidade/blob/main/notebooks/verificador_rapido_monitorar.ipynb)
   - Executar via linha de comando em Python:
     ```bash
     pip install -r scripts/requirements.txt
     python3 scripts/verificador_rapido_monitorar.py data/exemplo_PE_2025.zip --tabela 2020 --saida relatorio_pe
     ```

---

## Matriz de 10 Critérios Verificados

O verificador avalia os **seis poluentes do Índice de Qualidade do Ar (IQAr)** (`MP10`, `MP2,5`, `O3`, `CO`, `NO2` e `SO2`) conforme a Lei nº 14.850/2024, as Resoluções CONAMA nº 506/2024, nº 513/2026 e nº 518/2026, o Guia Técnico do MMA (2020 e 2026) e Coelho et al. (2026):

| Código | Dimensão | O que é auditado |
| :---: | :--- | :--- |
| **R1** | Estrutura | Preenchimento do campo `nu_concentracao` |
| **R2** | Estrutura | Separação efetiva entre concentração e valor do IQAr |
| **R3** | Estrutura | Coerência de unidade legal (`CO` em ppm; demais em µg/m³) |
| **R4** | Integridade | Duplicatas exatas (`R4a`) e conflitos de concentração no mesmo horário (`R4b`) |
| **R5** | Validação | Preenchimento de `cd_flag` e integridade de codificação UTF-8 em `ds_flag` |
| **R6** | Metadados | Consistência de `sg_uf`, coordenadas geográficas e minutos de registro (`:00` vs `:30`) |
| **R7** | Completude | Elegibilidade regulatória pelo Quadro 16 do Guia Técnico (≥ 16 h/dia e ≥ 50% dos dias em cada quadrimestre) |
| **R8** | IQAr | Reprodutibilidade do IQAr (±1 ponto) nas janelas móveis (1 h, 8 h e 24 h), arredondamento *half-to-even* e tabela vigente (2020 ou 2026) |
| **A1** | Metrologia | Leituras negativas brutas, banda de ruído esperado `[−3,0, 0,0) µg/m³` em MP10/MP2,5 e eventuais negativos marcados como `VA` |
| **A2 / A3** | Plausibilidade | Códigos sentinela ou extremos recorrentes marcados como `VA` (`A2`) e sensores travados em valor constante não nulo por ≥ 24 h (`A3`) |

---

## Estrutura do Repositório

```text
monitorar-conformidade/
├── index.html                           # Aplicativo Web (GitHub Pages)
├── styles.css                           # Design system institucional
├── verifier.js                          # Motor de auditoria client-side (paridade 100% com Python)
├── pdf-export.js                        # Exportador de Relatório Técnico em PDF (A4 paisagem)
├── app.js                               # Controlador de upload (.csv/.xlsx/.zip), filtros e modal
├── data/
│   └── exemplo_PE_2025.zip              # Recorte real de Pernambuco 2025 (4 estações CPRH, 20 séries)
├── notebooks/
│   └── verificador_rapido_monitorar.ipynb # Notebook 1-clique no Google Colab (Python + DuckDB)
├── scripts/
│   ├── verificador_rapido_monitorar.py  # CLI Python oficial do anexo operacional
│   ├── 00_inspecao_esquema.py           # Inspeção de esquema (MonitorAr 2022–2025)
│   ├── 01_auditoria_integridade.py      # Replicação Módulo 1 (integridade e assimetria QA/QC)
│   ├── 02_impacto_iqar_e_medias.py      # Replicação Módulo 2 (IQAr e médias CONAMA 506/2024)
│   ├── 04_figuras_cientificas.py        # Geração das 6 figuras científicas em 300 DPI
│   └── requirements.txt
├── docs/
│   └── PROTOCOLO_VERIFICACAO_MONITORAR_v1.md # Protocolo Técnico completo (v1.0)
└── LICENSE                              # Licença MIT
```

---

## Autoria e Citação

* **Autor:** André Henrique Oliveira Santos (Mestrado Profissional em Gestão Ambiental — MPGA / IFPE Recife)
* **Orientação:** Prof. Dr. Anselmo Cesar Vasconcelos Bezerra (Orientador) e Prof. Dr. Robson Silva Passos (Coorientador)
* **Dissertação:** *Avaliação da qualidade dos dados abertos do Sistema Nacional de Gestão da Qualidade do Ar (MonitorAr) e impacto no cálculo do Índice de Qualidade do Ar (IQAr)*, IFPE Recife, 2026/2027.
* **Fonte dos dados de demonstração:** Dados Abertos do MonitorAr (MMA / CPRH, 2025).
