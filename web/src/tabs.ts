// Pestañas del panel de análisis. Cada una recibe el contenedor, el nivel y el código de la unidad.
import { D, cargar, nombreDe, agregadoDe, serieDe, type Nivel, type Serie } from "./data";
import { S, set } from "./state";
import { num, escapar, esNulo, unidadCorta } from "./format";
import { lineas, sparkline, perfilZ, COLORES } from "./charts";
import { colorPerfil } from "./scales";
import { cuotaHipoteca } from "./calc";

/* eslint-disable @typescript-eslint/no-explicit-any */
const A = () => String(S.anio);
const html = (el: HTMLElement, s: string) => { el.innerHTML = s; };
const nota = (t: string, warn = false) => `<div class="note${warn ? " warn" : ""}">${t}</div>`;
const q = (k: string) => `<p class="q">${escapar(D.meta.metodologia[k]?.pregunta ?? "")}</p>`;
const esPct = (u: string) => u.startsWith("%");
const GRUPOS: Record<string, string> = {
  asequibilidad: "Asequibilidad", compra: "Compra", alquiler: "Alquiler", socioeconomico: "Socioeconómico",
  demografia: "Demografía", hogares: "Hogares", derivadas: "Derivadas", otros: "Otros",
};
const OCULTAS = new Set(["esfuerzo", "esfuerzo_q1", "dispersion_mensual_relativa", "dispersion_anual_m2_relativa"]);
const POR_SUMA = new Set(["num_hogares", "poblacion", "personas_extranjeras", "num_centros_sanitarios"]);

/** Bloque de datos de un módulo para municipio o agregado. */
function bloque(json: any, nivel: Nivel | "total", cod: string): any {
  if (nivel === "municipio") return json.municipios?.[cod];
  if (nivel === "total") return json.agregados?.total;
  return json.agregados?.[nivel === "ccaa" ? "ccaa" : "provincias"]?.[cod];
}

function difTexto(x: number | null | undefined, ref: number | null | undefined, unidad: string, dec: number, mayorEsPeor: boolean | null): string {
  if (esNulo(x) || esNulo(ref)) return "—";
  const pct = esPct(unidad);
  const d = pct ? x - ref : ref === 0 ? null : (x / ref - 1) * 100;
  if (d === null) return "—";
  const cls = Math.abs(d) < (pct ? 0.05 : 0.5) || mayorEsPeor === null ? "neutral" : (d > 0) === mayorEsPeor ? "up-bad" : "up-good";
  return `<b class="${cls}">${num(d, pct ? Math.max(1, Math.min(dec, 2)) : 0, true)}${pct ? " pp" : " %"}</b>`;
}

// ------------------------------------------------------------------ General
export function general(el: HTMLElement, nivel: Nivel, cod: string) {
  const vars = Object.entries(D.meta.variables).filter(([k]) => !OCULTAS.has(k) && (nivel === "municipio" || !POR_SUMA.has(k)));
  const porGrupo = new Map<string, [string, any][]>();
  for (const e of vars) porGrupo.set(e[1].grupo, [...(porGrupo.get(e[1].grupo) ?? []), e]);
  const medidas = S.medidas.filter((m) => D.meta.variables[m] && !OCULTAS.has(m) && (nivel === "municipio" || !POR_SUMA.has(m)));
  const anio = A();
  const m = nivel === "municipio" ? D.terr.municipios[cod] : null;
  const comparaciones: [string, Nivel | "total", string][] = [];
  if (nivel === "municipio") {
    if ((D.agr.provincias[m!.cod_provincia]?.n_municipios ?? 0) > 1) comparaciones.push(["Provincia", "provincia", m!.cod_provincia]);
    comparaciones.push(["CCAA", "ccaa", m!.cod_ccaa]);
  } else if (nivel === "provincia") comparaciones.push(["CCAA", "ccaa", D.terr.provincias[cod].cod_ccaa]);
  comparaciones.push(["Total", "total", "ES"]);

  const codsNivel = nivel === "municipio" ? Object.keys(D.terr.municipios) : Object.keys(nivel === "ccaa" ? D.agr.ccaa : D.agr.provincias);
  const puesto = (v: string, x: number | null) => {
    if (esNulo(x)) return "";
    const vals = codsNivel.map((c) => serieDe(nivel, c, v)?.[anio]).filter((y): y is number => !esNulo(y));
    return `puesto ${1 + vals.filter((y) => y > x).length} de ${vals.length}`;
  };

  // Rejilla según el número de medidas: columnas equilibradas (4 → 2×2, no 3+1) y, con pocas
  // medidas, tarjetas y sparklines más grandes para aprovechar el panel.
  const cs = getComputedStyle(el);
  const anchoUtil = Math.max(260, el.clientWidth - parseFloat(cs.paddingLeft || "0") - parseFloat(cs.paddingRight || "0"));
  const GAP = 8;
  const maxCols = Math.max(1, Math.floor((anchoUtil + GAP) / (190 + GAP)));
  // 4 medidas → 2×2 aunque quepan 4 en fila (tarjetas más grandes); si no, filas equilibradas
  const colsMax = medidas.length === 4 ? Math.min(2, maxCols) : maxCols;
  const filas = Math.max(1, Math.ceil(medidas.length / colsMax));
  const cols = Math.max(1, Math.ceil(medidas.length / filas));
  const anchoCard = (anchoUtil - (cols - 1) * GAP) / cols;
  const grande = medidas.length <= 4 && anchoCard >= 300;
  const altoSpark = Math.round(Math.max(34, Math.min(filas <= 2 ? 190 : 120, anchoCard * (filas === 1 ? 0.4 : filas === 2 ? 0.3 : 0.2))));
  const anchoSpark = Math.max(120, Math.round(anchoCard - (grande ? 34 : 26)));

  const tarjetas = medidas.map((v) => {
    const meta = D.meta.variables[v];
    const s = serieDe(nivel, cod, v) ?? {};
    const x = s[anio];
    const cmp = comparaciones.map(([t, n, c]) => `<span>${t} ${difTexto(x, serieDe(n, c, v)?.[anio], meta.unidad, meta.decimales, meta.mayor_es_peor)}</span>`).join("");
    const dec = Math.min(meta.decimales, 2);
    const primero = D.meta.anios.find((a) => !esNulo(s[String(a)]));
    const camb = primero && primero < +anio && !esNulo(x) ? difTexto(x, s[String(primero)], meta.unidad, dec, meta.mayor_es_peor) : null;
    return `<div class="card" title="${escapar(meta.descripcion)}">
      <div class="lbl">${escapar(meta.etiqueta)}</div>
      <div class="val">${esNulo(x) ? '<span class="muted">sin dato</span>' : num(x, dec)}<small>${esNulo(x) ? "" : escapar(unidadCorta(meta.unidad))}</small></div>
      ${sparkline(s, "#5aa6f0", +anio, anchoSpark, altoSpark)}
      <div class="cmp">${camb ? `<span>desde ${primero} ${camb}</span>` : ""}${cmp}</div>
      <div class="cmp"><span class="faint">${puesto(v, x ?? null)}${nivel !== "municipio" && !POR_SUMA.has(v) ? "" : ""}</span></div>
    </div>`;
  }).join("");

  let avisos = "";
  if (nivel === "municipio") {
    avisos = `<div id="avisos-calidad"></div>`;
    cargar("data_quality").then((dq) => {
      const sd = dq.municipios[cod]?.sin_dato;
      const c = el.querySelector("#avisos-calidad");
      if (!sd || !c) return;
      const porMotivo = new Map<string, string[]>();
      for (const [v, i] of Object.entries<any>(sd)) porMotivo.set(i.motivo, [...(porMotivo.get(i.motivo) ?? []), `${D.meta.variables[v]?.etiqueta ?? v} (${rango(i.anios)})`]);
      c.innerHTML = `<h3>Sin dato</h3>` + [...porMotivo].map(([mo, vs]) => nota(`<b>${escapar(mo)}</b><br>${vs.map(escapar).join(" · ")}`)).join("");
    });
  } else {
    const a = agregadoDe(nivel, cod)!;
    avisos = nota(`Media de ${a.n_municipios} municipio${a.n_municipios > 1 ? "s" : ""} analizado${a.n_municipios > 1 ? "s" : ""}: ${a.municipios.map((c) => `<a href="#" data-ir="municipio:${c}">${escapar(nombreDe("municipio", c))}</a>`).join(", ")}. ${escapar(D.meta.agregacion.descripcion)}`);
  }

  html(el, `
    <p class="q">Datos de <b>${anio}</b>. Diferencias frente a ${comparaciones.map((c) => (c[0] === "CCAA" ? "la CCAA" : c[0] === "Total" ? "el total de 102 municipios" : "la provincia")).join(", ")}: en pp si la medida es un %, en % si no. Puesto: de mayor a menor.</p>
    <details class="medidas">
      <summary>Elegir medidas (${medidas.length})</summary>
      ${[...porGrupo].map(([g, vs]) => `<div class="grupo"><span>${GRUPOS[g] ?? g}</span><div class="chips">
        ${vs.map(([k, v]) => `<button class="chip" data-medida="${k}" aria-pressed="${medidas.includes(k)}">${escapar(v.etiqueta)}</button>`).join("")}
      </div></div>`).join("")}
      <div style="margin-top:10px"><button class="btn" data-medidas-defecto>Restablecer</button></div>
    </details>
    <div class="cards medidas-grid${grande ? " grande" : ""}" style="grid-template-columns:repeat(${cols},minmax(0,1fr))">${tarjetas || '<div class="empty">Elige alguna medida.</div>'}</div>
    ${avisos}`);
  el.querySelector(".medidas")!.addEventListener("click", (e) => {
    const b = (e.target as HTMLElement).closest<HTMLElement>("button");
    if (!b) return;
    if (b.dataset.medida) {
      const k = b.dataset.medida;
      const nuevas = S.medidas.includes(k) ? S.medidas.filter((x) => x !== k) : [...S.medidas, k];
      set({ medidas: nuevas });
      (el.querySelector(".medidas") as HTMLDetailsElement).open = true;
    }
    if (b.dataset.medidasDefecto !== undefined) {
      localStorage.removeItem("medidas_v2");
      set({ medidas: ["precio_m2_vivienda", "alquiler_mensual_medio", "renta_media_anual_hogar", "esfuerzo_pct", "anios_renta_compra", "tasa_desempleo"] });
    }
  });
  // mantener abierto el selector tras re-render
  if (sessionStorage.getItem("medidas-abierto") === "1") (el.querySelector(".medidas") as HTMLDetailsElement).open = true;
  el.querySelector(".medidas")!.addEventListener("toggle", (e) => sessionStorage.setItem("medidas-abierto", (e.target as HTMLDetailsElement).open ? "1" : "0"));
}

function rango(anios: number[]): string {
  if (!anios.length) return "";
  const s = [...anios].sort();
  const cons = s.every((a, i) => i === 0 || a === s[i - 1] + 1);
  return cons && s.length > 1 ? `${s[0]}–${s[s.length - 1]}` : s.join(", ");
}

// ------------------------------------------------------------------ Municipios de una provincia / CCAA
export function municipios(el: HTMLElement, nivel: Nivel, cod: string) {
  const a = agregadoDe(nivel, cod)!;
  const vars = ["esfuerzo_pct", "alquiler_mensual_medio", "precio_m2_vivienda", "renta_media_anual_hogar"];
  const anio = A();
  html(el, `<p class="q">Municipios analizados en ${escapar(nombreDe(nivel, cod))} (${anio}). Pulsa uno para ver su análisis.</p>
    <table class="table"><thead><tr><th>Municipio</th>${vars.map((v) => `<th class="n">${escapar(D.meta.variables[v].etiqueta)}</th>`).join("")}</tr></thead>
    <tbody>${a.municipios.map((c) => `<tr class="click" data-ir="municipio:${c}"><td>${escapar(nombreDe("municipio", c))}${badgePerfil(c)}</td>${vars.map((v) => `<td class="n">${num(D.series.municipios[c][v]?.[anio], v === "esfuerzo_pct" ? 1 : 0)}</td>`).join("")}</tr>`).join("")}
    <tr><td><b>Media</b></td>${vars.map((v) => `<td class="n"><b>${num(a.series[v]?.[anio], v === "esfuerzo_pct" ? 1 : 0)}</b></td>`).join("")}</tr></tbody></table>
    ${nota(escapar(D.meta.agregacion.descripcion))}`);
}

// ------------------------------------------------------------------ M2 Comprar o alquilar
export async function comprar(el: HTMLElement, nivel: Nivel, cod: string) {
  const ca = await cargar("comprar_alquilar");
  const b = bloque(ca, nivel, cod);
  const p = ca.parametros;
  const plazo = S.plazo;
  const cuota: Serie = {};
  const esfuerzo: Serie = {};
  for (const a of D.meta.anios) {
    const k = String(a);
    const pr = b.prestamo?.[k];
    if (plazo === p.plazo_anios) {
      // plazo del análisis: valores exactos de Python
      cuota[k] = b.cuota?.[k] ?? null;
      esfuerzo[k] = b.esfuerzo_compra_pct?.[k] ?? null;
    } else {
      const c = esNulo(pr) ? null : cuotaHipoteca(pr, ca.tipo_interes[k], plazo);
      const renta = serieDe(nivel, cod, "renta_media_anual_hogar")?.[k];
      cuota[k] = c === null ? null : Math.round(c);
      esfuerzo[k] = c === null || esNulo(renta) ? null : (c * 12) / renta * 100;
    }
  }
  const k = A();
  const dif = esNulo(cuota[k]) || esNulo(b.alquiler_mes[k]) ? null : cuota[k]! - b.alquiler_mes[k];
  const nComp = D.meta.anios.filter((a) => (plazo === p.plazo_anios
    ? b.compra_mas_barata?.[String(a)] === true
    : !esNulo(cuota[String(a)]) && !esNulo(b.alquiler_mes[String(a)]) && cuota[String(a)]! < b.alquiler_mes[String(a)]));
  html(el, `${q("m02")}
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px">
      <span class="muted" style="font-size:12.5px">Plazo de la hipoteca</span>
      <div class="seg" role="group" aria-label="Plazo">${p.plazos_web.map((x: number) => `<button data-plazo="${x}" aria-pressed="${x === plazo}">${x} años</button>`).join("")}</div>
    </div>
    <div class="cards">
      <div class="card"><div class="lbl">Cuota hipotecaria · ${k}</div><div class="val">${num(cuota[k])}<small>€/mes</small></div><div class="cmp">tipo medio ${num(ca.tipo_interes[k], 2)} %</div></div>
      <div class="card"><div class="lbl">Alquiler de la misma vivienda · ${k}</div><div class="val">${num(b.alquiler_mes[k])}<small>€/mes</small></div><div class="cmp">${p.superficie_tipo_m2} m² × alquiler por m²</div></div>
      <div class="card"><div class="lbl">Hipoteca − alquiler</div><div class="val ${dif === null ? "" : dif < 0 ? "up-good" : "up-bad"}">${num(dif, 0, true)}<small>€/mes</small></div><div class="cmp">${dif === null ? "" : dif < 0 ? "comprar salía más barato al mes" : "alquilar salía más barato al mes"}</div></div>
      <div class="card"><div class="lbl">Entrada + gastos</div><div class="val">${num(b.entrada[k])}<small>€</small></div><div class="cmp"><b>${num(b.anios_ahorro_entrada[k], 1)}</b> años ahorrando el ${Math.round(p.tasa_ahorro * 100)} % de la renta</div></div>
      <div class="card wide"><div class="lbl">Cuota frente a la renta media del hogar · ${k}</div><div class="val">${num(esfuerzo[k], 1)}<small>%</small></div><div class="cmp">Precio de la vivienda tipo: <b>${num(b.precio_vivienda_tipo[k])} €</b> · préstamo ${num(b.prestamo[k])} € (${Math.round(p.financiacion * 100)} %)</div></div>
    </div>
    <h3>Cuota y alquiler al mes, 2017–2024</h3>
    <p>La hipoteca fue más barata que el alquiler en ${nComp.length} de ${D.meta.anios.length} años. La subida de tipos de 2022–2023 cambió el cálculo en muchos municipios.</p>
    <div id="g-comprar"></div>
    ${ca.avisos.map((a: string) => nota(escapar(a))).join("")}`);
  lineas(el.querySelector("#g-comprar")!, {
    series: [
      { nombre: `Cuota hipotecaria (${plazo} años)`, valores: cuota, color: COLORES[0] },
      { nombre: "Alquiler (80 m²)", valores: b.alquiler_mes, color: COLORES[1] },
    ],
    unidad: "€/mes", dec: 0,
  });
  el.querySelectorAll<HTMLButtonElement>("[data-plazo]").forEach((x) => x.addEventListener("click", () => set({ plazo: +x.dataset.plazo! })));
}

// ------------------------------------------------------------------ M3 Tijera
export async function tijera(el: HTMLElement, nivel: Nivel, cod: string) {
  const t = await cargar("tijera");
  const b = bloque(t, nivel, cod);
  const tot = t.agregados.total;
  const nombres: Record<string, string> = {
    alquiler_mensual_medio: "Alquiler medio", renta_media_anual_hogar: "Renta del hogar",
    precio_m2_vivienda: "Precio por m²", alquiler_mensual_q1: "Alquiler barato (Q1)",
  };
  const br = (k: string, x: any) => (esNulo(x) ? "—" : `<span class="${x > 0 ? "up-bad" : "up-good"}">${num(x, 1, true)} pp</span>`);
  html(el, `${q("m03")}
    <div class="cards">
      <div class="card"><div class="lbl">Alquiler − renta, 2017–2024</div><div class="val">${br("", b.brecha_alq_renta_2017_2024_pp)}</div><div class="cmp">Total 102 municipios: <b>${num(tot.brecha_alq_renta_2017_2024_pp, 1, true)} pp</b></div></div>
      <div class="card"><div class="lbl">Alquiler − renta, 2021–2024</div><div class="val">${br("", b.brecha_alq_renta_2021_2024_pp)}</div><div class="cmp">Total 102 municipios: <b>${num(tot.brecha_alq_renta_2021_2024_pp, 1, true)} pp</b></div></div>
    </div>
    <p style="margin-top:10px">Positivo: el alquiler subió más que la renta (se abre la tijera). ${nivel === "municipio" && !esNulo(b.crec_alquiler_2017_2024) ? `Aquí el alquiler subió un <b>${num(b.crec_alquiler_2017_2024, 1)} %</b> y la renta un <b>${num(b.crec_renta_2017_2024, 1)} %</b> entre 2017 y 2024.` : ""}</p>
    <h3>Índices, 2017 = 100</h3>
    <div id="g-tijera"></div>
    ${t.notas.map((n: string) => nota(escapar(n))).join("")}`);
  lineas(el.querySelector("#g-tijera")!, {
    series: t.variables.map((v: string, i: number) => ({ nombre: nombres[v] ?? v, valores: b.indices[v], color: COLORES[i] })),
    referencia: { valor: 100, etiqueta: "2017 = 100" }, dec: 1, alto: 280,
  });
}

// ------------------------------------------------------------------ M9 Mercado del alquiler
export async function mercado(el: HTMLElement, _nivel: Nivel, cod: string) {
  const m = await cargar("mercado_alquiler");
  const b = m.municipios[cod];
  const s = D.series.municipios[cod];
  const sinCuartiles = m.sin_datos.includes(cod);
  html(el, `${q("m09")}
    ${sinCuartiles ? nota(escapar(m.aviso), true) : `
    <div class="cards">
      <div class="card"><div class="lbl">Subida del alquiler barato (Q1) 2017–2024</div><div class="val">${num(b.crec_q1_2017_2024, 1, true)}<small>%</small></div><div class="cmp">Mediana de los municipios: <b>${num(m.resumen.mediana_crec_q1, 1)} %</b></div></div>
      <div class="card"><div class="lbl">Subida del alquiler caro (Q3) 2017–2024</div><div class="val">${num(b.crec_q3_2017_2024, 1, true)}<small>%</small></div><div class="cmp">Mediana de los municipios: <b>${num(m.resumen.mediana_crec_q3, 1)} %</b></div></div>
      <div class="card wide"><div class="lbl">¿Qué se encareció más?</div><div class="val" style="font-size:16px;font-family:var(--font)">${b.q1_crece_mas === null ? "sin dato" : b.q1_crece_mas ? "El alquiler barato subió más que el caro" : "El alquiler caro subió más que el barato"}</div>
      <div class="cmp">El barato subió más en ${m.resumen.n_q1_crece_mas} de ${m.resumen.n} municipios. 2021–2024: Q1 ${num(b.crec_q1_2021_2024, 1, true)} % · Q3 ${num(b.crec_q3_2021_2024, 1, true)} %</div></div>
    </div>`}
    <h3>Alquiler mensual: barato, mediano y caro</h3>
    <div id="g-cuartiles"></div>
    ${sinCuartiles ? "" : `<h3>Distancia entre el alquiler caro y el barato (Q3 ÷ Q1)</h3><div id="g-ratio"></div>`}`);
  lineas(el.querySelector("#g-cuartiles")!, {
    series: [
      { nombre: "Q3 (caro)", valores: s.alquiler_mensual_q3, color: COLORES[1] },
      { nombre: "Media", valores: s.alquiler_mensual_medio, color: "#e9edf3", discontinua: true, ancho: 1.5 },
      { nombre: "Mediana", valores: s.alquiler_mensual_mediana, color: COLORES[2] },
      { nombre: "Q1 (barato)", valores: s.alquiler_mensual_q1, color: COLORES[0] },
    ],
    unidad: "€/mes",
  });
  if (!sinCuartiles)
    lineas(el.querySelector("#g-ratio")!, {
      series: [
        { nombre: escapar(nombreDe("municipio", cod)), valores: b.ratio_q3_q1, color: COLORES[0] },
        { nombre: "Mediana de los municipios", valores: m.resumen.mediana_ratio_q3_q1, color: "#8891a1", discontinua: true },
      ],
      dec: 2, alto: 160,
    });
}

// ------------------------------------------------------------------ M4 Zona tensionada
export async function zona(el: HTMLElement, _nivel: Nivel, cod: string) {
  const z = await cargar("zona_tensionada");
  const pa = z.por_anio[cod];
  const badge = (v: boolean | null, txt = "") => (v === null ? `<span class="badge pend">sin dato</span>` : v ? `<span class="badge si">cumple${txt}</span>` : `<span class="badge no">no</span>`);
  const alq: Serie = {}, com: Serie = {};
  for (const a of D.meta.anios) {
    alq[String(a)] = pa[String(a)]?.esfuerzo_alquiler_pct ?? null;
    com[String(a)] = pa[String(a)]?.esfuerzo_compra_pct ?? null;
  }
  const nA = D.meta.anios.filter((a) => pa[String(a)]?.cumple_a).length;
  const nAlq = D.meta.anios.filter((a) => pa[String(a)]?.cumple_a_alquiler).length;
  const nCom = D.meta.anios.filter((a) => pa[String(a)]?.cumple_a_compra).length;
  const via = nAlq && nCom ? `con el alquiler en ${nAlq} y con la cuota hipotecaria en ${nCom}` : nAlq ? "por la vía del alquiler" : "por la vía de la cuota hipotecaria";
  html(el, `${q("m04")}
    <p>${nA ? `Cumple el criterio de esfuerzo en <b>${nA}</b> de ${D.meta.anios.length} años (${via}).` : "No cumple el criterio de esfuerzo en ningún año."} ${escapar(z.criterio)}</p>
    <h3>Coste de la vivienda frente a la renta</h3>
    <div id="g-zona"></div>
    <table class="table" style="margin-top:8px"><thead><tr><th>Año</th><th class="n">Alquiler</th><th>Con alquiler <span class="faint">(cota inferior)</span></th><th class="n">Hipoteca</th><th>Con hipoteca</th></tr></thead>
    <tbody>${D.meta.anios.map((a) => {
      const r = pa[String(a)] ?? {};
      return `<tr><td class="num">${a}</td><td class="n">${num(r.esfuerzo_alquiler_pct, 1)} %</td><td>${badge(r.cumple_a_alquiler ?? null)}</td><td class="n">${num(r.esfuerzo_compra_pct, 1)} %</td><td>${badge(r.cumple_a_compra ?? null)}</td></tr>`;
    }).join("")}</tbody></table>
    ${z.avisos.map((a: string) => nota(escapar(a))).join("")}`);
  lineas(el.querySelector("#g-zona")!, {
    series: [
      { nombre: "Alquiler medio ÷ renta (sin suministros)", valores: alq, color: COLORES[1] },
      { nombre: "Cuota hipotecaria ÷ renta", valores: com, color: COLORES[0] },
    ],
    referencia: { valor: z.umbral_esfuerzo_pct, etiqueta: `Umbral de la ley: ${z.umbral_esfuerzo_pct} %` },
    unidad: "%", dec: 1,
  });
}

// ------------------------------------------------------------------ M7 Municipios parecidos
export async function similares(el: HTMLElement, _nivel: Nivel, cod: string) {
  const s = await cargar("similares");
  const lista = s.municipios[cod] as { cod_municipio: string; distancia: number }[];
  const vars = ["precio_m2_vivienda", "alquiler_mensual_medio", "renta_media_anual_hogar", "esfuerzo_pct", "pct_vivienda_turistica"];
  const fila = (c: string, extra = "") => `<tr class="${c === cod ? "" : "click"}" ${c === cod ? "" : `data-ir="municipio:${c}"`}><td>${c === cod ? "<b>" : ""}${escapar(nombreDe("municipio", c))}${c === cod ? "</b>" : ""}<br><small class="faint">${escapar(D.terr.municipios[c].provincia)}</small></td>${extra}${vars.map((v) => `<td class="n">${num(D.series.municipios[c][v]?.["2024"], v.includes("pct") || v.includes("porcentaje") ? 1 : 0)}</td>`).join("")}</tr>`;
  html(el, `${q("m07")}
    <p>Los ${s.n} municipios más parecidos en ${s.variables.length} indicadores de ${s.anio}: ${s.variables.map((v: string) => escapar(s.etiquetas[v])).join(", ")}.</p>
    <table class="table"><thead><tr><th>Municipio</th><th class="n">Distancia</th>${vars.map((v) => `<th class="n">${escapar(D.meta.variables[v].etiqueta)}</th>`).join("")}</tr></thead>
    <tbody>${fila(cod, `<td class="n faint">—</td>`)}${lista.map((x) => fila(x.cod_municipio, `<td class="n">${num(x.distancia, 2)}</td>`)).join("")}</tbody></table>
    ${s.imputados[cod] ? nota(`Valores estimados para este municipio: ${s.imputados[cod].map((x: any) => `${escapar(s.etiquetas[x.variable] ?? x.variable)} (${escapar(x.metodo)})`).join(", ")}.`, true) : ""}
    ${nota(escapar(s.metodo) + " Distancia 0 = idénticos; cuanto menor, más parecidos.")}`);
}

// ------------------------------------------------------------------ M7 Perfil
/** Etiqueta corta del perfil de un municipio (punto de color + nombre), o "" si no hay perfiles. */
export function badgePerfil(cod: string, conTexto = false): string {
  const p = D.terr.municipios[cod]?.perfil;
  if (!p) return "";
  const n = D.meta.perfiles[String(p)] ?? `Perfil ${p}`;
  return conTexto
    ? `<button class="perfil-badge" data-tab="perfil" title="Ver su perfil"><i class="dot" style="background:${colorPerfil(p)}"></i>${escapar(n)}</button>`
    : `<br><small class="faint"><i class="dot" style="background:${colorPerfil(p)}"></i>${escapar(n)}</small>`;
}

const ETIQUETAS_PERFIL: Record<string, string> = {
  log_precio_m2: "Precio por m²", log_alquiler_m2: "Alquiler por m²", log_renta: "Renta del hogar",
  crec_alquiler_2017_2024: "Subida del alquiler 2017–24", crec_poblacion_2017_2024: "Subida de población 2017–24",
};

export async function perfil(el: HTMLElement, _nivel: Nivel, cod: string) {
  const P = await cargar("perfiles");
  const a = P.asignacion[cod];
  const et = (v: string) => ETIQUETAS_PERFIL[v] ?? P.etiquetas[v] ?? v;
  const c = P.centroides.find((x: any) => x.perfil === a.perfil);
  const miembros = Object.keys(P.asignacion).filter((m) => m !== cod && P.asignacion[m].perfil === a.perfil)
    .sort((x, y) => nombreDe("municipio", x).localeCompare(nombreDe("municipio", y), "es"));
  // Lo que distingue al perfil: indicadores con el centro a ≥ 0,5 desviaciones de la media
  const rasgos = Object.entries<number>(c.valores_z).filter(([, z]) => Math.abs(z) >= 0.5).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1]));
  const color = colorPerfil(a.perfil);
  html(el, `${q("m07")}
    <div class="perfil-head" style="--c:${color}">
      <div class="lbl">Perfil ${a.perfil} de ${P.k} · ${c.n} municipios</div>
      <div class="nombre"><i class="dot" style="background:${color}"></i>${escapar(c.nombre)}</div>
      ${rasgos.length ? `<div class="rasgos">Frente a la media de los 102: ${rasgos.map(([v, z]) =>
        `<span class="chip ${z > 0 ? "arriba" : "abajo"}" title="${num(z, 2, true)} desviaciones típicas">${z > 0 ? "↑" : "↓"} ${escapar(et(v))}</span>`).join("")}</div>` : ""}
    </div>
    <h3>${escapar(nombreDe("municipio", cod))} frente a los perfiles</h3>
    <p>Indicadores de ${P.anio} en puntuación z. Círculo blanco: el municipio; puntos de color: centro de cada perfil.</p>
    <div class="leyenda-html">
      <span><i class="sw" style="background:#fff;border:2px solid ${color}"></i>${escapar(nombreDe("municipio", cod))}</span>
      ${P.centroides.map((x: any) => `<span><i class="sw" style="background:${colorPerfil(x.perfil)}"></i>${escapar(x.nombre)}</span>`).join("")}
    </div>
    <div id="g-perfil"></div>
    <h3>Los otros ${miembros.length} municipios del perfil</h3>
    <div class="chips-mun">${miembros.map((m) => `<button data-ir="municipio:${m}">${escapar(nombreDe("municipio", m))}</button>`).join("")}</div>
    ${a.variables_imputadas ? nota(`Valores estimados para este municipio: ${a.variables_imputadas.map((x: any) => `${escapar(et(x.variable))} (${escapar(x.metodo)})`).join(", ")}.`, true) : ""}
    ${nota(`Agrupación orientativa. Silueta ${num(P.silueta, 2)}: según la escala habitual (más de 0,5 razonable, más de 0,7 fuerte) la estructura es débil y los grupos se solapan, así que conviene leerlos como tendencias, no como tipos cerrados. Estabilidad al remuestrear (ARI): ${num(P.estabilidad_ari, 2)}.`, true)}
    ${nota(escapar(P.metodo))}`);
  perfilZ(el.querySelector("#g-perfil")!, {
    variables: P.variables.map((v: string) => ({ id: v, etiqueta: et(v) })),
    centroides: P.centroides.map((x: any) => ({ nombre: x.nombre, color: colorPerfil(x.perfil), z: x.valores_z, propio: x.perfil === a.perfil })),
    municipio: { nombre: nombreDe("municipio", cod), color, z: a.z },
  });
}

// ------------------------------------------------------------------ M12 Construcción y población (CCAA)
export async function construccion(el: HTMLElement, _nivel: Nivel, cod: string) {
  const c = await cargar("ccaa");
  const x = c.ccaa[cod];
  const ac = x.acumulado_2021_2024;
  const ref = c.referencia_personas_hogar;
  html(el, `${q("m12")}
    <div class="cards">
      <div class="card wide"><div class="lbl">Personas nuevas por vivienda terminada, acumulado ${c.ventana_saldo[0]}–${c.ventana_saldo[1]}</div>
        <div class="val">${ac.ratio === null ? `<span class="muted">—</span>` : num(ac.ratio, 2)}</div>
        <div class="cmp">${ac.ratio === null ? escapar(ac.motivo ?? "sin dato") : `Saldo migratorio ${num(ac.saldo_total)} personas · ${num(ac.viviendas_terminadas)} viviendas terminadas`} · Referencia: <b>${num(ref["2024"], 2)}</b> personas por hogar (2024)</div></div>
    </div>
    <h3>Personas nuevas por vivienda terminada, por año</h3>
    <div id="g-ratio"></div>
    <h3>Precio de la vivienda (IPV) y salario medio, 2010 = 100</h3>
    <div id="g-ipv"></div>
    <h3>Viviendas terminadas</h3>
    <div id="g-term"></div>
    ${c.avisos.map((a: string) => nota(escapar(a))).join("")}`);
  lineas(el.querySelector("#g-ratio")!, {
    series: [
      { nombre: x.nombre, valores: x.series.ratio_saldo_viviendas, color: COLORES[0] },
      { nombre: "Personas por hogar (102 municipios)", valores: ref, color: "#8891a1", discontinua: true },
    ],
    anios: [2021, 2022, 2023, 2024], dec: 2, alto: 160,
  });
  lineas(el.querySelector("#g-ipv")!, {
    series: [
      { nombre: "Índice de precios de vivienda (IPV)", valores: x.indices_base_2010.indice_ipv, color: COLORES[1] },
      { nombre: "Salario medio", valores: x.indices_base_2010.salario_medio, color: COLORES[2] },
    ],
    anios: D.meta.anios_ccaa, referencia: { valor: 100, etiqueta: "2010 = 100" }, dec: 1,
  });
  lineas(el.querySelector("#g-term")!, {
    series: [{ nombre: "Viviendas terminadas", valores: x.series.viviendas_terminadas, color: COLORES[0] }],
    anios: D.meta.anios_ccaa, dec: 0, alto: 150, desdeCero: true,
  });
}
