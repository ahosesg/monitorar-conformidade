/**
 * pdf-export.js
 * Gerador de Relatório Técnico de Conformidade em PDF — Formato A4 Retrato (210 × 297 mm)
 * com brasão oficial do IFPE, pronto para anexação em processos SEI / licenciamento ambiental.
 * Requer jsPDF (window.jspdf.jsPDF), jsPDF-AutoTable e ifpe-logo-data.js.
 */

(function (root) {
  "use strict";

  /**
   * Sanitiza caracteres fora da codificação WinAnsi (Helvetica padrão do jsPDF)
   * preservando integralmente a acentuação portuguesa (á, é, í, ó, ú, ã, õ, ç, º).
   */
  function pdfSafe(text) {
    if (text == null) return "";
    return String(text)
      .replace(/\u2192/g, "->")
      .replace(/\u2265/g, ">=")
      .replace(/\u2264/g, "<=")
      .replace(/\u2212/g, "-")
      .replace(/\u2013|\u2014/g, "-")
      .replace(/\u00d7/g, "x")
      .replace(/\u03bc/g, "u")
      .replace(/\u00b5/g, "u")
      .replace(/\uFFFD/g, "?");
  }

  function fmtInt(n) {
    return Number.isFinite(n) ? n.toLocaleString("pt-BR") : "-";
  }

  function fmtPct(n, dec) {
    if (!Number.isFinite(n)) return "-";
    return n.toFixed(dec).replace(".", ",") + "%";
  }

  function fmtDec(n, dec) {
    if (!Number.isFinite(n)) return "-";
    return n.toFixed(dec).replace(".", ",");
  }

  function exportCompliancePdf(auditResult, metaInfo) {
    if (!window.jspdf || !window.jspdf.jsPDF) {
      throw new Error("Biblioteca jsPDF não carregada. Verifique sua conexão à internet.");
    }

    const { jsPDF } = window.jspdf;
    // Formato A4 Retrato padrão oficial (210 × 297 mm)
    const doc = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
    const pageW = doc.internal.pageSize.getWidth();  // 210 mm
    const pageH = doc.internal.pageSize.getHeight(); // 297 mm
    const margin = 12;
    const contentW = pageW - 2 * margin;             // 186 mm

    const summary = auditResult.summary;
    const rows = auditResult.rows;
    const now = new Date();
    const nowStr =
      now.toLocaleDateString("pt-BR") +
      " " +
      now.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

    // Paleta institucional
    const NAVY = [15, 41, 66];
    const ACCENT = [14, 90, 138];
    const IFPE_GREEN = [47, 158, 65];
    const SLATE = [71, 85, 105];
    const MUTED = [115, 131, 153];
    const BORDER = [214, 223, 234];
    const BG_LIGHT = [246, 248, 251];
    const OK_FG = [15, 110, 74];
    const OK_BG = [231, 247, 240];
    const ATT_FG = [146, 64, 14];
    const ATT_BG = [254, 246, 224];
    const NC_FG = [153, 27, 27];
    const NC_BG = [254, 236, 236];

    // 1. Cabeçalho Institucional A4 com Logo do IFPE
    // Faixa superior fina institucional
    doc.setFillColor(...NAVY);
    doc.rect(0, 0, pageW, 3.2, "F");
    doc.setFillColor(...IFPE_GREEN);
    doc.rect(0, 3.2, 54, 1.0, "F");

    let y = 8.5;
    // Logo oficial do IFPE (proporção 446 x 199 => 38 mm x 16.95 mm)
    if (window.IFPE_LOGO_DATA_URI) {
      doc.addImage(window.IFPE_LOGO_DATA_URI, "PNG", margin, y, 36, 16.1);
    }

    // Linha divisória vertical entre logo e título
    const titleX = margin + 40.5;
    doc.setDrawColor(...BORDER);
    doc.setLineWidth(0.35);
    doc.line(margin + 38.2, y + 0.5, margin + 38.2, y + 16.0);

    doc.setFont("helvetica", "bold");
    doc.setFontSize(11.8);
    doc.setTextColor(...NAVY);
    doc.text(
      pdfSafe("Relatório de Verificação de Conformidade"),
      titleX,
      y + 4.8
    );

    doc.setFont("helvetica", "bold");
    doc.setFontSize(9.2);
    doc.setTextColor(...ACCENT);
    doc.text(
      pdfSafe("Dados de Qualidade do Ar (MonitorAr) · Protocolo Técnico MPGA/IFPE v1.0"),
      titleX,
      y + 9.6
    );

    doc.setFont("helvetica", "normal");
    doc.setFontSize(7.4);
    doc.setTextColor(...SLATE);
    doc.text(
      pdfSafe("Lei nº 14.850/2024 | CONAMA nº 506/2024, nº 513/2026 e nº 518/2026 | Guia Técnico MMA (2020/2026)"),
      titleX,
      y + 13.8
    );

    doc.setFontSize(7.0);
    doc.setTextColor(...MUTED);
    doc.text(
      pdfSafe(`Emitido em ${nowStr} · Processamento local no navegador (sem envio a servidores)`),
      titleX,
      y + 17.5
    );

    // Linha divisória inferior do cabeçalho
    y = 28.5;
    doc.setDrawColor(...NAVY);
    doc.setLineWidth(0.45);
    doc.line(margin, y, pageW - margin, y);

    // 2. Bloco de Metadados da Auditoria
    y += 3.2;
    doc.setFillColor(...BG_LIGHT);
    doc.setDrawColor(...BORDER);
    doc.setLineWidth(0.25);
    doc.roundedRect(margin, y, contentW, 18.5, 1.5, 1.5, "FD");

    const tabelaLabel =
      summary.tabela === "2026"
        ? "CONAMA 506/2024 e Guia Técnico 2026"
        : "Guia Técnico MMA 2020 (séries até 2025)";
    const yearsLabel = summary.yearsFound.length ? summary.yearsFound.join(", ") : "-";
    const ufsLabel =
      summary.ufFilter !== "Todas"
        ? `${summary.ufFilter} (filtro ativo)`
        : summary.ufsFound.length
        ? summary.ufsFound.join(", ")
        : "Todas";

    doc.setFontSize(7.6);
    // Linha 1
    doc.setFont("helvetica", "bold");
    doc.setTextColor(...SLATE);
    doc.text(pdfSafe("Arquivo avaliado:"), margin + 3, y + 5.2);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe(metaInfo.fileName || "Arquivo local").slice(0, 52), margin + 29, y + 5.2);

    doc.setFont("helvetica", "bold");
    doc.setTextColor(...SLATE);
    doc.text(pdfSafe("UF(s):"), margin + 108, y + 5.2);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe(ufsLabel).slice(0, 34), margin + 118, y + 5.2);

    // Linha 2
    doc.setFont("helvetica", "bold");
    doc.setTextColor(...SLATE);
    doc.text(pdfSafe("Tabela IQAr:"), margin + 3, y + 10.4);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe(tabelaLabel), margin + 23, y + 10.4);

    doc.setFont("helvetica", "bold");
    doc.setTextColor(...SLATE);
    doc.text(pdfSafe("Anos:"), margin + 108, y + 10.4);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe(yearsLabel), margin + 118, y + 10.4);

    // Linha 3
    doc.setFont("helvetica", "bold");
    doc.setTextColor(...SLATE);
    doc.text(pdfSafe("Registros lidos (6 poluentes do IQAr):"), margin + 3, y + 15.6);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(
      pdfSafe(`${fmtInt(summary.iqarRowsMatched)} de ${fmtInt(summary.totalRowsRead)} linhas totais`),
      margin + 55,
      y + 15.6
    );

    doc.setFont("helvetica", "bold");
    doc.setTextColor(...SLATE);
    doc.text(pdfSafe("Erros A2 / Trav. >=24h:"), margin + 108, y + 15.6);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(
      pdfSafe(`${fmtInt(summary.totalErrosA2)} erros / ${fmtInt(summary.totalFlat24)} h`),
      margin + 141,
      y + 15.6
    );

    // 3. Cartões de Resumo (5 cartões proporcionais em 186 mm)
    y += 21.5;
    const cardGap = 2.6;
    const cardW = (contentW - 4 * cardGap) / 5; // 35.12 mm cada
    const cardH = 16.5;

    const pct = (n) =>
      summary.totalSeries ? `${((100 * n) / summary.totalSeries).toFixed(1).replace(".", ",")}%` : "0,0%";

    const cards = [
      {
        label: "Séries avaliadas",
        val: fmtInt(summary.totalSeries),
        sub: `${fmtInt(summary.uniqueStations)} estações`,
        bg: [255, 255, 255],
        fg: NAVY,
        bd: BORDER,
      },
      {
        label: "CONFORME",
        val: fmtInt(summary.conforme),
        sub: `${pct(summary.conforme)} (Verde)`,
        bg: OK_BG,
        fg: OK_FG,
        bd: [183, 231, 209],
      },
      {
        label: "ATENÇÃO",
        val: fmtInt(summary.atencao),
        sub: `${pct(summary.atencao)} (Amarelo)`,
        bg: ATT_BG,
        fg: ATT_FG,
        bd: [246, 218, 147],
      },
      {
        label: "NÃO CONFORME",
        val: fmtInt(summary.naoConforme),
        sub: `${pct(summary.naoConforme)} (Vermelho)`,
        bg: NC_BG,
        fg: NC_FG,
        bd: [248, 191, 191],
      },
      {
        label: "Quadro 16 (C2)",
        val: fmtInt(summary.elegivelQ16),
        sub: `${pct(summary.elegivelQ16)} elegíveis`,
        bg: [255, 255, 255],
        fg: ACCENT,
        bd: BORDER,
      },
    ];

    cards.forEach((c, idx) => {
      const cx = margin + idx * (cardW + cardGap);
      doc.setFillColor(...c.bg);
      doc.setDrawColor(...c.bd);
      doc.roundedRect(cx, y, cardW, cardH, 1.5, 1.5, "FD");

      doc.setFont("helvetica", "bold");
      doc.setFontSize(6.6);
      doc.setTextColor(...SLATE);
      doc.text(pdfSafe(c.label), cx + 2.4, y + 4.6);

      doc.setFontSize(13);
      doc.setTextColor(...c.fg);
      doc.text(pdfSafe(c.val), cx + 2.4, y + 10.8);

      doc.setFont("helvetica", "normal");
      doc.setFontSize(6.6);
      doc.setTextColor(...MUTED);
      doc.text(pdfSafe(c.sub), cx + 2.4, y + 14.6);
    });

    // 4. Tabela Completa de Triagem por Série (186 mm exatos em A4 Retrato)
    y += cardH + 4.5;

    const head = [
      [
        "Semáforo",
        "Estação / UF",
        "Pol.",
        "Reg. VA",
        "A2 / A3",
        "IQAr",
        "Dias (Q16)",
        "Média C0->C2",
        "Diagnóstico objetivo",
      ],
    ];

    const body = rows.map((r) => {
      const m0 = fmtDec(r.media_anual_c0, 1);
      const m2 = fmtDec(r.media_anual_c2, 1);
      const medStr = m0 === "-" && m2 === "-" ? "-" : `${m0} -> ${m2}`;
      const q16Str = `${r.dias_validos_c2} (${r.elegivel_q16_c2 === 1 ? "Sim" : "Não"})`;
      const estLabel = `${r.no_estacao} (${r.uf})\n${r.no_municipio || "-"} · ID ${r.id_estacao}`;
      const a2a3Str = `${fmtInt(r.n_a2_erros_va)} / ${fmtInt(r.n_a3_flat24_h)}h`;
      return [
        pdfSafe(r.status_semaforo),
        pdfSafe(estLabel),
        pdfSafe(r.poluente),
        fmtInt(r.n_va),
        pdfSafe(a2a3Str),
        fmtPct(r.pct_reprod_iqar, 1),
        pdfSafe(q16Str),
        pdfSafe(medStr),
        pdfSafe(r.motivos_triagem),
      ];
    });

    // Soma das larguras = 21 + 33 + 11 + 13 + 16 + 13 + 16 + 19 + 44 = 186 mm exatos
    doc.autoTable({
      startY: y,
      head,
      body,
      rowPageBreak: "avoid",
      margin: { left: margin, right: margin, bottom: 16 },
      theme: "grid",
      styles: {
        font: "helvetica",
        fontSize: 6.7,
        cellPadding: { top: 2.0, right: 1.8, bottom: 2.0, left: 1.8 },
        textColor: [36, 52, 71],
        lineColor: [226, 232, 240],
        lineWidth: 0.15,
        overflow: "linebreak",
        valign: "middle",
      },
      headStyles: {
        fillColor: NAVY,
        textColor: [255, 255, 255],
        fontStyle: "bold",
        fontSize: 6.7,
        halign: "left",
      },
      alternateRowStyles: {
        fillColor: [250, 251, 253],
      },
      columnStyles: {
        0: { cellWidth: 21, fontStyle: "bold", halign: "center" },
        1: { cellWidth: 33 },
        2: { cellWidth: 11, halign: "center", fontStyle: "bold" },
        3: { cellWidth: 13, halign: "right" },
        4: { cellWidth: 16, halign: "right" },
        5: { cellWidth: 13, halign: "right" },
        6: { cellWidth: 16, halign: "right" },
        7: { cellWidth: 19, halign: "right" },
        8: { cellWidth: 44 },
      },
      didParseCell: function (data) {
        if (data.section === "body" && data.column.index === 0) {
          const val = data.cell.raw;
          if (val === "CONFORME") {
            data.cell.styles.fillColor = OK_BG;
            data.cell.styles.textColor = OK_FG;
          } else if (val === "ATENÇÃO") {
            data.cell.styles.fillColor = ATT_BG;
            data.cell.styles.textColor = ATT_FG;
          } else {
            data.cell.styles.fillColor = NC_BG;
            data.cell.styles.textColor = NC_FG;
          }
        }
        if (data.section === "body" && data.column.index === 4) {
          const txt = String(data.cell.raw || "");
          const parts = txt.split("/");
          const a2 = parseInt((parts[0] || "").replace(/\D/g, ""), 10) || 0;
          const a3 = parseInt((parts[1] || "").replace(/\D/g, ""), 10) || 0;
          if (a2 > 0) {
            data.cell.styles.textColor = NC_FG;
            data.cell.styles.fontStyle = "bold";
          } else if (a3 > 0) {
            data.cell.styles.textColor = ATT_FG;
            data.cell.styles.fontStyle = "bold";
          }
        }
      },
    });

    // 5. Quadro de orientação administrativa ao final do relatório
    let finalY = doc.lastAutoTable ? doc.lastAutoTable.finalY + 5 : y + 10;
    if (finalY > pageH - 42) {
      doc.addPage();
      finalY = 16;
    }

    doc.setFillColor(...BG_LIGHT);
    doc.setDrawColor(...BORDER);
    doc.roundedRect(margin, finalY, contentW, 27, 1.5, 1.5, "FD");

    doc.setFont("helvetica", "bold");
    doc.setFontSize(7.6);
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe("Interpretação operacional do semáforo e base metodológica"), margin + 3.2, finalY + 5.0);

    doc.setFont("helvetica", "normal");
    doc.setFontSize(6.9);
    doc.setTextColor(...SLATE);
    const notes = [
      "• CONFORME (Verde): série atende aos 10 critérios objetivos e auxiliares, apta para integração ao MonitorAr e cômputo regulatório (Quadro 16).",
      "• ATENÇÃO (Amarelo): aceitação condicional com ressalva no parecer (abaixo do Quadro 16, lacunas R1, metadados R5/R6 ou travamentos < 5%).",
      "• NÃO CONFORME (Vermelho): emitir notificação técnica de retificação antes da validação definitiva (R1 >= 95%, R2 conc=IQAr, R4b, A2 VA, A3 >= 5% ou R8 < 80%).",
      "• Coluna 'A2 / A3': erros extremos/sentinelas marcados como VA (A2) e horas travadas consecutivas >= 24 h (A3). Sem imputação de lacunas.",
      "• Referências: Lei 14.850/2024; CONAMA 506/2024, 513/2026 e 518/2026; Guia Técnico MMA (2020 e 2026); Coelho et al. (2026).",
    ];
    notes.forEach((line, idx) => {
      doc.text(pdfSafe(line), margin + 3.2, finalY + 9.4 + idx * 3.8);
    });

    // 6. Rodapé paginado em todas as páginas
    const totalPages = doc.internal.getNumberOfPages();
    for (let p = 1; p <= totalPages; p++) {
      doc.setPage(p);
      doc.setDrawColor(...BORDER);
      doc.line(margin, pageH - 11.5, pageW - margin, pageH - 11.5);
      doc.setFont("helvetica", "normal");
      doc.setFontSize(7.0);
      doc.setTextColor(...MUTED);
      doc.text(
        pdfSafe(
          "IFPE Campus Recife · MPGA · Verificador MonitorAr · https://ahosesg.github.io/monitorar-conformidade/"
        ),
        margin,
        pageH - 7.2
      );
      doc.text(pdfSafe(`Página ${p} de ${totalPages}`), pageW - margin, pageH - 7.2, {
        align: "right",
      });
    }

    const ufTag =
      summary.ufFilter !== "Todas"
        ? summary.ufFilter
        : summary.ufsFound.length === 1
        ? summary.ufsFound[0]
        : "BR";
    const dateTag = now.toISOString().slice(0, 10);
    const filename = `Relatorio_Conformidade_MonitorAr_${ufTag}_${dateTag}.pdf`;
    doc.save(filename);
    return filename;
  }

  root.MonitorArPdfExport = {
    exportCompliancePdf,
  };
})(typeof self !== "undefined" ? self : this);
