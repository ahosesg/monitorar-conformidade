/**
 * pdf-export.js
 * Gerador de Relatório Técnico em PDF (A4 paisagem) para anexação em processos
 * de licenciamento ambiental (SEI / CPRH / Sisnama).
 * Requer jsPDF (window.jspdf.jsPDF) e jsPDF-AutoTable.
 */

(function (root) {
  "use strict";

  /**
   * Sanitiza caracteres fora da codificação WinAnsi (Helvetica padrão do jsPDF)
   * preservando integralmente a acentuação portuguesa (á, é, í, ó, ú, ã, õ, ç, º, µ).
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
    const doc = new jsPDF({ orientation: "landscape", unit: "mm", format: "a4" });
    const pageW = doc.internal.pageSize.getWidth(); // 297 mm
    const pageH = doc.internal.pageSize.getHeight(); // 210 mm
    const margin = 12;

    const summary = auditResult.summary;
    const rows = auditResult.rows;
    const now = new Date();
    const nowStr =
      now.toLocaleDateString("pt-BR") +
      " " +
      now.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

    // Paleta institucional (espelhando styles.css)
    const NAVY = [15, 41, 66];
    const ACCENT = [14, 90, 138];
    const SLATE = [71, 85, 105];
    const MUTED = [115, 131, 153];
    const BORDER = [218, 226, 236];
    const BG_LIGHT = [245, 247, 250];
    const OK_FG = [15, 110, 74];
    const OK_BG = [231, 247, 240];
    const ATT_FG = [146, 64, 14];
    const ATT_BG = [254, 246, 224];
    const NC_FG = [153, 27, 27];
    const NC_BG = [254, 236, 236];

    // 1. Cabeçalho institucional (faixa azul marinho)
    doc.setFillColor(...NAVY);
    doc.rect(0, 0, pageW, 24, "F");

    doc.setTextColor(255, 255, 255);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(13.5);
    doc.text(
      pdfSafe("Relatório de Verificação de Conformidade - Dados de Qualidade do Ar"),
      margin,
      10.5
    );

    doc.setFont("helvetica", "normal");
    doc.setFontSize(8.5);
    doc.setTextColor(208, 224, 240);
    doc.text(
      pdfSafe(
        "Protocolo Técnico MPGA / IFPE Recife (v1.0) | Lei nº 14.850/2024, CONAMA nº 506/2024, nº 513/2026 e Guia Técnico MMA (2020/2026)"
      ),
      margin,
      16.2
    );

    doc.setFontSize(8);
    doc.text(pdfSafe(`Emitido em ${nowStr}`), pageW - margin, 10.5, { align: "right" });
    doc.text(pdfSafe("Processamento local (sem envio a servidores)"), pageW - margin, 16.2, {
      align: "right",
    });

    // 2. Bloco de Metadados da Auditoria
    let y = 28.5;
    doc.setFillColor(...BG_LIGHT);
    doc.setDrawColor(...BORDER);
    doc.roundedRect(margin, y, pageW - 2 * margin, 14.5, 1.8, 1.8, "FD");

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

    doc.setFontSize(8);
    doc.setTextColor(...SLATE);
    doc.setFont("helvetica", "bold");
    doc.text(pdfSafe("Arquivo avaliado:"), margin + 3.5, y + 5.2);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe(metaInfo.fileName || "Arquivo local").slice(0, 72), margin + 31, y + 5.2);

    doc.setTextColor(...SLATE);
    doc.setFont("helvetica", "bold");
    doc.text(pdfSafe("Tabela IQAr:"), margin + 128, y + 5.2);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe(tabelaLabel), margin + 148, y + 5.2);

    doc.setTextColor(...SLATE);
    doc.setFont("helvetica", "bold");
    doc.text(pdfSafe("UF(s):"), margin + 3.5, y + 10.8);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe(ufsLabel).slice(0, 48), margin + 15, y + 10.8);

    doc.setTextColor(...SLATE);
    doc.setFont("helvetica", "bold");
    doc.text(pdfSafe("Anos:"), margin + 88, y + 10.8);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe(yearsLabel), margin + 98, y + 10.8);

    doc.setTextColor(...SLATE);
    doc.setFont("helvetica", "bold");
    doc.text(pdfSafe("Registros lidos (6 poluentes):"), margin + 128, y + 10.8);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(...NAVY);
    doc.text(
      pdfSafe(`${fmtInt(summary.iqarRowsMatched)} de ${fmtInt(summary.totalRowsRead)} linhas totais`),
      margin + 174,
      y + 10.8
    );

    // 3. Cartões de Resumo (Semáforo Operacional)
    y += 18;
    const cardGap = 3.5;
    const totalW = pageW - 2 * margin;
    const cardW = (totalW - 4 * cardGap) / 5;
    const cardH = 16.5;

    const pct = (n) => (summary.totalSeries ? `${((100 * n) / summary.totalSeries).toFixed(1).replace(".", ",")}%` : "0,0%");
    const cards = [
      {
        label: "Séries avaliadas",
        val: fmtInt(summary.totalSeries),
        sub: `${fmtInt(summary.uniqueStations)} estações distintas`,
        bg: [255, 255, 255],
        fg: NAVY,
        bd: BORDER,
      },
      {
        label: "CONFORME (Verde)",
        val: fmtInt(summary.conforme),
        sub: `${pct(summary.conforme)} das séries`,
        bg: OK_BG,
        fg: OK_FG,
        bd: [183, 231, 209],
      },
      {
        label: "ATENÇÃO (Amarelo)",
        val: fmtInt(summary.atencao),
        sub: `${pct(summary.atencao)} das séries`,
        bg: ATT_BG,
        fg: ATT_FG,
        bd: [246, 218, 147],
      },
      {
        label: "NÃO CONFORME (Vermelho)",
        val: fmtInt(summary.naoConforme),
        sub: `${pct(summary.naoConforme)} das séries`,
        bg: NC_BG,
        fg: NC_FG,
        bd: [248, 191, 191],
      },
      {
        label: "Elegíveis Quadro 16 (C2)",
        val: fmtInt(summary.elegivelQ16),
        sub: `${pct(summary.elegivelQ16)} com média anual`,
        bg: [255, 255, 255],
        fg: ACCENT,
        bd: BORDER,
      },
    ];

    cards.forEach((c, idx) => {
      const cx = margin + idx * (cardW + cardGap);
      doc.setFillColor(...c.bg);
      doc.setDrawColor(...c.bd);
      doc.roundedRect(cx, y, cardW, cardH, 1.6, 1.6, "FD");

      doc.setFont("helvetica", "bold");
      doc.setFontSize(7.2);
      doc.setTextColor(...SLATE);
      doc.text(pdfSafe(c.label), cx + 3.2, y + 4.8);

      doc.setFontSize(13.5);
      doc.setTextColor(...c.fg);
      doc.text(pdfSafe(c.val), cx + 3.2, y + 11.2);

      doc.setFont("helvetica", "normal");
      doc.setFontSize(7.2);
      doc.setTextColor(...MUTED);
      doc.text(pdfSafe(c.sub), cx + 3.2, y + 14.8);
    });

    // 4. Tabela Completa de Triagem por Série
    y += cardH + 4.5;

    const head = [
      [
        "Semáforo",
        "UF",
        "Estação / Município",
        "Pol.",
        "Reg. VA",
        "Erros A2",
        "Trav. >=24h",
        "Reprod. IQAr",
        "Dias (Q16)",
        "Média C0 -> C2",
        "Diagnóstico objetivo",
      ],
    ];

    const body = rows.map((r) => {
      const m0 = fmtDec(r.media_anual_c0, 2);
      const m2 = fmtDec(r.media_anual_c2, 2);
      const medStr = m0 === "-" && m2 === "-" ? "-" : `${m0} -> ${m2}`;
      const q16Str = `${r.dias_validos_c2} (${r.elegivel_q16_c2 === 1 ? "Sim" : "Não"})`;
      const estLabel = `${r.no_estacao}\n${r.no_municipio || "-"} (ID ${r.id_estacao})`;
      return [
        pdfSafe(r.status_semaforo),
        pdfSafe(r.uf),
        pdfSafe(estLabel),
        pdfSafe(r.poluente),
        fmtInt(r.n_va),
        fmtInt(r.n_a2_erros_va),
        fmtInt(r.n_a3_flat24_h),
        fmtPct(r.pct_reprod_iqar, 1),
        pdfSafe(q16Str),
        pdfSafe(medStr),
        pdfSafe(r.motivos_triagem),
      ];
    });

    doc.autoTable({
      startY: y,
      head,
      body,
      rowPageBreak: "avoid",
      margin: { left: margin, right: margin, bottom: 16 },
      theme: "grid",
      styles: {
        font: "helvetica",
        fontSize: 7.4,
        cellPadding: { top: 2.2, right: 2.2, bottom: 2.2, left: 2.2 },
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
        fontSize: 7.4,
        halign: "left",
      },
      alternateRowStyles: {
        fillColor: [250, 251, 253],
      },
      columnStyles: {
        0: { cellWidth: 25, fontStyle: "bold", halign: "center" },
        1: { cellWidth: 10, halign: "center" },
        2: { cellWidth: 42 },
        3: { cellWidth: 13, halign: "center", fontStyle: "bold" },
        4: { cellWidth: 16, halign: "right" },
        5: { cellWidth: 15, halign: "right" },
        6: { cellWidth: 17, halign: "right" },
        7: { cellWidth: 19, halign: "right" },
        8: { cellWidth: 20, halign: "right" },
        9: { cellWidth: 24, halign: "right" },
        10: { cellWidth: 72 },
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
        if (data.section === "body" && (data.column.index === 5 || data.column.index === 6)) {
          const rawNum = parseInt(String(data.cell.raw).replace(/\D/g, ""), 10) || 0;
          if (rawNum > 0) {
            data.cell.styles.textColor = data.column.index === 5 ? NC_FG : ATT_FG;
            data.cell.styles.fontStyle = "bold";
          }
        }
      },
    });

    // 5. Quadro de orientação administrativa ao final do relatório
    let finalY = doc.lastAutoTable ? doc.lastAutoTable.finalY + 5 : y + 10;
    if (finalY > pageH - 36) {
      doc.addPage();
      finalY = 16;
    }

    doc.setFillColor(...BG_LIGHT);
    doc.setDrawColor(...BORDER);
    doc.roundedRect(margin, finalY, pageW - 2 * margin, 22, 1.6, 1.6, "FD");

    doc.setFont("helvetica", "bold");
    doc.setFontSize(8);
    doc.setTextColor(...NAVY);
    doc.text(pdfSafe("Interpretação operacional do semáforo e base metodológica"), margin + 3.5, finalY + 5);

    doc.setFont("helvetica", "normal");
    doc.setFontSize(7.3);
    doc.setTextColor(...SLATE);
    const notes = [
      "• CONFORME (Verde): série atende aos 10 critérios objetivos e auxiliares, apta para integração ao MonitorAr e cômputo regulatório (Quadro 16).",
      "• ATENÇÃO (Amarelo): aceitação condicional com ressalva no parecer (ex.: abaixo do Quadro 16, pequenas lacunas R1, metadados R5/R6 ou travamentos < 5%).",
      "• NÃO CONFORME (Vermelho): emitir notificação técnica de retificação antes da validação definitiva (falha R1 >= 95%, R2 conc=IQAr, R4b conflitos, A2 erros VA, A3 >= 5% ou R8 < 80%).",
      "• Critérios sem imputação de lacunas. Referências: Lei 14.850/2024; CONAMA 506/2024, 513/2026 e 518/2026; Guia Técnico MMA (2020 e 2026); Coelho et al. (2026).",
    ];
    notes.forEach((line, idx) => {
      doc.text(pdfSafe(line), margin + 3.5, finalY + 9.5 + idx * 3.6);
    });

    // 6. Rodapé paginado em todas as páginas
    const totalPages = doc.internal.getNumberOfPages();
    for (let p = 1; p <= totalPages; p++) {
      doc.setPage(p);
      doc.setDrawColor(...BORDER);
      doc.line(margin, pageH - 11, pageW - margin, pageH - 11);
      doc.setFont("helvetica", "normal");
      doc.setFontSize(7.5);
      doc.setTextColor(...MUTED);
      doc.text(
        pdfSafe(
          "Verificador de Conformidade MonitorAr · Produto Técnico MPGA/IFPE Recife · https://ahosesg.github.io/monitorar-conformidade/"
        ),
        margin,
        pageH - 6.8
      );
      doc.text(pdfSafe(`Página ${p} de ${totalPages}`), pageW - margin, pageH - 6.8, {
        align: "right",
      });
    }

    const ufTag = summary.ufFilter !== "Todas" ? summary.ufFilter : summary.ufsFound.length === 1 ? summary.ufsFound[0] : "BR";
    const dateTag = now.toISOString().slice(0, 10);
    const filename = `Relatorio_Conformidade_MonitorAr_${ufTag}_${dateTag}.pdf`;
    doc.save(filename);
    return filename;
  }

  root.MonitorArPdfExport = {
    exportCompliancePdf,
  };
})(typeof self !== "undefined" ? self : this);
