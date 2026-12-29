#!/usr/bin/env python3
"""
00_inspecao_esquema.py
Raio-X estrutural rapido via DuckDB dos arquivos anuais abertos do MonitorAr (2022 a 2025).
"""

import glob
import json
import os
import zipfile
import duckdb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "01_dados_brutos")
DOC_DIR = os.path.join(BASE_DIR, "02_documentacao")
TMP_CSV = "/tmp/monitorar_csv"
YEARS = [2022, 2023, 2024, 2025]


def ensure_extracted(year: int) -> list[str]:
    ydir = os.path.join(TMP_CSV, str(year))
    if not os.path.exists(ydir) or not glob.glob(os.path.join(ydir, "**", "*.csv"), recursive=True):
        os.makedirs(ydir, exist_ok=True)
        zpath = os.path.join(RAW_DIR, f"dados_monitorar_{year}.zip")
        with zipfile.ZipFile(zpath, "r") as zf:
            zf.extractall(ydir)
    csvs = sorted(glob.glob(os.path.join(ydir, "**", "*.csv"), recursive=True))
    return [c for c in csvs if "__MACOSX" not in c]


def inspect_year(con: duckdb.DuckDBPyConnection, year: int) -> dict:
    csvs = ensure_extracted(year)
    rel = con.read_csv(csvs, all_varchar=True, ignore_errors=False, sample_size=50000)
    cols = rel.columns
    con.register("t", rel)

    total = con.execute("SELECT COUNT(*) FROM t").fetchone()[0]

    def top_counts(col_candidates, limit=50):
        for c in col_candidates:
            if c in cols:
                rows = con.execute(
                    f'SELECT COALESCE("{c}", \'\') AS v, COUNT(*) AS n FROM t GROUP BY 1 ORDER BY 2 DESC LIMIT {limit}'
                ).fetchall()
                return {"column": c, "counts": {str(k): int(v) for k, v in rows}}
        return {"column": None, "counts": {}}

    uf_info = top_counts(["sg_uf", "uf", "UF"])
    fonte_info = top_counts(["no_fonte_dados", "fonte_dados"])
    pol_info = top_counts(["cd_normalizado", "no_item_monitorado", "poluente"])
    sit_info = top_counts(["st_situacao", "st_situacao_item", "st_validacao", "situacao"])
    cflag_info = top_counts(["cd_flag", "flag"])
    dflag_info = top_counts(["ds_flag", "desc_flag"])
    siqar_info = top_counts(["st_situacao_iqar"])
    sest_info = top_counts(["st_estacao"])

    # Date samples & min/max
    dt_col = next((c for c in ["dh_medicao", "data_hora", "datetime"] if c in cols), None)
    dt_stats = {}
    if dt_col:
        r = con.execute(
            f'SELECT MIN("{dt_col}"), MAX("{dt_col}") FROM t WHERE "{dt_col}" IS NOT NULL AND "{dt_col}" <> \'\''
        ).fetchone()
        samples = [
            x[0]
            for x in con.execute(
                f'SELECT DISTINCT "{dt_col}" FROM t WHERE "{dt_col}" IS NOT NULL LIMIT 5'
            ).fetchall()
        ]
        dt_stats = {"column": dt_col, "min": r[0], "max": r[1], "samples": samples}

    # Concentration & IQAr nulls + negatives + min/max by pollutant
    conc_col = next((c for c in ["nu_concentracao", "concentracao", "valor"] if c in cols), None)
    iqar_col = next((c for c in ["nu_iqar", "iqar"] if c in cols), None)
    pol_col = pol_info["column"]

    null_conc = None
    null_iqar = None
    pol_stats = {}
    if conc_col:
        null_conc = con.execute(
            f'SELECT COUNT(*) FROM t WHERE "{conc_col}" IS NULL OR TRIM("{conc_col}") = \'\''
        ).fetchone()[0]
    if iqar_col:
        null_iqar = con.execute(
            f'SELECT COUNT(*) FROM t WHERE "{iqar_col}" IS NULL OR TRIM("{iqar_col}") = \'\''
        ).fetchone()[0]
    if conc_col and pol_col:
        q = f"""
        SELECT
            "{pol_col}" AS pol,
            COUNT(*) AS n_total,
            SUM(CASE WHEN "{conc_col}" IS NULL OR TRIM("{conc_col}") = '' THEN 1 ELSE 0 END) AS n_null,
            SUM(CASE WHEN TRY_CAST(REPLACE("{conc_col}", ',', '.') AS DOUBLE) < 0 THEN 1 ELSE 0 END) AS n_neg,
            SUM(CASE WHEN TRY_CAST(REPLACE("{conc_col}", ',', '.') AS DOUBLE) < -3.0 THEN 1 ELSE 0 END) AS n_lt_m3,
            MIN(TRY_CAST(REPLACE("{conc_col}", ',', '.') AS DOUBLE)) AS min_val,
            MAX(TRY_CAST(REPLACE("{conc_col}", ',', '.') AS DOUBLE)) AS max_val
        FROM t
        GROUP BY 1
        ORDER BY 2 DESC
        """
        for row in con.execute(q).fetchall():
            pol_stats[str(row[0])] = {
                "n_total": int(row[1]),
                "n_null": int(row[2]),
                "n_neg": int(row[3]),
                "n_lt_m3": int(row[4]),
                "min": row[5],
                "max": row[6],
            }

    return {
        "year": year,
        "csv_files": [os.path.basename(c) for c in csvs],
        "columns": cols,
        "total_rows": int(total),
        "ufs": uf_info,
        "fontes": fonte_info,
        "poluentes": pol_info,
        "st_situacao": sit_info,
        "cd_flag": cflag_info,
        "ds_flag": dflag_info,
        "st_situacao_iqar": siqar_info,
        "st_estacao": sest_info,
        "dh_medicao": dt_stats,
        "null_conc": int(null_conc) if null_conc is not None else None,
        "null_iqar": int(null_iqar) if null_iqar is not None else None,
        "pol_stats": pol_stats,
    }


def main():
    con = duckdb.connect()
    summary = {}
    for y in YEARS:
        print(f"Inspecionando {y}...", flush=True)
        summary[str(y)] = inspect_year(con, y)
        s = summary[str(y)]
        print(
            f"  {y}: {s['total_rows']:,} linhas | {len(s['columns'])} cols | "
            f"{len(s['ufs']['counts'])} UFs | cols={s['columns']}",
            flush=True,
        )

    out_json = os.path.join(DOC_DIR, "raio_x_esquema_2022_2025.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"Salvo em {out_json}", flush=True)


if __name__ == "__main__":
    main()
