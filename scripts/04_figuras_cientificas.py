#!/usr/bin/env python3
"""
Geração de figuras científicas (300 DPI) e base cartográfica QGIS (.gpkg)
Pesquisa: Avaliação da qualidade dos dados abertos do MonitorAr (2022–2025)
Mestrado Profissional em Gestão Ambiental (MPGA / IFPE Recife)
Autor: André Henrique Oliveira Santos
"""

import json
import os
import shutil
import warnings
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, box
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D
from matplotlib.gridspec import GridSpec
from matplotlib.colors import LogNorm

warnings.filterwarnings("ignore")

# ---------------------------------------------------------------------------
# Configurações globais (padrão Q1 + ABNT, 300 DPI, fundo branco puro)
# ---------------------------------------------------------------------------
mpl.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "savefig.dpi": 300,
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.2,
    "axes.edgecolor": "#334155",
    "axes.linewidth": 0.8,
})

BASE = "/home/antigravity/pesquisa_monitorar"
B1 = f"{BASE}/04_resultados/modulo_01_integridade"
B2 = f"{BASE}/04_resultados/modulo_02_iqar_medias"
OUT_FIG = f"{BASE}/04_resultados/figuras"
OUT_GEO = f"{BASE}/geoprocessamento"
os.makedirs(OUT_FIG, exist_ok=True)
os.makedirs(f"{OUT_GEO}/brutos", exist_ok=True)

# Paleta acessível (Okabe-Ito / Tol científica)
C_NAVY = "#1B365D"
C_TEAL = "#00798C"
C_GREEN = "#2A9D8F"
C_AMBER = "#D98A1C"
C_RED = "#C83E37"
C_PURPLE = "#6D4C9A"
C_SLATE = "#64748B"
C_LIGHT = "#F1F5F9"

PROJ_ALBERS = (
    "+proj=aea +lat_0=-12 +lon_0=-54 +lat_1=-2 +lat_2=-22 "
    "+x_0=5000000 +y_0=10000000 +ellps=GRS80 +towgs84=0,0,0,0,0,0,0 +units=m +no_defs"
)

def fmt_pt(val, dec=0):
    if pd.isna(val):
        return ""
    if dec == 0:
        return f"{int(round(val)):,}".replace(",", ".")
    s = f"{val:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def add_scale_bar(ax, length_km, x_frac=0.05, y_frac=0.05, height_frac=0.015, segments=2):
    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    x0 = xlim[0] + x_frac * (xlim[1] - xlim[0])
    y0 = ylim[0] + y_frac * (ylim[1] - ylim[0])
    total_m = length_km * 1000.0
    h = height_frac * (ylim[1] - ylim[0])
    seg_m = total_m / segments
    # Fundo semitransparente
    pad_x = total_m * 0.14
    pad_y = h * 2.2
    bg = mpatches.FancyBboxPatch(
        (x0 - pad_x * 0.5, y0 - h * 0.9),
        total_m + pad_x * 1.35,
        h * 3.8,
        boxstyle="round,pad=0.0",
        facecolor="white",
        edgecolor="#94A3B8",
        linewidth=0.6,
        alpha=0.90,
        zorder=8,
    )
    ax.add_patch(bg)
    for i in range(segments):
        fc = "#1E293B" if i % 2 == 0 else "white"
        rect = mpatches.Rectangle(
            (x0 + i * seg_m, y0), seg_m, h,
            facecolor=fc, edgecolor="#1E293B", linewidth=0.8, zorder=9
        )
        ax.add_patch(rect)
    for i in range(segments + 1):
        lbl = fmt_pt(int(length_km * i / segments))
        if i == segments:
            lbl += " km"
        ax.text(
            x0 + i * seg_m, y0 + h * 1.45, lbl,
            ha="center", va="bottom", fontsize=7.5, color="#0F172A",
            fontweight="bold" if i == segments else "normal", zorder=10
        )

def add_north_arrow(ax, x_frac=0.93, y_frac=0.92):
    ax.annotate(
        "N",
        xy=(x_frac, y_frac),
        xytext=(x_frac, y_frac - 0.085),
        xycoords="axes fraction",
        textcoords="axes fraction",
        ha="center", va="center",
        fontsize=9.5, fontweight="bold", color="#0F172A",
        arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55",
                        color="#0F172A", lw=1.4),
        bbox=dict(boxstyle="circle,pad=0.18", facecolor="white", edgecolor="#94A3B8", lw=0.6, alpha=0.9),
        zorder=10,
    )

# ---------------------------------------------------------------------------
# Carregamento de bases consolidadas dos Módulos 1 e 2
# ---------------------------------------------------------------------------
est = pd.read_csv(f"{B1}/02_auditoria_estacao_poluente_ano.csv")
inv = pd.read_csv(f"{B1}/01_inventario_geral_ano.csv")
neg_df = pd.read_csv("/tmp/negativos_todos_status.csv")
m2_rep = pd.read_csv(f"{B2}/02_reprodutibilidade_iqar_uf_poluente_ano.csv")
m2_faixa = pd.read_csv(f"{B2}/03_mudancas_faixa_iqar_saude.csv")
m2_med = pd.read_csv(f"{B2}/04_impacto_medias_regulatorias_estacao_ano.csv")

# ---------------------------------------------------------------------------
# FIGURA 1: Mapa Cartográfico da Rede MonitorAr (SIRGAS 2000 / Albers IBGE)
# + Exportação de GeoPackage consolidado para QGIS
# ---------------------------------------------------------------------------
def build_fig01_and_gpkg():
    shutil.copy("/tmp/br_ufs_ibge.geojson", f"{OUT_GEO}/brutos/br_ufs_ibge_4674.geojson")
    shutil.copy("/tmp/br_ufs_meta.json", f"{OUT_GEO}/brutos/br_ufs_meta_ibge.json")

    with open("/tmp/br_ufs_meta.json", encoding="utf-8") as f:
        ibge_meta = {str(x["id"]): x for x in json.load(f)}

    gdf_uf = gpd.read_file("/tmp/br_ufs_ibge.geojson")
    if gdf_uf.crs is None:
        gdf_uf = gdf_uf.set_crs("EPSG:4674")
    gdf_uf["sigla"] = gdf_uf["codarea"].astype(str).map(lambda c: ibge_meta[c]["sigla"])
    gdf_uf["nome"] = gdf_uf["codarea"].astype(str).map(lambda c: ibge_meta[c]["nome"])
    gdf_uf["regiao"] = gdf_uf["codarea"].astype(str).map(lambda c: ibge_meta[c]["regiao"]["nome"])

    # Métricas por UF
    uf_m1 = est.groupby("uf_efetiva").agg(
        n_estacoes=("id_estacao", "nunique"),
        n_series=("cd_normalizado", "count"),
        n_linhas_6pol=("n_total", "sum"),
        r1_aus=("n_r1_conc_ausente", "sum"),
        r2_series=("flag_r2_conc_igual_iqar", "sum"),
        a2_rec=("n_a2_recorrente_suspeito", "sum"),
        a2_sent=("n_a2_sentinela_classico", "sum"),
        a3_f24=("n_a3_flat24_nonzero", "sum"),
        q16_c0=("elegivel_q16_c0", "sum"),
        q16_c2=("elegivel_q16_c2", "sum"),
    ).reset_index()

    m2_uf = m2_rep.groupby("uf_efetiva").agg(
        horas_comp_c0=("n_horas_comp_c0", "sum"),
        tol1_g2020=("n_tol1_g2020_c0", "sum"),
    ).reset_index()
    m2_uf["pct_reprod_g2020"] = np.where(
        m2_uf["horas_comp_c0"] > 0,
        100.0 * m2_uf["tol1_g2020"] / m2_uf["horas_comp_c0"],
        np.nan,
    )
    uf_m1 = uf_m1.merge(m2_uf[["uf_efetiva", "pct_reprod_g2020"]], on="uf_efetiva", how="left")

    gdf_uf = gdf_uf.merge(uf_m1, left_on="sigla", right_on="uf_efetiva", how="left")
    gdf_uf["no_monitorar"] = gdf_uf["n_estacoes"].notna().astype(int)
    for col in ["n_estacoes", "n_series", "n_linhas_6pol", "r1_aus", "r2_series", "a2_rec", "a2_sent", "a3_f24", "q16_c0", "q16_c2"]:
        gdf_uf[col] = gdf_uf[col].fillna(0).astype(int)

    def classify_uf(row):
        if row["no_monitorar"] == 0:
            return "Ausente no MonitorAr (14 UFs)"
        if row["sigla"] in ("SP", "ES"):
            return "Defeito estrutural total (SP, ES)"
        if row["sigla"] in ("PR", "MA", "BA", "MS"):
            return "Erros A2 ou travamentos A3 relevantes (BA, MA, MS, PR)"
        return "Sem defeito estrutural bloqueante (DF, MG, PA, PE, RJ, RS, SC)"

    gdf_uf["perfil_qualidade"] = gdf_uf.apply(classify_uf, axis=1)

    # Reprojetar para SIRGAS 2000 / Albers IBGE e calcular área
    gdf_uf_alb = gdf_uf.to_crs(PROJ_ALBERS)
    gdf_uf_alb["area_km2"] = (gdf_uf_alb.geometry.area / 1e6).round(2)

    # Agregar estações únicas
    st = est.sort_values("ano").groupby("id_estacao").agg(
        uf_efetiva=("uf_efetiva", "last"),
        no_estacao=("no_estacao", "last"),
        no_fonte_dados=("no_fonte_dados", "last"),
        lat=("lat", "last"),
        lon=("lon", "last"),
        n_series=("cd_normalizado", "count"),
        q16_c2_sum=("elegivel_q16_c2", "sum"),
        r1_sum=("n_r1_conc_ausente", "sum"),
        r2_sum=("flag_r2_conc_igual_iqar", "sum"),
        a2_sum=("n_a2_recorrente_suspeito", "sum"),
        a2_sent=("n_a2_sentinela_classico", "sum"),
        a3_f24=("n_a3_flat24_nonzero", "sum"),
        n_va=("n_va", "sum"),
        coord_div=("flag_r6_coord_divergente_anos", "max"),
    ).reset_index()

    st_valid = st[(st["lat"].between(-35, 6)) & (st["lon"].between(-75, -30))].copy()
    def classify_st(r):
        pct_f24 = (100.0 * r["a3_f24"] / r["n_va"]) if r["n_va"] > 0 else 0.0
        if r["r1_sum"] > 0 or r["r2_sum"] > 0 or (r["a2_sum"] + r["a2_sent"]) > 0 or pct_f24 >= 5.0:
            return "Defeito estrutural, A2 ou A3 ≥ 5%"
        if r["q16_c2_sum"] > 0:
            return "Elegível Quadro 16 (C2) sem defeito grave"
        return "Sem elegibilidade Q16 (completude parcial)"

    st_valid["classe_estacao"] = st_valid.apply(classify_st, axis=1)
    gdf_st = gpd.GeoDataFrame(
        st_valid,
        geometry=[Point(xy) for xy in zip(st_valid["lon"], st_valid["lat"])],
        crs="EPSG:4674",
    ).to_crs(PROJ_ALBERS)

    # Exportar GeoPackage consolidado pronto para QGIS
    gpkg_path = f"{OUT_GEO}/monitorar_rede_nacional_sirgas2000_albers.gpkg"
    if os.path.exists(gpkg_path):
        os.remove(gpkg_path)
    gdf_uf_alb.to_file(gpkg_path, layer="ufs_brasil_monitorar", driver="GPKG")
    gdf_st.to_file(gpkg_path, layer="estacoes_monitorar_2022_2025", driver="GPKG")
    print(f"GPKG salvo: {gpkg_path} ({len(gdf_uf_alb)} UFs, {len(gdf_st)} estações)")

    # --- Plotagem da Figura 1 (Cartografia IBGE/ABNT 300 DPI) ---
    fig = plt.figure(figsize=(12.6, 8.2), dpi=300)
    gs = GridSpec(2, 2, figure=fig, width_ratios=[1.46, 1.0], height_ratios=[1.18, 0.82],
                  wspace=0.16, hspace=0.16, left=0.115, right=0.985, top=0.96, bottom=0.075)

    ax_main = fig.add_subplot(gs[:, 0])
    ax_zoom = fig.add_subplot(gs[0, 1])
    ax_info = fig.add_subplot(gs[1, 1])
    ax_info.axis("off")

    uf_colors = {
        "Ausente no MonitorAr (14 UFs)": "#F1F5F9",
        "Defeito estrutural total (SP, ES)": "#FDE2E1",
        "Erros A2 ou travamentos A3 relevantes (BA, MA, MS, PR)": "#FEF3C7",
        "Sem defeito estrutural bloqueante (DF, MG, PA, PE, RJ, RS, SC)": "#D8F3EE",
    }
    uf_edges = {
        "Ausente no MonitorAr (14 UFs)": "#CBD5E1",
        "Defeito estrutural total (SP, ES)": "#C83E37",
        "Erros A2 ou travamentos A3 relevantes (BA, MA, MS, PR)": "#B45309",
        "Sem defeito estrutural bloqueante (DF, MG, PA, PE, RJ, RS, SC)": "#0F766E",
    }

    st_style = {
        "Elegível Quadro 16 (C2) sem defeito grave": dict(color="#0F766E", marker="o", s=26, zorder=6),
        "Sem elegibilidade Q16 (completude parcial)": dict(color="#2563EB", marker="^", s=24, zorder=5),
        "Defeito estrutural, A2 ou A3 ≥ 5%": dict(color="#C83E37", marker="s", s=24, zorder=7),
    }

    # Plot UFs no mapa principal
    for cat, col in uf_colors.items():
        sub = gdf_uf_alb[gdf_uf_alb["perfil_qualidade"] == cat]
        sub.plot(ax=ax_main, facecolor=col, edgecolor=uf_edges[cat], linewidth=0.85 if "Ausente" not in cat else 0.55, zorder=2)

    # Estações no mapa principal
    for cls, sty in st_style.items():
        sub = gdf_st[gdf_st["classe_estacao"] == cls]
        ax_main.scatter(
            sub.geometry.x, sub.geometry.y,
            c=sty["color"], marker=sty["marker"], s=sty["s"],
            edgecolors="white", linewidths=0.45, alpha=0.92, zorder=sty["zorder"]
        )

    # Retângulo de detalhe (Sudeste + PR/SC)
    zoom_states = gdf_uf_alb[gdf_uf_alb["sigla"].isin(["SP", "MG", "RJ", "ES", "PR", "SC"])]
    zx0, zy0, zx1, zy1 = zoom_states.total_bounds
    pad_z = 110_000
    zx0, zy0, zx1, zy1 = zx0 - pad_z, zy0 - pad_z, zx1 + pad_z, zy1 + pad_z
    zrect = mpatches.Rectangle(
        (zx0, zy0), zx1 - zx0, zy1 - zy0,
        facecolor="none", edgecolor="#0F172A", linewidth=1.35, linestyle="--", zorder=8
    )
    ax_main.add_patch(zrect)
    ax_main.text(zx1 - 30_000, zy0 + 60_000, "Detalhe B", fontsize=7.8, fontweight="bold",
                 ha="right", va="bottom",
                 color="#0F172A", bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#0F172A", lw=0.65, alpha=0.95), zorder=9)

    # Rótulos das UFs no mapa principal (fora do miolo denso SE/Sul)
    label_offsets = {
        "PA": (0, 0), "MA": (0, 0), "PE": (280_000, 120_000), "BA": (0, 30_000),
        "DF": (-320_000, 260_000), "MS": (0, 0), "RS": (0, -40_000),
        "AM": (0, 0), "MT": (-100_000, 40_000), "GO": (-30_000, -100_000), "TO": (0, 0), "PI": (0, 0), "CE": (0, 0),
    }
    for _, r in gdf_uf_alb.iterrows():
        sg = r["sigla"]
        if sg not in label_offsets:
            continue
        pt = r.geometry.representative_point()
        dx, dy = label_offsets[sg]
        if r["no_monitorar"] == 1:
            txt = f"{sg} ({r['n_estacoes']})"
            if dx != 0 or dy != 0:
                ax_main.annotate(
                    txt, xy=(pt.x, pt.y), xytext=(pt.x + dx, pt.y + dy),
                    fontsize=7.6, fontweight="bold", color="#0F172A",
                    ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#475569", lw=0.55, alpha=0.92),
                    arrowprops=dict(arrowstyle="-", color="#475569", lw=0.7),
                    zorder=9
                )
            else:
                ax_main.text(
                    pt.x, pt.y, txt, fontsize=7.6, fontweight="bold", color="#0F172A",
                    ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#475569", lw=0.55, alpha=0.88),
                    zorder=9
                )
        else:
            ax_main.text(pt.x, pt.y, sg, fontsize=7.0, color="#64748B", ha="center", va="center", zorder=4)

    # Limites, grade métrica e elementos cartográficos no mapa principal
    bx0, by0, bx1, by1 = gdf_uf_alb.total_bounds
    ax_main.set_xlim(bx0 - 220_000, bx1 + 380_000)
    ax_main.set_ylim(by0 - 320_000, by1 + 280_000)
    ax_main.set_aspect("equal")
    ax_main.set_xlabel("Coordenada Leste (Albers SIRGAS 2000)", fontsize=8.4, labelpad=5)
    ax_main.set_ylabel("Coordenada Norte (Albers SIRGAS 2000)", fontsize=8.4, labelpad=5)
    ax_main.grid(True, linestyle=":", linewidth=0.5, color="#94A3B8", alpha=0.7, zorder=1)
    ax_main.xaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda x, pos: f"{fmt_pt(x)} m E"))
    ax_main.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda y, pos: f"{fmt_pt(y)} m N"))
    ax_main.tick_params(axis="x", rotation=0, labelsize=7.4)
    ax_main.tick_params(axis="y", labelsize=7.4)
    ax_main.locator_params(axis="x", nbins=4)
    ax_main.locator_params(axis="y", nbins=5)
    ax_main.text(0.02, 0.975, "A) Distribuição nacional (241 estações georreferenciadas; 13 UFs)",
                 transform=ax_main.transAxes, ha="left", va="top", fontsize=9.1, fontweight="bold",
                 color="#0F172A", bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#CBD5E1", lw=0.7, alpha=0.95), zorder=10)
    add_north_arrow(ax_main, x_frac=0.935, y_frac=0.915)
    add_scale_bar(ax_main, length_km=1000, x_frac=0.04, y_frac=0.035, height_frac=0.013, segments=2)

    # --- Painel B: Zoom Sudeste / Sul ---
    for cat, col in uf_colors.items():
        sub = gdf_uf_alb[gdf_uf_alb["perfil_qualidade"] == cat]
        sub.plot(ax=ax_zoom, facecolor=col, edgecolor=uf_edges[cat], linewidth=0.9 if "Ausente" not in cat else 0.55, zorder=2)
    for cls, sty in st_style.items():
        sub = gdf_st[gdf_st["classe_estacao"] == cls]
        ax_zoom.scatter(
            sub.geometry.x, sub.geometry.y,
            c=sty["color"], marker=sty["marker"], s=sty["s"] * 0.95,
            edgecolors="white", linewidths=0.45, alpha=0.92, zorder=sty["zorder"]
        )
    zoom_lbl = {
        "MG": (-120_000, 120_000), "SP": (-160_000, 60_000),
        "PR": (-150_000, 50_000), "SC": (145_000, -75_000),
        "RJ": (175_000, -140_000), "ES": (195_000, -10_000),
    }
    for sg, (dx, dy) in zoom_lbl.items():
        r = gdf_uf_alb[gdf_uf_alb["sigla"] == sg].iloc[0]
        pt = r.geometry.representative_point()
        txt = f"{sg} ({r['n_estacoes']})"
        ax_zoom.annotate(
            txt, xy=(pt.x, pt.y), xytext=(pt.x + dx, pt.y + dy),
            fontsize=7.6, fontweight="bold", color="#0F172A",
            ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#475569", lw=0.6, alpha=0.92),
            arrowprops=dict(arrowstyle="-", color="#475569", lw=0.7),
            zorder=9
        )
    ax_zoom.set_xlim(zx0, zx1 + 210_000)
    ax_zoom.set_ylim(zy0 - 110_000, zy1)
    ax_zoom.set_aspect("equal")
    ax_zoom.set_xlabel("Coordenada Leste (km)", fontsize=8.0, labelpad=4)
    ax_zoom.set_ylabel("Coordenada Norte (km)", fontsize=8.0, labelpad=4)
    ax_zoom.grid(True, linestyle=":", linewidth=0.45, color="#94A3B8", alpha=0.65, zorder=1)
    ax_zoom.xaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda x, pos: f"{fmt_pt(x/1000, 0)} km"))
    ax_zoom.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda y, pos: f"{fmt_pt(y/1000, 0)} km"))
    ax_zoom.tick_params(labelsize=7.0)
    ax_zoom.locator_params(axis="x", nbins=3)
    ax_zoom.locator_params(axis="y", nbins=4)
    ax_zoom.text(0.03, 0.965, "B) Detalhe Sudeste e Sul (190 estações)",
                 transform=ax_zoom.transAxes, ha="left", va="top", fontsize=8.5, fontweight="bold",
                 color="#0F172A", bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CBD5E1", lw=0.7, alpha=0.95), zorder=10)
    add_scale_bar(ax_zoom, length_km=400, x_frac=0.56, y_frac=0.04, height_frac=0.018, segments=2)

    # --- Painel Inferior Direito: Legenda Unificada + Cartela Técnica ---
    leg_handles = [
        mpatches.Patch(facecolor="#D8F3EE", edgecolor="#0F766E", lw=0.8, label="UF sem defeito estrutural bloqueante (7 UFs)"),
        mpatches.Patch(facecolor="#FEF3C7", edgecolor="#B45309", lw=0.8, label="UF com erros A2 ou travamentos A3 relevantes (4 UFs)"),
        mpatches.Patch(facecolor="#FDE2E1", edgecolor="#C83E37", lw=0.8, label="UF com defeito estrutural total: R1 em SP; R2 em ES (2 UFs)"),
        mpatches.Patch(facecolor="#F1F5F9", edgecolor="#CBD5E1", lw=0.8, label="UF sem séries no MonitorAr 2022–2025 (14 UFs)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#0F766E", markeredgecolor="white", markersize=7.2, label="Estação elegível Quadro 16 (C2) sem defeito grave"),
        Line2D([0], [0], marker="^", color="w", markerfacecolor="#2563EB", markeredgecolor="white", markersize=7.2, label="Estação sem elegibilidade Q16 (completude parcial)"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#C83E37", markeredgecolor="white", markersize=6.8, label="Estação com defeito estrutural, A2 ou A3 ≥ 5%"),
    ]
    leg = ax_info.legend(
        handles=leg_handles, loc="upper left", bbox_to_anchor=(0.0, 1.02),
        frameon=True, facecolor="white", edgecolor="#CBD5E1", framealpha=1.0,
        title="Legenda", title_fontsize=8.6, fontsize=7.6, borderpad=0.6, labelspacing=0.42
    )
    leg.get_title().set_fontweight("bold")

    meta_text = (
        "METADADOS CARTOGRÁFICOS\n"
        "SRC: SIRGAS 2000 / Cônica Equivalente de Albers (IBGE)\n"
        "Datum: SIRGAS 2000 (elipsoide GRS80) | Unidade: metros\n"
        "Parâmetros: φ0 = −12°, λ0 = −54°, φ1 = −2°, φ2 = −22°\n"
        "Base vetorial: Malha Territorial das UFs (IBGE, 2024)\n"
        "Dados temáticos: MonitorAr 2022–2025 (247 estações; 6 em ES sem lat/lon)\n"
        "Elaboração: Autor (2026) | Reprodutível em QGIS (.gpkg)"
    )
    ax_info.text(
        0.0, 0.01, meta_text, transform=ax_info.transAxes,
        ha="left", va="bottom", fontsize=7.1, color="#1E293B", linespacing=1.35,
        bbox=dict(boxstyle="round,pad=0.45", facecolor="#F8FAFC", edgecolor="#94A3B8", lw=0.75)
    )

    out_path = f"{OUT_FIG}/fig01_mapa_rede_monitorar_brasil.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print("Saved:", out_path)

# ---------------------------------------------------------------------------
# FIGURA 2: Assimetria do Controle de Qualidade (Cauda Inferior vs. Superior)
# ---------------------------------------------------------------------------
def build_fig02_assimetria():
    fig = plt.figure(figsize=(12.2, 4.6), dpi=300)
    gs = GridSpec(1, 3, figure=fig, width_ratios=[1.15, 1.05, 1.05], wspace=0.28,
                  left=0.065, right=0.98, top=0.89, bottom=0.15)

    # Painel A: Leituras negativas bloqueadas pelo sistema (IN) por faixa e poluente
    axA = fig.add_subplot(gs[0, 0])
    order_pol = ["MP2,5", "MP10", "CO", "O3", "NO2", "SO2"]
    nd = neg_df.set_index("cd_normalizado").loc[order_pol]
    x = np.arange(len(order_pol))
    v1 = nd["neg_m3_0"].values / 1000.0
    v2 = nd["neg_m10_m3"].values / 1000.0
    v3 = nd["neg_lt_m10"].values / 1000.0

    axA.bar(x, v1, color=C_TEAL, label="[−3,0; 0,0) ruído esperado", width=0.62)
    axA.bar(x, v2, bottom=v1, color=C_AMBER, label="[−10,0; −3,0)", width=0.62)
    axA.bar(x, v3, bottom=v1 + v2, color=C_NAVY, label="< −10,0 (inclui sentinelas)", width=0.62)

    for i, pol in enumerate(order_pol):
        tot = nd.loc[pol, "neg_total"]
        pct_ruido = 100.0 * nd.loc[pol, "neg_m3_0"] / tot
        axA.text(i, (tot / 1000.0) + 1.0, f"{fmt_pt(tot)}\n({fmt_pt(pct_ruido, 1)}%)",
                 ha="center", va="bottom", fontsize=7.2, color="#0F172A",
                 fontweight="bold" if pol in ("MP2,5", "MP10") else "normal")

    axA.set_xticks(x)
    axA.set_xticklabels(order_pol)
    axA.set_ylabel("Registros negativos bloqueados (milhares)")
    axA.set_ylim(0, 58)
    axA.set_title("A) Cauda inferior: 99,96% bloqueados (IN; 0 VA)", loc="left", fontsize=9.2, fontweight="bold", pad=8)
    axA.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.3, loc="upper right")
    axA.spines["top"].set_visible(False)
    axA.spines["right"].set_visible(False)
    axA.grid(axis="y", linestyle=":", alpha=0.55)
    axA.text(0.98, 0.56, "Total: 111.537 neg.\nMP10+MP2,5 em [−3;0):\n27.704 (43,8%)",
             transform=axA.transAxes, ha="right", va="top", fontsize=7.2, color="#0F172A",
             bbox=dict(boxstyle="round,pad=0.3", facecolor="#F0FDFA", edgecolor=C_TEAL, lw=0.7))

    # Painel B: Defeitos da cauda superior (A2 recorrentes) e travamentos (A3 >=24 h) publicados como VA por UF
    axB = fig.add_subplot(gs[0, 1])
    uf_top = est.groupby("uf_efetiva").agg(
        a2_err=("n_a2_recorrente_suspeito", "sum"),
        a2_sent=("n_a2_sentinela_classico", "sum"),
        a3_f24=("n_a3_flat24_nonzero", "sum"),
    ).reset_index()
    uf_top["a2_tot"] = uf_top["a2_err"] + uf_top["a2_sent"]
    uf_top["tot_def"] = uf_top["a2_tot"] + uf_top["a3_f24"]
    uf_top = uf_top[uf_top["tot_def"] > 0].sort_values("tot_def", ascending=True).tail(8)

    y = np.arange(len(uf_top))
    axB.barh(y - 0.17, uf_top["a3_f24"] + 0.5, height=0.33, color=C_AMBER, label="Travamentos A3 ≥ 24 h (VA)")
    axB.barh(y + 0.17, uf_top["a2_tot"] + 0.5, height=0.33, color=C_RED, label="Erros A2 recorrentes/sentinela (VA)")
    axB.set_xscale("log")
    axB.set_xlim(0.8, 700_000)
    axB.set_ylim(-1.35, 7.6)
    axB.set_yticks(y)
    axB.set_yticklabels(uf_top["uf_efetiva"])
    axB.set_xlabel("Registros publicados como VA (escala log)")
    axB.set_title("B) Cauda superior e travamentos aceitos (VA)", loc="left", fontsize=9.1, fontweight="bold", pad=8)
    for idx, (_, r) in enumerate(uf_top.iterrows()):
        if r["a3_f24"] > 0:
            axB.text(r["a3_f24"] * 1.22, idx - 0.18, fmt_pt(r["a3_f24"]), va="center", ha="left", fontsize=7.0, color="#92400E")
        if r["a2_tot"] > 0:
            axB.text(r["a2_tot"] * 1.22, idx + 0.18, fmt_pt(r["a2_tot"]), va="center", ha="left", fontsize=7.0, color="#991B1B", fontweight="bold")
    axB.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.0, loc="lower right")
    axB.spines["top"].set_visible(False)
    axB.spines["right"].set_visible(False)
    axB.grid(axis="x", linestyle=":", alpha=0.55)

    # Painel C: Sensibilidade de flatlines não nulas (12 h, 24 h, 48 h) por poluente
    axC = fig.add_subplot(gs[0, 2])
    fl = est.groupby("cd_normalizado")[["n_a3_flat12_nonzero", "n_a3_flat24_nonzero", "n_a3_flat48_nonzero"]].sum()
    fl_ord = fl.sort_values("n_a3_flat24_nonzero", ascending=False)
    xc = np.arange(len(fl_ord))
    w = 0.26
    axC.bar(xc - w, fl_ord["n_a3_flat12_nonzero"] / 1000.0, width=w, color="#94A3B8", label="≥ 12 h (336.220 h)")
    axC.bar(xc,     fl_ord["n_a3_flat24_nonzero"] / 1000.0, width=w, color=C_AMBER, label="≥ 24 h principal (141.408 h)")
    axC.bar(xc + w, fl_ord["n_a3_flat48_nonzero"] / 1000.0, width=w, color=C_RED, label="≥ 48 h (38.854 h)")
    for i, pol in enumerate(fl_ord.index):
        v24 = fl_ord.loc[pol, "n_a3_flat24_nonzero"] / 1000.0
        x_off = 0.14 if pol == "NO2" else 0.04
        axC.text(i + x_off, v24 + 2.5, fmt_pt(fl_ord.loc[pol, "n_a3_flat24_nonzero"]), ha="center", va="bottom",
                 fontsize=6.9, color="#92400E", fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.08", facecolor="white", edgecolor="none", alpha=0.82))
    axC.set_xticks(xc)
    axC.set_xticklabels(fl_ord.index)
    axC.set_ylabel("Horas em sequência constante (milhares)")
    axC.set_ylim(0, 152)
    axC.set_title("C) Sensibilidade A3 (12, 24 e 48 h)", loc="left", fontsize=9.1, fontweight="bold", pad=8)
    axC.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.1, loc="upper right")
    axC.spines["top"].set_visible(False)
    axC.spines["right"].set_visible(False)
    axC.grid(axis="y", linestyle=":", alpha=0.55)

    out_path = f"{OUT_FIG}/fig02_assimetria_qaqc_monitorar.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print("Saved:", out_path)

# ---------------------------------------------------------------------------
# FIGURA 3: Matriz de Prevalência de Defeitos por UF + Elegibilidade Quadro 16
# ---------------------------------------------------------------------------
def build_fig03_matriz_q16():
    fig = plt.figure(figsize=(12.2, 5.4), dpi=300)
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1.25, 1.0], wspace=0.25,
                  left=0.06, right=0.98, top=0.90, bottom=0.14)

    # Painel A: Heatmap de prevalência (%) de não conformidades por UF
    axA = fig.add_subplot(gs[0, 0])
    uf_g = est.groupby("uf_efetiva").agg(
        n_total=("n_total", "sum"),
        n_va=("n_va", "sum"),
        n_series=("cd_normalizado", "count"),
        r1=("n_r1_conc_ausente", "sum"),
        r2=("flag_r2_conc_igual_iqar", "sum"),
        r5_cd=("n_cd_flag_vazio", "sum"),
        r5_ds=("n_ds_flag_corrompido", "sum"),
        r6_m30=("n_min30", "sum"),
        a2_rec=("n_a2_recorrente_suspeito", "sum"),
        a2_sent=("n_a2_sentinela_classico", "sum"),
        a3_f24=("n_a3_flat24_nonzero", "sum"),
    )
    mat = pd.DataFrame(index=uf_g.index)
    mat["R1\nConc. ausente\n(% reg.)"] = 100.0 * uf_g["r1"] / uf_g["n_total"]
    mat["R2\nConc. = IQAr\n(% séries)"] = 100.0 * uf_g["r2"] / uf_g["n_series"]
    mat["R5\ncd_flag vazio\n(% reg.)"] = 100.0 * uf_g["r5_cd"] / uf_g["n_total"]
    mat["R6\nCarimbo :30\n(% reg.)"] = 100.0 * uf_g["r6_m30"] / uf_g["n_total"]
    mat["A2\nErros VA\n(% VA × 10)"] = np.minimum(100.0, 1000.0 * (uf_g["a2_rec"] + uf_g["a2_sent"]) / uf_g["n_va"].replace(0, np.nan)).fillna(0.0)
    mat["A3\nFlatline ≥24h\n(% VA)"] = (100.0 * uf_g["a3_f24"] / uf_g["n_va"].replace(0, np.nan)).fillna(0.0)
    a2_real_pct = (100.0 * (uf_g["a2_rec"] + uf_g["a2_sent"]) / uf_g["n_va"].replace(0, np.nan)).fillna(0.0)

    uf_order = ["SP", "ES", "BA", "PR", "MA", "MS", "SC", "MG", "PA", "RJ", "RS", "PE", "DF"]
    mat = mat.loc[uf_order]
    a2_real_pct = a2_real_pct.loc[uf_order]

    im = axA.imshow(mat.values, cmap="YlOrRd", aspect="auto", vmin=0, vmax=100)
    axA.set_xticks(np.arange(mat.shape[1]))
    axA.set_xticklabels(mat.columns, fontsize=7.6)
    axA.set_yticks(np.arange(len(uf_order)))
    axA.set_yticklabels(uf_order, fontsize=8.4, fontweight="bold")
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat.values[i, j]
            if j == 4:
                real_v = a2_real_pct.iloc[i]
                if real_v == 0:
                    txt = "0,0%"
                elif real_v < 0.01:
                    txt = "<0,01%"
                else:
                    txt = f"{fmt_pt(real_v, 2)}%"
            else:
                txt = "0,0%" if v == 0 else f"{fmt_pt(v, 1)}%"
            color = "white" if v >= 58 else "#0F172A"
            axA.text(j, i, txt, ha="center", va="center", fontsize=7.2, color=color,
                     fontweight="bold" if (v > 5 or (j == 4 and a2_real_pct.iloc[i] > 0)) else "normal")
    axA.set_title("A) Perfil estadual de não conformidades (2022–2025)", loc="left", fontsize=9.4, fontweight="bold", pad=10)
    axA.set_xticks(np.arange(-0.5, mat.shape[1], 1), minor=True)
    axA.set_yticks(np.arange(-0.5, mat.shape[0], 1), minor=True)
    axA.grid(which="minor", color="white", linestyle="-", linewidth=1.2)
    axA.tick_params(which="minor", bottom=False, left=False)
    cbar = fig.colorbar(im, ax=axA, fraction=0.032, pad=0.025)
    cbar.set_label("Prevalência (%) [A2 em escala ×10]", fontsize=7.6)
    cbar.ax.tick_params(labelsize=7.5)

    # Painel B: Evolução anual da elegibilidade Quadro 16 (C0 vs C1 vs C2) e total de séries
    axB = fig.add_subplot(gs[0, 1])
    yr = est.groupby("ano").agg(
        total=("cd_normalizado", "count"),
        c0=("elegivel_q16_c0", "sum"),
        c1=("elegivel_q16_c1", "sum"),
        c2=("elegivel_q16_c2", "sum"),
    ).reset_index()

    x = np.arange(len(yr))
    w = 0.22
    axB.bar(x - 1.5*w, yr["total"], width=w, color="#CBD5E1", edgecolor="#94A3B8", lw=0.6, label="Total de séries (n = 2.312)")
    axB.bar(x - 0.5*w, yr["c0"],    width=w, color=C_NAVY, label="Elegível Q16 em C0 (n = 584; 25,3%)")
    axB.bar(x + 0.5*w, yr["c1"],    width=w, color=C_TEAL, label="Elegível Q16 em C1 (n = 524; 22,7%)")
    axB.bar(x + 1.5*w, yr["c2"],    width=w, color=C_GREEN, label="Elegível Q16 em C2 (n = 499; 21,6%)")

    for i, r in yr.iterrows():
        axB.text(i - 1.5*w, r["total"] + 12, fmt_pt(r["total"]), ha="center", va="bottom", fontsize=7.4, color="#475569")
        axB.text(i - 0.5*w, r["c0"] + 12,    fmt_pt(r["c0"]),    ha="center", va="bottom", fontsize=7.4, color=C_NAVY, fontweight="bold")
        axB.text(i + 0.5*w, r["c1"] + 12,    fmt_pt(r["c1"]),    ha="center", va="bottom", fontsize=7.4, color=C_TEAL)
        axB.text(i + 1.5*w, r["c2"] + 12,    fmt_pt(r["c2"]),    ha="center", va="bottom", fontsize=7.4, color="#0F766E", fontweight="bold")

    axB.set_xticks(x)
    axB.set_xticklabels(yr["ano"].astype(str), fontsize=8.8)
    axB.set_ylabel("Número de séries (estação × poluente × ano)")
    axB.set_ylim(0, 1080)
    axB.set_title("B) Elegibilidade pelo Quadro 16 entre cenários (C0, C1, C2)", loc="left", fontsize=9.4, fontweight="bold", pad=10)
    axB.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.3, loc="upper left")
    axB.spines["top"].set_visible(False)
    axB.spines["right"].set_visible(False)
    axB.grid(axis="y", linestyle=":", alpha=0.55)

    axB.text(0.02, 0.74,
             "Perda acumulada de elegibilidade:\n• C0 → C1: −60 séries (ES, R2)\n• C1 → C2: −25 séries (21 BA; 4 PR)",
             transform=axB.transAxes, ha="left", va="top", fontsize=7.0, color="#0F172A",
             bbox=dict(boxstyle="round,pad=0.32", facecolor="#F8FAFC", edgecolor="#94A3B8", lw=0.7))

    out_path = f"{OUT_FIG}/fig03_elegibilidade_quadro16_evolucao.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print("Saved:", out_path)

# ---------------------------------------------------------------------------
# FIGURA 4: Reprodutibilidade do IQAr por UF + Transição Assíncrona em 2025
# ---------------------------------------------------------------------------
def build_fig04_iqar_reprod():
    fig = plt.figure(figsize=(12.2, 4.9), dpi=300)
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1.15, 1.05], wspace=0.25,
                  left=0.065, right=0.98, top=0.89, bottom=0.14)

    # Painel A: Reprodutibilidade ±1 ponto (Guia 2020) por UF
    axA = fig.add_subplot(gs[0, 0])
    uf_r = m2_rep.groupby("uf_efetiva").agg(
        comp=("n_horas_comp_c0", "sum"),
        t20=("n_tol1_g2020_c0", "sum"),
        pub=("n_horas_iqar_pub", "sum"),
    ).reset_index()
    uf_r["pct"] = np.where(uf_r["comp"] > 0, 100.0 * uf_r["t20"] / uf_r["comp"], 0.0)
    uf_r = uf_r.sort_values("pct", ascending=True).reset_index(drop=True)

    y = np.arange(len(uf_r))
    colors = []
    for _, r in uf_r.iterrows():
        if r["uf_efetiva"] == "SP":
            colors.append("#CBD5E1")
        elif r["pct"] >= 95.0:
            colors.append(C_GREEN)
        elif r["pct"] >= 80.0:
            colors.append(C_AMBER)
        else:
            colors.append(C_RED)

    axA.barh(y, uf_r["pct"], color=colors, height=0.66, edgecolor="none", zorder=3)
    axA.axvline(95.0, color="#0F766E", linestyle="--", linewidth=1.0, zorder=4, label="Limiar Conforme (95%)")
    axA.axvline(80.0, color="#B45309", linestyle=":", linewidth=1.0, zorder=4, label="Limiar Atenção (80%)")
    axA.axvline(79.18, color=C_NAVY, linestyle="-.", linewidth=1.0, zorder=4, label="Média nacional (79,2%)")

    for i, r in uf_r.iterrows():
        if r["uf_efetiva"] == "SP":
            axA.text(2.0, i, "Não calculável (100% sem concentração; 1,84 mi h)", va="center", ha="left", fontsize=7.3, color="#64748B", style="italic", zorder=6)
        else:
            axA.text(r["pct"] + 1.4, i, f"{fmt_pt(r['pct'], 1)}%", va="center", ha="left", fontsize=7.7,
                     fontweight="bold" if r["pct"] < 80 or r["pct"] >= 99 else "normal", color="#0F172A",
                     bbox=dict(boxstyle="round,pad=0.06", facecolor="white", edgecolor="none", alpha=0.88), zorder=6)

    axA.set_yticks(y)
    axA.set_yticklabels(uf_r["uf_efetiva"], fontweight="bold")
    axA.set_xlim(0, 115)
    axA.set_xlabel("Reprodutibilidade do IQAr ±1 ponto sob Guia 2020 (%)")
    axA.set_title("A) Reprodutibilidade estadual do IQAr (2022–2025)", loc="left", fontsize=9.3, fontweight="bold", pad=8)
    axA.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.2, loc="lower right")
    axA.spines["top"].set_visible(False)
    axA.spines["right"].set_visible(False)
    axA.grid(axis="x", linestyle=":", alpha=0.55)

    # Painel B: Transição antecipada e assíncrona para CONAMA 506 em 2025 (SC e PR)
    axB = fig.add_subplot(gs[0, 1])
    sub = m2_rep[
        ((m2_rep["uf_efetiva"] == "SC") & (m2_rep["cd_normalizado"].isin(["MP10", "MP2,5"])) & (m2_rep["ano"].isin([2024, 2025]))) |
        ((m2_rep["uf_efetiva"] == "PR") & (m2_rep["cd_normalizado"].isin(["MP10", "MP2,5"])) & (m2_rep["ano"] == 2025)) |
        ((m2_rep["uf_efetiva"] == "PR") & (m2_rep["cd_normalizado"] == "MP10") & (m2_rep["ano"] == 2024))
    ].copy()
    sub["label"] = sub["uf_efetiva"] + " " + sub["cd_normalizado"] + "\n(" + sub["ano"].astype(str) + ")"
    ord_lbl = ["SC MP10\n(2024)", "SC MP10\n(2025)", "SC MP2,5\n(2024)", "SC MP2,5\n(2025)", "PR MP10\n(2024)", "PR MP10\n(2025)", "PR MP2,5\n(2025)"]
    sub = sub.set_index("label").loc[ord_lbl].reset_index()

    xb = np.arange(len(sub))
    w = 0.36
    axB.bar(xb - w/2, sub["pct_tol1_g2020_c0"], width=w, color=C_NAVY, label="Tabela Guia 2020 (vigente até dez./2025)")
    axB.bar(xb + w/2, sub["pct_tol1_g2026_c0"], width=w, color=C_AMBER, label="Tabela CONAMA 506 / Guia 2026 (vigente 2026+)")

    for i, r in sub.iterrows():
        axB.text(i - w/2 - 0.02, r["pct_tol1_g2020_c0"] + 1.6, f"{fmt_pt(r['pct_tol1_g2020_c0'], 1)}%", ha="center", va="bottom",
                 fontsize=6.7, color=C_NAVY, fontweight="bold")
        axB.text(i + w/2 + 0.04, r["pct_tol1_g2026_c0"] + 1.6, f"{fmt_pt(r['pct_tol1_g2026_c0'], 1)}%", ha="center", va="bottom",
                 fontsize=6.7, color="#B45309", fontweight="bold")

    axB.set_xticks(xb)
    axB.set_xticklabels(sub["label"], fontsize=7.5)
    axB.set_ylabel("Concordância ±1 ponto (%)")
    axB.set_ylim(0, 120)
    axB.set_title("B) Transição assíncrona de tabela do IQAr em 2025", loc="left", fontsize=9.3, fontweight="bold", pad=8)
    axB.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.3, loc="upper right")
    axB.spines["top"].set_visible(False)
    axB.spines["right"].set_visible(False)
    axB.grid(axis="y", linestyle=":", alpha=0.55)
    axB.axvline(3.5, color="#94A3B8", linestyle="--", linewidth=0.8)

    out_path = f"{OUT_FIG}/fig04_reprodutibilidade_iqar_transicao.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print("Saved:", out_path)

# ---------------------------------------------------------------------------
# FIGURA 5: Matriz de Transição de Faixas de Risco à Saúde (N1–N5) e N5 Péssima
# ---------------------------------------------------------------------------
def build_fig05_transicao_faixas():
    fig = plt.figure(figsize=(12.2, 4.9), dpi=300)
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1.22, 0.98], wspace=0.28,
                  left=0.09, right=0.98, top=0.89, bottom=0.14)

    faixas = [1, 2, 3, 4, 5]
    labels = ["N1\nBoa", "N2\nModerada", "N3\nRuim", "N4\nMuito Ruim", "N5\nPéssima"]
    piv = m2_faixa.pivot_table(index="faixa_pub", columns="faixa_c2", values="n_horas", aggfunc="sum", fill_value=0)
    piv = piv.reindex(index=faixas, columns=faixas, fill_value=0)
    row_pct = piv.div(piv.sum(axis=1), axis=0) * 100.0

    # Painel A: Matriz de transição (% por linha com contagem exata)
    axA = fig.add_subplot(gs[0, 0])
    im = axA.imshow(row_pct.values, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    axA.set_xticks(np.arange(5))
    axA.set_xticklabels(labels, fontsize=8.0)
    axA.set_yticks(np.arange(5))
    axA.set_yticklabels(labels, fontsize=8.0)
    axA.set_xlabel("Faixa recalculada após depuração completa (Cenário C2)")
    axA.set_ylabel("Faixa publicada no MonitorAr (VA)")
    axA.set_title("A) Matriz de transição de faixas de risco à saúde (N1–N5)", loc="left", fontsize=9.3, fontweight="bold", pad=10)

    for i in range(5):
        for j in range(5):
            cnt = int(piv.values[i, j])
            pct = float(row_pct.values[i, j])
            color = "white" if pct >= 55 else "#0F172A"
            if i > j and cnt > 0:
                rect = mpatches.Rectangle((j - 0.48, i - 0.48), 0.96, 0.96, facecolor="none", edgecolor=C_RED, lw=1.0, alpha=0.65)
                axA.add_patch(rect)
            if cnt == 0:
                txt = "0"
            elif pct < 0.05:
                txt = f"{fmt_pt(cnt)}\n(<0,1%)"
            else:
                txt = f"{fmt_pt(cnt)}\n({fmt_pt(pct, 1)}%)"
            axA.text(j, i, txt, ha="center", va="center", fontsize=7.2, color=color,
                     fontweight="bold" if (i == j or (i == 4 and j == 0)) else "normal")
    cbar = fig.colorbar(im, ax=axA, fraction=0.036, pad=0.025)
    cbar.set_label("Proporção na faixa publicada (%)", fontsize=7.6)
    cbar.ax.tick_params(labelsize=7.5)

    # Painel B: Destino das 2.811 horas publicadas como N5 Péssima
    axB = fig.add_subplot(gs[0, 1])
    n5_vals = [int(piv.loc[5, f]) for f in faixas]
    n5_pcts = [100.0 * v / sum(n5_vals) for v in n5_vals]
    bar_cols = [C_GREEN, "#EAB308", "#F97316", C_RED, "#6B21A8"]
    xb = np.arange(5)
    axB.bar(xb, n5_vals, color=bar_cols, width=0.58, edgecolor="#334155", linewidth=0.6)
    for i, (v, p) in enumerate(zip(n5_vals, n5_pcts)):
        axB.text(i, v + 22, f"{fmt_pt(v)} h\n({fmt_pt(p, 1)}%)", ha="center", va="bottom",
                 fontsize=7.7, fontweight="bold" if i in (0, 4) else "normal", color="#0F172A")
    axB.set_xticks(xb)
    axB.set_xticklabels(labels, fontsize=8.0)
    axB.set_ylabel("Horas publicadas como N5 Péssima")
    axB.set_ylim(0, 1480)
    axB.set_title("B) Reclassificação das 2.811 h publicadas como N5 Péssima", loc="left", fontsize=9.1, fontweight="bold", pad=10)
    axB.spines["top"].set_visible(False)
    axB.spines["right"].set_visible(False)
    axB.grid(axis="y", linestyle=":", alpha=0.55)
    axB.text(0.03, 0.96,
             "61,7% (1.734 h) não se sustentam em N5 após C2\n• 424 h (15,1%) caem direto de N5 Péssima para N1 Boa\n• Nacional: 30.100 superestimações vs. 4.283 subestimações",
             transform=axB.transAxes, ha="left", va="top", fontsize=7.2, color="#0F172A",
             bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF2F2", edgecolor=C_RED, lw=0.75))

    out_path = f"{OUT_FIG}/fig05_matriz_transicao_faixas_iqar.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print("Saved:", out_path)

# ---------------------------------------------------------------------------
# FIGURA 6: Impacto nas Médias Anuais (Dumbbell + CONAMA 506) e Curto Prazo
# ---------------------------------------------------------------------------
def build_fig06_impacto_medias():
    fig = plt.figure(figsize=(12.4, 5.3), dpi=300)
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1.22, 0.98], wspace=0.28,
                  left=0.20, right=0.98, top=0.89, bottom=0.14)

    # Painel A: Dumbbell C0 -> C2 das top séries elegíveis Quadro 16 com maior distorção
    axA = fig.add_subplot(gs[0, 0])
    q16 = m2_med[(m2_med["q16_c0"] == 1) & (m2_med["q16_c2"] == 1) & (m2_med["media_anual_c0"].notna()) & (m2_med["media_anual_c2"].notna())].copy()
    q16["abs_diff"] = (q16["media_anual_c2"] - q16["media_anual_c0"]).abs()
    q16["flip"] = (q16["muda_enq_anual_vig"] == 1) | (q16["muda_enq_anual_pf"] == 1)
    top_flips = q16[q16["flip"]].copy()
    top_other = q16[~q16["flip"]].sort_values("abs_diff", ascending=False).head(4)
    sel = pd.concat([top_flips, top_other]).sort_values("abs_diff", ascending=True).reset_index(drop=True)

    def short_name(r):
        st_n = str(r["no_estacao"])
        if "Ribas do Rio Pardo" in st_n:
            st_n = "Suzano Ribas R. Pardo"
        elif len(st_n) > 20:
            st_n = st_n[:20]
        star = " ★" if r["flip"] else ""
        return f"{r['uf_efetiva']} {st_n} ({r['cd_normalizado']}, {r['ano']}){star}"

    sel["lbl"] = sel.apply(short_name, axis=1)
    y = np.arange(len(sel))

    for i, r in sel.iterrows():
        col_line = C_RED if r["flip"] else C_SLATE
        axA.plot([r["media_anual_c0"], r["media_anual_c2"]], [i, i], color=col_line, lw=2.0 if r["flip"] else 1.4, zorder=3)
    axA.scatter(sel["media_anual_c0"], y, color=C_RED, s=46, zorder=5, label="Cenário C0 (bruto VA)")
    axA.scatter(sel["media_anual_c2"], y, color=C_GREEN, s=46, marker="D", zorder=6, label="Cenário C2 (depurado)")

    axA.axvline(40.0, color="#B45309", linestyle="--", lw=0.9, alpha=0.85, label="MP10 PI-1 (40 µg/m³, até 2024)")
    axA.axvline(35.0, color="#D97706", linestyle="-.", lw=0.85, alpha=0.8, label="MP10 PI-2 (35 µg/m³, 2025)")
    axA.axvline(15.0, color="#0F766E", linestyle=":", lw=0.95, alpha=0.85, label="MP10 PF (15 µg/m³)")

    for i, r in sel.iterrows():
        xmax = max(r["media_anual_c0"], r["media_anual_c2"])
        pct_v = r["delta_anual_pct"]
        pct_str = f"+{fmt_pt(pct_v, 1)}%" if pct_v > 0 else f"−{fmt_pt(abs(pct_v), 1)}%"
        axA.text(xmax * 1.11, i, f"{fmt_pt(r['media_anual_c0'], 1)} → {fmt_pt(r['media_anual_c2'], 1)} ({pct_str})",
                 va="center", ha="left", fontsize=7.0, color="#0F172A",
                 fontweight="bold" if r["flip"] else "normal",
                 bbox=dict(boxstyle="round,pad=0.06", facecolor="white", edgecolor="none", alpha=0.8))

    axA.set_xscale("log")
    axA.set_xlim(5.8, 1550)
    axA.set_yticks(y)
    axA.set_yticklabels(sel["lbl"], fontsize=7.7)
    axA.set_xlabel("Média anual (µg/m³, escala logarítmica)")
    axA.set_title("A) Distorção anual (Q16) e inversões CONAMA 506 (★)", loc="left", fontsize=9.1, fontweight="bold", pad=10)
    axA.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=6.7, loc="lower right")
    axA.spines["top"].set_visible(False)
    axA.spines["right"].set_visible(False)
    axA.grid(axis="x", linestyle=":", alpha=0.55)

    # Painel B: Redução de ultrapassagens de curto prazo (PI vigente) por UF (C0 vs C2)
    axB = fig.add_subplot(gs[0, 1])
    st_uf = m2_med.groupby("uf_efetiva")[["ultrap_curto_vig_c0", "ultrap_curto_vig_c2"]].sum().reset_index()
    st_uf = st_uf[st_uf["ultrap_curto_vig_c0"] > 0].sort_values("ultrap_curto_vig_c0", ascending=True).reset_index(drop=True)
    yb = np.arange(len(st_uf))
    h = 0.36
    axB.barh(yb + h/2, st_uf["ultrap_curto_vig_c0"], height=h, color=C_RED, alpha=0.85, label="Cenário C0 (2.052 dias)")
    axB.barh(yb - h/2, st_uf["ultrap_curto_vig_c2"], height=h, color=C_GREEN, label="Cenário C2 (1.271; −38,1%)")

    for i, r in st_uf.iterrows():
        c0v, c2v = int(r["ultrap_curto_vig_c0"]), int(r["ultrap_curto_vig_c2"])
        if c0v != c2v:
            diff_pct = 100.0 * (c2v - c0v) / c0v
            axB.text(c0v + 12, i, f"{fmt_pt(c0v)} → {fmt_pt(c2v)} (−{fmt_pt(abs(diff_pct), 0)}%)",
                     va="center", ha="left", fontsize=7.2, color="#991B1B", fontweight="bold")
        else:
            axB.text(c0v + 12, i, fmt_pt(c0v), va="center", ha="left", fontsize=7.2, color="#475569")

    axB.set_yticks(yb)
    axB.set_yticklabels(st_uf["uf_efetiva"], fontweight="bold")
    axB.set_xlim(0, 990)
    axB.set_xlabel("Ultrapassagens de curto prazo (PI vigente, 2022–2025)")
    axB.set_title("B) Ultrapassagens de curto prazo (C0 vs. C2)", loc="left", fontsize=9.1, fontweight="bold", pad=10)
    axB.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.3, loc="lower right")
    axB.spines["top"].set_visible(False)
    axB.spines["right"].set_visible(False)
    axB.grid(axis="x", linestyle=":", alpha=0.55)

    out_path = f"{OUT_FIG}/fig06_impacto_medias_conama506.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print("Saved:", out_path)

if __name__ == "__main__":
    build_fig01_and_gpkg()
    build_fig02_assimetria()
    build_fig03_matriz_q16()
    build_fig04_iqar_reprod()
    build_fig05_transicao_faixas()
    build_fig06_impacto_medias()
    print("ALL 6 FIGURES AND GPKG COMPLETED SUCCESSFULLY!")
