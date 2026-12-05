// Mapa de España (D3 + TopoJSON). Península, Baleares, Ceuta y Melilla con una cónica conforme;
// Canarias en un recuadro con su propia proyección. Vecinos (Portugal, Francia, Marruecos…) apagados de fondo.
import * as d3 from "d3";
import * as topojson from "topojson-client";
import { D, type Nivel, nombreDe, agregadoDe } from "./data";
import { S, set, seleccionar, suscribir } from "./state";
import { VARS, varPorId, valor, valorTotal, frenteMedia, unidadFrenteMedia, asegurarExtra, sinFrenteMedia, esCategorica, type VarMapa } from "./variables";
import { escalaSecuencial, escalaDivergente, ZONA, SIN_DATO, colorPerfil, type Escala } from "./scales";
import { num, conUnidad, escapar } from "./format";
import { mostrar, mover, ocultar, fila } from "./tooltip";

type Feat = d3.ExtendedFeature<d3.GeoGeometryObjects, Record<string, unknown>> & { id: string };

let svg: d3.Selection<SVGSVGElement, unknown, null, undefined>;
let gZoom: d3.Selection<SVGGElement, unknown, null, undefined>;
let zoom: d3.ZoomBehavior<SVGSVGElement, unknown>;
let k = 1;
let escalaActual: Escala | null = null;
let feats: { ccaa: Feat[]; provincias: Feat[]; municipios: Feat[]; vecinos: Feat[] };
let pathPen: d3.GeoPath;
let pathCan: d3.GeoPath;
let projPen: d3.GeoProjection;
let projCan: d3.GeoProjection;
let insetBox = { x: 0, y: 0, w: 0, h: 0 };
let radio: d3.ScalePower<number, number>;
const CANARIAS = "05";
const esCanarias = (f: Feat, nivel: "ccaa" | "provincias" | "municipios") =>
  nivel === "ccaa" ? f.id === CANARIAS : nivel === "provincias" ? f.id === "35" || f.id === "38" : f.id.startsWith("35") || f.id.startsWith("38");

export function iniciarMapa(cont: HTMLElement) {
  const g = D.geo;
  feats = {
    ccaa: (topojson.feature(g, g.objects.ccaa) as any).features as Feat[],
    provincias: (topojson.feature(g, g.objects.provincias) as any).features as Feat[],
    municipios: (topojson.feature(g, g.objects.municipios) as any).features as Feat[],
    vecinos: (topojson.feature(g, g.objects.vecinos) as any).features as Feat[],
  };
  const pob = Object.keys(D.terr.municipios).map((c) => D.series.municipios[c].poblacion?.["2024"] ?? 0);
  radio = d3.scaleSqrt().domain([0, d3.max(pob)!]).range([2.5, 13]);

  const wrap = document.createElement("div");
  wrap.className = "map-wrap";
  cont.appendChild(wrap);
  svg = d3.select(wrap).append("svg").attr("role", "img").attr("aria-label", "Mapa de España");
  const defs = svg.append("defs");
  const pat = defs.append("pattern").attr("id", "rayado").attr("width", 6).attr("height", 6)
    .attr("patternUnits", "userSpaceOnUse").attr("patternTransform", "rotate(45)");
  pat.append("rect").attr("width", 6).attr("height", 6).attr("fill", SIN_DATO);
  pat.append("line").attr("x1", 0).attr("y1", 0).attr("x2", 0).attr("y2", 6).attr("stroke", "#36405a").attr("stroke-width", 1.6);

  gZoom = svg.append("g").attr("class", "zoom");
  svg.append("g").attr("class", "inset");

  zoom = d3.zoom<SVGSVGElement, unknown>().scaleExtent([1, 12])
    .filter((ev) => !(ev.type === "wheel" && ev.ctrlKey) && !ev.button)
    .on("zoom", (ev) => {
      k = ev.transform.k;
      gZoom.attr("transform", ev.transform.toString());
      ajustarAlZoom();
    });
  svg.call(zoom).on("dblclick.zoom", null);
  svg.on("click", (ev) => {
    if (ev.target === svg.node()) seleccionar(S.nivel, null);
  });

  new ResizeObserver(() => dibujarBase()).observe(wrap);
  // El panel de análisis cambia de ancho al arrastrar su borde: se reencuadra al soltar
  window.addEventListener("drawer-resize", () => dibujarBase());
  let ultimaAltura = 0;
  window.addEventListener("topbar-resize", () => {
    const h = (document.querySelector(".topbar") as HTMLElement | null)?.offsetHeight ?? 0;
    if (h && h !== ultimaAltura) {
      ultimaAltura = h;
      dibujarBase();
    }
  });
  suscribir((c) => {
    if (c.has("nivel") || c.has("variable") || c.has("anio") || c.has("escala")) pintar();
    if (c.has("filtroCcaa") || c.has("filtroProv")) {
      pintar();
      encuadrar();
    }
    if (c.has("sel")) {
      if (!!S.sel !== panelAbierto) {
        panelAbierto = !!S.sel;
        requestAnimationFrame(() => dibujarBase());
      } else marcarSeleccion();
    }
  });
}

/** Ancho que tapa el panel de análisis (en escritorio): el mapa se encuadra en el espacio libre. */
function anchoPanel(): number {
  const d = document.getElementById("drawer");
  if (!d?.classList.contains("abierto") || matchMedia("(max-width: 900px)").matches) return 0;
  return d.offsetWidth;
}
let panelAbierto = false;
let ultimoAnchoLibre = 0;
let ultimoAlto = 0;

function dibujarBase() {
  const node = svg.node()!;
  const W = node.clientWidth, H = node.clientHeight;
  if (!W || !H) return;
  const penin = { type: "FeatureCollection", features: feats.ccaa.filter((f) => f.id !== CANARIAS) } as d3.ExtendedFeatureCollection;
  // Conservar el zoom manual al reencuadrar (abrir/cerrar el panel, cambiar el tamaño de la ventana):
  // se guarda el punto geográfico del centro de la zona visible y la escala, y se reaplican después.
  let conservar: { k: number; geo: [number, number] } | null = null;
  const t0 = d3.zoomTransform(node);
  if (projPen && t0.k > 1.01) {
    const centro = t0.invert([ultimoAnchoLibre / 2, ultimoAlto / 2]);
    const geo = projPen.invert!(centro);
    if (geo) conservar = { k: t0.k, geo: geo as [number, number] };
  }
  const arriba = ((document.querySelector(".topbar") as HTMLElement | null)?.offsetHeight ?? 56) + 30;
  projPen = d3.geoConicConformal().rotate([3.6, 0]).parallels([37, 43])
    .fitExtent([[28, arriba], [Math.max(28 + 200, W - anchoPanel() - 28), Math.max(arriba + 200, H - 28)]], penin);
  pathPen = d3.geoPath(projPen);

  // Recuadro de Canarias: en la esquina inferior izquierda del mapa, sin subir nunca por encima del sur
  // del Algarve (así no tapa la península cuando el mapa es estrecho).
  const a = projPen([-9.9, 36.65])!, b = projPen([-6.75, 35.2])!;
  const wIns = b[0] - Math.max(12, a[0]), hIns = b[1] - a[1];
  insetBox = { x: 16, y: Math.max(a[1], H - hIns - 16), w: wIns, h: hIns };
  const can = { type: "FeatureCollection", features: feats.ccaa.filter((f) => f.id === CANARIAS) } as d3.ExtendedFeatureCollection;
  projCan = d3.geoConicConformal().rotate([15.7, 0]).parallels([27.5, 29])
    .fitExtent([[insetBox.x + 10, insetBox.y + 20], [insetBox.x + insetBox.w - 10, insetBox.y + insetBox.h - 8]], can);
  pathCan = d3.geoPath(projCan);

  // Capas peninsulares
  gZoom.selectAll("*").remove();
  gZoom.append("g").selectAll("path").data(feats.vecinos).join("path").attr("class", "vecino").attr("d", pathPen);
  gZoom.append("g").attr("class", "capa-unidades");
  gZoom.append("path").attr("class", "borde-prov")
    .datum(topojson.mesh(D.geo, D.geo.objects.provincias, (a: any, b: any) => a !== b)).attr("d", pathPen);
  gZoom.append("path").attr("class", "borde-ccaa")
    .datum(topojson.mesh(D.geo, D.geo.objects.ccaa, (a: any, b: any) => a !== b)).attr("d", pathPen);
  gZoom.append("g").attr("class", "capa-sel");
  gZoom.append("g").attr("class", "capa-puntos");
  gZoom.append("g").attr("class", "capa-etiquetas");

  // Capa de Canarias (fija, sin zoom)
  const ins = svg.select<SVGGElement>("g.inset");
  ins.selectAll("*").remove();
  ins.append("rect").attr("class", "inset-marco").attr("x", insetBox.x).attr("y", insetBox.y)
    .attr("width", insetBox.w).attr("height", insetBox.h).attr("rx", 8);
  ins.append("text").attr("class", "inset-titulo").attr("x", insetBox.x + 10).attr("y", insetBox.y + 15).text("Canarias");
  ins.append("g").attr("class", "capa-unidades");
  ins.append("g").attr("class", "capa-sel");
  ins.append("g").attr("class", "capa-puntos");
  ins.append("g").attr("class", "capa-etiquetas");

  ultimoAnchoLibre = W - anchoPanel();
  ultimoAlto = H;
  if (conservar && !S.filtroCcaa && !S.filtroProv) {
    const p = projPen(conservar.geo)!;
    svg.call(zoom.transform, d3.zoomIdentity.translate(ultimoAnchoLibre / 2 - conservar.k * p[0], H / 2 - conservar.k * p[1]).scale(conservar.k));
    pintar();
  } else {
    svg.call(zoom.transform, d3.zoomIdentity);
    pintar();
    encuadrar(false);
  }
}

/** Nombre corto para etiquetas: "Palmas de Gran Canaria, Las" → "Las Palmas de Gran Canaria"; "Alacant/Alicante" → "Alicante". */
export function nombreCorto(n: string): string {
  const m = n.match(/^(.*), (Las|Los|La|El|Les|L'|A|O)$/);
  if (m) n = `${m[2]}${m[2].endsWith("'") ? "" : " "}${m[1]}`;
  return n.includes("/") ? n.split("/").pop()! : n;
}

const unidadesNivel = (n: Nivel) => (n === "ccaa" ? feats.ccaa : n === "provincia" ? feats.provincias : []);

function dentroDeFiltro(nivel: Nivel, cod: string): boolean {
  if (!S.filtroCcaa && !S.filtroProv) return true;
  if (nivel === "ccaa") return !S.filtroCcaa || cod === S.filtroCcaa;
  if (nivel === "provincia") {
    if (S.filtroProv) return cod === S.filtroProv;
    return D.terr.provincias[cod]?.cod_ccaa === S.filtroCcaa;
  }
  const m = D.terr.municipios[cod];
  if (S.filtroProv) return m.cod_provincia === S.filtroProv;
  return m.cod_ccaa === S.filtroCcaa;
}

/** Valor mostrado (valor o diferencia frente al total) para una unidad. */
export function valorMostrado(v: VarMapa, nivel: Nivel, cod: string): number | null {
  const x = valor(v, nivel, cod, S.anio);
  if (S.escala === "media" && !sinFrenteMedia(v)) return frenteMedia(v, x, valorTotal(v, S.anio));
  return x;
}

export function escalaPara(v: VarMapa, nivel: Nivel): Escala | null {
  if (esCategorica(v)) return null;
  const cods = nivel === "municipio" ? Object.keys(D.terr.municipios) : Object.keys(nivel === "ccaa" ? D.agr.ccaa : D.agr.provincias);
  const vals = cods.map((c) => valorMostrado(v, nivel, c)).filter((x): x is number => x !== null);
  const div = v.divergente || (S.escala === "media" && !sinFrenteMedia(v));
  return div ? escalaDivergente(vals, v.mayorEsPeor) : escalaSecuencial(vals);
}

const colorZona = (x: number | null) => (x === null ? SIN_DATO : x === 2 ? ZONA.alquiler : x === 1 ? ZONA.compra : ZONA.no);

export async function pintar() {
  if (!pathPen) return;
  let v = varPorId(S.variable);
  if (!v.niveles.includes(S.nivel)) {
    const alt = VARS.find((x) => x.niveles.includes(S.nivel))!;
    set({ variable: alt.id });
    v = alt;
    return;
  }
  await asegurarExtra(v);
  const nivel = S.nivel;
  const esc = escalaPara(v, nivel);
  escalaActual = esc;
  const color = (x: number | null) => (v.tipo === "zona" ? colorZona(x) : v.tipo === "perfil" ? colorPerfil(x) : esc!.color(x));
  const t = d3.transition().duration(matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 350);

  for (const [capa, path, canarias] of [[gZoom, pathPen, false], [svg.select<SVGGElement>("g.inset"), pathCan, true]] as const) {
    // Unidades (CCAA o provincias). En el nivel municipio se dibujan las CCAA como fondo.
    const nivelUnidades: Nivel = nivel === "municipio" ? "ccaa" : nivel;
    const clave = nivelUnidades === "ccaa" ? "ccaa" : "provincias";
    const datos = unidadesNivel(nivelUnidades).filter((f) => esCanarias(f, clave) === canarias);
    capa.select("g.capa-unidades").selectAll<SVGPathElement, Feat>("path").data(datos, (d) => `${nivelUnidades}-${d.id}`)
      .join("path")
      .attr("d", path)
      .attr("class", (d) => {
        if (nivel === "municipio") return "unidad base" + (dentroDeFiltro("ccaa", d.id) ? "" : " atenuada");
        const tiene = nivel === "ccaa" ? !!D.agr.ccaa[d.id] : !!D.agr.provincias[d.id];
        return `unidad${tiene && valorMostrado(v, nivel, d.id) !== null ? "" : " sin-dato"}${dentroDeFiltro(nivel, d.id) ? "" : " atenuada"}`;
      })
      .on("mousemove", (ev, d) => (nivel === "municipio" ? ocultar() : tooltipUnidad(ev, nivel, d.id, v)))
      .on("mouseleave", ocultar)
      .on("click", (ev, d) => {
        ev.stopPropagation();
        if (nivel === "municipio") return seleccionar("municipio", null);
        const tiene = nivel === "ccaa" ? !!D.agr.ccaa[d.id] : !!D.agr.provincias[d.id];
        if (tiene) seleccionar(nivel, d.id);
      })
      .transition(t as any)
      .style("fill", (d) => (nivel === "municipio" ? null : color(valorMostrado(v, nivel, d.id))) as any);

    // Puntos de municipios
    const muns = Object.values(D.terr.municipios).filter((m) => (m.lat! < 30) === canarias && m.lat !== null);
    const proj = canarias ? projCan : projPen;
    const gp = capa.select("g.capa-puntos");
    const esMun = nivel === "municipio";
    const r = (cod: string) => radio(D.series.municipios[cod].poblacion?.["2024"] ?? 0) / (canarias ? 1 : Math.sqrt(k));
    gp.selectAll<SVGCircleElement, (typeof muns)[0]>("circle.punto").data(muns.sort((a, b) => r(b.cod_municipio) - r(a.cod_municipio)), (d) => d.cod_municipio)
      .join("circle")
      .attr("cx", (d) => proj([d.lon!, d.lat!])![0])
      .attr("cy", (d) => proj([d.lon!, d.lat!])![1])
      .attr("class", (d) => `punto${esMun ? "" : " contexto"}${dentroDeFiltro("municipio", d.cod_municipio) ? "" : " atenuada"}`)
      .attr("data-cod", (d) => d.cod_municipio)
      .transition(t as any)
      .attr("r", (d) => (esMun ? r(d.cod_municipio) : 1.6 / (canarias ? 1 : Math.sqrt(k))))
      .style("fill", (d) => (esMun ? color(valorMostrado(v, "municipio", d.cod_municipio)) : null) as any);
    // Zonas de impacto mayores que el punto
    gp.selectAll<SVGCircleElement, (typeof muns)[0]>("circle.hit").data(esMun ? muns : [], (d) => d.cod_municipio)
      .join("circle").attr("class", "hit")
      .attr("cx", (d) => proj([d.lon!, d.lat!])![0])
      .attr("cy", (d) => proj([d.lon!, d.lat!])![1])
      .attr("r", (d) => r(d.cod_municipio) + 5 / (canarias ? 1 : Math.sqrt(k)))
      .on("mousemove", (ev, d) => tooltipUnidad(ev, "municipio", d.cod_municipio, v))
      .on("mouseleave", ocultar)
      .on("click", (ev, d) => {
        ev.stopPropagation();
        seleccionar("municipio", d.cod_municipio);
      });

    // Etiquetas de las ciudades grandes
    const grandes = muns.filter((m) => (D.series.municipios[m.cod_municipio].poblacion?.["2024"] ?? 0) > (canarias ? 350000 : 480000));
    capa.select("g.capa-etiquetas").selectAll<SVGTextElement, (typeof muns)[0]>("text").data(grandes, (d) => d.cod_municipio)
      .join("text").attr("class", "etiqueta")
      .attr("x", (d) => proj([d.lon!, d.lat!])![0] + (esMun ? radio(D.series.municipios[d.cod_municipio].poblacion?.["2024"] ?? 0) : 2) + 4)
      .attr("y", (d) => proj([d.lon!, d.lat!])![1] + 4)
      .text((d) => (canarias ? nombreCorto(d.municipio).replace(" de Gran Canaria", "") : nombreCorto(d.municipio)));
  }
  ajustarAlZoom();
  marcarSeleccion();
  dibujarLeyenda(v, esc);
}

function ajustarAlZoom() {
  if (!gZoom) return;
  const f = 1 / Math.sqrt(k);
  const esMun = S.nivel === "municipio";
  gZoom.selectAll<SVGPathElement, unknown>(".borde-prov").style("stroke-width", 0.5 / k);
  gZoom.selectAll<SVGPathElement, unknown>(".borde-ccaa").style("stroke-width", 0.8 / k);
  gZoom.selectAll<SVGPathElement, unknown>(".unidad").style("stroke-width", 0.6 / k);
  gZoom.selectAll<SVGTextElement, { cod_municipio: string; lon: number; lat: number }>(".etiqueta")
    .style("font-size", `${11 / k}px`).style("stroke-width", `${3 / k}px`)
    .attr("x", (d) => projPen([d.lon, d.lat])![0] + (esMun ? radio(D.series.municipios[d.cod_municipio].poblacion?.["2024"] ?? 0) : 2) * f + 4 / k)
    .attr("y", (d) => projPen([d.lon, d.lat])![1] + 4 / k);
  gZoom.selectAll<SVGCircleElement, { cod_municipio: string }>("circle.punto")
    .attr("r", (d) => (esMun ? radio(D.series.municipios[d.cod_municipio].poblacion?.["2024"] ?? 0) * f : 1.6 * f))
    .style("stroke-width", 1.2 / k);
  gZoom.selectAll<SVGCircleElement, { cod_municipio: string }>("circle.hit")
    .attr("r", (d) => (radio(D.series.municipios[d.cod_municipio].poblacion?.["2024"] ?? 0) + 5) * f);
  gZoom.selectAll(".seleccion").style("stroke-width", 1.8 / k);
  gZoom.selectAll<SVGCircleElement, { cod_municipio: string }>("circle.anillo")
    .attr("r", (d) => (radio(D.series.municipios[d.cod_municipio].poblacion?.["2024"] ?? 0) + 4) * f);
}

function marcarSeleccion() {
  if (!gZoom) return;
  const sel = S.sel;
  d3.selectAll<SVGCircleElement, { cod_municipio: string }>("circle.punto").classed("sel", (d) => sel?.nivel === "municipio" && d.cod_municipio === sel.cod);
  // Anillo blanco alrededor del municipio seleccionado (el color de relleno puede ser casi blanco)
  const ms = sel?.nivel === "municipio" ? D.terr.municipios[sel.cod] : null;
  for (const [capa, proj, canarias] of [[gZoom, projPen, false], [svg.select<SVGGElement>("g.inset"), projCan, true]] as const) {
    const datos = ms && ms.lat !== null && (ms.lat < 30) === canarias ? [ms] : [];
    capa.select("g.capa-etiquetas").selectAll<SVGCircleElement, typeof ms>("circle.anillo").data(datos).join("circle")
      .attr("class", "anillo seleccion")
      .attr("cx", (d) => proj([d!.lon!, d!.lat!])![0]).attr("cy", (d) => proj([d!.lon!, d!.lat!])![1])
      .attr("r", (d) => (radio(D.series.municipios[d!.cod_municipio].poblacion?.["2024"] ?? 0) + 4) / (canarias ? 1 : Math.sqrt(k)))
      .style("stroke-width", canarias ? 1.8 : 1.8 / k);
  }
  for (const [capa, path, canarias] of [[gZoom, pathPen, false], [svg.select<SVGGElement>("g.inset"), pathCan, true]] as const) {
    let datos: Feat[] = [];
    if (sel && sel.nivel !== "municipio") {
      const clave = sel.nivel === "ccaa" ? "ccaa" : "provincias";
      datos = feats[clave].filter((f) => f.id === sel.cod && esCanarias(f, clave) === canarias);
    }
    capa.select("g.capa-sel").selectAll("path").data(datos).join("path").attr("class", "seleccion").attr("d", path)
      .style("stroke-width", canarias ? 1.8 : 1.8 / k);
  }
}

function encuadrar(animar = true) {
  if (!projPen) return;
  const node = svg.node()!;
  const W = node.clientWidth, H = node.clientHeight;
  let f: Feat | undefined;
  if (S.filtroProv) f = feats.provincias.find((x) => x.id === S.filtroProv);
  else if (S.filtroCcaa) f = feats.ccaa.find((x) => x.id === S.filtroCcaa);
  let tr = d3.zoomIdentity;
  if (f && !esCanarias(f, S.filtroProv ? "provincias" : "ccaa")) {
    const [[x0, y0], [x1, y1]] = pathPen.bounds(f);
    const derecha = anchoPanel();
    const ancho = W - derecha;
    const s = Math.min(8, 0.75 / Math.max((x1 - x0) / ancho, (y1 - y0) / (H - 200)));
    tr = d3.zoomIdentity.translate(ancho / 2 - (s * (x0 + x1)) / 2, (H - 40) / 2 - (s * (y0 + y1)) / 2).scale(s);
  }
  (animar ? svg.transition().duration(650) : svg).call(zoom.transform as any, tr);
}

export function zoomPor(f: number) {
  svg.transition().duration(300).call(zoom.scaleBy as any, f);
}
export function zoomReset() {
  set({ filtroCcaa: null, filtroProv: null });
  svg.transition().duration(500).call(zoom.transform as any, d3.zoomIdentity);
}

// ------------------------------------------------------------------ tooltip
function tooltipUnidad(ev: MouseEvent, nivel: Nivel, cod: string, v: VarMapa) {
  const x = valor(v, nivel, cod, S.anio);
  let sub = "";
  if (nivel === "municipio") {
    const m = D.terr.municipios[cod];
    sub = `${m.provincia} · ${m.ccaa}`;
  } else {
    const a = agregadoDe(nivel, cod);
    if (!a) {
      sub = "Ningún municipio analizado";
    } else if (a.n_municipios === 1) {
      sub = `Solo 1 municipio analizado: ${escapar(nombreDe("municipio", a.municipios[0]))}`;
    } else sub = `Media de ${a.n_municipios} municipios analizados`;
  }
  let html = `<h4>${escapar(nombreDe(nivel, cod))}</h4><div class="sub">${sub}</div>`;
  const etiquetaAnio = v.anual ? ` (${S.anio})` : "";
  if (v.tipo === "perfil") {
    html += fila("Perfil", x === null ? "sin dato" : escapar(D.meta.perfiles[String(x)] ?? `Perfil ${x}`));
  } else if (v.tipo === "zona") {
    html += fila("Criterio de esfuerzo" + etiquetaAnio, x === null ? "sin dato" : x === 2 ? "cumple (alquiler e hipoteca)" : x === 1 ? "cumple con la hipoteca" : "no cumple");
  } else {
    html += fila(v.etiqueta + etiquetaAnio, conUnidad(x, v.unidad, v.dec, v.divergente));
    if (S.escala === "media" && !sinFrenteMedia(v)) {
      const d = frenteMedia(v, x, valorTotal(v, S.anio));
      html += fila("Frente al total", conUnidad(d, unidadFrenteMedia(v), 1, true));
    }
  }
  mostrar(html, ev);
  mover(ev);
}

// ------------------------------------------------------------------ leyenda
function dibujarLeyenda(v: VarMapa, esc: Escala | null) {
  const el = document.getElementById("leyenda");
  if (!el) return;
  const media = S.escala === "media" && !sinFrenteMedia(v);
  const u = media ? unidadFrenteMedia(v) : v.unidad;
  const titulo = `${v.etiqueta}${v.anual ? ` · ${S.anio}` : ""}`;
  const nivelTxt = S.nivel === "municipio" ? `${Object.keys(D.terr.municipios).length} municipios · tamaño del punto = población` : S.nivel === "ccaa" ? "Media de los municipios analizados de cada comunidad" : "Media de los municipios analizados de cada provincia";
  let cuerpo = "";
  if (v.tipo === "perfil") {
    const n = (p: string) => Object.values(D.terr.municipios).filter((m) => String(m.perfil) === p).length;
    cuerpo = `<div class="cat">${Object.entries(D.meta.perfiles).map(([p, nombre]) =>
      `<span><i style="background:${colorPerfil(+p)}"></i>${escapar(nombre)} <b class="num faint">${n(p)}</b></span>`).join("")}</div>`;
  } else if (v.tipo === "zona") {
    cuerpo = `<div class="cat">
      <span><i style="background:${ZONA.compra}"></i>Cumple con la cuota hipotecaria (> 30 % de la renta)</span>
      <span><i style="background:${ZONA.alquiler}"></i>Cumple también con el alquiler (cota inferior)</span>
      <span><i style="background:${ZONA.no}"></i>No cumple el criterio de esfuerzo</span></div>`;
  } else if (esc) {
    const fmt = (x: number | null) => (x === null ? "" : num(x, Math.abs(x) < 10 ? Math.min(2, Math.max(v.dec, v.dec ? 1 : 0)) : Math.abs(x) < 100 ? Math.min(1, v.dec) : 0));
    cuerpo = `<div class="bins">${esc.clases.map((c, i) => `<div><i style="background:${c.color}"></i><span>${
      esc.divergente ? (c.desde === null ? `< ${fmt(c.hasta)}` : c.hasta === null ? `> ${fmt(c.desde)}` : i === Math.floor(esc.clases.length / 2) ? `±${fmt(c.hasta)}` : fmt(c.desde)) : fmt(c.desde)
    }</span></div>`).join("")}</div>`;
    if (esc.divergente) {
      const malo = v.mayorEsPeor;
      cuerpo += `<div class="extra"><span>${media ? "Por debajo del total" : "Negativo"}</span><span style="margin-left:auto">${media ? "Por encima del total" : "Positivo"}${malo === null ? "" : malo ? " (peor)" : " (mejor)"}</span></div>`;
    }
  }
  const sinDato = S.nivel !== "municipio" ? `<span><i style="background:url(#);background:repeating-linear-gradient(45deg,#1a2030 0 3px,#2b3446 3px 5px)"></i>Sin municipios analizados</span>` : `<span><i style="background:${SIN_DATO};border-radius:50%"></i>Sin dato</span>`;
  el.innerHTML = `<h3>${escapar(titulo)}</h3><div class="sub">${[media ? `Diferencia frente al total de 102 municipios (${u})` : escapar(u), nivelTxt].filter(Boolean).join(" · ")}</div>${cuerpo}
    <div class="extra">${sinDato}${v.nota ? `<span>${escapar(v.nota)}</span>` : ""}</div>`;
}

export const escalaVisible = () => escalaActual;
