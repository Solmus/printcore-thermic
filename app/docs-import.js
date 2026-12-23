/* PDF e NF-e (XML) como origem das etiquetas */
(function () {
  "use strict";

  /* ---------- PDF: cada página é recortada e ajustada à etiqueta ---------- */
  function recortar(c) {
    const { width: w, height: h } = c;
    const d = c.getContext("2d").getImageData(0, 0, w, h).data;
    let x0 = w, y0 = h, x1 = -1, y1 = -1;
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const i = (y * w + x) * 4;
        if (d[i] < 245 || d[i + 1] < 245 || d[i + 2] < 245) {
          if (x < x0) x0 = x;
          if (x > x1) x1 = x;
          if (y < y0) y0 = y;
          if (y > y1) y1 = y;
        }
      }
    }
    return x1 < 0 ? [0, 0, w, h] : [x0, y0, x1 - x0 + 1, y1 - y0 + 1];
  }

  async function pdfParaPaginas(bytes, larg, alt) {
    if (!window.pdfjsLib) throw new Error("Leitor de PDF não encontrado (pasta pdfjs/).");
    const tarefa = pdfjsLib.getDocument({ data: bytes.slice(), isEvalSupported: false });
    const pdf = await tarefa.promise;
    try {
      if (pdf.numPages > 100) throw new Error("PDF com mais de 100 páginas.");
      const paginas = [];
      for (let n = 1; n <= pdf.numPages; n++) {
        const page = await pdf.getPage(n);
        const base = page.getViewport({ scale: 1 });
        const escala = Math.min(8, 2400 / Math.max(base.width, base.height));
        const vp = page.getViewport({ scale: escala });
        const origem = document.createElement("canvas");
        origem.width = Math.ceil(vp.width);
        origem.height = Math.ceil(vp.height);
        const o = origem.getContext("2d", { willReadFrequently: true });
        o.fillStyle = "#fff";
        o.fillRect(0, 0, origem.width, origem.height);
        await page.render({ canvasContext: o, viewport: vp, intent: "print" }).promise;

        const [x, y, w, h] = recortar(origem);
        const destino = document.createElement("canvas");
        destino.width = larg;
        destino.height = alt;
        const ctx = destino.getContext("2d");
        ctx.fillStyle = "#fff";
        ctx.fillRect(0, 0, larg, alt);
        const margem = Math.round(larg * 0.02);
        const f = Math.min((larg - 2 * margem) / w, (alt - 2 * margem) / h);
        ctx.imageSmoothingQuality = "high";
        ctx.drawImage(origem, x, y, w, h, (larg - w * f) / 2, (alt - h * f) / 2, w * f, h * f);
        const blob = await new Promise((ok) => destino.toBlob(ok, "image/png"));
        paginas.push(new Uint8Array(await blob.arrayBuffer()));
      }
      return paginas;
    } finally {
      tarefa.destroy();
    }
  }

  /* ---------- NF-e: DANFE Simplificado em ZPL ---------- */
  function nfeParaZpl(xml, larg, alt) {
    const doc = new DOMParser().parseFromString(xml, "application/xml");
    const um = (pai, tag) => pai && pai.getElementsByTagName(tag)[0];
    const t = (pai, tag) => { const e = um(pai, tag); return e ? e.textContent.trim().replace(/[\^~]/g, " ") : ""; };
    const inf = um(doc, "infNFe");
    if (doc.getElementsByTagName("parsererror").length || !inf) throw new Error("Este XML não é uma NF-e.");
    const ide = um(inf, "ide"), emit = um(inf, "emit"), dest = um(inf, "dest"), prot = um(doc, "infProt");
    if (t(ide, "mod") !== "55") throw new Error("Somente NF-e (modelo 55) é suportada.");
    const chave = (inf.getAttribute("Id") || "").replace(/^NFe/, "");
    if (!/^[0-9A-Z]{44}$/.test(chave)) throw new Error("Chave de acesso inválida no XML.");

    const data = (s) => s.slice(0, 10).split("-").reverse().join("/");
    const docId = (p) => t(p, "CNPJ") || t(p, "CPF") || t(p, "idEstrangeiro");
    const valor = Number(t(um(inf, "ICMSTot"), "vNF") || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2 });
    const autorizada = ["100", "150"].includes(t(prot, "cStat"));

    // base de 1200 x 800 pontos (deitada, 150 x 100 mm), escalada para a etiqueta
    const s = Math.min(larg / 1200, alt / 800);
    const p = (v) => Math.round(v * s);
    const x0 = Math.round((larg - 1200 * s) / 2);
    let z = `^XA^CI28^PW${larg}^LL${alt}`;
    let y = 24;
    // col e w: posição e largura do bloco na base
    const linha = (texto, h, centro, linhas = 1, col = 24, w = 1152) => {
      z += `^FO${x0 + p(col)},${p(y)}^A0N,${p(h)},${p(h)}^FB${p(w)},${linhas},0,${centro ? "C" : "L"}^FD${texto}${centro ? "\\&" : ""}^FS`;
      y += (h + 8) * linhas;
    };
    const traco = () => { z += `^FO${x0 + p(24)},${p(y)}^GB${p(1152)},${Math.max(1, p(3))},${Math.max(1, p(3))}^FS`; y += 14; };

    linha("DANFE SIMPLIFICADO - ETIQUETA", 42, true);
    if (t(ide, "tpAmb") === "2") linha("HOMOLOGAÇÃO - SEM VALOR FISCAL", 30, true);
    if (!autorizada) linha("SEM PROTOCOLO DE AUTORIZAÇÃO NO XML", 30, true);
    linha(`${t(ide, "tpNF") === "0" ? "0 - ENTRADA" : "1 - SAÍDA"}    Nº ${t(ide, "nNF")}    SÉRIE ${t(ide, "serie")}    Emissão: ${data(t(ide, "dhEmi"))}`, 30, true);
    traco();
    linha("CHAVE DE ACESSO", 24, true);
    const modulos = /^\d+$/.test(chave) ? 277 : 519;
    const modulo = Math.max(1, Math.min(3, Math.floor((larg - p(48)) / modulos)));
    z += `^FO${Math.max(0, Math.round((larg - modulo * modulos) / 2))},${p(y)}^BY${modulo}^BCN,${p(140)},N,N,N,A^FD${chave}^FS`;
    y += 152;
    linha(chave.replace(/(.{4})/g, "$1 ").trim(), 26, true);
    if (autorizada) linha(`Protocolo: ${t(prot, "nProt")}  ${data(t(prot, "dhRecbto"))}`, 26, true);
    traco();

    const topo = y;
    const esq = (texto, h, linhas) => linha(texto, h, false, linhas, 24, 500);
    esq("EMITENTE", 24);
    esq(t(emit, "xNome"), 30, 3);
    esq(`CNPJ/CPF: ${docId(emit)}`, 26);
    esq(`IE: ${t(emit, "IE")}   UF: ${t(um(emit, "enderEmit"), "UF")}`, 26);
    const fim = y;
    y = topo;
    const dir = (texto, h, linhas) => linha(texto, h, false, linhas, 560, 616);
    const end = um(dest, "enderDest");
    dir("DESTINATÁRIO", 24);
    dir(t(dest, "xNome") || "Não identificado", 34, 2);
    dir(`CNPJ/CPF: ${docId(dest)}  IE: ${t(dest, "IE")}`, 26);
    if (end) {
      dir(`${t(end, "xLgr")}, ${t(end, "nro")} ${t(end, "xCpl")} - ${t(end, "xBairro")}`, 28, 2);
      dir(`${t(end, "xMun")}/${t(end, "UF")}  CEP ${t(end, "CEP")}`, 30);
    }
    y = Math.max(y, fim);
    traco();
    linha(`VALOR TOTAL DA NOTA: R$ ${valor}`, 36, true);
    return z + "^XZ";
  }

  window.DocsImport = { pdfParaPaginas, nfeParaZpl };
})();
