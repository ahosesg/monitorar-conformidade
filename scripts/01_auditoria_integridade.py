#!/usr/bin/env python3
"""
01_auditoria_integridade.py
Módulo 1 (Objetivo 1 / Artigo 1) — Auditoria de integridade, consistência,
códigos de validação, plausibilidade (com análise de sensibilidade) e
representatividade temporal (Quadro 16) dos dados abertos do MonitorAr (2022–2025).

Segue estritamente 02_documentacao/REGRAS_CONGELADAS_v1.md, sem imputação de lacunas.
"""

import glob
import os
import zipfile
import duckdb
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "01_dados_brutos")
OUT_DIR = os.path.join(BASE_DIR, "04_resultados", "modulo_01_integridade")
TMP_CSV = "/tmp/monitorar_csv"

YEARS = [2022, 2023, 2024, 2025]
IQAR_POLS = ("MP10", "MP2,5", "O3", "CO", "NO2", "SO2")

# Tetos superiores da faixa N5 (Quadro 17, Guia Técnico 2026, p. 61)
N5_CEIL = {
    "MP10": 600.0,
    "MP2,5": 300.0,
    "O3": 800.0,
    "CO": 50.0,
    "NO2": 3750.0,
    "SO2": 2620.0,
}

# Limites geográficos aproximados do território brasileiro (R6)
BR_LAT_MIN, BR_LAT_MAX = -34.0, 6.0
BR_LON_MIN, BR_LON_MAX = -74.5, -34.0


def ensure_extracted(year: int) -> str:
    ydir = os.path.join(TMP_CSV, str(year))
    csvs = [c for c in glob.glob(os.path.join(ydir, "**", "*.csv"), recursive=True) if "__MACOSX" not in c]
    if not csvs:
        os.makedirs(ydir, exist_ok=True)
        zpath = os.path.join(RAW_DIR, f"dados_monitorar_{year}.zip")
        with zipfile.ZipFile(zpath, "r") as zf:
            zf.extractall(ydir)
        csvs = [c for c in glob.glob(os.path.join(ydir, "**", "*.csv"), recursive=True) if "__MACOSX" not in c]
    return sorted(csvs)[0]


def build_raw_view(con: duckdb.DuckDBPyConnection, year: int, csv_path: str) -> str:
    """Create a harmonized DuckDB view for a given year (handling st_situacao_item in 2024)."""
    cols = con.read_csv(csv_path, all_varchar=True, sample_size=10000).columns
    sit_col = "st_situacao_item" if "st_situacao_item" in cols else "st_situacao"

    con.execute(f"""
        CREATE OR REPLACE VIEW raw_{year} AS
        SELECT
            {year}::INTEGER AS ano,
            TRIM(COALESCE(no_fonte_dados, '')) AS no_fonte_dados,
            TRIM(COALESCE(dh_medicao, '')) AS dh_medicao,
            TRY_CAST(SUBSTR(TRIM(COALESCE(dh_medicao, '')), 1, 19) AS TIMESTAMP) AS ts,
            TRIM(COALESCE(nu_iqar, '')) AS nu_iqar_raw,
            TRY_CAST(REPLACE(NULLIF(TRIM(COALESCE(nu_iqar, '')), ''), ',', '.') AS DOUBLE) AS nu_iqar,
            TRIM(COALESCE(nu_concentracao, '')) AS nu_conc_raw,
            TRY_CAST(REPLACE(NULLIF(TRIM(COALESCE(nu_concentracao, '')), ''), ',', '.') AS DOUBLE) AS nu_conc,
            TRIM(COALESCE("{sit_col}", '')) AS st_situacao,
            TRIM(COALESCE(cd_flag, '')) AS cd_flag,
            TRIM(COALESCE(ds_flag, '')) AS ds_flag,
            TRIM(COALESCE(st_situacao_iqar, '')) AS st_situacao_iqar,
            TRIM(COALESCE(no_item_monitorado, '')) AS no_item_monitorado,
            TRIM(COALESCE(cd_normalizado, '')) AS cd_normalizado,
            TRIM(COALESCE(id_estacao, '')) AS id_estacao,
            TRIM(COALESCE(cod_estacao, '')) AS cod_estacao,
            TRIM(COALESCE(no_estacao, '')) AS no_estacao,
            TRY_CAST(REPLACE(NULLIF(TRIM(COALESCE(nu_latitude, '')), ''), ',', '.') AS DOUBLE) AS lat,
            TRY_CAST(REPLACE(NULLIF(TRIM(COALESCE(nu_longitude, '')), ''), ',', '.') AS DOUBLE) AS lon,
            TRIM(COALESCE(st_estacao, '')) AS st_estacao,
            TRIM(COALESCE(id_municipio, '')) AS id_municipio,
            TRIM(COALESCE(no_municipio, '')) AS no_municipio,
            TRIM(COALESCE(sg_uf, '')) AS sg_uf_orig,
            CASE
                WHEN TRIM(COALESCE(sg_uf, '')) <> '' THEN TRIM(sg_uf)
                WHEN no_fonte_dados ILIKE '%Espírito Santo%' OR no_fonte_dados ILIKE '%IEMA%' THEN 'ES'
                ELSE 'SEM_UF'
            END AS uf_efetiva
        FROM read_csv('{csv_path}', all_varchar=True)
    """)
    return sit_col


def process_year(con: duckdb.DuckDBPyConnection, year: int):
    csv_path = ensure_extracted(year)
    sit_col = build_raw_view(con, year, csv_path)

    # 1. Inventario geral do ano
    inv = con.execute(f"""
        SELECT
            {year} AS ano,
            '{sit_col}' AS coluna_situacao,
            COUNT(*) AS n_linhas_total,
            SUM(CASE WHEN cd_normalizado IN {IQAR_POLS} THEN 1 ELSE 0 END) AS n_linhas_6pol,
            COUNT(DISTINCT id_estacao) AS n_estacoes_total,
            COUNT(DISTINCT CASE WHEN cd_normalizado IN {IQAR_POLS} THEN id_estacao END) AS n_estacoes_6pol,
            COUNT(DISTINCT NULLIF(sg_uf_orig, '')) AS n_ufs_orig,
            COUNT(DISTINCT uf_efetiva) AS n_ufs_efetivas,
            COUNT(DISTINCT no_fonte_dados) AS n_fontes,
            SUM(CASE WHEN sg_uf_orig = '' THEN 1 ELSE 0 END) AS n_uf_vazia,
            SUM(CASE WHEN ts IS NOT NULL AND EXTRACT(MINUTE FROM ts) = 30 THEN 1 ELSE 0 END) AS n_carimbo_min30,
            SUM(CASE WHEN ts IS NOT NULL AND EXTRACT(MINUTE FROM ts) NOT IN (0, 30) THEN 1 ELSE 0 END) AS n_carimbo_min_outros,
            SUM(CASE WHEN cd_flag = '' THEN 1 ELSE 0 END) AS n_cd_flag_vazio,
            SUM(CASE WHEN ds_flag LIKE '%\ufffd%' OR ds_flag LIKE '%?%' THEN 1 ELSE 0 END) AS n_ds_flag_corrompido
        FROM raw_{year}
    """).fetchdf()

    # 2. Codigos de validacao (R5) — 6 poluentes
    flags_df = con.execute(f"""
        SELECT
            ano, uf_efetiva, st_situacao, st_situacao_iqar, cd_flag,
            CASE WHEN ds_flag LIKE '%\ufffd%' OR ds_flag LIKE '%?%' THEN 1 ELSE 0 END AS ds_flag_corrompido,
            COUNT(*) AS n_registros
        FROM raw_{year}
        WHERE cd_normalizado IN {IQAR_POLS}
        GROUP BY 1,2,3,4,5,6
    """).fetchdf()

    # 3. Tabela base dos 6 poluentes para o ano (materializada em memoria DuckDB)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE p6 AS
        SELECT
            ano, uf_efetiva, sg_uf_orig, no_fonte_dados,
            id_estacao, cod_estacao, no_estacao, st_estacao, lat, lon,
            cd_normalizado, dh_medicao, ts,
            DATE_TRUNC('hour', ts) AS ts_hora,
            nu_conc, nu_conc_raw, nu_iqar, st_situacao, cd_flag, ds_flag,
            CASE cd_normalizado
                WHEN 'MP10' THEN 600.0
                WHEN 'MP2,5' THEN 300.0
                WHEN 'O3' THEN 800.0
                WHEN 'CO' THEN 50.0
                WHEN 'NO2' THEN 3750.0
                WHEN 'SO2' THEN 2620.0
            END AS teto_n5
        FROM raw_{year}
        WHERE cd_normalizado IN {IQAR_POLS}
    """)

    # 4. Metricas brutas + R1, R2, R5, R6 por estacao-poluente
    con.execute("""
        CREATE OR REPLACE TEMP TABLE m_raw AS
        SELECT
            ano,
            ANY_VALUE(uf_efetiva) AS uf_efetiva,
            ANY_VALUE(sg_uf_orig) AS sg_uf_orig,
            ANY_VALUE(no_fonte_dados) AS no_fonte_dados,
            id_estacao,
            ANY_VALUE(cod_estacao) AS cod_estacao,
            ANY_VALUE(no_estacao) AS no_estacao,
            ANY_VALUE(st_estacao) AS st_estacao,
            MEDIAN(lat) AS lat,
            MEDIAN(lon) AS lon,
            cd_normalizado,
            COUNT(*) AS n_total,
            SUM(CASE WHEN st_situacao = 'VA' THEN 1 ELSE 0 END) AS n_va,
            SUM(CASE WHEN st_situacao IN ('VU','VR','VE') THEN 1 ELSE 0 END) AS n_v_outros,
            SUM(CASE WHEN st_situacao NOT IN ('VA','VU','VR','VE') THEN 1 ELSE 0 END) AS n_invalidos_sistema,
            SUM(CASE WHEN ts IS NOT NULL AND EXTRACT(MINUTE FROM ts) = 30 THEN 1 ELSE 0 END) AS n_min30,
            SUM(CASE WHEN ts IS NOT NULL AND EXTRACT(MINUTE FROM ts) NOT IN (0, 30) THEN 1 ELSE 0 END) AS n_min_outros,
            -- R1
            SUM(CASE WHEN nu_conc IS NULL THEN 1 ELSE 0 END) AS n_r1_conc_ausente,
            SUM(CASE WHEN st_situacao = 'VA' AND nu_conc IS NULL THEN 1 ELSE 0 END) AS n_r1_va_ausente,
            -- R2
            SUM(CASE WHEN nu_conc IS NOT NULL AND nu_iqar IS NOT NULL AND nu_conc > 0 AND nu_iqar > 0 THEN 1 ELSE 0 END) AS n_pares_conc_iqar_pos,
            SUM(CASE WHEN nu_conc IS NOT NULL AND nu_iqar IS NOT NULL AND nu_conc > 0 AND nu_iqar > 0 AND ABS(nu_conc - nu_iqar) < 1e-6 THEN 1 ELSE 0 END) AS n_conc_eq_iqar,
            -- R5
            SUM(CASE WHEN cd_flag = '' THEN 1 ELSE 0 END) AS n_cd_flag_vazio,
            SUM(CASE WHEN ds_flag LIKE '%\ufffd%' OR ds_flag LIKE '%?%' THEN 1 ELSE 0 END) AS n_ds_flag_corrompido,
            -- R6
            MAX(CASE WHEN sg_uf_orig = '' THEN 1 ELSE 0 END) AS flag_r6_uf_vazia,
            MAX(CASE WHEN lat IS NULL OR lon IS NULL OR lat < -34.0 OR lat > 6.0 OR lon < -74.5 OR lon > -34.0 THEN 1 ELSE 0 END) AS flag_r6_coord_invalida,
            -- R3 stats (apenas VA com concentracao nao nula)
            MEDIAN(CASE WHEN st_situacao = 'VA' THEN nu_conc END) AS mediana_va,
            QUANTILE_CONT(CASE WHEN st_situacao = 'VA' THEN nu_conc END, 0.95) AS p95_va
        FROM p6
        GROUP BY ano, id_estacao, cd_normalizado
    """)

    # 5. R4a (duplicata exata) e R4b (conflito de valor na mesma chave estacao-poluente-dh_medicao)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE m_dup AS
        WITH grp AS (
            SELECT
                id_estacao, cd_normalizado, dh_medicao,
                COUNT(*) AS cnt,
                COUNT(DISTINCT nu_conc) AS n_vals_distintos,
                COUNT(DISTINCT CASE WHEN nu_conc IS NULL THEN 1 END) AS has_null
            FROM p6
            GROUP BY 1,2,3
        )
        SELECT
            id_estacao, cd_normalizado,
            SUM(CASE WHEN cnt > 1 AND n_vals_distintos <= 1 AND (n_vals_distintos = 0 OR has_null = 0) THEN cnt - 1 ELSE 0 END) AS n_r4a_dup_exata_extras,
            SUM(CASE WHEN cnt > 1 AND (n_vals_distintos > 1 OR (n_vals_distintos = 1 AND has_null = 1)) THEN 1 ELSE 0 END) AS n_r4b_chaves_conflito
        FROM grp
        GROUP BY 1,2
    """)

    # 6. Serie horaria deduplicada de registros VA (base para A1, A2, A3 e R7)
    # Conflitos na mesma hora (R4b horario) sao marcados e excluidos em C1/C2
    con.execute("""
        CREATE OR REPLACE TEMP TABLE va_hourly AS
        WITH agg AS (
            SELECT
                id_estacao,
                cd_normalizado,
                ts_hora,
                ANY_VALUE(uf_efetiva) AS uf_efetiva,
                ANY_VALUE(no_estacao) AS no_estacao,
                ANY_VALUE(teto_n5) AS teto_n5,
                COUNT(*) AS cnt_hora,
                COUNT(DISTINCT nu_conc) AS n_vals_hora,
                MIN(nu_conc) AS val_min,
                MAX(nu_conc) AS val_max
            FROM p6
            WHERE st_situacao = 'VA' AND ts_hora IS NOT NULL AND nu_conc IS NOT NULL
            GROUP BY 1,2,3
        ),
        r2_flags AS (
            SELECT
                id_estacao, cd_normalizado,
                CASE WHEN n_pares_conc_iqar_pos >= 24 AND (n_conc_eq_iqar * 1.0 / n_pares_conc_iqar_pos) >= 0.95 THEN 1 ELSE 0 END AS is_r2
            FROM m_raw
        ),
        rec_vals AS (
            -- Valores extremos/atipicos recorrentes (A2c):
            -- valor >= teto_n5 OU (valor inteiro >= 500 em poluente != NO2/SO2/O3, ou >= teto_n5 em qualquer)
            -- com >= 10 ocorrencias exatas na mesma estacao-poluente-ano
            SELECT
                id_estacao, cd_normalizado, val_min AS val_rec,
                COUNT(*) AS n_occ_rec
            FROM agg
            WHERE n_vals_hora = 1
              AND (val_min <= -999.0 OR val_min >= teto_n5)
            GROUP BY 1,2,3
            HAVING COUNT(*) >= 10
        )
        SELECT
            a.id_estacao,
            a.cd_normalizado,
            a.ts_hora,
            a.uf_efetiva,
            a.no_estacao,
            a.teto_n5,
            a.cnt_hora,
            CASE WHEN a.n_vals_hora > 1 THEN 1 ELSE 0 END AS is_conflito_hora,
            CASE WHEN a.n_vals_hora = 1 THEN a.val_min ELSE NULL END AS val,
            r2.is_r2,
            CASE WHEN rv.n_occ_rec IS NOT NULL THEN 1 ELSE 0 END AS is_a2_recorrente
        FROM agg a
        JOIN r2_flags r2 USING (id_estacao, cd_normalizado)
        LEFT JOIN rec_vals rv
          ON a.id_estacao = rv.id_estacao
         AND a.cd_normalizado = rv.cd_normalizado
         AND a.n_vals_hora = 1
         AND a.val_min = rv.val_rec
    """)

    # 7. Catalogo de valores extremos/sentinelas recorrentes marcados como VA (A2 audit trail)
    extremos_df = con.execute(f"""
        SELECT
            {year} AS ano,
            uf_efetiva,
            id_estacao,
            no_estacao,
            cd_normalizado,
            val AS valor_concentracao,
            COUNT(*) AS n_horas_va,
            CASE
                WHEN val <= -999.0 OR val >= 9999.0 THEN 'sentinela_classico'
                WHEN COUNT(*) >= 10 AND val >= teto_n5 THEN 'extremo_recorrente_suspeito'
                ELSE 'extremo_acima_n5'
            END AS categoria_a2
        FROM va_hourly
        WHERE is_conflito_hora = 0 AND is_r2 = 0
          AND (val <= -999.0 OR val >= teto_n5)
        GROUP BY 1,2,3,4,5,6, teto_n5
        HAVING COUNT(*) >= 5 OR val <= -999.0 OR val >= 9999.0
        ORDER BY n_horas_va DESC
    """).fetchdf()

    # 8. Deteccao de sequencias constantes (flatlines A3: 12h, 24h, 48h consecutivas em passo de 1h)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE va_flat AS
        WITH ordered AS (
            SELECT
                id_estacao, cd_normalizado, ts_hora, val, is_conflito_hora, is_r2, teto_n5, is_a2_recorrente,
                LAG(ts_hora) OVER (PARTITION BY id_estacao, cd_normalizado ORDER BY ts_hora) AS prev_ts,
                LAG(val)     OVER (PARTITION BY id_estacao, cd_normalizado ORDER BY ts_hora) AS prev_val
            FROM va_hourly
            WHERE is_conflito_hora = 0 AND val IS NOT NULL
        ),
        runs AS (
            SELECT
                *,
                SUM(CASE
                    WHEN prev_ts IS NOT NULL
                     AND DATE_DIFF('hour', prev_ts, ts_hora) = 1
                     AND prev_val = val
                    THEN 0 ELSE 1
                END) OVER (PARTITION BY id_estacao, cd_normalizado ORDER BY ts_hora ROWS UNBOUNDED PRECEDING) AS run_id
            FROM ordered
        ),
        run_sizes AS (
            SELECT
                id_estacao, cd_normalizado, run_id,
                COUNT(*) AS run_len
            FROM runs
            GROUP BY 1,2,3
        )
        SELECT
            r.id_estacao, r.cd_normalizado, r.ts_hora, r.val, r.is_r2, r.teto_n5, r.is_a2_recorrente,
            s.run_len
        FROM runs r
        JOIN run_sizes s USING (id_estacao, cd_normalizado, run_id)
    """)

    # 9. Agregacao A1, A2, A3 por estacao-poluente
    con.execute("""
        CREATE OR REPLACE TEMP TABLE m_plaus AS
        SELECT
            id_estacao, cd_normalizado,
            COUNT(*) AS n_horas_va_unicas,
            -- A1 negativos
            SUM(CASE WHEN val < 0.0 THEN 1 ELSE 0 END) AS n_a1_neg_total,
            SUM(CASE WHEN val >= -3.0 AND val < 0.0 THEN 1 ELSE 0 END) AS n_a1_entre_m3_e_0,
            SUM(CASE WHEN val < -3.0 THEN 1 ELSE 0 END) AS n_a1_lt_m3,
            SUM(CASE WHEN val < -5.0 THEN 1 ELSE 0 END) AS n_a1_lt_m5,
            SUM(CASE WHEN val < -10.0 THEN 1 ELSE 0 END) AS n_a1_lt_m10,
            -- A2 sentinelas e extremos
            SUM(CASE WHEN val <= -999.0 OR val >= 9999.0 THEN 1 ELSE 0 END) AS n_a2_sentinela_classico,
            SUM(CASE WHEN val >= teto_n5 THEN 1 ELSE 0 END) AS n_a2_acima_teto_n5,
            SUM(CASE WHEN is_a2_recorrente = 1 THEN 1 ELSE 0 END) AS n_a2_recorrente_suspeito,
            -- A3 flatlines (nao-zero vs zero)
            SUM(CASE WHEN run_len >= 12 AND val <> 0 THEN 1 ELSE 0 END) AS n_a3_flat12_nonzero,
            SUM(CASE WHEN run_len >= 24 AND val <> 0 THEN 1 ELSE 0 END) AS n_a3_flat24_nonzero,
            SUM(CASE WHEN run_len >= 48 AND val <> 0 THEN 1 ELSE 0 END) AS n_a3_flat48_nonzero,
            SUM(CASE WHEN run_len >= 12 AND val = 0  THEN 1 ELSE 0 END) AS n_a3_flat12_zero,
            SUM(CASE WHEN run_len >= 24 AND val = 0  THEN 1 ELSE 0 END) AS n_a3_flat24_zero,
            SUM(CASE WHEN run_len >= 48 AND val = 0  THEN 1 ELSE 0 END) AS n_a3_flat48_zero
        FROM va_flat
        GROUP BY 1,2
    """)

    # 10. R7: Representatividade temporal (Quadro 16) nos cenarios C0, C1 e C2
    # Dias por quadrimestre (ano bissexto 2024 tem 121 dias no Q1; demais 120; Q2=123; Q3=122)
    q1_min = 61 if year % 4 == 0 else 60
    q2_min = 62  # ceil(123/2)
    q3_min = 61  # 122/2

    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE m_q16 AS
        WITH flags_h AS (
            SELECT
                id_estacao,
                cd_normalizado,
                CAST(ts_hora AS DATE) AS dt,
                CASE
                    WHEN EXTRACT(MONTH FROM ts_hora) BETWEEN 1 AND 4 THEN 1
                    WHEN EXTRACT(MONTH FROM ts_hora) BETWEEN 5 AND 8 THEN 2
                    ELSE 3
                END AS quad,
                -- C0: todos os VA com concentracao nao nula (sem filtrar conflitos ou R2)
                1 AS ok_c0,
                -- C1: exclui R2 (conc == IQAr) e conflitos na hora
                CASE WHEN is_r2 = 0 THEN 1 ELSE 0 END AS ok_c1,
                -- C2: C1 + exclui A1 (<-3 MP; <0 gases) + A2 (sentinela/recorrente) + A3 (flat24 nonzero)
                CASE
                    WHEN is_r2 = 0
                     AND NOT ((cd_normalizado IN ('MP10','MP2,5') AND val < -3.0) OR (cd_normalizado NOT IN ('MP10','MP2,5') AND val < 0.0))
                     AND NOT (val <= -999.0 OR val >= 9999.0 OR is_a2_recorrente = 1)
                     AND NOT (run_len >= 24 AND val <> 0)
                    THEN 1 ELSE 0
                END AS ok_c2
            FROM va_flat
        ),
        daily AS (
            SELECT
                id_estacao, cd_normalizado, dt, quad,
                CASE WHEN SUM(ok_c0) >= 16 THEN 1 ELSE 0 END AS d_c0,
                CASE WHEN SUM(ok_c1) >= 16 THEN 1 ELSE 0 END AS d_c1,
                CASE WHEN SUM(ok_c2) >= 16 THEN 1 ELSE 0 END AS d_c2
            FROM flags_h
            GROUP BY 1,2,3,4
        )
        SELECT
            id_estacao, cd_normalizado,
            SUM(d_c0) AS dias_validos_c0,
            SUM(CASE WHEN quad = 1 THEN d_c0 ELSE 0 END) AS q1_dias_c0,
            SUM(CASE WHEN quad = 2 THEN d_c0 ELSE 0 END) AS q2_dias_c0,
            SUM(CASE WHEN quad = 3 THEN d_c0 ELSE 0 END) AS q3_dias_c0,
            CASE WHEN SUM(CASE WHEN quad = 1 THEN d_c0 ELSE 0 END) >= {q1_min}
                  AND SUM(CASE WHEN quad = 2 THEN d_c0 ELSE 0 END) >= {q2_min}
                  AND SUM(CASE WHEN quad = 3 THEN d_c0 ELSE 0 END) >= {q3_min}
                 THEN 1 ELSE 0 END AS elegivel_q16_c0,
            SUM(d_c1) AS dias_validos_c1,
            CASE WHEN SUM(CASE WHEN quad = 1 THEN d_c1 ELSE 0 END) >= {q1_min}
                  AND SUM(CASE WHEN quad = 2 THEN d_c1 ELSE 0 END) >= {q2_min}
                  AND SUM(CASE WHEN quad = 3 THEN d_c1 ELSE 0 END) >= {q3_min}
                 THEN 1 ELSE 0 END AS elegivel_q16_c1,
            SUM(d_c2) AS dias_validos_c2,
            CASE WHEN SUM(CASE WHEN quad = 1 THEN d_c2 ELSE 0 END) >= {q1_min}
                  AND SUM(CASE WHEN quad = 2 THEN d_c2 ELSE 0 END) >= {q2_min}
                  AND SUM(CASE WHEN quad = 3 THEN d_c2 ELSE 0 END) >= {q3_min}
                 THEN 1 ELSE 0 END AS elegivel_q16_c2
        FROM daily
        GROUP BY 1,2
    """)

    # 11. Juntar tudo na tabela mestra estacao-poluente-ano
    master_df = con.execute("""
        SELECT
            r.*,
            ROUND(100.0 * r.n_r1_conc_ausente / NULLIF(r.n_total, 0), 2) AS pct_r1_conc_ausente,
            ROUND(100.0 * r.n_conc_eq_iqar / NULLIF(r.n_pares_conc_iqar_pos, 0), 2) AS pct_conc_eq_iqar,
            CASE WHEN r.n_pares_conc_iqar_pos >= 24 AND (r.n_conc_eq_iqar * 1.0 / r.n_pares_conc_iqar_pos) >= 0.95 THEN 1 ELSE 0 END AS flag_r2_conc_igual_iqar,
            CASE WHEN r.cd_normalizado = 'CO' AND r.mediana_va > 20.0 THEN 1 ELSE 0 END AS flag_r3_unidade_suspeita,
            COALESCE(d.n_r4a_dup_exata_extras, 0) AS n_r4a_dup_exata_extras,
            COALESCE(d.n_r4b_chaves_conflito, 0) AS n_r4b_chaves_conflito,
            COALESCE(p.n_horas_va_unicas, 0) AS n_horas_va_unicas,
            COALESCE(p.n_a1_neg_total, 0) AS n_a1_neg_total,
            COALESCE(p.n_a1_entre_m3_e_0, 0) AS n_a1_entre_m3_e_0,
            COALESCE(p.n_a1_lt_m3, 0) AS n_a1_lt_m3,
            COALESCE(p.n_a1_lt_m5, 0) AS n_a1_lt_m5,
            COALESCE(p.n_a1_lt_m10, 0) AS n_a1_lt_m10,
            COALESCE(p.n_a2_sentinela_classico, 0) AS n_a2_sentinela_classico,
            COALESCE(p.n_a2_acima_teto_n5, 0) AS n_a2_acima_teto_n5,
            COALESCE(p.n_a2_recorrente_suspeito, 0) AS n_a2_recorrente_suspeito,
            COALESCE(p.n_a3_flat12_nonzero, 0) AS n_a3_flat12_nonzero,
            COALESCE(p.n_a3_flat24_nonzero, 0) AS n_a3_flat24_nonzero,
            COALESCE(p.n_a3_flat48_nonzero, 0) AS n_a3_flat48_nonzero,
            COALESCE(p.n_a3_flat12_zero, 0) AS n_a3_flat12_zero,
            COALESCE(p.n_a3_flat24_zero, 0) AS n_a3_flat24_zero,
            COALESCE(p.n_a3_flat48_zero, 0) AS n_a3_flat48_zero,
            COALESCE(q.dias_validos_c0, 0) AS dias_validos_c0,
            COALESCE(q.q1_dias_c0, 0) AS q1_dias_c0,
            COALESCE(q.q2_dias_c0, 0) AS q2_dias_c0,
            COALESCE(q.q3_dias_c0, 0) AS q3_dias_c0,
            COALESCE(q.elegivel_q16_c0, 0) AS elegivel_q16_c0,
            COALESCE(q.dias_validos_c1, 0) AS dias_validos_c1,
            COALESCE(q.elegivel_q16_c1, 0) AS elegivel_q16_c1,
            COALESCE(q.dias_validos_c2, 0) AS dias_validos_c2,
            COALESCE(q.elegivel_q16_c2, 0) AS elegivel_q16_c2
        FROM m_raw r
        LEFT JOIN m_dup d USING (id_estacao, cd_normalizado)
        LEFT JOIN m_plaus p USING (id_estacao, cd_normalizado)
        LEFT JOIN m_q16 q USING (id_estacao, cd_normalizado)
        ORDER BY r.uf_efetiva, r.cd_normalizado, r.id_estacao
    """).fetchdf()

    return inv, flags_df, master_df, extremos_df


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    con = duckdb.connect()

    inv_list, flags_list, master_list, ext_list = [], [], [], []
    for y in YEARS:
        print(f"[Módulo 1] Processando {y}...", flush=True)
        inv, flg, mst, ext = process_year(con, y)
        inv_list.append(inv)
        flags_list.append(flg)
        master_list.append(mst)
        ext_list.append(ext)
        print(
            f"  -> {y}: {len(mst)} séries estação-poluente | "
            f"Q16 C0={mst['elegivel_q16_c0'].sum()} | "
            f"C1={mst['elegivel_q16_c1'].sum()} | "
            f"C2={mst['elegivel_q16_c2'].sum()}",
            flush=True,
        )

    inv_all = pd.concat(inv_list, ignore_index=True)
    flags_all = pd.concat(flags_list, ignore_index=True)
    master_all = pd.concat(master_list, ignore_index=True)
    ext_all = pd.concat(ext_list, ignore_index=True)

    # Checar divergencia de coordenadas entre anos para o mesmo id_estacao (R6)
    coord_span = (
        master_all.groupby("id_estacao", as_index=False)
        .agg(
            uf_efetiva=("uf_efetiva", "first"),
            no_estacao=("no_estacao", "first"),
            no_fonte_dados=("no_fonte_dados", "first"),
            n_anos=("ano", "nunique"),
            lat_min=("lat", "min"),
            lat_max=("lat", "max"),
            lon_min=("lon", "min"),
            lon_max=("lon", "max"),
            teve_uf_vazia=("flag_r6_uf_vazia", "max"),
            teve_coord_invalida=("flag_r6_coord_invalida", "max"),
        )
    )
    coord_span["delta_lat"] = (coord_span["lat_max"] - coord_span["lat_min"]).fillna(0).round(6)
    coord_span["delta_lon"] = (coord_span["lon_max"] - coord_span["lon_min"]).fillna(0).round(6)
    coord_span["flag_r6_coord_divergente_anos"] = (
        (coord_span["delta_lat"] > 0.001) | (coord_span["delta_lon"] > 0.001)
    ).astype(int)

    master_all = master_all.merge(
        coord_span[["id_estacao", "flag_r6_coord_divergente_anos"]],
        on="id_estacao",
        how="left",
    )

    meta_incons = coord_span[
        (coord_span["teve_uf_vazia"] == 1)
        | (coord_span["teve_coord_invalida"] == 1)
        | (coord_span["flag_r6_coord_divergente_anos"] == 1)
    ].sort_values(["uf_efetiva", "id_estacao"])

    # Resumo por UF x poluente x ano
    uf_pol = (
        master_all.groupby(["ano", "uf_efetiva", "cd_normalizado"], as_index=False)
        .agg(
            n_estacoes=("id_estacao", "nunique"),
            n_total=("n_total", "sum"),
            n_va=("n_va", "sum"),
            n_horas_va_unicas=("n_horas_va_unicas", "sum"),
            n_r1_conc_ausente=("n_r1_conc_ausente", "sum"),
            n_est_r2_conc_igual_iqar=("flag_r2_conc_igual_iqar", "sum"),
            n_est_r3_unid_suspeita=("flag_r3_unidade_suspeita", "sum"),
            n_r4a_dup_exata=("n_r4a_dup_exata_extras", "sum"),
            n_r4b_conflito=("n_r4b_chaves_conflito", "sum"),
            n_a1_neg_total=("n_a1_neg_total", "sum"),
            n_a1_entre_m3_e_0=("n_a1_entre_m3_e_0", "sum"),
            n_a1_lt_m3=("n_a1_lt_m3", "sum"),
            n_a2_sentinela=("n_a2_sentinela_classico", "sum"),
            n_a2_acima_n5=("n_a2_acima_teto_n5", "sum"),
            n_a2_recorrente=("n_a2_recorrente_suspeito", "sum"),
            n_a3_flat24_nonzero=("n_a3_flat24_nonzero", "sum"),
            n_a3_flat24_zero=("n_a3_flat24_zero", "sum"),
            n_q16_c0=("elegivel_q16_c0", "sum"),
            n_q16_c1=("elegivel_q16_c1", "sum"),
            n_q16_c2=("elegivel_q16_c2", "sum"),
        )
    )
    uf_pol["pct_r1_ausente"] = (100.0 * uf_pol["n_r1_conc_ausente"] / uf_pol["n_total"].replace(0, float("nan"))).round(2)
    uf_pol["pct_a3_flat24_nonzero"] = (100.0 * uf_pol["n_a3_flat24_nonzero"] / uf_pol["n_horas_va_unicas"].replace(0, float("nan"))).round(2)

    # Sensibilidade nacional A1 (negativos) e A3 (flatlines) por poluente e ano
    sens = (
        master_all.groupby(["ano", "cd_normalizado"], as_index=False)
        .agg(
            n_horas_va_unicas=("n_horas_va_unicas", "sum"),
            a1_lt_0=("n_a1_neg_total", "sum"),
            a1_entre_m3_0=("n_a1_entre_m3_e_0", "sum"),
            a1_lt_m3=("n_a1_lt_m3", "sum"),
            a1_lt_m5=("n_a1_lt_m5", "sum"),
            a1_lt_m10=("n_a1_lt_m10", "sum"),
            a3_flat12_nz=("n_a3_flat12_nonzero", "sum"),
            a3_flat24_nz=("n_a3_flat24_nonzero", "sum"),
            a3_flat48_nz=("n_a3_flat48_nonzero", "sum"),
            a3_flat12_z=("n_a3_flat12_zero", "sum"),
            a3_flat24_z=("n_a3_flat24_zero", "sum"),
            a3_flat48_z=("n_a3_flat48_zero", "sum"),
        )
    )
    for col in ["a1_lt_0", "a1_lt_m3", "a1_lt_m5", "a1_lt_m10", "a3_flat12_nz", "a3_flat24_nz", "a3_flat48_nz"]:
        sens[f"pct_{col}"] = (100.0 * sens[col] / sens["n_horas_va_unicas"].replace(0, float("nan"))).round(3)

    # Salvar CSVs
    inv_all.to_csv(os.path.join(OUT_DIR, "01_inventario_geral_ano.csv"), index=False)
    master_all.to_csv(os.path.join(OUT_DIR, "02_auditoria_estacao_poluente_ano.csv"), index=False)
    uf_pol.to_csv(os.path.join(OUT_DIR, "03_resumo_uf_poluente_ano.csv"), index=False)
    flags_all.to_csv(os.path.join(OUT_DIR, "04_resumo_codigos_validacao.csv"), index=False)
    meta_incons.to_csv(os.path.join(OUT_DIR, "05_inconsistencias_metadados_estacoes.csv"), index=False)
    ext_all.to_csv(os.path.join(OUT_DIR, "06_valores_extremos_recorrentes.csv"), index=False)
    sens.to_csv(os.path.join(OUT_DIR, "07_sensibilidade_negativos_e_flatlines.csv"), index=False)

    # Gerar relatorio Markdown executivo
    tot_linhas = int(inv_all["n_linhas_total"].sum())
    tot_6pol = int(inv_all["n_linhas_6pol"].sum())
    tot_series = len(master_all)
    tot_q16_c0 = int(master_all["elegivel_q16_c0"].sum())
    tot_q16_c1 = int(master_all["elegivel_q16_c1"].sum())
    tot_q16_c2 = int(master_all["elegivel_q16_c2"].sum())

    md = [
        "# Relatório do Módulo 1 — Auditoria de Integridade, Consistência e Representatividade (MonitorAr 2022–2025)",
        "",
        f"- **Total de registros auditados (todos os parâmetros):** {tot_linhas:,}".replace(",", "."),
        f"- **Registros nos 6 poluentes do IQAr (MP10, MP2,5, O3, CO, NO2, SO2):** {tot_6pol:,}".replace(",", "."),
        f"- **Séries estação × poluente × ano avaliadas:** {tot_series:,}".replace(",", "."),
        f"- **Séries elegíveis pelo Quadro 16 (Guia Técnico 2026):** C0 = {tot_q16_c0} | C1 = {tot_q16_c1} | C2 = {tot_q16_c2}",
        f"- **Estações com inconsistência de metadados (R6):** {len(meta_incons)} (UF vazia em 2022–2023, coordenadas inválidas ou divergentes entre anos)",
        "",
        "## 1. Inventário geral por ano",
        "",
        inv_all.to_markdown(index=False),
        "",
        "## 2. Elegibilidade Quadro 16 por poluente e ano (C0 vs. C1 vs. C2)",
        "",
        master_all.groupby(["ano", "cd_normalizado"], as_index=False)
        .agg(
            series=("id_estacao", "count"),
            r2_conc_eq_iqar=("flag_r2_conc_igual_iqar", "sum"),
            q16_c0=("elegivel_q16_c0", "sum"),
            q16_c1=("elegivel_q16_c1", "sum"),
            q16_c2=("elegivel_q16_c2", "sum"),
        )
        .to_markdown(index=False),
        "",
        "## 3. Sensibilidade de negativos (A1) e sequências constantes não nulas (A3) — acumulado 2022–2025",
        "",
        sens.groupby("cd_normalizado", as_index=False)[
            ["n_horas_va_unicas", "a1_lt_0", "a1_entre_m3_0", "a1_lt_m3", "a1_lt_m5", "a1_lt_m10", "a3_flat12_nz", "a3_flat24_nz", "a3_flat48_nz"]
        ]
        .sum()
        .to_markdown(index=False),
    ]
    with open(os.path.join(OUT_DIR, "RELATORIO_MODULO_01.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    print("MODULO_01_CONCLUIDO:", OUT_DIR, flush=True)


if __name__ == "__main__":
    main()
