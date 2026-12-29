#!/usr/bin/env python3
"""
verificador_rapido_monitorar.py
Anexo Operacional do Protocolo Técnico de Verificação de Conformidade de Dados de Qualidade do Ar
(MPGA / IFPE — André Henrique Oliveira Santos).

Uso simples (pasta ou arquivo):
  python3 verificador_rapido_monitorar.py                         # busca CSV/ZIP na pasta atual
  python3 verificador_rapido_monitorar.py dados_2025.zip --uf PE --tabela 2020 --saida relatorio_pe
  python3 verificador_rapido_monitorar.py estacao.csv --tabela 2026 --saida relatorio_estacao

Gera:
  - <saida>/triagem_conformidade.csv
  - <saida>/relatorio_conformidade.html (relatório visual com semáforo Verde/Amarelo/Vermelho)
"""

from __future__ import annotations

import argparse
import glob
import html
import os
import tempfile
import zipfile
from datetime import datetime

import duckdb
import numpy as np
import pandas as pd

IQAR_POLS = ("MP10", "MP2,5", "O3", "CO", "NO2", "SO2")
ANNUAL_POLS = {"MP10", "MP2,5", "NO2", "SO2"}

BREAKPOINTS = {
    "2020": {
        "MP10":  [(0, 50, 0, 40), (50, 100, 40, 80), (100, 150, 80, 120), (150, 250, 120, 200), (250, 600, 200, 400)],
        "MP2,5": [(0, 25, 0, 40), (25, 50, 40, 80), (50, 75, 80, 120), (75, 125, 120, 200), (125, 300, 200, 400)],
        "O3":    [(0, 100, 0, 40), (100, 130, 40, 80), (130, 160, 80, 120), (160, 200, 120, 200), (200, 800, 200, 400)],
        "CO":    [(0, 9, 0, 40), (9, 11, 40, 80), (11, 13, 80, 120), (13, 15, 120, 200), (15, 50, 200, 400)],
        "NO2":   [(0, 200, 0, 40), (200, 240, 40, 80), (240, 320, 80, 120), (320, 1130, 120, 200), (1130, 3750, 200, 400)],
        "SO2":   [(0, 20, 0, 40), (20, 40, 40, 80), (40, 365, 80, 120), (365, 800, 120, 200), (800, 2620, 200, 400)],
    },
    "2026": {
        "MP10":  [(0, 45, 0, 40), (45, 100, 40, 80), (100, 150, 80, 120), (150, 250, 120, 200), (250, 600, 200, 400)],
        "MP2,5": [(0, 15, 0, 40), (15, 50, 40, 80), (50, 75, 80, 120), (75, 125, 120, 200), (125, 300, 200, 400)],
        "O3":    [(0, 100, 0, 40), (100, 130, 40, 80), (130, 160, 80, 120), (160, 200, 120, 200), (200, 800, 200, 400)],
        "CO":    [(0, 9, 0, 40), (9, 11, 40, 80), (11, 13, 80, 120), (13, 15, 120, 200), (15, 50, 200, 400)],
        "NO2":   [(0, 200, 0, 40), (200, 240, 40, 80), (240, 320, 80, 120), (320, 1130, 120, 200), (1130, 3750, 200, 400)],
        "SO2":   [(0, 40, 0, 40), (40, 50, 40, 80), (50, 125, 80, 120), (125, 800, 120, 200), (800, 2620, 200, 400)],
    },
}


def resolve_input_csv(input_path: str | None) -> tuple[str, tempfile.TemporaryDirectory | None]:
    if input_path is None:
        cands = sorted(glob.glob("*.csv") + glob.glob("*.zip"))
        if not cands:
            raise FileNotFoundError("Nenhum arquivo .csv ou .zip encontrado na pasta atual.")
        input_path = cands[0]

    if input_path.lower().endswith(".zip"):
        td = tempfile.TemporaryDirectory()
        with zipfile.ZipFile(input_path, "r") as zf:
            zf.extractall(td.name)
        csvs = sorted(c for c in glob.glob(os.path.join(td.name, "**", "*.csv"), recursive=True) if "__MACOSX" not in c)
        if not csvs:
            td.cleanup()
            raise FileNotFoundError(f"Nenhum CSV encontrado dentro de {input_path}.")
        return csvs[0], td
    return input_path, None


def calc_iqar_vec(conc_arr: np.ndarray, pol: str, table: dict) -> np.ndarray:
    c = np.asarray(conc_arr, dtype=float)
    out = np.full_like(c, np.nan, dtype=float)
    valid = np.isfinite(c) & (c >= 0.0)
    if not np.any(valid):
        return out
    cv = np.round(c[valid], 1) if pol == "CO" else np.round(c[valid], 0)
    res = np.full_like(cv, np.nan, dtype=float)
    bps = table[pol]
    for idx, (c_ini, c_fin, i_ini, i_fin) in enumerate(bps):
        mask = (cv >= c_ini) & (cv <= c_fin) if idx == 0 else (cv > c_ini) & (cv <= c_fin)
        if np.any(mask):
            res[mask] = i_ini + ((i_fin - i_ini) / (c_fin - c_ini)) * (cv[mask] - c_ini)
    above = cv > bps[-1][1]
    if np.any(above):
        c_ini, c_fin, i_ini, i_fin = bps[-1]
        res[above] = i_ini + ((i_fin - i_ini) / (c_fin - c_ini)) * (cv[above] - c_ini)
    out[valid] = res
    return out


def iqar_band_vec(iqar_arr: np.ndarray) -> np.ndarray:
    v = np.asarray(iqar_arr, dtype=float)
    b = np.zeros(len(v), dtype=np.int8)
    valid = np.isfinite(v) & (v >= 0.0)
    if not np.any(valid):
        return b
    vr = np.round(v[valid], 0)
    b[valid] = np.where(vr <= 40, 1, np.where(vr <= 80, 2, np.where(vr <= 120, 3, np.where(vr <= 200, 4, 5)))).astype(np.int8)
    return b


def evaluate_series(csv_path: str, uf_filter: str | None, tabela: str) -> pd.DataFrame:
    con = duckdb.connect()
    cols = con.read_csv(csv_path, all_varchar=True, sample_size=10000).columns
    sit_col = "st_situacao_item" if "st_situacao_item" in cols else "st_situacao"

    uf_clause = ""
    if uf_filter:
        uf_up = uf_filter.strip().upper()
        uf_clause = f"AND UPPER(TRIM(COALESCE(sg_uf, ''))) = '{uf_up}'"

    df = con.execute(f"""
        WITH base AS (
            SELECT
                UPPER(TRIM(COALESCE(sg_uf, ''))) AS sg_uf,
                TRIM(COALESCE(no_fonte_dados, '')) AS no_fonte_dados,
                TRIM(COALESCE(id_estacao, '')) AS id_estacao,
                TRIM(COALESCE(no_estacao, '')) AS no_estacao,
                TRIM(COALESCE(no_municipio, '')) AS no_municipio,
                TRY_CAST(REPLACE(NULLIF(TRIM(COALESCE(nu_latitude, '')), ''), ',', '.') AS DOUBLE) AS lat,
                TRY_CAST(REPLACE(NULLIF(TRIM(COALESCE(nu_longitude, '')), ''), ',', '.') AS DOUBLE) AS lon,
                TRIM(COALESCE(cd_normalizado, '')) AS pol,
                TRIM(COALESCE(dh_medicao, '')) AS dh_medicao,
                TRY_CAST(SUBSTR(TRIM(COALESCE(dh_medicao, '')), 1, 19) AS TIMESTAMP) AS ts,
                DATE_TRUNC('hour', TRY_CAST(SUBSTR(TRIM(COALESCE(dh_medicao, '')), 1, 19) AS TIMESTAMP)) AS ts_hora,
                TRY_CAST(REPLACE(NULLIF(TRIM(COALESCE(nu_concentracao, '')), ''), ',', '.') AS DOUBLE) AS conc,
                TRY_CAST(REPLACE(NULLIF(TRIM(COALESCE(nu_iqar, '')), ''), ',', '.') AS DOUBLE) AS iqar_pub,
                TRIM(COALESCE("{sit_col}", '')) AS st_sit,
                TRIM(COALESCE(st_situacao_iqar, '')) AS st_iqar,
                TRIM(COALESCE(cd_flag, '')) AS cd_flag,
                TRIM(COALESCE(ds_flag, '')) AS ds_flag,
                CASE TRIM(COALESCE(cd_normalizado, ''))
                    WHEN 'MP10' THEN 600.0
                    WHEN 'MP2,5' THEN 300.0
                    WHEN 'O3' THEN 800.0
                    WHEN 'CO' THEN 50.0
                    WHEN 'NO2' THEN 3750.0
                    WHEN 'SO2' THEN 2620.0
                END AS teto_n5
            FROM read_csv('{csv_path}', all_varchar=True)
            WHERE TRIM(COALESCE(cd_normalizado, '')) IN {IQAR_POLS}
            {uf_clause}
        )
        SELECT * FROM base
        ORDER BY sg_uf, id_estacao, pol, ts
    """).fetchdf()

    if df.empty:
        return pd.DataFrame()

    table_bps = BREAKPOINTS[tabela]
    rows = []

    for (uf, id_est, pol), g in df.groupby(["sg_uf", "id_estacao", "pol"], sort=False):
        no_est = g["no_estacao"].iloc[0]
        no_mun = g["no_municipio"].iloc[0]
        fonte = g["no_fonte_dados"].iloc[0]
        n_total = len(g)
        n_va = int((g["st_sit"] == "VA").sum())
        n_r1 = int(g["conc"].isna().sum())
        pct_r1 = round(100.0 * n_r1 / n_total, 2) if n_total else 0.0

        # R2: conc == iqar
        pares = g[g["conc"].notna() & g["iqar_pub"].notna() & (g["conc"] > 0) & (g["iqar_pub"] > 0)]
        n_pares = len(pares)
        pct_eq = round(100.0 * (np.abs(pares["conc"] - pares["iqar_pub"]) < 1e-6).mean(), 2) if n_pares else 0.0
        flag_r2 = int(n_pares >= 24 and pct_eq >= 95.0)

        # R4: duplicatas / conflitos
        dup_counts = g.groupby("dh_medicao")["conc"].agg(["size", "nunique"])
        n_r4a = int((dup_counts["size"][(dup_counts["size"] > 1) & (dup_counts["nunique"] <= 1)] - 1).sum())
        n_r4b = int(((dup_counts["size"] > 1) & (dup_counts["nunique"] > 1)).sum())

        # R5: flags
        pct_cd_vazio = round(100.0 * (g["cd_flag"] == "").mean(), 1)
        n_ds_corromp = int(g["ds_flag"].str.contains("\ufffd|\\?", regex=True, na=False).sum())

        # R6: metadados
        flag_uf_vazia = int(uf == "")
        lat_med = g["lat"].median()
        lon_med = g["lon"].median()
        flag_coord_inv = int(pd.isna(lat_med) or pd.isna(lon_med) or lat_med < -34 or lat_med > 6 or lon_med < -74.5 or lon_med > -34)
        n_min30 = int((g["ts"].dt.minute == 30).sum()) if g["ts"].notna().any() else 0
        n_min_irr = int((~g["ts"].dt.minute.isin([0, 30])).sum()) if g["ts"].notna().any() else 0

        # A1: negativos (brutos e em VA)
        n_neg_raw = int((g["conc"] < 0).sum())
        n_neg_m3_0_raw = int(((g["conc"] >= -3.0) & (g["conc"] < 0)).sum())
        n_neg_va = int(((g["st_sit"] == "VA") & (g["conc"] < 0)).sum())

        # Serie horaria VA para A2, A3, R7 e R8
        teto_n5 = float(g["teto_n5"].iloc[0])
        g_h = g.dropna(subset=["ts_hora"]).sort_values("ts_hora")
        if g_h["ts_hora"].duplicated().any():
            g_h = g_h.groupby("ts_hora", as_index=False).first()

        va_mask = (g_h["st_sit"] == "VA") & g_h["conc"].notna()
        c_va = g_h.loc[va_mask, "conc"]

        # A2: sentinelas e extremos recorrentes
        n_a2_sent = int(((c_va <= -999.0) | (c_va >= 9999.0)).sum())
        vc_ext = c_va[(c_va <= -999.0) | (c_va >= teto_n5)].value_counts()
        rec_vals = set(vc_ext[vc_ext >= 10].index.tolist())
        n_a2_rec = int(c_va.isin(rec_vals).sum()) if rec_vals else 0

        # A3: flatline >= 24h (nao nulo)
        va_df = g_h.loc[va_mask, ["ts_hora", "conc"]].copy()
        if not va_df.empty:
            dt_diff = va_df["ts_hora"].diff().dt.total_seconds().eq(3600)
            same_val = va_df["conc"].eq(va_df["conc"].shift(1))
            run_id = (~(dt_diff & same_val)).cumsum()
            run_len = run_id.map(run_id.value_counts())
            is_flat24 = (run_len >= 24) & (va_df["conc"] != 0)
            n_a3_flat24 = int(is_flat24.sum())
            va_df["is_flat24"] = is_flat24
        else:
            n_a3_flat24 = 0
            va_df["is_flat24"] = pd.Series(dtype=bool)

        pct_a3_flat24 = round(100.0 * n_a3_flat24 / len(va_df), 2) if len(va_df) else 0.0

        # R7 (Quadro 16) e Medias C0 vs C2
        year_ref = int(g_h["ts_hora"].dt.year.mode().iloc[0]) if not g_h.empty else 2025
        q1_min = 61 if year_ref % 4 == 0 else 60
        q2_min, q3_min = 62, 61

        def calc_q16_and_mean(sub_df: pd.DataFrame):
            if sub_df.empty:
                return 0, 0, np.nan
            tmp = sub_df.copy()
            tmp["dt"] = tmp["ts_hora"].dt.date
            tmp["quad"] = np.where(tmp["ts_hora"].dt.month <= 4, 1, np.where(tmp["ts_hora"].dt.month <= 8, 2, 3))
            d = tmp.groupby(["dt", "quad"], as_index=False).agg(nh=("conc", "count"), m=("conc", "mean"))
            dv = d[d["nh"] >= 16]
            q1 = int((dv["quad"] == 1).sum())
            q2 = int((dv["quad"] == 2).sum())
            q3 = int((dv["quad"] == 3).sum())
            eleg = int(q1 >= q1_min and q2 >= q2_min and q3 >= q3_min)
            mean_val = float(dv["m"].mean()) if (pol in ANNUAL_POLS and len(dv) > 0) else np.nan
            return len(dv), eleg, mean_val

        dias_c0, q16_c0, media_c0 = calc_q16_and_mean(va_df)
        if not va_df.empty and flag_r2 == 0:
            neg_cut = -3.0 if pol in ("MP10", "MP2,5") else 0.0
            ok_c2 = (
                (va_df["conc"] >= neg_cut)
                & (~((va_df["conc"] <= -999.0) | (va_df["conc"] >= 9999.0) | va_df["conc"].isin(rec_vals)))
                & (~va_df["is_flat24"])
            )
            va_c2 = va_df[ok_c2]
        else:
            va_c2 = va_df.iloc[0:0]
        dias_c2, q16_c2, media_c2 = calc_q16_and_mean(va_c2)

        # R8: reprodutibilidade do IQAr
        ts_idx = pd.DatetimeIndex(g_h["ts_hora"])
        c0_arr = np.where(g_h["st_sit"] == "VA", g_h["conc"].to_numpy(dtype=float), np.nan)
        iq_pub = np.where(g_h["st_iqar"] == "VA", g_h["iqar_pub"].to_numpy(dtype=float), np.nan)
        s0 = pd.Series(c0_arr, index=ts_idx)
        if pol == "NO2":
            cwin = s0.to_numpy(dtype=float)
        elif pol in ("O3", "CO"):
            cwin = s0.rolling("8h", min_periods=6).mean().to_numpy(dtype=float)
        else:
            cwin = s0.rolling("24h", min_periods=16).mean().to_numpy(dtype=float)
        iq_calc = calc_iqar_vec(cwin, pol, table_bps)
        m_iq = np.isfinite(iq_pub) & np.isfinite(iq_calc)
        n_comp_iq = int(m_iq.sum())
        pct_reprod = round(100.0 * (np.abs(iq_calc[m_iq] - iq_pub[m_iq]) <= 1.0).mean(), 1) if n_comp_iq else np.nan
        n_faixa_diff = int((iqar_band_vec(iq_pub[m_iq]) != iqar_band_vec(iq_calc[m_iq])).sum()) if n_comp_iq else 0

        # Classificacao por Semaforo Operacional (Protocolo MPGA/IFPE)
        motivos_vermelho = []
        motivos_amarelo = []

        if pct_r1 >= 95.0:
            motivos_vermelho.append(f"R1: concentração ausente ({pct_r1}%)")
        elif pct_r1 > 5.0:
            motivos_amarelo.append(f"R1: lacunas de concentração ({pct_r1}%)")

        if flag_r2 == 1:
            motivos_vermelho.append(f"R2: concentração = IQAr ({pct_eq}%)")
        if n_r4b > 0:
            motivos_vermelho.append(f"R4b: {n_r4b} conflitos temporais")
        if n_a2_sent > 0 or n_a2_rec > 0:
            motivos_vermelho.append(f"A2: {n_a2_sent + n_a2_rec} sentinelas/extremos recorrentes como VA")
        if pd.notna(pct_reprod) and pct_reprod < 80.0:
            motivos_vermelho.append(f"R8: IQAr reproduzível em apenas {pct_reprod}% (<80%)")
        elif pd.notna(pct_reprod) and pct_reprod < 95.0:
            motivos_amarelo.append(f"R8: IQAr reproduzível em {pct_reprod}% (80–95%)")

        if pct_a3_flat24 >= 5.0:
            motivos_vermelho.append(f"A3: sensor travado ≥24 h em {pct_a3_flat24}% das horas")
        elif n_a3_flat24 > 0:
            motivos_amarelo.append(f"A3: {n_a3_flat24} h travadas ≥24 h ({pct_a3_flat24}%)")

        if flag_uf_vazia or flag_coord_inv:
            motivos_amarelo.append("R6: metadado UF/coordenada inconsistente")
        if n_ds_corromp > 0:
            motivos_amarelo.append(f"R5: {n_ds_corromp} flags com codificação corrompida")
        if q16_c2 == 0:
            motivos_amarelo.append(f"R7: não atinge Quadro 16 ({dias_c2} dias válidos)")

        if motivos_vermelho:
            status = "NÃO CONFORME"
        elif motivos_amarelo:
            status = "ATENÇÃO"
        else:
            status = "CONFORME"

        motivos = "; ".join(motivos_vermelho + motivos_amarelo) if (motivos_vermelho or motivos_amarelo) else "Todos os critérios atendidos"

        rows.append({
            "uf": uf or "SEM_UF",
            "id_estacao": id_est,
            "no_estacao": no_est,
            "no_municipio": no_mun,
            "no_fonte_dados": fonte,
            "poluente": pol,
            "status_semaforo": status,
            "n_total": n_total,
            "n_va": n_va,
            "pct_r1_ausente": pct_r1,
            "flag_r2_conc_eq_iqar": flag_r2,
            "n_r4a_dup": n_r4a,
            "n_r4b_conflito": n_r4b,
            "n_a2_erros_va": n_a2_sent + n_a2_rec,
            "n_a3_flat24_h": n_a3_flat24,
            "pct_a3_flat24": pct_a3_flat24,
            "n_neg_raw": n_neg_raw,
            "n_neg_ruido_m3_0": n_neg_m3_0_raw,
            "n_neg_va": n_neg_va,
            "pct_reprod_iqar": pct_reprod,
            "n_faixa_iqar_diff": n_faixa_diff,
            "dias_validos_c2": dias_c2,
            "elegivel_q16_c2": q16_c2,
            "media_anual_c0": round(media_c0, 2) if pd.notna(media_c0) else np.nan,
            "media_anual_c2": round(media_c2, 2) if pd.notna(media_c2) else np.nan,
            "n_min30": n_min30,
            "n_min_irreg": n_min_irr,
            "motivos_triagem": motivos,
        })

    out_df = pd.DataFrame(rows)
    order_map = {"NÃO CONFORME": 0, "ATENÇÃO": 1, "CONFORME": 2}
    out_df["_ord"] = out_df["status_semaforo"].map(order_map)
    return out_df.sort_values(["_ord", "uf", "no_estacao", "poluente"]).drop(columns=["_ord"])


def render_html(df: pd.DataFrame, source_label: str, tabela: str, out_html: str) -> None:
    n_tot = len(df)
    n_ok = int((df["status_semaforo"] == "CONFORME").sum())
    n_att = int((df["status_semaforo"] == "ATENÇÃO").sum())
    n_nc = int((df["status_semaforo"] == "NÃO CONFORME").sum())
    n_q16 = int(df["elegivel_q16_c2"].sum())

    badge = {
        "CONFORME": '<span class="b b-ok">CONFORME</span>',
        "ATENÇÃO": '<span class="b b-att">ATENÇÃO</span>',
        "NÃO CONFORME": '<span class="b b-nc">NÃO CONFORME</span>',
    }

    trs = []
    for _, r in df.iterrows():
        m0 = "—" if pd.isna(r["media_anual_c0"]) else f"{r['media_anual_c0']:.2f}"
        m2 = "—" if pd.isna(r["media_anual_c2"]) else f"{r['media_anual_c2']:.2f}"
        rep = "—" if pd.isna(r["pct_reprod_iqar"]) else f"{r['pct_reprod_iqar']:.1f}%"
        q16 = "Sim" if r["elegivel_q16_c2"] == 1 else "Não"
        trs.append(
            f"<tr>"
            f"<td>{badge[r['status_semaforo']]}</td>"
            f"<td>{html.escape(str(r['uf']))}</td>"
            f"<td><strong>{html.escape(str(r['no_estacao']))}</strong><br><small>{html.escape(str(r['no_municipio']))} (ID {html.escape(str(r['id_estacao']))})</small></td>"
            f"<td><strong>{html.escape(str(r['poluente']))}</strong></td>"
            f"<td class='num'>{r['n_va']:,}</td>"
            f"<td class='num'>{r['n_a2_erros_va']:,}</td>"
            f"<td class='num'>{r['n_a3_flat24_h']:,}</td>"
            f"<td class='num'>{rep}</td>"
            f"<td class='num'>{r['dias_validos_c2']} ({q16})</td>"
            f"<td class='num'>{m0} → {m2}</td>"
            f"<td>{html.escape(str(r['motivos_triagem']))}</td>"
            f"</tr>"
        )

    now_s = datetime.now().strftime("%d/%m/%Y %H:%M")
    page = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <title>Relatório de Conformidade MonitorAr — {html.escape(source_label)}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; margin: 24px; color: #1a202c; background: #f7fafc; }}
    h1 {{ font-size: 20px; color: #1a365d; margin-bottom: 4px; }}
    .sub {{ font-size: 13px; color: #4a5568; margin-bottom: 18px; }}
    .kpis {{ display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 18px; }}
    .kpi {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 16px; min-width: 140px; box-shadow: 0 1px 2px rgba(0,0,0,0.04); }}
    .kpi .v {{ font-size: 22px; font-weight: 700; }}
    .kpi .l {{ font-size: 12px; color: #4a5568; }}
    .ok {{ color: #22543d; }} .att {{ color: #975a16; }} .nc {{ color: #9b2c2c; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; font-size: 12.5px; border: 1px solid #e2e8f0; }}
    th {{ background: #edf2f7; color: #2d3748; text-align: left; padding: 8px; border-bottom: 2px solid #cbd5e0; }}
    td {{ padding: 7px 8px; border-bottom: 1px solid #edf2f7; vertical-align: top; }}
    td.num {{ text-align: right; white-space: nowrap; }}
    .b {{ display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 700; white-space: nowrap; }}
    .b-ok {{ background: #c6f6d5; color: #22543d; }}
    .b-att {{ background: #fefcbf; color: #975a16; }}
    .b-nc {{ background: #fed7d7; color: #9b2c2c; }}
    .foot {{ margin-top: 14px; font-size: 11.5px; color: #718096; }}
  </style>
</head>
<body>
  <h1>Relatório de Avaliação Rápida de Conformidade — Dados de Qualidade do Ar</h1>
  <div class="sub">
    <strong>Arquivo avaliado:</strong> {html.escape(source_label)} &nbsp;|&nbsp;
    <strong>Tabela IQAr:</strong> Guia Técnico {html.escape(tabela)} &nbsp;|&nbsp;
    <strong>Gerado em:</strong> {now_s} &nbsp;|&nbsp;
    <strong>Protocolo MPGA/IFPE v1.0</strong>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="v">{n_tot}</div><div class="l">Séries estação × poluente</div></div>
    <div class="kpi"><div class="v ok">{n_ok}</div><div class="l">Conforme (Verde)</div></div>
    <div class="kpi"><div class="v att">{n_att}</div><div class="l">Atenção (Amarelo)</div></div>
    <div class="kpi"><div class="v nc">{n_nc}</div><div class="l">Não Conforme (Vermelho)</div></div>
    <div class="kpi"><div class="v">{n_q16}</div><div class="l">Elegíveis Quadro 16 (C2)</div></div>
  </div>
  <table>
    <thead>
      <tr>
        <th>Semáforo</th><th>UF</th><th>Estação / Município</th><th>Poluente</th>
        <th>Reg. VA</th><th>Erros A2</th><th>Trav. ≥24h</th><th>Reprod. IQAr</th>
        <th>Dias (Q16)</th><th>Média C0 → C2</th><th>Diagnóstico objetivo</th>
      </tr>
    </thead>
    <tbody>
      {"".join(trs)}
    </tbody>
  </table>
  <div class="foot">
    Critérios ancorados na Lei nº 14.850/2024, Resolução CONAMA nº 506/2024, Resolução CONAMA nº 513/2026, Guia Técnico MMA (2020 e 2026) e Coelho et al. (2026). Sem imputação de lacunas.
  </div>
</body>
</html>
"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(page)


def main() -> int:
    ap = argparse.ArgumentParser(description="Verificador Rápido de Conformidade de Dados de Qualidade do Ar (MonitorAr / MPGA-IFPE).")
    ap.add_argument("entrada", nargs="?", default=None, help="Caminho para arquivo .csv ou .zip (opcional; busca na pasta atual se omitido)")
    ap.add_argument("--uf", default=None, help="Filtrar por sigla da UF (ex.: PE, PR, MG)")
    ap.add_argument("--tabela", choices=["2020", "2026"], default="2020", help="Tabela de faixas do IQAr (2020 para até 2025; 2026 a partir de 01/01/2026)")
    ap.add_argument("--saida", default="saida_conformidade", help="Pasta de saída para CSV e relatório HTML")
    args = ap.parse_args()

    csv_path, td = resolve_input_csv(args.entrada)
    try:
        os.makedirs(args.saida, exist_ok=True)
        res = evaluate_series(csv_path, args.uf, args.tabela)
        if res.empty:
            print("Nenhum registro encontrado nos 6 poluentes do IQAr para o filtro informado.")
            return 1
        csv_out = os.path.join(args.saida, "triagem_conformidade.csv")
        html_out = os.path.join(args.saida, "relatorio_conformidade.html")
        res.to_csv(csv_out, index=False)
        label = os.path.basename(args.entrada or csv_path) + (f" (UF={args.uf.upper()})" if args.uf else "")
        render_html(res, label, args.tabela, html_out)
        print(f"Triagem concluída: {len(res)} séries | CONFORME={(res['status_semaforo']=='CONFORME').sum()} | ATENÇÃO={(res['status_semaforo']=='ATENÇÃO').sum()} | NÃO CONFORME={(res['status_semaforo']=='NÃO CONFORME').sum()}")
        print(f"  CSV : {csv_out}")
        print(f"  HTML: {html_out}")
        return 0
    finally:
        if td is not None:
            td.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
