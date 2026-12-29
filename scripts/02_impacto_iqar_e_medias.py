#!/usr/bin/env python3
"""
02_impacto_iqar_e_medias.py
Módulo 2 (Objetivo 2 / Artigo 2) — Reprodutibilidade do IQAr divulgado à população,
mudanças de faixa de risco à saúde (N1–N5) e impacto das não conformidades sobre
as médias regulatórias (anuais para MP10, MP2,5, NO2, SO2; 8 h para O3 e CO)
nos cenários C0, C1 e C2 (MonitorAr 2022–2025).

Segue estritamente 02_documentacao/REGRAS_CONGELADAS_v1.md, sem imputação de lacunas.
"""

import glob
import os
import zipfile
import duckdb
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "01_dados_brutos")
OUT_DIR = os.path.join(BASE_DIR, "04_resultados", "modulo_02_iqar_medias")
TMP_CSV = "/tmp/monitorar_csv"

YEARS = [2022, 2023, 2024, 2025]
IQAR_POLS = ("MP10", "MP2,5", "O3", "CO", "NO2", "SO2")
ANNUAL_POLS = {"MP10", "MP2,5", "NO2", "SO2"}

# Tabelas oficiais do IQAr: lista de tuplas (C_ini, C_fin, I_ini, I_fin)
# Faixas N1 (0-40), N2 (41-80), N3 (81-120), N4 (121-200), N5 (201-400)
# Guia Técnico 2020 (vigente em 2022–2025)
BREAKPOINTS_2020 = {
    "MP10":  [(0, 50, 0, 40), (50, 100, 40, 80), (100, 150, 80, 120), (150, 250, 120, 200), (250, 600, 200, 400)],
    "MP2,5": [(0, 25, 0, 40), (25, 50, 40, 80), (50, 75, 80, 120), (75, 125, 120, 200), (125, 300, 200, 400)],
    "O3":    [(0, 100, 0, 40), (100, 130, 40, 80), (130, 160, 80, 120), (160, 200, 120, 200), (200, 800, 200, 400)],
    "CO":    [(0, 9, 0, 40), (9, 11, 40, 80), (11, 13, 80, 120), (13, 15, 120, 200), (15, 50, 200, 400)],
    "NO2":   [(0, 200, 0, 40), (200, 240, 40, 80), (240, 320, 80, 120), (320, 1130, 120, 200), (1130, 3750, 200, 400)],
    "SO2":   [(0, 20, 0, 40), (20, 40, 40, 80), (40, 365, 80, 120), (365, 800, 120, 200), (800, 2620, 200, 400)],
}

# CONAMA 506/2024 Anexo II + Guia Técnico 2026 Quadro 17 (obrigatória a partir de 01/01/2026)
BREAKPOINTS_2026 = {
    "MP10":  [(0, 45, 0, 40), (45, 100, 40, 80), (100, 150, 80, 120), (150, 250, 120, 200), (250, 600, 200, 400)],
    "MP2,5": [(0, 15, 0, 40), (15, 50, 40, 80), (50, 75, 80, 120), (75, 125, 120, 200), (125, 300, 200, 400)],
    "O3":    [(0, 100, 0, 40), (100, 130, 40, 80), (130, 160, 80, 120), (160, 200, 120, 200), (200, 800, 200, 400)],
    "CO":    [(0, 9, 0, 40), (9, 11, 40, 80), (11, 13, 80, 120), (13, 15, 120, 200), (15, 50, 200, 400)],
    "NO2":   [(0, 200, 0, 40), (200, 240, 40, 80), (240, 320, 80, 120), (320, 1130, 120, 200), (1130, 3750, 200, 400)],
    "SO2":   [(0, 40, 0, 40), (40, 50, 40, 80), (50, 125, 80, 120), (125, 800, 120, 200), (800, 2620, 200, 400)],
}

# Padrões CONAMA 506/2024 Anexo I (PI-1: até 2024; PI-2: a partir de 2025; PF: final)
CONAMA_506_ANUAL = {
    "MP10":  {"PI1": 40.0, "PI2": 35.0, "PF": 15.0},
    "MP2,5": {"PI1": 20.0, "PI2": 17.0, "PF": 5.0},
    "NO2":   {"PI1": 60.0, "PI2": 50.0, "PF": 10.0},
    "SO2":   {"PI1": 40.0, "PI2": 30.0, "PF": 20.0},
}
CONAMA_506_CURTO = {
    "MP10":  {"PI1": 120.0, "PI2": 100.0, "PF": 45.0},
    "MP2,5": {"PI1": 60.0,  "PI2": 50.0,  "PF": 15.0},
    "O3":    {"PI1": 140.0, "PI2": 130.0, "PF": 100.0},
    "CO":    {"PI1": 9.0,   "PI2": 9.0,   "PF": 9.0},
    "NO2":   {"PI1": 260.0, "PI2": 240.0, "PF": 200.0},
    "SO2":   {"PI1": 125.0, "PI2": 50.0,  "PF": 40.0},
}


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


def calc_iqar_vec(conc_arr: np.ndarray, pol: str, table: dict) -> np.ndarray:
    """Calcula IQAr vetorizado aplicando arredondamento oficial do Guia 2026 (p. 62) antes da interpolação."""
    c = np.asarray(conc_arr, dtype=float)
    out = np.full_like(c, np.nan, dtype=float)
    valid = np.isfinite(c) & (c >= 0.0)
    if not np.any(valid):
        return out

    # Arredondamento oficial (round half to even = numpy.round): CO 1 decimal, demais inteiros
    cv = np.round(c[valid], 1) if pol == "CO" else np.round(c[valid], 0)
    res = np.full_like(cv, np.nan, dtype=float)
    bps = table[pol]
    for idx, (c_ini, c_fin, i_ini, i_fin) in enumerate(bps):
        if idx == 0:
            mask = (cv >= c_ini) & (cv <= c_fin)
        else:
            mask = (cv > c_ini) & (cv <= c_fin)
        if np.any(mask):
            res[mask] = i_ini + ((i_fin - i_ini) / (c_fin - c_ini)) * (cv[mask] - c_ini)
    # Acima do teto N5 -> extrapola linearmente na ultima faixa (pratica padrao de calculo)
    above = cv > bps[-1][1]
    if np.any(above):
        c_ini, c_fin, i_ini, i_fin = bps[-1]
        res[above] = i_ini + ((i_fin - i_ini) / (c_fin - c_ini)) * (cv[above] - c_ini)

    out[valid] = res
    return out


def iqar_band_vec(iqar_arr: np.ndarray) -> np.ndarray:
    """Classifica IQAr em faixas N1=1 (0-40), N2=2 (41-80), N3=3 (81-120), N4=4 (121-200), N5=5 (>200). 0=NaN."""
    v = np.asarray(iqar_arr, dtype=float)
    b = np.zeros(len(v), dtype=np.int8)
    valid = np.isfinite(v) & (v >= 0.0)
    if not np.any(valid):
        return b
    vr = np.round(v[valid], 0)
    bv = np.where(vr <= 40, 1,
         np.where(vr <= 80, 2,
         np.where(vr <= 120, 3,
         np.where(vr <= 200, 4, 5)))).astype(np.int8)
    b[valid] = bv
    return b


def rolling_conc_for_iqar(ts_index: pd.DatetimeIndex, vals: np.ndarray, pol: str) -> np.ndarray:
    """Calcula a concentracao na janela movel oficial do IQAr (1h NO2, 8h>=6 O3/CO, 24h>=16 MP/SO2)."""
    s = pd.Series(vals, index=ts_index)
    if pol == "NO2":
        return s.to_numpy(dtype=float)
    elif pol in ("O3", "CO"):
        return s.rolling("8h", min_periods=6).mean().to_numpy(dtype=float)
    else:
        return s.rolling("24h", min_periods=16).mean().to_numpy(dtype=float)


def compute_regulatory_metrics(df_s: pd.DataFrame, val_col: str, pol: str, year: int):
    """Calcula metricas diarias, elegibilidade Quadro 16, media anual (4 poluentes) e ultrapassagens CONAMA 506."""
    q1_min = 61 if year % 4 == 0 else 60
    q2_min = 62
    q3_min = 61

    sub = df_s[["ts_hora", val_col]].dropna(subset=[val_col]).copy()
    if sub.empty:
        return {
            "dias_validos": 0, "elegivel_q16": 0,
            "media_anual": np.nan, "max_metrica_curto": np.nan, "p98_metrica_curto": np.nan,
            "ultrap_curto_vig": 0, "ultrap_curto_pf": 0,
        }

    sub = sub.sort_values("ts_hora")
    sub["dt"] = sub["ts_hora"].dt.date
    sub["quad"] = np.where(sub["ts_hora"].dt.month <= 4, 1, np.where(sub["ts_hora"].dt.month <= 8, 2, 3))

    if pol in ("O3", "CO"):
        # Media movel 8h (>=6h) e depois maxima diaria nos dias com >=16 horas validas
        s_idx = pd.Series(sub[val_col].to_numpy(dtype=float), index=sub["ts_hora"])
        sub["mm8"] = s_idx.rolling("8h", min_periods=6).mean().to_numpy()
        daily = sub.groupby(["dt", "quad"], as_index=False).agg(
            n_h=(val_col, "count"),
            metrica_dia=("mm8", "max"),
        )
    elif pol == "NO2":
        daily = sub.groupby(["dt", "quad"], as_index=False).agg(
            n_h=(val_col, "count"),
            metrica_dia=(val_col, "max"),
            media_dia=(val_col, "mean"),
        )
    else:
        daily = sub.groupby(["dt", "quad"], as_index=False).agg(
            n_h=(val_col, "count"),
            metrica_dia=(val_col, "mean"),
        )
        daily["media_dia"] = daily["metrica_dia"]

    daily_valid = daily[daily["n_h"] >= 16].dropna(subset=["metrica_dia"])
    n_dias = len(daily_valid)
    q1 = int((daily_valid["quad"] == 1).sum())
    q2 = int((daily_valid["quad"] == 2).sum())
    q3 = int((daily_valid["quad"] == 3).sum())
    eleg = int(q1 >= q1_min and q2 >= q2_min and q3 >= q3_min)

    lim_vig = CONAMA_506_CURTO[pol]["PI2" if year >= 2025 else "PI1"]
    lim_pf = CONAMA_506_CURTO[pol]["PF"]

    media_anual = float(daily_valid["media_dia"].mean()) if (pol in ANNUAL_POLS and n_dias > 0) else np.nan
    max_curto = float(daily_valid["metrica_dia"].max()) if n_dias > 0 else np.nan
    p98_curto = float(np.percentile(daily_valid["metrica_dia"], 98)) if n_dias > 0 else np.nan
    ultrap_vig = int((daily_valid["metrica_dia"] > lim_vig).sum()) if n_dias > 0 else 0
    ultrap_pf = int((daily_valid["metrica_dia"] > lim_pf).sum()) if n_dias > 0 else 0

    return {
        "dias_validos": n_dias,
        "elegivel_q16": eleg,
        "media_anual": media_anual,
        "max_metrica_curto": max_curto,
        "p98_metrica_curto": p98_curto,
        "ultrap_curto_vig": ultrap_vig,
        "ultrap_curto_pf": ultrap_pf,
    }


def process_year(con: duckdb.DuckDBPyConnection, year: int):
    csv_path = ensure_extracted(year)
    cols = con.read_csv(csv_path, all_varchar=True, sample_size=10000).columns
    sit_col = "st_situacao_item" if "st_situacao_item" in cols else "st_situacao"

    # Carrega apenas as colunas essenciais dos 6 poluentes ja pre-classificados em DuckDB (muito rapido)
    df = con.execute(f"""
        WITH base AS (
            SELECT
                CASE
                    WHEN TRIM(COALESCE(sg_uf, '')) <> '' THEN TRIM(sg_uf)
                    WHEN no_fonte_dados ILIKE '%Espírito Santo%' OR no_fonte_dados ILIKE '%IEMA%' THEN 'ES'
                    ELSE 'SEM_UF'
                END AS uf_efetiva,
                TRIM(id_estacao) AS id_estacao,
                TRIM(no_estacao) AS no_estacao,
                TRIM(cd_normalizado) AS pol,
                DATE_TRUNC('hour', TRY_CAST(SUBSTR(TRIM(dh_medicao), 1, 19) AS TIMESTAMP)) AS ts_hora,
                TRY_CAST(REPLACE(NULLIF(TRIM(nu_concentracao), ''), ',', '.') AS DOUBLE) AS conc,
                TRY_CAST(REPLACE(NULLIF(TRIM(nu_iqar), ''), ',', '.') AS DOUBLE) AS iqar_pub,
                TRIM(COALESCE("{sit_col}", '')) AS st_sit,
                TRIM(COALESCE(st_situacao_iqar, '')) AS st_iqar,
                CASE TRIM(cd_normalizado)
                    WHEN 'MP10' THEN 600.0
                    WHEN 'MP2,5' THEN 300.0
                    WHEN 'O3' THEN 800.0
                    WHEN 'CO' THEN 50.0
                    WHEN 'NO2' THEN 3750.0
                    WHEN 'SO2' THEN 2620.0
                END AS teto_n5
            FROM read_csv('{csv_path}', all_varchar=True)
            WHERE TRIM(cd_normalizado) IN {IQAR_POLS}
        ),
        r2_tbl AS (
            SELECT
                id_estacao, pol,
                CASE
                    WHEN SUM(CASE WHEN conc IS NOT NULL AND iqar_pub IS NOT NULL AND conc > 0 AND iqar_pub > 0 THEN 1 ELSE 0 END) >= 24
                     AND SUM(CASE WHEN conc IS NOT NULL AND iqar_pub IS NOT NULL AND conc > 0 AND iqar_pub > 0 AND ABS(conc - iqar_pub) < 1e-6 THEN 1 ELSE 0 END) * 1.0
                         / NULLIF(SUM(CASE WHEN conc IS NOT NULL AND iqar_pub IS NOT NULL AND conc > 0 AND iqar_pub > 0 THEN 1 ELSE 0 END), 0) >= 0.95
                    THEN 1 ELSE 0
                END AS is_r2
            FROM base
            GROUP BY 1,2
        ),
        rec_tbl AS (
            SELECT id_estacao, pol, conc AS val_rec
            FROM base
            WHERE st_sit = 'VA' AND conc IS NOT NULL AND (conc <= -999.0 OR conc >= teto_n5)
            GROUP BY 1,2,3
            HAVING COUNT(*) >= 10
        ),
        va_ord AS (
            SELECT
                b.*,
                r2.is_r2,
                CASE WHEN rc.val_rec IS NOT NULL THEN 1 ELSE 0 END AS is_a2_rec,
                LAG(ts_hora) OVER (PARTITION BY b.id_estacao, b.pol ORDER BY ts_hora) AS prev_ts,
                LAG(conc)    OVER (PARTITION BY b.id_estacao, b.pol ORDER BY ts_hora) AS prev_conc
            FROM base b
            JOIN r2_tbl r2 USING (id_estacao, pol)
            LEFT JOIN rec_tbl rc ON b.id_estacao = rc.id_estacao AND b.pol = rc.pol AND b.conc = rc.val_rec AND b.st_sit = 'VA'
            WHERE b.ts_hora IS NOT NULL
              AND (b.st_sit = 'VA' OR b.st_iqar = 'VA')
        ),
        runs AS (
            SELECT
                *,
                SUM(CASE
                    WHEN st_sit = 'VA' AND prev_ts IS NOT NULL
                     AND DATE_DIFF('hour', prev_ts, ts_hora) = 1
                     AND prev_conc = conc AND conc IS NOT NULL
                    THEN 0 ELSE 1
                END) OVER (PARTITION BY id_estacao, pol ORDER BY ts_hora ROWS UNBOUNDED PRECEDING) AS run_id
            FROM va_ord
        ),
        run_len AS (
            SELECT id_estacao, pol, run_id, COUNT(*) AS rlen
            FROM runs
            WHERE st_sit = 'VA' AND conc IS NOT NULL
            GROUP BY 1,2,3
        )
        SELECT
            r.uf_efetiva, r.id_estacao, r.no_estacao, r.pol, r.ts_hora,
            CASE WHEN r.st_sit = 'VA' THEN r.conc ELSE NULL END AS conc_c0,
            CASE WHEN r.st_sit = 'VA' AND r.is_r2 = 0 THEN r.conc ELSE NULL END AS conc_c1,
            CASE
                WHEN r.st_sit = 'VA' AND r.is_r2 = 0 AND r.conc IS NOT NULL
                 AND NOT ((r.pol IN ('MP10','MP2,5') AND r.conc < -3.0) OR (r.pol NOT IN ('MP10','MP2,5') AND r.conc < 0.0))
                 AND NOT (r.conc <= -999.0 OR r.conc >= 9999.0 OR r.is_a2_rec = 1)
                 AND NOT (COALESCE(rl.rlen, 0) >= 24 AND r.conc <> 0)
                THEN r.conc ELSE NULL
            END AS conc_c2,
            CASE WHEN r.st_iqar = 'VA' THEN r.iqar_pub ELSE NULL END AS iqar_pub,
            r.is_r2
        FROM runs r
        LEFT JOIN run_len rl USING (id_estacao, pol, run_id)
        ORDER BY r.uf_efetiva, r.pol, r.id_estacao, r.ts_hora
    """).fetchdf()

    iqar_rows = []
    reg_rows = []
    band_transitions = []

    for (uf, pol, id_est), g in df.groupby(["uf_efetiva", "pol", "id_estacao"], sort=False):
        no_est = g["no_estacao"].iloc[0]
        is_r2 = int(g["is_r2"].iloc[0])
        g = g.sort_values("ts_hora")
        # Garantir unicidade horaria caso haja 2 linhas (e.g., VA + outro)
        if g["ts_hora"].duplicated().any():
            g = g.groupby("ts_hora", as_index=False).first()

        ts_idx = pd.DatetimeIndex(g["ts_hora"])
        iqar_pub = g["iqar_pub"].to_numpy(dtype=float)
        c0_vals = g["conc_c0"].to_numpy(dtype=float)
        c2_vals = g["conc_c2"].to_numpy(dtype=float)

        # Janela movel IQAr em C0 e C2
        cwin_c0 = rolling_conc_for_iqar(ts_idx, c0_vals, pol)
        cwin_c2 = rolling_conc_for_iqar(ts_idx, c2_vals, pol)

        iq_c0_20 = calc_iqar_vec(cwin_c0, pol, BREAKPOINTS_2020)
        iq_c0_26 = calc_iqar_vec(cwin_c0, pol, BREAKPOINTS_2026)
        iq_c2_20 = calc_iqar_vec(cwin_c2, pol, BREAKPOINTS_2020)

        n_pub = int(np.isfinite(iqar_pub).sum())
        mask_c0 = np.isfinite(iqar_pub) & np.isfinite(iq_c0_20)
        n_comp_c0 = int(mask_c0.sum())

        b_pub = iqar_band_vec(iqar_pub)
        b_c0 = iqar_band_vec(iq_c0_20)
        b_c2 = iqar_band_vec(iq_c2_20)

        if n_comp_c0 > 0:
            diff_c0_20 = np.abs(iq_c0_20[mask_c0] - iqar_pub[mask_c0])
            diff_c0_26 = np.abs(iq_c0_26[mask_c0] - iqar_pub[mask_c0])
            exact_20 = int((diff_c0_20 <= 0.05).sum())
            tol1_20 = int((diff_c0_20 <= 1.0).sum())
            tol1_26 = int((diff_c0_26 <= 1.0).sum())
            mae_20 = float(np.mean(diff_c0_20))
            med_ae_20 = float(np.median(diff_c0_20))
            bp_c0 = b_pub[mask_c0]
            bc_c0 = b_c0[mask_c0]
            band_eq_c0 = int((bp_c0 == bc_c0).sum())
            band_diff_c0 = int((bp_c0 != bc_c0).sum())
            pub_over_c0 = int((bp_c0 > bc_c0).sum())
            pub_under_c0 = int((bp_c0 < bc_c0).sum())
        else:
            exact_20 = tol1_20 = tol1_26 = band_eq_c0 = band_diff_c0 = pub_over_c0 = pub_under_c0 = 0
            mae_20 = med_ae_20 = np.nan

        # Comparacao IQAr publicado vs IQAr recalculado apos depuracao completa (C2)
        mask_c2 = np.isfinite(iqar_pub) & np.isfinite(iq_c2_20)
        n_comp_c2 = int(mask_c2.sum())
        # Tambem contar horas com IQAr publicado onde C2 INVALIDOU a janela (nao ha mais base valida!)
        n_pub_sem_base_c2 = int((np.isfinite(iqar_pub) & (~np.isfinite(iq_c2_20))).sum())

        if n_comp_c2 > 0:
            bp_c2 = b_pub[mask_c2]
            bc_c2 = b_c2[mask_c2]
            band_diff_c2 = int((bp_c2 != bc_c2).sum())
            pub_over_c2 = int((bp_c2 > bc_c2).sum())
            pub_under_c2 = int((bp_c2 < bc_c2).sum())
            # Registrar matriz de transicao (apenas onde houve diferenca ou resumo por faixa)
            for f_pub in range(1, 6):
                m_fp = (bp_c2 == f_pub)
                if not np.any(m_fp):
                    continue
                for f_c2 in range(1, 6):
                    cnt_t = int((m_fp & (bc_c2 == f_c2)).sum())
                    if cnt_t > 0:
                        band_transitions.append((year, uf, pol, f_pub, f_c2, cnt_t))
        else:
            band_diff_c2 = pub_over_c2 = pub_under_c2 = 0

        iqar_rows.append({
            "ano": year, "uf_efetiva": uf, "id_estacao": id_est, "no_estacao": no_est,
            "cd_normalizado": pol, "flag_r2_conc_igual_iqar": is_r2,
            "n_horas_iqar_pub": n_pub,
            "n_horas_comp_c0": n_comp_c0,
            "n_exato_g2020_c0": exact_20,
            "n_tol1_g2020_c0": tol1_20,
            "n_tol1_g2026_c0": tol1_26,
            "pct_tol1_g2020_c0": round(100.0 * tol1_20 / n_comp_c0, 2) if n_comp_c0 else np.nan,
            "pct_tol1_g2026_c0": round(100.0 * tol1_26 / n_comp_c0, 2) if n_comp_c0 else np.nan,
            "mae_g2020_c0": round(mae_20, 3) if np.isfinite(mae_20) else np.nan,
            "med_ae_g2020_c0": round(med_ae_20, 3) if np.isfinite(med_ae_20) else np.nan,
            "n_faixa_diff_c0": band_diff_c0,
            "n_pub_superestima_faixa_c0": pub_over_c0,
            "n_pub_subestima_faixa_c0": pub_under_c0,
            "n_horas_comp_c2": n_comp_c2,
            "n_pub_sem_base_c2": n_pub_sem_base_c2,
            "n_faixa_diff_c2": band_diff_c2,
            "n_pub_superestima_faixa_c2": pub_over_c2,
            "n_pub_subestima_faixa_c2": pub_under_c2,
        })

        # Metricas regulatorias C0 vs C1 vs C2
        m0 = compute_regulatory_metrics(g, "conc_c0", pol, year)
        m1 = compute_regulatory_metrics(g, "conc_c1", pol, year)
        m2 = compute_regulatory_metrics(g, "conc_c2", pol, year)

        delta_anual = (m2["media_anual"] - m0["media_anual"]) if (np.isfinite(m0["media_anual"]) and np.isfinite(m2["media_anual"])) else np.nan
        delta_anual_pct = (100.0 * delta_anual / m0["media_anual"]) if (np.isfinite(delta_anual) and m0["media_anual"] != 0) else np.nan

        # Enquadramento anual CONAMA 506 (PI vigente e PF) apenas para os 4 poluentes anuais
        muda_enq_vig = 0
        muda_enq_pf = 0
        if pol in ANNUAL_POLS and m0["elegivel_q16"] == 1 and m2["elegivel_q16"] == 1 and np.isfinite(m0["media_anual"]) and np.isfinite(m2["media_anual"]):
            lim_a_vig = CONAMA_506_ANUAL[pol]["PI2" if year >= 2025 else "PI1"]
            lim_a_pf = CONAMA_506_ANUAL[pol]["PF"]
            muda_enq_vig = int((m0["media_anual"] > lim_a_vig) != (m2["media_anual"] > lim_a_vig))
            muda_enq_pf = int((m0["media_anual"] > lim_a_pf) != (m2["media_anual"] > lim_a_pf))

        reg_rows.append({
            "ano": year, "uf_efetiva": uf, "id_estacao": id_est, "no_estacao": no_est,
            "cd_normalizado": pol, "flag_r2_conc_igual_iqar": is_r2,
            "dias_c0": m0["dias_validos"], "q16_c0": m0["elegivel_q16"],
            "dias_c1": m1["dias_validos"], "q16_c1": m1["elegivel_q16"],
            "dias_c2": m2["dias_validos"], "q16_c2": m2["elegivel_q16"],
            "media_anual_c0": round(m0["media_anual"], 3) if np.isfinite(m0["media_anual"]) else np.nan,
            "media_anual_c1": round(m1["media_anual"], 3) if np.isfinite(m1["media_anual"]) else np.nan,
            "media_anual_c2": round(m2["media_anual"], 3) if np.isfinite(m2["media_anual"]) else np.nan,
            "delta_anual_c2_c0": round(delta_anual, 3) if np.isfinite(delta_anual) else np.nan,
            "delta_anual_pct": round(delta_anual_pct, 2) if np.isfinite(delta_anual_pct) else np.nan,
            "max_curto_c0": round(m0["max_metrica_curto"], 3) if np.isfinite(m0["max_metrica_curto"]) else np.nan,
            "max_curto_c2": round(m2["max_metrica_curto"], 3) if np.isfinite(m2["max_metrica_curto"]) else np.nan,
            "p98_curto_c0": round(m0["p98_metrica_curto"], 3) if np.isfinite(m0["p98_metrica_curto"]) else np.nan,
            "p98_curto_c2": round(m2["p98_metrica_curto"], 3) if np.isfinite(m2["p98_metrica_curto"]) else np.nan,
            "ultrap_curto_vig_c0": m0["ultrap_curto_vig"],
            "ultrap_curto_vig_c2": m2["ultrap_curto_vig"],
            "ultrap_curto_pf_c0": m0["ultrap_curto_pf"],
            "ultrap_curto_pf_c2": m2["ultrap_curto_pf"],
            "muda_enq_anual_vig": muda_enq_vig,
            "muda_enq_anual_pf": muda_enq_pf,
        })

    bt_df = pd.DataFrame(band_transitions, columns=["ano", "uf_efetiva", "cd_normalizado", "faixa_pub", "faixa_c2", "n_horas"])
    if not bt_df.empty:
        bt_df = bt_df.groupby(["ano", "uf_efetiva", "cd_normalizado", "faixa_pub", "faixa_c2"], as_index=False)["n_horas"].sum()

    return pd.DataFrame(iqar_rows), pd.DataFrame(reg_rows), bt_df


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    con = duckdb.connect()

    iq_list, reg_list, bt_list = [], [], []
    for y in YEARS:
        print(f"[Módulo 2] Processando {y}...", flush=True)
        iq, rg, bt = process_year(con, y)
        iq_list.append(iq)
        reg_list.append(rg)
        bt_list.append(bt)
        print(
            f"  -> {y}: {len(iq)} séries | horas IQAr comp C0={int(iq['n_horas_comp_c0'].sum()):,} | "
            f"tol±1 G2020={100*iq['n_tol1_g2020_c0'].sum()/max(1,iq['n_horas_comp_c0'].sum()):.1f}% | "
            f"faixa diff C2={int(iq['n_faixa_diff_c2'].sum()):,}",
            flush=True,
        )

    iq_all = pd.concat(iq_list, ignore_index=True)
    reg_all = pd.concat(reg_list, ignore_index=True)
    bt_all = pd.concat(bt_list, ignore_index=True)

    # Resumos por UF x poluente x ano
    iq_uf = (
        iq_all.groupby(["ano", "uf_efetiva", "cd_normalizado"], as_index=False)
        .agg(
            n_estacoes=("id_estacao", "nunique"),
            n_horas_iqar_pub=("n_horas_iqar_pub", "sum"),
            n_horas_comp_c0=("n_horas_comp_c0", "sum"),
            n_tol1_g2020_c0=("n_tol1_g2020_c0", "sum"),
            n_tol1_g2026_c0=("n_tol1_g2026_c0", "sum"),
            n_faixa_diff_c0=("n_faixa_diff_c0", "sum"),
            n_horas_comp_c2=("n_horas_comp_c2", "sum"),
            n_pub_sem_base_c2=("n_pub_sem_base_c2", "sum"),
            n_faixa_diff_c2=("n_faixa_diff_c2", "sum"),
            n_pub_superestima_faixa_c2=("n_pub_superestima_faixa_c2", "sum"),
            n_pub_subestima_faixa_c2=("n_pub_subestima_faixa_c2", "sum"),
        )
    )
    iq_uf["pct_tol1_g2020_c0"] = (100.0 * iq_uf["n_tol1_g2020_c0"] / iq_uf["n_horas_comp_c0"].replace(0, float("nan"))).round(2)
    iq_uf["pct_tol1_g2026_c0"] = (100.0 * iq_uf["n_tol1_g2026_c0"] / iq_uf["n_horas_comp_c0"].replace(0, float("nan"))).round(2)
    iq_uf["pct_faixa_diff_c2"] = (100.0 * iq_uf["n_faixa_diff_c2"] / iq_uf["n_horas_comp_c2"].replace(0, float("nan"))).round(2)

    reg_uf = (
        reg_all.groupby(["ano", "uf_efetiva", "cd_normalizado"], as_index=False)
        .agg(
            n_estacoes=("id_estacao", "nunique"),
            q16_c0=("q16_c0", "sum"),
            q16_c1=("q16_c1", "sum"),
            q16_c2=("q16_c2", "sum"),
            ultrap_curto_vig_c0=("ultrap_curto_vig_c0", "sum"),
            ultrap_curto_vig_c2=("ultrap_curto_vig_c2", "sum"),
            ultrap_curto_pf_c0=("ultrap_curto_pf_c0", "sum"),
            ultrap_curto_pf_c2=("ultrap_curto_pf_c2", "sum"),
            muda_enq_anual_vig=("muda_enq_anual_vig", "sum"),
            muda_enq_anual_pf=("muda_enq_anual_pf", "sum"),
        )
    )

    iq_all.to_csv(os.path.join(OUT_DIR, "01_reprodutibilidade_iqar_estacao_ano.csv"), index=False)
    iq_uf.to_csv(os.path.join(OUT_DIR, "02_reprodutibilidade_iqar_uf_poluente_ano.csv"), index=False)
    bt_all.to_csv(os.path.join(OUT_DIR, "03_mudancas_faixa_iqar_saude.csv"), index=False)
    reg_all.to_csv(os.path.join(OUT_DIR, "04_impacto_medias_regulatorias_estacao_ano.csv"), index=False)
    reg_uf.to_csv(os.path.join(OUT_DIR, "05_impacto_medias_uf_poluente_ano.csv"), index=False)

    # Relatorio executivo Markdown
    uf_sum = (
        iq_all.groupby("uf_efetiva", as_index=False)
        .agg(
            horas_iqar_pub=("n_horas_iqar_pub", "sum"),
            horas_comp_c0=("n_horas_comp_c0", "sum"),
            tol1_g2020=("n_tol1_g2020_c0", "sum"),
            tol1_g2026=("n_tol1_g2026_c0", "sum"),
            pub_sem_base_c2=("n_pub_sem_base_c2", "sum"),
            faixa_diff_c2=("n_faixa_diff_c2", "sum"),
            pub_superestima_c2=("n_pub_superestima_faixa_c2", "sum"),
            pub_subestima_c2=("n_pub_subestima_faixa_c2", "sum"),
        )
    )
    uf_sum["pct_reprod_g2020"] = (100.0 * uf_sum["tol1_g2020"] / uf_sum["horas_comp_c0"].replace(0, float("nan"))).round(1)
    uf_sum["pct_reprod_g2026"] = (100.0 * uf_sum["tol1_g2026"] / uf_sum["horas_comp_c0"].replace(0, float("nan"))).round(1)

    # Matriz 5x5 nacional de transicao de faixa (Publicado vs C2)
    mat5 = bt_all.pivot_table(index="faixa_pub", columns="faixa_c2", values="n_horas", aggfunc="sum", fill_value=0)
    labels = {1: "N1_Boa", 2: "N2_Mod", 3: "N3_Ruim", 4: "N4_MuitoRuim", 5: "N5_Pessima"}
    mat5.index = [labels.get(i, str(i)) for i in mat5.index]
    mat5.columns = [labels.get(c, str(c)) for c in mat5.columns]

    # Top estacoes com maior distorcao na media anual (elegiveis Q16 em C0 e C2)
    an_valid = reg_all[
        (reg_all["cd_normalizado"].isin(ANNUAL_POLS))
        & (reg_all["q16_c0"] == 1)
        & (reg_all["q16_c2"] == 1)
        & (reg_all["delta_anual_c2_c0"].abs() > 0.1)
    ].sort_values("delta_anual_c2_c0")

    md = [
        "# Relatório do Módulo 2 — Reprodutibilidade do IQAr e Impacto nas Médias Regulatórias (MonitorAr 2022–2025)",
        "",
        f"- **Total de horas com IQAr publicado (`st_situacao_iqar = VA`):** {int(iq_all['n_horas_iqar_pub'].sum()):,}".replace(",", "."),
        f"- **Horas com base de concentração comparável (C0):** {int(iq_all['n_horas_comp_c0'].sum()):,}".replace(",", "."),
        f"- **Reprodutibilidade global (±1 ponto) sob Guia 2020 (vigente):** {100.0 * iq_all['n_tol1_g2020_c0'].sum() / max(1, iq_all['n_horas_comp_c0'].sum()):.2f}%",
        f"- **Reprodutibilidade global (±1 ponto) sob Guia 2026 (CONAMA 506):** {100.0 * iq_all['n_tol1_g2026_c0'].sum() / max(1, iq_all['n_horas_comp_c0'].sum()):.2f}%",
        f"- **Horas com IQAr publicado sem base válida após depuração (C2):** {int(iq_all['n_pub_sem_base_c2'].sum()):,}".replace(",", "."),
        f"- **Horas com divergência de faixa de risco à saúde (Publicado vs. C2):** {int(iq_all['n_faixa_diff_c2'].sum()):,} (superestimação: {int(iq_all['n_pub_superestima_faixa_c2'].sum()):,} | subestimação: {int(iq_all['n_pub_subestima_faixa_c2'].sum()):,})".replace(",", "."),
        f"- **Séries anuais elegíveis (Q16 C0 e C2) com mudança de enquadramento CONAMA 506:** PI vigente = {int(reg_all['muda_enq_anual_vig'].sum())} | PF = {int(reg_all['muda_enq_anual_pf'].sum())}",
        f"- **Redução de ultrapassagens de curto prazo (PI vigente) entre C0 e C2:** {int(reg_all['ultrap_curto_vig_c0'].sum()):,} → {int(reg_all['ultrap_curto_vig_c2'].sum()):,}".replace(",", "."),
        "",
        "## 1. Reprodutibilidade do IQAr por UF (2022–2025 acumulado)",
        "",
        uf_sum.to_markdown(index=False),
        "",
        "## 2. Matriz nacional de transição de faixas de risco à saúde (Linhas = IQAr Publicado; Colunas = IQAr Depurado C2)",
        "",
        mat5.to_markdown(),
        "",
        "## 3. Estações elegíveis (Quadro 16) com maior distorção na média anual (C0 vs. C2)",
        "",
        an_valid[["ano", "uf_efetiva", "no_estacao", "cd_normalizado", "media_anual_c0", "media_anual_c2", "delta_anual_c2_c0", "delta_anual_pct", "muda_enq_anual_vig", "muda_enq_anual_pf"]].head(25).to_markdown(index=False) if not an_valid.empty else "_Nenhuma estação com variação > 0,1._",
    ]
    with open(os.path.join(OUT_DIR, "RELATORIO_MODULO_02.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    print("MODULO_02_CONCLUIDO:", OUT_DIR, flush=True)


if __name__ == "__main__":
    main()
