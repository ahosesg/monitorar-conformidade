/**
 * verifier.js
 * Motor de verificação de conformidade de dados de qualidade do ar (MonitorAr).
 * Portagem fiel em JavaScript de verificador_rapido_monitorar.py
 * (Protocolo Técnico MPGA / IFPE v1.0 — André Henrique Oliveira Santos).
 *
 * Funciona 100% no navegador (sem envio a servidores) e também em Node.js para testes.
 */

(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.MonitorArVerifier = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const IQAR_POLS = new Set(["MP10", "MP2,5", "O3", "CO", "NO2", "SO2"]);
  const ANNUAL_POLS = new Set(["MP10", "MP2,5", "NO2", "SO2"]);

  const TETO_N5 = {
    MP10: 600.0,
    "MP2,5": 300.0,
    O3: 800.0,
    CO: 50.0,
    NO2: 3750.0,
    SO2: 2620.0,
  };

  const BREAKPOINTS = {
    "2020": {
      MP10: [[0, 50, 0, 40], [50, 100, 40, 80], [100, 150, 80, 120], [150, 250, 120, 200], [250, 600, 200, 400]],
      "MP2,5": [[0, 25, 0, 40], [25, 50, 40, 80], [50, 75, 80, 120], [75, 125, 120, 200], [125, 300, 200, 400]],
      O3: [[0, 100, 0, 40], [100, 130, 40, 80], [130, 160, 80, 120], [160, 200, 120, 200], [200, 800, 200, 400]],
      CO: [[0, 9, 0, 40], [9, 11, 40, 80], [11, 13, 80, 120], [13, 15, 120, 200], [15, 50, 200, 400]],
      NO2: [[0, 200, 0, 40], [200, 240, 40, 80], [240, 320, 80, 120], [320, 1130, 120, 200], [1130, 3750, 200, 400]],
      SO2: [[0, 20, 0, 40], [20, 40, 40, 80], [40, 365, 80, 120], [365, 800, 120, 200], [800, 2620, 200, 400]],
    },
    "2026": {
      MP10: [[0, 45, 0, 40], [45, 100, 40, 80], [100, 150, 80, 120], [150, 250, 120, 200], [250, 600, 200, 400]],
      "MP2,5": [[0, 15, 0, 40], [15, 50, 40, 80], [50, 75, 80, 120], [75, 125, 120, 200], [125, 300, 200, 400]],
      O3: [[0, 100, 0, 40], [100, 130, 40, 80], [130, 160, 80, 120], [160, 200, 120, 200], [200, 800, 200, 400]],
      CO: [[0, 9, 0, 40], [9, 11, 40, 80], [11, 13, 80, 120], [13, 15, 120, 200], [15, 50, 200, 400]],
      NO2: [[0, 200, 0, 40], [200, 240, 40, 80], [240, 320, 80, 120], [320, 1130, 120, 200], [1130, 3750, 200, 400]],
      SO2: [[0, 40, 0, 40], [40, 50, 40, 80], [50, 125, 80, 120], [125, 800, 120, 200], [800, 2620, 200, 400]],
    },
  };

  /**
   * Arredondamento half-to-even (ABNT NBR 5891 / NumPy / Guia Técnico 2026).
   */
  function roundHalfToEven(value, decimals) {
    if (!Number.isFinite(value)) return NaN;
    const factor = decimals === 0 ? 1 : Math.pow(10, decimals);
    const scaled = value * factor;
    const floor = Math.floor(scaled);
    const diff = scaled - floor;
    let rounded;
    if (Math.abs(diff - 0.5) < 1e-11) {
      rounded = floor % 2 === 0 ? floor : floor + 1;
    } else {
      rounded = Math.round(scaled);
    }
    return rounded / factor;
  }

  function roundStd(value, decimals) {
    if (!Number.isFinite(value)) return NaN;
    return roundHalfToEven(value, decimals);
  }

  function normalizePol(raw) {
    if (raw == null) return "";
    const s = String(raw).trim();
    if (IQAR_POLS.has(s)) return s;
    const up = s.toUpperCase().replace(/\s+/g, "");
    if (up === "MP10" || up === "PM10") return "MP10";
    if (up === "MP2,5" || up === "MP2.5" || up === "PM2,5" || up === "PM2.5") return "MP2,5";
    if (up === "O3" || up === "O₃") return "O3";
    if (up === "CO") return "CO";
    if (up === "NO2" || up === "NO₂") return "NO2";
    if (up === "SO2" || up === "SO₂") return "SO2";
    return s;
  }

  function parseNumber(raw) {
    if (raw == null) return NaN;
    if (typeof raw === "number") return Number.isFinite(raw) ? raw : NaN;
    const s = String(raw).trim();
    if (!s) return NaN;
    const norm = s.replace(",", ".");
    const n = Number(norm);
    return Number.isFinite(n) ? n : NaN;
  }

  /**
   * Analisa data/hora como timestamp UTC determinístico (independente de fuso local).
   * Aceita YYYY-MM-DD HH:MM:SS(.fff), YYYY-MM-DDTHH:MM:SS, DD/MM/YYYY HH:MM(:SS) e objeto Date.
   */
  function parseTimestamp(raw) {
    if (raw == null) return null;
    if (raw instanceof Date && Number.isFinite(raw.getTime())) {
      const y = raw.getFullYear();
      const mo = raw.getMonth() + 1;
      const d = raw.getDate();
      const h = raw.getHours();
      const mi = raw.getMinutes();
      const se = raw.getSeconds();
      const ts = Date.UTC(y, mo - 1, d, h, mi, se);
      const tsHora = Date.UTC(y, mo - 1, d, h, 0, 0);
      return { ts, tsHora, year: y, month: mo, day: d, minute: mi };
    }
    const s = String(raw).trim();
    if (!s) return null;

    // Formato ISO / MonitorAr: YYYY-MM-DD HH:MM:SS...
    let m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?/.exec(s);
    if (m) {
      const y = +m[1], mo = +m[2], d = +m[3], h = +m[4], mi = +m[5], se = m[6] ? +m[6] : 0;
      if (mo >= 1 && mo <= 12 && d >= 1 && d <= 31 && h <= 23 && mi <= 59 && se <= 59) {
        return {
          ts: Date.UTC(y, mo - 1, d, h, mi, se),
          tsHora: Date.UTC(y, mo - 1, d, h, 0, 0),
          year: y,
          month: mo,
          day: d,
          minute: mi,
        };
      }
    }

    // Formato BR de planilhas Excel: DD/MM/YYYY HH:MM(:SS)
    m = /^(\d{2})\/(\d{2})\/(\d{4})[ T](\d{2}):(\d{2})(?::(\d{2}))?/.exec(s);
    if (m) {
      const d = +m[1], mo = +m[2], y = +m[3], h = +m[4], mi = +m[5], se = m[6] ? +m[6] : 0;
      if (mo >= 1 && mo <= 12 && d >= 1 && d <= 31 && h <= 23 && mi <= 59 && se <= 59) {
        return {
          ts: Date.UTC(y, mo - 1, d, h, mi, se),
          tsHora: Date.UTC(y, mo - 1, d, h, 0, 0),
          year: y,
          month: mo,
          day: d,
          minute: mi,
        };
      }
    }

    return null;
  }

  function calcIqarSingle(conc, pol, tableBps) {
    if (!Number.isFinite(conc) || conc < 0.0) return NaN;
    const cv = pol === "CO" ? roundHalfToEven(conc, 1) : roundHalfToEven(conc, 0);
    const bps = tableBps[pol];
    for (let i = 0; i < bps.length; i++) {
      const [cIni, cFin, iIni, iFin] = bps[i];
      if ((i === 0 && cv >= cIni && cv <= cFin) || (i > 0 && cv > cIni && cv <= cFin)) {
        return iIni + ((iFin - iIni) / (cFin - cIni)) * (cv - cIni);
      }
    }
    const last = bps[bps.length - 1];
    if (cv > last[1]) {
      return last[2] + ((last[3] - last[2]) / (last[1] - last[0])) * (cv - last[0]);
    }
    return NaN;
  }

  function iqarBand(val) {
    if (!Number.isFinite(val) || val < 0.0) return 0;
    const vr = roundHalfToEven(val, 0);
    if (vr <= 40) return 1;
    if (vr <= 80) return 2;
    if (vr <= 120) return 3;
    if (vr <= 200) return 4;
    return 5;
  }

  function medianNumeric(arr) {
    if (!arr.length) return NaN;
    const sorted = arr.slice().sort((a, b) => a - b);
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 !== 0 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2.0;
  }

  /**
   * Mapeia cabeçalho de CSV/XLSX para índices de colunas (priorizando o padrão MonitorAr).
   */
  function resolveColumnMap(rawHeaders) {
    const clean = rawHeaders.map((h) => String(h || "").replace(/^\uFEFF/, "").trim().toLowerCase());
    function findCol(candidates) {
      for (const c of candidates) {
        const idx = clean.indexOf(c);
        if (idx !== -1) return idx;
      }
      return -1;
    }

    const sitItemIdx = findCol(["st_situacao_item"]);
    const sitIdx = sitItemIdx !== -1 ? sitItemIdx : findCol(["st_situacao", "situacao", "status", "validacao"]);

    return {
      sg_uf: findCol(["sg_uf", "uf", "estado"]),
      no_fonte_dados: findCol(["no_fonte_dados", "fonte_dados", "fonte", "orgao"]),
      id_estacao: findCol(["id_estacao", "cod_estacao", "codigo_estacao"]),
      no_estacao: findCol(["no_estacao", "estacao", "nome_estacao"]),
      no_municipio: findCol(["no_municipio", "municipio", "cidade"]),
      nu_latitude: findCol(["nu_latitude", "latitude", "lat"]),
      nu_longitude: findCol(["nu_longitude", "longitude", "lon", "lng"]),
      cd_normalizado: findCol(["cd_normalizado", "poluente", "parametro", "cd_poluente"]),
      dh_medicao: findCol(["dh_medicao", "data_hora", "datahora", "timestamp", "datetime"]),
      nu_concentracao: findCol(["nu_concentracao", "concentracao", "valor", "conc"]),
      nu_iqar: findCol(["nu_iqar", "iqar", "indice"]),
      st_sit: sitIdx,
      st_sit_name: sitItemIdx !== -1 ? "st_situacao_item" : "st_situacao",
      st_situacao_iqar: findCol(["st_situacao_iqar", "situacao_iqar"]),
      cd_flag: findCol(["cd_flag", "flag", "codigo_flag"]),
      ds_flag: findCol(["ds_flag", "descricao_flag", "desc_flag"]),
    };
  }

  /**
   * Acumulador streaming para processar arquivos de dezenas ou centenas de MB no navegador.
   */
  function createAccumulator(options) {
    const opts = options || {};
    const ufFilter = opts.ufFilter ? String(opts.ufFilter).trim().toUpperCase() : "";
    const tabela = opts.tabela === "2026" ? "2026" : "2020";

    let colMap = null;
    let totalRowsRead = 0;
    let iqarRowsMatched = 0;
    const ufsSeen = new Set();
    const yearsSeen = new Set();
    const groups = new Map();
    let seqCounter = 0;

    function setHeader(headers) {
      colMap = resolveColumnMap(headers);
      if (colMap.cd_normalizado === -1 || colMap.dh_medicao === -1) {
        throw new Error(
          "Colunas obrigatórias não encontradas. Verifique se o arquivo possui pelo menos 'cd_normalizado' (ou 'poluente') e 'dh_medicao' (ou 'data_hora')."
        );
      }
      return colMap;
    }

    function addRowArray(row) {
      if (!colMap) return;
      totalRowsRead++;

      const pol = normalizePol(row[colMap.cd_normalizado]);
      if (!IQAR_POLS.has(pol)) return;

      const uf = colMap.sg_uf !== -1 && row[colMap.sg_uf] != null ? String(row[colMap.sg_uf]).trim().toUpperCase() : "";
      if (uf) ufsSeen.add(uf);
      if (ufFilter && uf !== ufFilter) return;

      iqarRowsMatched++;

      const idEstRaw = colMap.id_estacao !== -1 && row[colMap.id_estacao] != null ? String(row[colMap.id_estacao]).trim() : "";
      const noEstRaw = colMap.no_estacao !== -1 && row[colMap.no_estacao] != null ? String(row[colMap.no_estacao]).trim() : "";
      const idEst = idEstRaw || noEstRaw || "SEM_ID";
      const noEst = noEstRaw || idEst;
      const noMun = colMap.no_municipio !== -1 && row[colMap.no_municipio] != null ? String(row[colMap.no_municipio]).trim() : "";
      const fonte = colMap.no_fonte_dados !== -1 && row[colMap.no_fonte_dados] != null ? String(row[colMap.no_fonte_dados]).trim() : "";

      const key = `${uf}\x1f${idEst}\x1f${pol}`;
      let g = groups.get(key);
      if (!g) {
        g = {
          uf,
          idEst,
          pol,
          noEst,
          noMun,
          fonte,
          minTs: Infinity,
          nTotal: 0,
          nVa: 0,
          nR1: 0,
          nPares: 0,
          nParesEq: 0,
          dupMap: new Map(),
          nCdVazio: 0,
          nDsCorromp: 0,
          lats: [],
          lons: [],
          nMin30: 0,
          nMinIrr: 0,
          hasValidTs: false,
          nNegRaw: 0,
          nNegM30: 0,
          nNegVa: 0,
          // Registros com ts válido para série horária ordenada
          records: [],
        };
        groups.set(key, g);
      }

      g.nTotal++;

      const dhRaw = row[colMap.dh_medicao] != null ? String(row[colMap.dh_medicao]).trim() : "";
      const parsedTs = parseTimestamp(row[colMap.dh_medicao]);
      const conc = colMap.nu_concentracao !== -1 ? parseNumber(row[colMap.nu_concentracao]) : NaN;
      const iqarPub = colMap.nu_iqar !== -1 ? parseNumber(row[colMap.nu_iqar]) : NaN;
      const stSit = colMap.st_sit !== -1 && row[colMap.st_sit] != null ? String(row[colMap.st_sit]).trim() : "";
      const stIqar = colMap.st_situacao_iqar !== -1 && row[colMap.st_situacao_iqar] != null ? String(row[colMap.st_situacao_iqar]).trim() : "";
      const cdFlag = colMap.cd_flag !== -1 && row[colMap.cd_flag] != null ? String(row[colMap.cd_flag]).trim() : "";
      const dsFlag = colMap.ds_flag !== -1 && row[colMap.ds_flag] != null ? String(row[colMap.ds_flag]).trim() : "";
      const lat = colMap.nu_latitude !== -1 ? parseNumber(row[colMap.nu_latitude]) : NaN;
      const lon = colMap.nu_longitude !== -1 ? parseNumber(row[colMap.nu_longitude]) : NaN;

      const isVA = stSit === "VA";
      const isIqarVA = stIqar === "VA";

      if (isVA) g.nVa++;
      if (!Number.isFinite(conc)) g.nR1++;

      // R2: conc == iqar
      if (Number.isFinite(conc) && Number.isFinite(iqarPub) && conc > 0 && iqarPub > 0) {
        g.nPares++;
        if (Math.abs(conc - iqarPub) < 1e-6) g.nParesEq++;
      }

      // R4: duplicatas e conflitos por dh_medicao
      let dup = g.dupMap.get(dhRaw);
      if (!dup) {
        dup = { size: 1, hasVal: Number.isFinite(conc), val: conc, conflict: false };
        g.dupMap.set(dhRaw, dup);
      } else {
        dup.size++;
        if (Number.isFinite(conc)) {
          if (!dup.hasVal) {
            dup.hasVal = true;
            dup.val = conc;
          } else if (dup.val !== conc) {
            dup.conflict = true;
          }
        }
      }

      // R5: flags
      if (cdFlag === "") g.nCdVazio++;
      if (dsFlag.indexOf("\ufffd") !== -1 || dsFlag.indexOf("?") !== -1) g.nDsCorromp++;

      // R6: coordenadas e minutos
      if (Number.isFinite(lat)) g.lats.push(lat);
      if (Number.isFinite(lon)) g.lons.push(lon);

      if (parsedTs) {
        g.hasValidTs = true;
        yearsSeen.add(parsedTs.year);
        if (parsedTs.ts < g.minTs) {
          g.minTs = parsedTs.ts;
          g.noEst = noEst;
          g.noMun = noMun;
          g.fonte = fonte;
        }
        if (parsedTs.minute === 30) {
          g.nMin30++;
        } else if (parsedTs.minute !== 0) {
          g.nMinIrr++;
        }
        g.records.push({
          seq: seqCounter++,
          ts: parsedTs.ts,
          tsHora: parsedTs.tsHora,
          year: parsedTs.year,
          month: parsedTs.month,
          day: parsedTs.day,
          conc,
          iqarPub,
          isVA,
          isIqarVA,
        });
      } else {
        // DuckDB ORDER BY coloca NULLs por último; se já houver ts válido não sobrescreve
        if (g.minTs === Infinity) {
          g.noEst = noEst;
          g.noMun = noMun;
          g.fonte = fonte;
        }
      }

      // A1: negativos
      if (Number.isFinite(conc) && conc < 0) {
        g.nNegRaw++;
        if (conc >= -3.0) g.nNegM30++;
        if (isVA) g.nNegVa++;
      }
    }

    function finalize() {
      const tableBps = BREAKPOINTS[tabela];
      const results = [];

      for (const g of groups.values()) {
        const nTotal = g.nTotal;
        const nVa = g.nVa;
        const pctR1 = nTotal ? roundStd((100.0 * g.nR1) / nTotal, 2) : 0.0;

        // R2
        const pctEq = g.nPares ? roundStd((100.0 * g.nParesEq) / g.nPares, 2) : 0.0;
        const flagR2 = g.nPares >= 24 && pctEq >= 95.0 ? 1 : 0;

        // R4
        let nR4a = 0;
        let nR4b = 0;
        for (const dup of g.dupMap.values()) {
          if (dup.size > 1) {
            if (dup.conflict) {
              nR4b++;
            } else {
              nR4a += dup.size - 1;
            }
          }
        }
        g.dupMap.clear();

        // R5
        const pctCdVazio = nTotal ? roundStd((100.0 * g.nCdVazio) / nTotal, 1) : 0.0;
        const nDsCorromp = g.nDsCorromp;

        // R6
        const flagUfVazia = g.uf === "" ? 1 : 0;
        const latMed = medianNumeric(g.lats);
        const lonMed = medianNumeric(g.lons);
        const flagCoordInv =
          !Number.isFinite(latMed) ||
          !Number.isFinite(lonMed) ||
          latMed < -34 ||
          latMed > 6 ||
          lonMed < -74.5 ||
          lonMed > -34
            ? 1
            : 0;
        const nMin30 = g.hasValidTs ? g.nMin30 : 0;
        const nMinIrr = g.hasValidTs ? g.nMinIrr : 0;

        // Ordena registros por ts crescente e mantém o primeiro por tsHora (equivalente a groupby("ts_hora").first())
        g.records.sort((a, b) => a.ts - b.ts || a.seq - b.seq);
        const gh = [];
        let lastHora = NaN;
        const yearCounts = new Map();
        for (let i = 0; i < g.records.length; i++) {
          const rec = g.records[i];
          if (rec.tsHora !== lastHora) {
            gh.push(rec);
            lastHora = rec.tsHora;
            yearCounts.set(rec.year, (yearCounts.get(rec.year) || 0) + 1);
          }
        }

        // Série VA horária
        const vaRows = [];
        for (let i = 0; i < gh.length; i++) {
          if (gh[i].isVA && Number.isFinite(gh[i].conc)) {
            vaRows.push(gh[i]);
          }
        }

        // A2: sentinelas e extremos recorrentes
        const tetoN5 = TETO_N5[g.pol];
        let nA2Sent = 0;
        const extFreq = new Map();
        for (let i = 0; i < vaRows.length; i++) {
          const c = vaRows[i].conc;
          if (c <= -999.0 || c >= 9999.0) nA2Sent++;
          if (c <= -999.0 || c >= tetoN5) {
            extFreq.set(c, (extFreq.get(c) || 0) + 1);
          }
        }
        const recVals = new Set();
        for (const [val, cnt] of extFreq.entries()) {
          if (cnt >= 10) recVals.add(val);
        }
        let nA2Rec = 0;
        if (recVals.size > 0) {
          for (let i = 0; i < vaRows.length; i++) {
            if (recVals.has(vaRows[i].conc)) nA2Rec++;
          }
        }

        // A3: flatline >= 24h (não nulo)
        const isFlat24 = new Uint8Array(vaRows.length);
        let nA3Flat24 = 0;
        if (vaRows.length > 0) {
          let runStart = 0;
          for (let i = 1; i <= vaRows.length; i++) {
            const continues =
              i < vaRows.length &&
              vaRows[i].tsHora - vaRows[i - 1].tsHora === 3600000 &&
              vaRows[i].conc === vaRows[i - 1].conc;
            if (!continues) {
              const runLen = i - runStart;
              if (runLen >= 24 && vaRows[runStart].conc !== 0) {
                for (let j = runStart; j < i; j++) {
                  isFlat24[j] = 1;
                }
                nA3Flat24 += runLen;
              }
              runStart = i;
            }
          }
        }
        const pctA3Flat24 = vaRows.length ? roundStd((100.0 * nA3Flat24) / vaRows.length, 2) : 0.0;

        // R7 (Quadro 16) e Médias C0 vs C2
        let yearRef = 2025;
        let maxYearCnt = -1;
        for (const [yr, cnt] of yearCounts.entries()) {
          if (cnt > maxYearCnt || (cnt === maxYearCnt && yr < yearRef)) {
            maxYearCnt = cnt;
            yearRef = yr;
          }
        }
        const q1Min = yearRef % 4 === 0 ? 61 : 60;
        const q2Min = 62;
        const q3Min = 61;

        function calcQ16AndMean(rowsSubset) {
          if (!rowsSubset.length) return { dias: 0, eleg: 0, mean: NaN };
          const dayMap = new Map();
          for (let i = 0; i < rowsSubset.length; i++) {
            const r = rowsSubset[i];
            const dk = r.year * 10000 + r.month * 100 + r.day;
            let dm = dayMap.get(dk);
            if (!dm) {
              const quad = r.month <= 4 ? 1 : r.month <= 8 ? 2 : 3;
              dm = { quad, sum: r.conc, count: 1 };
              dayMap.set(dk, dm);
            } else {
              dm.sum += r.conc;
              dm.count++;
            }
          }
          let q1 = 0, q2 = 0, q3 = 0, validDays = 0, sumMeans = 0;
          for (const dm of dayMap.values()) {
            if (dm.count >= 16) {
              validDays++;
              if (dm.quad === 1) q1++;
              else if (dm.quad === 2) q2++;
              else q3++;
              sumMeans += dm.sum / dm.count;
            }
          }
          const eleg = q1 >= q1Min && q2 >= q2Min && q3 >= q3Min ? 1 : 0;
          const meanVal = ANNUAL_POLS.has(g.pol) && validDays > 0 ? sumMeans / validDays : NaN;
          return { dias: validDays, eleg, mean: meanVal };
        }

        const resC0 = calcQ16AndMean(vaRows);
        const vaC2 = [];
        if (vaRows.length > 0 && flagR2 === 0) {
          const negCut = g.pol === "MP10" || g.pol === "MP2,5" ? -3.0 : 0.0;
          for (let i = 0; i < vaRows.length; i++) {
            const c = vaRows[i].conc;
            if (
              c >= negCut &&
              !(c <= -999.0 || c >= 9999.0 || recVals.has(c)) &&
              !isFlat24[i]
            ) {
              vaC2.push(vaRows[i]);
            }
          }
        }
        const resC2 = calcQ16AndMean(vaC2);

        // R8: Reprodutibilidade do IQAr (janela móvel baseada em tempo exato, igual ao Pandas rolling("8h"/"24h"))
        const nGh = gh.length;
        const cwin = new Float64Array(nGh);
        if (g.pol === "NO2") {
          for (let i = 0; i < nGh; i++) {
            cwin[i] = gh[i].isVA && Number.isFinite(gh[i].conc) ? gh[i].conc : NaN;
          }
        } else {
          const winMs = g.pol === "O3" || g.pol === "CO" ? 8 * 3600000 : 24 * 3600000;
          const minPeriods = g.pol === "O3" || g.pol === "CO" ? 6 : 16;
          let left = 0;
          for (let i = 0; i < nGh; i++) {
            const tCur = gh[i].tsHora;
            // Pandas time-based rolling("8h"/"24h") é (t - W, t], remove quando tCur - tLeft >= winMs
            while (left <= i && tCur - gh[left].tsHora >= winMs) {
              left++;
            }
            let sum = 0.0;
            let validCnt = 0;
            for (let k = left; k <= i; k++) {
              if (gh[k].isVA && Number.isFinite(gh[k].conc)) {
                sum += gh[k].conc;
                validCnt++;
              }
            }
            cwin[i] = validCnt >= minPeriods ? sum / validCnt : NaN;
          }
        }

        let nCompIq = 0;
        let nReprodOk = 0;
        let nFaixaDiff = 0;
        for (let i = 0; i < nGh; i++) {
          const iqPub = gh[i].isIqarVA && Number.isFinite(gh[i].iqarPub) ? gh[i].iqarPub : NaN;
          if (!Number.isFinite(iqPub)) continue;
          const iqCalc = calcIqarSingle(cwin[i], g.pol, tableBps);
          if (!Number.isFinite(iqCalc)) continue;
          nCompIq++;
          if (Math.abs(iqCalc - iqPub) <= 1.0) nReprodOk++;
          if (iqarBand(iqPub) !== iqarBand(iqCalc)) nFaixaDiff++;
        }
        const pctReprod = nCompIq > 0 ? roundStd((100.0 * nReprodOk) / nCompIq, 1) : NaN;

        // Classificação pelo Semáforo Operacional (Protocolo MPGA/IFPE)
        const motivosVermelho = [];
        const motivosAmarelo = [];

        if (pctR1 >= 95.0) {
          motivosVermelho.push(`R1: concentração ausente (${pctR1}%)`);
        } else if (pctR1 > 5.0) {
          motivosAmarelo.push(`R1: lacunas de concentração (${pctR1}%)`);
        }

        if (flagR2 === 1) {
          motivosVermelho.push(`R2: concentração = IQAr (${pctEq}%)`);
        }
        if (nR4b > 0) {
          motivosVermelho.push(`R4b: ${nR4b} conflitos temporais`);
        }
        if (nA2Sent > 0 || nA2Rec > 0) {
          motivosVermelho.push(`A2: ${nA2Sent + nA2Rec} sentinelas/extremos recorrentes como VA`);
        }
        if (Number.isFinite(pctReprod) && pctReprod < 80.0) {
          motivosVermelho.push(`R8: IQAr reproduzível em apenas ${pctReprod.toFixed(1)}% (<80%)`);
        } else if (Number.isFinite(pctReprod) && pctReprod < 95.0) {
          motivosAmarelo.push(`R8: IQAr reproduzível em ${pctReprod.toFixed(1)}% (80–95%)`);
        }

        if (pctA3Flat24 >= 5.0) {
          motivosVermelho.push(`A3: sensor travado ≥24 h em ${pctA3Flat24}% das horas`);
        } else if (nA3Flat24 > 0) {
          motivosAmarelo.push(`A3: ${nA3Flat24} h travadas ≥24 h (${pctA3Flat24}%)`);
        }

        if (flagUfVazia || flagCoordInv) {
          motivosAmarelo.push("R6: metadado UF/coordenada inconsistente");
        }
        if (nDsCorromp > 0) {
          motivosAmarelo.push(`R5: ${nDsCorromp} flags com codificação corrompida`);
        }
        if (resC2.eleg === 0) {
          motivosAmarelo.push(`R7: não atinge Quadro 16 (${resC2.dias} dias válidos)`);
        }

        let status = "CONFORME";
        if (motivosVermelho.length > 0) status = "NÃO CONFORME";
        else if (motivosAmarelo.length > 0) status = "ATENÇÃO";

        const allMotivos = motivosVermelho.concat(motivosAmarelo);
        const motivos = allMotivos.length > 0 ? allMotivos.join("; ") : "Todos os critérios atendidos";

        results.push({
          uf: g.uf || "SEM_UF",
          id_estacao: g.idEst,
          no_estacao: g.noEst,
          no_municipio: g.noMun,
          no_fonte_dados: g.fonte,
          poluente: g.pol,
          status_semaforo: status,
          n_total: nTotal,
          n_va: nVa,
          pct_r1_ausente: pctR1,
          flag_r2_conc_eq_iqar: flagR2,
          pct_r2_eq: pctEq,
          n_r4a_dup: nR4a,
          n_r4b_conflito: nR4b,
          pct_cd_vazio: pctCdVazio,
          n_ds_corromp: nDsCorromp,
          flag_uf_vazia: flagUfVazia,
          flag_coord_inv: flagCoordInv,
          lat_med: Number.isFinite(latMed) ? roundStd(latMed, 5) : NaN,
          lon_med: Number.isFinite(lonMed) ? roundStd(lonMed, 5) : NaN,
          n_a2_erros_va: nA2Sent + nA2Rec,
          n_a3_flat24_h: nA3Flat24,
          pct_a3_flat24: pctA3Flat24,
          n_neg_raw: g.nNegRaw,
          n_neg_ruido_m3_0: g.nNegM30,
          n_neg_va: g.nNegVa,
          pct_reprod_iqar: pctReprod,
          n_comp_iqar: nCompIq,
          n_faixa_iqar_diff: nFaixaDiff,
          dias_validos_c0: resC0.dias,
          elegivel_q16_c0: resC0.eleg,
          dias_validos_c2: resC2.dias,
          elegivel_q16_c2: resC2.eleg,
          media_anual_c0: Number.isFinite(resC0.mean) ? roundStd(resC0.mean, 2) : NaN,
          media_anual_c2: Number.isFinite(resC2.mean) ? roundStd(resC2.mean, 2) : NaN,
          n_min30: nMin30,
          n_min_irreg: nMinIrr,
          motivos_triagem: motivos,
          motivos_vermelho: motivosVermelho,
          motivos_amarelo: motivosAmarelo,
        });
      }

      const orderMap = { "NÃO CONFORME": 0, "ATENÇÃO": 1, CONFORME: 2 };
      results.sort((a, b) => {
        if (orderMap[a.status_semaforo] !== orderMap[b.status_semaforo]) {
          return orderMap[a.status_semaforo] - orderMap[b.status_semaforo];
        }
        if (a.uf !== b.uf) return a.uf < b.uf ? -1 : 1;
        if (a.no_estacao !== b.no_estacao) return a.no_estacao < b.no_estacao ? -1 : 1;
        if (a.poluente !== b.poluente) return a.poluente < b.poluente ? -1 : 1;
        return 0;
      });

      const summary = {
        totalSeries: results.length,
        uniqueStations: new Set(results.map((r) => `${r.uf}|${r.id_estacao}`)).size,
        conforme: results.filter((r) => r.status_semaforo === "CONFORME").length,
        atencao: results.filter((r) => r.status_semaforo === "ATENÇÃO").length,
        naoConforme: results.filter((r) => r.status_semaforo === "NÃO CONFORME").length,
        elegivelQ16: results.filter((r) => r.elegivel_q16_c2 === 1).length,
        totalErrosA2: results.reduce((s, r) => s + r.n_a2_erros_va, 0),
        totalFlat24: results.reduce((s, r) => s + r.n_a3_flat24_h, 0),
        totalRowsRead,
        iqarRowsMatched,
        ufsFound: Array.from(ufsSeen).sort(),
        yearsFound: Array.from(yearsSeen).sort((a, b) => a - b),
        sitColUsed: colMap ? colMap.st_sit_name : "st_situacao",
        tabela,
        ufFilter: ufFilter || "Todas",
      };

      return { rows: results, summary };
    }

    return {
      setHeader,
      addRowArray,
      finalize,
      getStats: () => ({ totalRowsRead, iqarRowsMatched }),
    };
  }

  /**
   * Converte resultado para CSV no mesmo esquema de 28 colunas de triagem_conformidade.csv.
   */
  function toCsvString(rows) {
    const cols = [
      "uf", "id_estacao", "no_estacao", "no_municipio", "no_fonte_dados", "poluente",
      "status_semaforo", "n_total", "n_va", "pct_r1_ausente", "flag_r2_conc_eq_iqar",
      "n_r4a_dup", "n_r4b_conflito", "n_a2_erros_va", "n_a3_flat24_h", "pct_a3_flat24",
      "n_neg_raw", "n_neg_ruido_m3_0", "n_neg_va", "pct_reprod_iqar", "n_faixa_iqar_diff",
      "dias_validos_c2", "elegivel_q16_c2", "media_anual_c0", "media_anual_c2",
      "n_min30", "n_min_irreg", "motivos_triagem",
    ];
    const esc = (v) => {
      if (v == null || (typeof v === "number" && !Number.isFinite(v))) return "";
      const s = String(v);
      return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const lines = [cols.join(",")];
    for (const r of rows) {
      lines.push(cols.map((c) => esc(r[c])).join(","));
    }
    return "\uFEFF" + lines.join("\r\n");
  }

  return {
    IQAR_POLS,
    ANNUAL_POLS,
    BREAKPOINTS,
    roundHalfToEven,
    parseTimestamp,
    calcIqarSingle,
    iqarBand,
    createAccumulator,
    toCsvString,
  };
});
