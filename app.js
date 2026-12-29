/**
 * app.js
 * Controlador da interface web do Verificador de Conformidade MonitorAr.
 * Suporta .csv, .zip, .xlsx e .xls integralmente no navegador (client-side).
 */

(function () {
  "use strict";

  const state = {
    currentFile: null,      // File ou Blob
    currentFileName: "",
    auditResult: null,      // { rows, summary }
    filterStatus: "ALL",
    filterPol: "ALL",
    searchQuery: "",
    sortKey: null,
    sortAsc: true,
    isBusy: false,
  };

  // Referências DOM
  const el = {
    dropZone: document.getElementById("dropZone"),
    fileInput: document.getElementById("fileInput"),
    selectedFilePill: document.getElementById("selectedFilePill"),
    selectedFileName: document.getElementById("selectedFileName"),
    btnDemoPe: document.getElementById("btnDemoPe"),
    btnDownloadTemplate: document.getElementById("btnDownloadTemplate"),
    btnRunAudit: document.getElementById("btnRunAudit"),
    ufSelect: document.getElementById("ufSelect"),
    progressBox: document.getElementById("progressBox"),
    progressStage: document.getElementById("progressStage"),
    progressDetail: document.getElementById("progressDetail"),
    progressFill: document.getElementById("progressFill"),
    alertBanner: document.getElementById("alertBanner"),
    alertText: document.getElementById("alertText"),
    resultsSection: document.getElementById("resultsSection"),
    resultsMeta: document.getElementById("resultsMeta"),
    btnExportPdf: document.getElementById("btnExportPdf"),
    btnExportCsv: document.getElementById("btnExportCsv"),
    btnReset: document.getElementById("btnReset"),
    kpiTotal: document.getElementById("kpiTotal"),
    kpiTotalSub: document.getElementById("kpiTotalSub"),
    kpiOk: document.getElementById("kpiOk"),
    kpiOkSub: document.getElementById("kpiOkSub"),
    kpiAtt: document.getElementById("kpiAtt"),
    kpiAttSub: document.getElementById("kpiAttSub"),
    kpiNc: document.getElementById("kpiNc"),
    kpiNcSub: document.getElementById("kpiNcSub"),
    kpiQ16: document.getElementById("kpiQ16"),
    kpiQ16Sub: document.getElementById("kpiQ16Sub"),
    distSegOk: document.getElementById("distSegOk"),
    distSegAtt: document.getElementById("distSegAtt"),
    distSegNc: document.getElementById("distSegNc"),
    distSummaryText: document.getElementById("distSummaryText"),
    polFilterSelect: document.getElementById("polFilterSelect"),
    searchInput: document.getElementById("searchInput"),
    resultsBody: document.getElementById("resultsBody"),
    tableCountInfo: document.getElementById("tableCountInfo"),
    statusPills: document.querySelectorAll("[data-status-filter]"),
    sortableHeaders: document.querySelectorAll("th.sortable"),
    modalBackdrop: document.getElementById("detailModal"),
    modalClose: document.getElementById("modalClose"),
    modalTitle: document.getElementById("modalTitle"),
    modalSub: document.getElementById("modalSub"),
    modalBody: document.getElementById("modalBody"),
  };

  function getSelectedTabela() {
    const checked = document.querySelector('input[name="tabelaIqar"]:checked');
    return checked ? checked.value : "2020";
  }

  function showError(msg) {
    el.alertText.textContent = msg;
    el.alertBanner.classList.add("visible");
  }

  function hideError() {
    el.alertBanner.classList.remove("visible");
  }

  function setProgress(visible, stage, detail, pct) {
    if (!visible) {
      el.progressBox.classList.remove("visible");
      return;
    }
    el.progressBox.classList.add("visible");
    if (stage != null) el.progressStage.textContent = stage;
    if (detail != null) el.progressDetail.textContent = detail;
    if (pct != null) el.progressFill.style.width = `${Math.max(4, Math.min(100, pct))}%`;
  }

  function setBusy(busy) {
    state.isBusy = busy;
    el.btnRunAudit.disabled = busy || !state.currentFile;
    el.btnDemoPe.disabled = busy;
  }

  function formatBytes(bytes) {
    if (!bytes) return "0 B";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtInt(n) {
    return Number.isFinite(n) ? n.toLocaleString("pt-BR") : "—";
  }

  function fmtDec(n, d) {
    return Number.isFinite(n) ? n.toFixed(d).replace(".", ",") : "—";
  }

  function setSelectedFile(file, customName) {
    state.currentFile = file;
    state.currentFileName = customName || file.name || "arquivo_dados";
    el.selectedFileName.textContent = `${state.currentFileName} (${formatBytes(file.size)})`;
    el.selectedFilePill.classList.add("visible");
    el.btnRunAudit.disabled = false;
    hideError();
  }

  function yieldFrame() {
    return new Promise((resolve) => setTimeout(resolve, 16));
  }

  /**
   * Processa um Blob/File CSV em streaming via PapaParse (chunked, baixa memória).
   */
  function parseCsvStreaming(blob, acc, totalBytes) {
    return new Promise((resolve, reject) => {
      let headerSet = false;
      let lastUpdate = 0;

      window.Papa.parse(blob, {
        header: false,
        skipEmptyLines: true,
        chunkSize: 1024 * 1024 * 2, // 2 MB por bloco
        chunk: function (results, parser) {
          try {
            const rows = results.data;
            for (let i = 0; i < rows.length; i++) {
              const row = rows[i];
              if (!headerSet) {
                acc.setHeader(row);
                headerSet = true;
              } else {
                acc.addRowArray(row);
              }
            }
            const now = performance.now();
            if (now - lastUpdate > 120) {
              lastUpdate = now;
              const cursor = results.meta && results.meta.cursor ? results.meta.cursor : 0;
              const pct = totalBytes > 0 ? Math.min(88, Math.round(15 + (cursor / totalBytes) * 73)) : 50;
              const st = acc.getStats();
              setProgress(
                true,
                "Lendo registros em fluxo local...",
                `${st.totalRowsRead.toLocaleString("pt-BR")} linhas lidas`,
                pct
              );
            }
          } catch (err) {
            parser.abort();
            reject(err);
          }
        },
        complete: function () {
          if (!headerSet) {
            reject(new Error("O arquivo CSV parece estar vazio ou sem cabeçalho válido."));
            return;
          }
          resolve();
        },
        error: function (err) {
          reject(new Error("Erro ao ler o arquivo CSV: " + (err && err.message ? err.message : err)));
        },
      });
    });
  }

  /**
   * Processa planilha Excel (.xlsx / .xls) via SheetJS.
   */
  async function parseExcelFile(blob, acc) {
    if (!window.XLSX) {
      throw new Error("Biblioteca SheetJS não carregada para leitura de planilhas Excel.");
    }
    setProgress(true, "Lendo planilha Excel...", "Convertendo primeira aba", 30);
    await yieldFrame();
    const ab = await blob.arrayBuffer();
    const wb = window.XLSX.read(ab, { type: "array", cellDates: true });
    const firstSheetName = wb.SheetNames[0];
    if (!firstSheetName) throw new Error("A planilha Excel não contém abas.");
    const sheet = wb.Sheets[firstSheetName];
    const rows = window.XLSX.utils.sheet_to_json(sheet, { header: 1, defval: "", raw: true });
    if (!rows.length) throw new Error("A primeira aba da planilha está vazia.");

    acc.setHeader(rows[0]);
    for (let i = 1; i < rows.length; i++) {
      const r = rows[i];
      if (!r || !r.length) continue;
      acc.addRowArray(r);
      if (i % 25000 === 0) {
        const pct = Math.min(88, Math.round(35 + (i / rows.length) * 53));
        setProgress(true, "Processando linhas da planilha...", `${i.toLocaleString("pt-BR")} linhas`, pct);
        await yieldFrame();
      }
    }
  }

  /**
   * Executa auditoria completa do arquivo selecionado.
   */
  async function runAudit() {
    if (!state.currentFile || state.isBusy) return;
    hideError();
    setBusy(true);
    const t0 = performance.now();

    try {
      const file = state.currentFile;
      const fname = state.currentFileName.toLowerCase();
      const tabela = getSelectedTabela();
      const ufFilter = el.ufSelect.value || "";

      const acc = window.MonitorArVerifier.createAccumulator({ tabela, ufFilter });

      let targetBlob = file;
      let targetExt = fname.split(".").pop();

      if (targetExt === "zip") {
        if (!window.JSZip) throw new Error("Biblioteca JSZip não carregada.");
        setProgress(true, "Descompactando arquivo .zip localmente...", state.currentFileName, 10);
        await yieldFrame();
        const zip = await window.JSZip.loadAsync(file);
        const candidates = Object.keys(zip.files)
          .filter((name) => {
            const entry = zip.files[name];
            if (entry.dir || name.includes("__MACOSX")) return false;
            const low = name.toLowerCase();
            return low.endsWith(".csv") || low.endsWith(".xlsx") || low.endsWith(".xls");
          })
          .sort();

        if (!candidates.length) {
          throw new Error("Nenhum arquivo .csv ou .xlsx foi encontrado dentro do pacote .zip.");
        }
        const chosen = candidates[0];
        setProgress(true, "Extraindo tabela interna do .zip...", chosen, 16);
        await yieldFrame();
        targetBlob = await zip.files[chosen].async("blob");
        targetExt = chosen.toLowerCase().split(".").pop();
      }

      if (targetExt === "xlsx" || targetExt === "xls") {
        await parseExcelFile(targetBlob, acc);
      } else {
        await parseCsvStreaming(targetBlob, acc, targetBlob.size);
      }

      setProgress(true, "Calculando janelas móveis, IQAr e Quadro 16...", "Finalizando semáforo operacional", 92);
      await yieldFrame();

      const result = acc.finalize();
      const elapsedSec = ((performance.now() - t0) / 1000).toFixed(2);
      result.summary.elapsedSec = elapsedSec;

      if (!result.rows.length) {
        const ufsHint = result.summary.ufsFound.length
          ? ` UFs presentes no arquivo: ${result.summary.ufsFound.join(", ")}.`
          : "";
        throw new Error(
          `Nenhuma série encontrada nos seis poluentes do IQAr (MP10, MP2,5, O3, CO, NO2, SO2) para o filtro selecionado.${ufsHint}`
        );
      }

      state.auditResult = result;
      state.filterStatus = "ALL";
      state.filterPol = "ALL";
      state.searchQuery = "";
      state.sortKey = null;
      el.polFilterSelect.value = "ALL";
      el.searchInput.value = "";
      updateStatusPillsUI();

      renderResults();
      setProgress(false);
      el.resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      setProgress(false);
      showError(err && err.message ? err.message : "Ocorreu um erro inesperado ao processar o arquivo.");
    } finally {
      setBusy(false);
    }
  }

  /**
   * Carrega o arquivo real de demonstração (Pernambuco 2025 — CPRH) em 1 clique.
   */
  async function loadDemoPernambuco() {
    if (state.isBusy) return;
    hideError();
    setBusy(true);
    setProgress(true, "Baixando conjunto real de Pernambuco 2025 (CPRH)...", "data/exemplo_PE_2025.zip (655 KB)", 8);

    try {
      const resp = await fetch("./data/exemplo_PE_2025.zip");
      if (!resp.ok) {
        throw new Error(`Não foi possível carregar o arquivo de demonstração (HTTP ${resp.status}).`);
      }
      const blob = await resp.blob();
      // Ajusta tabela para Guia 2020 (vigente em 2025) e filtro UF para Todas
      const r2020 = document.querySelector('input[name="tabelaIqar"][value="2020"]');
      if (r2020) r2020.checked = true;
      el.ufSelect.value = "";
      setSelectedFile(blob, "exemplo_PE_2025.zip");
      setBusy(false);
      await runAudit();
    } catch (err) {
      setProgress(false);
      setBusy(false);
      showError(err && err.message ? err.message : "Falha ao carregar o exemplo real de Pernambuco 2025.");
    }
  }

  /**
   * Gera e baixa planilha CSV modelo no esquema oficial do MonitorAr.
   */
  function downloadTemplateCsv() {
    const sample = [
      "no_fonte_dados,dh_medicao,nu_iqar,nu_concentracao,st_situacao,cd_flag,ds_flag,st_situacao_iqar,no_item_monitorado,cd_normalizado,id_estacao,cod_estacao,no_estacao,nu_latitude,nu_longitude,st_estacao,id_municipio,no_municipio,sg_uf",
      "CPRH,2026-01-01 00:00:00.000,18.000,20.400,VA,V,Válido,VA,Material Particulado com diâmetro de até 10 µm,MP10,900001,EST01,Estação Exemplo Licenciamento,-8.398889,-35.063889,O,2607208,Ipojuca,PE",
      "CPRH,2026-01-01 01:00:00.000,19.000,21.100,VA,V,Válido,VA,Material Particulado com diâmetro de até 10 µm,MP10,900001,EST01,Estação Exemplo Licenciamento,-8.398889,-35.063889,O,2607208,Ipojuca,PE",
      "CPRH,2026-01-01 00:00:00.000,12.000,30.000,VA,V,Válido,VA,Ozônio,O3,900001,EST01,Estação Exemplo Licenciamento,-8.398889,-35.063889,O,2607208,Ipojuca,PE",
    ].join("\r\n");

    const blob = new Blob(["\uFEFF" + sample], { type: "text/csv;charset=utf-8;" });
    triggerDownload(blob, "modelo_envio_monitorar.csv");
  }

  function triggerDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function renderResults() {
    const { rows, summary } = state.auditResult;
    el.resultsSection.classList.add("visible");

    const tabelaStr = summary.tabela === "2026" ? "CONAMA 506 / Guia 2026" : "Guia Técnico 2020";
    const yearsStr = summary.yearsFound.length ? summary.yearsFound.join(", ") : "—";
    el.resultsMeta.innerHTML = [
      `<span><strong>Arquivo:</strong> ${escHtml(state.currentFileName)}</span>`,
      `<span><strong>Tabela IQAr:</strong> ${escHtml(tabelaStr)}</span>`,
      `<span><strong>UF:</strong> ${escHtml(summary.ufFilter)}</span>`,
      `<span><strong>Anos:</strong> ${escHtml(yearsStr)}</span>`,
      `<span><strong>Registros (6 poluentes):</strong> ${fmtInt(summary.iqarRowsMatched)} de ${fmtInt(summary.totalRowsRead)} (${summary.elapsedSec} s)</span>`,
    ].join("");

    const pct = (n) => (summary.totalSeries ? ((100 * n) / summary.totalSeries).toFixed(1).replace(".", ",") + "%" : "0,0%");
    el.kpiTotal.textContent = fmtInt(summary.totalSeries);
    el.kpiTotalSub.textContent = `${fmtInt(summary.uniqueStations)} estações distintas`;
    el.kpiOk.textContent = fmtInt(summary.conforme);
    el.kpiOkSub.textContent = `${pct(summary.conforme)} das séries`;
    el.kpiAtt.textContent = fmtInt(summary.atencao);
    el.kpiAttSub.textContent = `${pct(summary.atencao)} das séries`;
    el.kpiNc.textContent = fmtInt(summary.naoConforme);
    el.kpiNcSub.textContent = `${pct(summary.naoConforme)} das séries`;
    el.kpiQ16.textContent = fmtInt(summary.elegivelQ16);
    el.kpiQ16Sub.textContent = `${pct(summary.elegivelQ16)} elegíveis (C2)`;

    const wOk = summary.totalSeries ? (100 * summary.conforme) / summary.totalSeries : 0;
    const wAtt = summary.totalSeries ? (100 * summary.atencao) / summary.totalSeries : 0;
    const wNc = summary.totalSeries ? (100 * summary.naoConforme) / summary.totalSeries : 0;
    el.distSegOk.style.width = `${wOk}%`;
    el.distSegAtt.style.width = `${wAtt}%`;
    el.distSegNc.style.width = `${wNc}%`;
    el.distSummaryText.textContent =
      `Erros A2 como VA: ${fmtInt(summary.totalErrosA2)} · Horas travadas ≥24 h: ${fmtInt(summary.totalFlat24)}`;

    renderTableRows();
  }

  function getFilteredRows() {
    if (!state.auditResult) return [];
    const q = state.searchQuery.trim().toLowerCase();
    let list = state.auditResult.rows.filter((r) => {
      if (state.filterStatus !== "ALL" && r.status_semaforo !== state.filterStatus) return false;
      if (state.filterPol !== "ALL" && r.poluente !== state.filterPol) return false;
      if (q) {
        const hay = `${r.uf} ${r.no_estacao} ${r.no_municipio} ${r.id_estacao} ${r.no_fonte_dados} ${r.poluente} ${r.motivos_triagem}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (state.sortKey) {
      const k = state.sortKey;
      const dir = state.sortAsc ? 1 : -1;
      list = list.slice().sort((a, b) => {
        const va = a[k];
        const vb = b[k];
        const aNaN = typeof va === "number" && !Number.isFinite(va);
        const bNaN = typeof vb === "number" && !Number.isFinite(vb);
        if (aNaN && bNaN) return 0;
        if (aNaN) return 1;
        if (bNaN) return -1;
        if (typeof va === "number" && typeof vb === "number") return (va - vb) * dir;
        return String(va).localeCompare(String(vb), "pt-BR") * dir;
      });
    }
    return list;
  }

  function renderTableRows() {
    const list = getFilteredRows();
    const total = state.auditResult ? state.auditResult.rows.length : 0;
    el.tableCountInfo.textContent = `Exibindo ${list.length} de ${total} séries estação × poluente. Clique em qualquer linha para abrir o detalhamento completo dos 10 critérios.`;

    if (!list.length) {
      el.resultsBody.innerHTML =
        '<tr><td colspan="11" style="text-align:center;padding:28px;color:#738399;">Nenhuma série corresponde aos filtros aplicados.</td></tr>';
      return;
    }

    const htmlRows = list.map((r, idx) => {
      const statusCls = r.status_semaforo === "NÃO CONFORME" ? "status-NÃO-CONFORME" : `status-${r.status_semaforo}`;
      const dotCls =
        r.status_semaforo === "CONFORME" ? "dot-ok" : r.status_semaforo === "ATENÇÃO" ? "dot-att" : "dot-nc";
      const m0 = fmtDec(r.media_anual_c0, 2);
      const m2 = fmtDec(r.media_anual_c2, 2);
      const mediaText = m0 === "—" && m2 === "—" ? "—" : `${m0} → ${m2}`;
      const repText = Number.isFinite(r.pct_reprod_iqar) ? `${fmtDec(r.pct_reprod_iqar, 1)}%` : "—";
      const repCls =
        Number.isFinite(r.pct_reprod_iqar) && r.pct_reprod_iqar < 80
          ? "val-danger"
          : Number.isFinite(r.pct_reprod_iqar) && r.pct_reprod_iqar < 95
          ? "val-warn"
          : "";
      const q16Text = `${r.dias_validos_c2} (${r.elegivel_q16_c2 === 1 ? "Sim" : "Não"})`;
      const a2Cls = r.n_a2_erros_va > 0 ? "val-danger" : "";
      const a3Cls = r.pct_a3_flat24 >= 5 ? "val-danger" : r.n_a3_flat24_h > 0 ? "val-warn" : "";

      return (
        `<tr data-row-idx="${idx}">` +
        `<td><span class="status-badge ${statusCls}"><span class="dot ${dotCls}"></span>${escHtml(r.status_semaforo)}</span></td>` +
        `<td><strong>${escHtml(r.uf)}</strong></td>` +
        `<td><div class="station-name">${escHtml(r.no_estacao)}</div><div class="station-meta">${escHtml(r.no_municipio || "Município não informado")} · ID ${escHtml(r.id_estacao)}</div></td>` +
        `<td><span class="pol-badge">${escHtml(r.poluente)}</span></td>` +
        `<td class="num">${fmtInt(r.n_va)}</td>` +
        `<td class="num ${a2Cls}">${fmtInt(r.n_a2_erros_va)}</td>` +
        `<td class="num ${a3Cls}">${fmtInt(r.n_a3_flat24_h)}</td>` +
        `<td class="num ${repCls}">${repText}</td>` +
        `<td class="num">${escHtml(q16Text)}</td>` +
        `<td class="num">${escHtml(mediaText)}</td>` +
        `<td class="motivo-cell">${escHtml(r.motivos_triagem)}</td>` +
        `</tr>`
      );
    });

    el.resultsBody.innerHTML = htmlRows.join("");
    el.resultsBody.querySelectorAll("tr[data-row-idx]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const i = Number(tr.getAttribute("data-row-idx"));
        openDetailModal(list[i]);
      });
    });
  }

  function openDetailModal(r) {
    if (!r) return;
    const statusCls = r.status_semaforo === "NÃO CONFORME" ? "status-NÃO-CONFORME" : `status-${r.status_semaforo}`;
    const dotCls =
      r.status_semaforo === "CONFORME" ? "dot-ok" : r.status_semaforo === "ATENÇÃO" ? "dot-att" : "dot-nc";

    el.modalTitle.innerHTML = `${escHtml(r.no_estacao)} <span class="pol-badge" style="vertical-align:middle;margin-left:6px;">${escHtml(r.poluente)}</span>`;
    el.modalSub.innerHTML =
      `<span class="status-badge ${statusCls}" style="margin-right:8px;"><span class="dot ${dotCls}"></span>${escHtml(r.status_semaforo)}</span>` +
      `${escHtml(r.no_municipio || "—")} / ${escHtml(r.uf)} · Fonte: ${escHtml(r.no_fonte_dados || "—")} · ID ${escHtml(r.id_estacao)}`;

    const coordStr =
      Number.isFinite(r.lat_med) && Number.isFinite(r.lon_med)
        ? `${r.lat_med}, ${r.lon_med}`
        : "Ausente/inválida";

    const items = [
      ["Registros totais / VA", `${fmtInt(r.n_total)} / ${fmtInt(r.n_va)}`],
      ["R1 Concentração ausente", `${fmtDec(r.pct_r1_ausente, 2)}%`],
      ["R2 Conc. igual ao IQAr", r.flag_r2_conc_eq_iqar ? `Sim (${fmtDec(r.pct_r2_eq, 1)}%)` : `Não (${fmtDec(r.pct_r2_eq, 1)}%)`],
      ["R4 Duplicatas / Conflitos", `${fmtInt(r.n_r4a_dup)} dup. / ${fmtInt(r.n_r4b_conflito)} confl.`],
      ["R5 cd_flag vazio / ds_flag corromp.", `${fmtDec(r.pct_cd_vazio, 1)}% / ${fmtInt(r.n_ds_corromp)}`],
      ["R6 Coordenadas medianas", coordStr],
      ["R6 Minutos :30 / Irregulares", `${fmtInt(r.n_min30)} / ${fmtInt(r.n_min_irreg)}`],
      ["A1 Negativos brutos / [-3, 0) / VA", `${fmtInt(r.n_neg_raw)} / ${fmtInt(r.n_neg_ruido_m3_0)} / ${fmtInt(r.n_neg_va)}`],
      ["A2 Sentinelas e extremos VA", `${fmtInt(r.n_a2_erros_va)}`],
      ["A3 Sensor travado ≥24 h", `${fmtInt(r.n_a3_flat24_h)} h (${fmtDec(r.pct_a3_flat24, 2)}%)`],
      ["R8 Reprodutibilidade IQAr (±1 pt)", Number.isFinite(r.pct_reprod_iqar) ? `${fmtDec(r.pct_reprod_iqar, 1)}% (${fmtInt(r.n_faixa_iqar_diff)} mud. faixa)` : "Sem pares comparáveis"],
      ["R7 Dias válidos C2 / Quadro 16", `${fmtInt(r.dias_validos_c2)} dias (${r.elegivel_q16_c2 ? "Elegível" : "Inelegível"})`],
      ["Média anual C0 (bruta VA)", fmtDec(r.media_anual_c0, 2)],
      ["Média anual C2 (depurada)", fmtDec(r.media_anual_c2, 2)],
      ["Diferença C2 − C0", Number.isFinite(r.media_anual_c0) && Number.isFinite(r.media_anual_c2) ? fmtDec(r.media_anual_c2 - r.media_anual_c0, 2) : "—"],
    ];

    let recAction = "Série apta para integração regular ao MonitorAr e acompanhamento no licenciamento.";
    if (r.status_semaforo === "NÃO CONFORME") {
      recAction = "Emitir notificação técnica ao operador/empreendedor anexando o relatório em PDF para correção dos itens críticos antes da validação definitiva.";
    } else if (r.status_semaforo === "ATENÇÃO") {
      recAction = "Integração possível com ressalva técnica registrada no parecer do licenciamento e acompanhamento das pendências apontadas.";
    }

    el.modalBody.innerHTML =
      `<div class="detail-grid">` +
      items
        .map(
          ([k, v]) =>
            `<div class="detail-item"><div class="detail-label">${escHtml(k)}</div><div class="detail-val">${escHtml(v)}</div></div>`
        )
        .join("") +
      `</div>` +
      `<div class="detail-diagnosis">` +
      `<strong>Diagnóstico objetivo da triagem</strong>` +
      `<p style="margin:0 0 8px;">${escHtml(r.motivos_triagem)}</p>` +
      `<strong>Ação recomendada ao órgão ambiental</strong>` +
      `<p style="margin:0;">${escHtml(recAction)}</p>` +
      `</div>`;

    el.modalBackdrop.classList.add("open");
    el.modalClose.focus();
  }

  function closeDetailModal() {
    el.modalBackdrop.classList.remove("open");
  }

  function updateStatusPillsUI() {
    el.statusPills.forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-status-filter") === state.filterStatus);
    });
  }

  // Event Listeners
  el.dropZone.addEventListener("click", () => el.fileInput.click());
  el.dropZone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      el.fileInput.click();
    }
  });

  el.fileInput.addEventListener("change", (e) => {
    const file = e.target.files && e.target.files[0];
    if (file) {
      setSelectedFile(file);
      runAudit();
    }
  });

  ["dragenter", "dragover"].forEach((evt) => {
    el.dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      el.dropZone.classList.add("is-dragover");
    });
  });

  ["dragleave", "drop"].forEach((evt) => {
    el.dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      el.dropZone.classList.remove("is-dragover");
    });
  });

  el.dropZone.addEventListener("drop", (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) {
      setSelectedFile(file);
      runAudit();
    }
  });

  el.btnRunAudit.addEventListener("click", runAudit);
  el.btnDemoPe.addEventListener("click", loadDemoPernambuco);
  el.btnDownloadTemplate.addEventListener("click", downloadTemplateCsv);

  el.btnExportPdf.addEventListener("click", () => {
    if (!state.auditResult) return;
    try {
      window.MonitorArPdfExport.exportCompliancePdf(state.auditResult, {
        fileName: state.currentFileName,
      });
    } catch (err) {
      showError(err && err.message ? err.message : "Erro ao gerar relatório em PDF.");
    }
  });

  el.btnExportCsv.addEventListener("click", () => {
    if (!state.auditResult) return;
    const csv = window.MonitorArVerifier.toCsvString(state.auditResult.rows);
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const s = state.auditResult.summary;
    const ufTag = s.ufFilter !== "Todas" ? s.ufFilter : s.ufsFound.length === 1 ? s.ufsFound[0] : "BR";
    triggerDownload(blob, `triagem_conformidade_${ufTag}.csv`);
  });

  el.btnReset.addEventListener("click", () => {
    state.currentFile = null;
    state.currentFileName = "";
    state.auditResult = null;
    el.fileInput.value = "";
    el.selectedFilePill.classList.remove("visible");
    el.btnRunAudit.disabled = true;
    el.resultsSection.classList.remove("visible");
    hideError();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  el.statusPills.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.filterStatus = btn.getAttribute("data-status-filter");
      updateStatusPillsUI();
      renderTableRows();
    });
  });

  el.polFilterSelect.addEventListener("change", (e) => {
    state.filterPol = e.target.value;
    renderTableRows();
  });

  el.searchInput.addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    renderTableRows();
  });

  el.sortableHeaders.forEach((th) => {
    th.addEventListener("click", () => {
      const key = th.getAttribute("data-sort-key");
      if (state.sortKey === key) {
        state.sortAsc = !state.sortAsc;
      } else {
        state.sortKey = key;
        state.sortAsc = true;
      }
      renderTableRows();
    });
  });

  el.modalClose.addEventListener("click", closeDetailModal);
  el.modalBackdrop.addEventListener("click", (e) => {
    if (e.target === el.modalBackdrop) closeDetailModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && el.modalBackdrop.classList.contains("open")) {
      closeDetailModal();
    }
  });
})();
