// Gráficos SVG con D3: líneas (con cruz y tooltip), sparklines, dispersión y perfil (z).
// Reglas (skill dataviz): un solo eje Y, trazos de 2 px, marcadores ≥ 8 px, rejilla discreta, leyenda
// siempre con ≥ 2 series, tooltip en todo gráfico, periodo covid sombreado (2019-2022) y ley marcada.
import * as d3 from "d3";
import { D, type Serie } from "./data";
import { num, compacto, escapar, esNulo } from "./format";
import { mostrar, mover, ocultar, fila } from "./tooltip";

export const COLORES = ["#338ced", "#e76624", "#00a888", "#d28e05"];

export interface SerieLinea {
  nombre: string;
  valores: Serie;
  color: string;
  discontinua?: boolean;
  ancho?: number;
  apagada?: boolean;
}

export interface OpcionesLinea {
  series: SerieLinea[];
  anios?: number[];
  unidad?: string;
  dec?: number;
  alto?: number;          // alto con el ancho inicial del panel; crece en proporción al ensancharlo
  altoFijo?: boolean;     // no escalar el alto con el ancho
  banda?: { bajo: Serie; alto: Serie; color: string; nombre: string };
  referencia?: { valor: number; etiqueta: string };
  marcas?: boolean;
  desdeCero?: boolean;
  formato?: (x: number) => string;
  leyenda?: boolean;
  separacion?: number;   // año a partir del cual se dibuja una línea vertical "hoy"
}

const anchoDe = (el: HTMLElement) => Math.max(260, el.clientWidth || el.parentElement?.clientWidth || 400);

/** Ancho útil del panel con su ancho inicial (468 px menos el relleno). */
const ANCHO_REF = 428;
/** Alto que mantiene la proporción del gráfico al ensanchar el panel, sin pasar del 60 % de la ventana. */
export const altoProporcional = (W: number, base: number) =>
  Math.round(Math.max(base, Math.min(base * W / ANCHO_REF, window.innerHeight * 0.6)));

function marcasFecha(g: d3.Selection<SVGGElement, unknown, null, undefined>, x: d3.ScaleLinear<number, number>, alto: number, anios: number[]) {
  const covid = D.meta.marcas.covid.filter((a) => anios.includes(a));
  if (covid.length) {
    const a0 = Math.max(x.domain()[0], d3.min(covid)! - 0.5), a1 = Math.min(x.domain()[1], d3.max(covid)! + 0.5);
    g.append("rect").attr("x", x(a0)).attr("y", 0).attr("width", x(a1) - x(a0)).attr("height", alto)
      .attr("fill", "var(--covid)").append("title").text(D.meta.textos_marcas.covid);
    g.append("text").attr("x", x(a0) + 4).attr("y", 10).attr("font-size", 9.5).attr("fill", "rgba(251,179,21,.6)").text("covid 2019–22");
  }
  const ley = D.meta.marcas.ley_vivienda.filter((a) => anios.includes(a));
  if (ley.length) {
    const a = d3.min(ley)! - 0.5;
    if (a > x.domain()[0]) {
      g.append("line").attr("x1", x(a)).attr("x2", x(a)).attr("y1", 0).attr("y2", alto)
        .attr("stroke", "rgba(90,185,252,.45)").attr("stroke-dasharray", "3 3").append("title").text(D.meta.textos_marcas.ley_vivienda);
      g.append("text").attr("x", x(a) + 4).attr("y", 10).attr("font-size", 9.5).attr("fill", "rgba(90,185,252,.7)").text("ley");
    }
  }
}

/** Gráfico de líneas por año con cruz y tooltip. */
export function lineas(el: HTMLElement, o: OpcionesLinea) {
  el.innerHTML = "";
  el.classList.add("chart");
  const anios = o.anios ?? [...new Set(o.series.flatMap((s) => Object.keys(s.valores).map(Number)))].sort();
  const W = anchoDe(el), H = o.altoFijo ? o.alto ?? 190 : altoProporcional(W, o.alto ?? 190);
  const m = { t: 14, r: 14, b: 22, l: 46 };
  const fmt = o.formato ?? ((x: number) => num(x, o.dec ?? 0));
  const todos: number[] = [];
  for (const s of o.series) for (const a of anios) { const v = s.valores[String(a)]; if (!esNulo(v)) todos.push(v); }
  if (o.banda) for (const a of anios) for (const k of ["bajo", "alto"] as const) { const v = o.banda[k][String(a)]; if (!esNulo(v)) todos.push(v); }
  if (o.referencia) todos.push(o.referencia.valor);
  if (!todos.length) {
    el.innerHTML = `<div class="empty">Sin datos para este gráfico.</div>`;
    return;
  }
  let [y0, y1] = d3.extent(todos) as [number, number];
  if (o.desdeCero) y0 = Math.min(0, y0);
  const pad = (y1 - y0) * 0.12 || Math.abs(y1) * 0.1 || 1;
  const y = d3.scaleLinear().domain([o.desdeCero ? y0 : y0 - pad, y1 + pad]).nice(4).range([H - m.b, m.t]);
  const x = d3.scaleLinear().domain(d3.extent(anios) as [number, number]).range([m.l, W - m.r]);

  const svg = d3.select(el).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("height", H);
  if (o.marcas !== false) marcasFecha(svg.append("g").attr("transform", `translate(0,${m.t})`), x, H - m.t - m.b, anios);
  svg.append("g").attr("class", "grid").attr("transform", `translate(${m.l},0)`)
    .call(d3.axisLeft(y).ticks(4).tickSize(-(W - m.l - m.r)).tickFormat(() => ""));
  svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`)
    .call(d3.axisLeft(y).ticks(4).tickSize(0).tickPadding(6).tickFormat((d) => compacto(+d))).call((g) => g.select(".domain").remove());
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`)
    .call(d3.axisBottom(x).tickValues(anios.length > 10 ? anios.filter((a) => a % 2 === 0) : anios).tickFormat((d) => String(d)).tickSize(0).tickPadding(8))
    .call((g) => g.select(".domain").attr("stroke", "var(--axis)"));
  if (o.referencia) {
    svg.append("line").attr("x1", m.l).attr("x2", W - m.r).attr("y1", y(o.referencia.valor)).attr("y2", y(o.referencia.valor))
      .attr("stroke", "#e9edf3").attr("stroke-opacity", 0.55).attr("stroke-dasharray", "5 4");
    svg.append("text").attr("x", W - m.r).attr("y", y(o.referencia.valor) - 5).attr("text-anchor", "end").attr("font-size", 10.5)
      .attr("fill", "var(--ink-2)").text(o.referencia.etiqueta);
  }
  if (o.separacion) {
    svg.append("line").attr("x1", x(o.separacion)).attr("x2", x(o.separacion)).attr("y1", m.t).attr("y2", H - m.b)
      .attr("stroke", "var(--axis)");
  }
  if (o.banda) {
    const pts = anios.filter((a) => !esNulo(o.banda!.bajo[String(a)]) && !esNulo(o.banda!.alto[String(a)]));
    const area = d3.area<number>().x((a) => x(a)).y0((a) => y(o.banda!.bajo[String(a)]!)).y1((a) => {
      // si la horquilla tiene anchura 0, se le da un mínimo visible de 2 px
      const lo = y(o.banda!.bajo[String(a)]!), hi = y(o.banda!.alto[String(a)]!);
      return Math.abs(lo - hi) < 2 ? lo - 2 : hi;
    });
    svg.append("path").datum(pts).attr("d", area).attr("fill", o.banda.color).attr("fill-opacity", 0.22);
  }
  const linea = d3.line<[number, number]>().defined((d) => !esNulo(d[1])).x((d) => x(d[0])).y((d) => y(d[1]));
  for (const s of o.series) {
    const datos = anios.map((a) => [a, s.valores[String(a)] ?? null] as [number, number]);
    svg.append("path").datum(datos).attr("d", linea).attr("fill", "none").attr("stroke", s.color)
      .attr("stroke-width", s.ancho ?? 2).attr("stroke-linejoin", "round").attr("stroke-linecap", "round")
      .attr("stroke-dasharray", s.discontinua ? "5 4" : null).attr("stroke-opacity", s.apagada ? 0.55 : 1);
    // puntos sueltos (series con huecos)
    svg.append("g").selectAll("circle").data(datos.filter((d, i) => !esNulo(d[1]) && esNulo(datos[i - 1]?.[1]) && esNulo(datos[i + 1]?.[1])))
      .join("circle").attr("cx", (d) => x(d[0])).attr("cy", (d) => y(d[1])).attr("r", 3).attr("fill", s.color);
  }
  // Cruz + tooltip
  const cruz = svg.append("line").attr("y1", m.t).attr("y2", H - m.b).attr("stroke", "var(--ink-2)").attr("stroke-opacity", 0).attr("pointer-events", "none");
  const puntos = svg.append("g").attr("pointer-events", "none");
  svg.append("rect").attr("x", m.l).attr("y", 0).attr("width", W - m.l - m.r).attr("height", H).attr("fill", "transparent")
    .on("mousemove", (ev) => {
      const [px] = d3.pointer(ev);
      const a = anios.reduce((p, c) => (Math.abs(x(c) - px) < Math.abs(x(p) - px) ? c : p), anios[0]);
      cruz.attr("x1", x(a)).attr("x2", x(a)).attr("stroke-opacity", 0.35);
      const vis = o.series.filter((s) => !esNulo(s.valores[String(a)]));
      puntos.selectAll("circle").data(vis).join("circle").attr("cx", x(a)).attr("cy", (s) => y(s.valores[String(a)]!)).attr("r", 4)
        .attr("fill", (s) => s.color).attr("stroke", "var(--surface)").attr("stroke-width", 2);
      let html = `<h4>${a}${D.meta.marcas.covid.includes(a) ? ' <span class="faint" style="font-weight:400">· covid</span>' : ""}</h4>`;
      html += o.series.map((s) => fila(escapar(s.nombre), esNulo(s.valores[String(a)]) ? "sin dato" : fmt(s.valores[String(a)]!) + (o.unidad ? ` ${o.unidad}` : ""), s.color)).join("");
      if (o.banda && !esNulo(o.banda.bajo[String(a)])) html += fila(escapar(o.banda.nombre), `${fmt(o.banda.bajo[String(a)]!)} – ${fmt(o.banda.alto[String(a)]!)}`);
      mostrar(html, ev);
      mover(ev);
    })
    .on("mouseleave", () => {
      ocultar();
      cruz.attr("stroke-opacity", 0);
      puntos.selectAll("*").remove();
    });
  if (o.leyenda !== false && (o.series.length > 1 || o.banda)) {
    const lg = document.createElement("div");
    lg.className = "legend-inline";
    lg.innerHTML = o.series.map((s) => `<span><i class="${s.discontinua ? "dash" : ""}" style="background:${s.color};color:${s.color}"></i>${escapar(s.nombre)}</span>`).join("") +
      (o.banda ? `<span><i class="band" style="background:${o.banda.color};opacity:.35"></i>${escapar(o.banda.nombre)}</span>` : "");
    el.appendChild(lg);
  }
}

/** Línea mínima para tarjetas. */
export function sparkline(serie: Serie, color: string, anioSel?: number, ancho = 180, alto = 34): string {
  const anios = D.meta.anios.filter((a) => serie[String(a)] !== undefined);
  const pts = anios.map((a) => [a, serie[String(a)]] as [number, number | null]).filter((p) => !esNulo(p[1])) as [number, number][];
  if (pts.length < 2) return "";
  const x = d3.scaleLinear().domain([D.meta.anios[0], D.meta.anios[D.meta.anios.length - 1]]).range([3, ancho - 3]);
  const y = d3.scaleLinear().domain(d3.extent(pts, (p) => p[1]) as [number, number]).range([alto - 4, 4]);
  const covid = D.meta.marcas.covid;
  const c0 = x(d3.min(covid)! - 0.5), c1 = x(Math.min(d3.max(covid)! + 0.5, D.meta.anios[D.meta.anios.length - 1]));
  const d = d3.line<[number, number]>().x((p) => x(p[0])).y((p) => y(p[1]))(pts)!;
  const sel = pts.find((p) => p[0] === anioSel);
  return `<svg width="100%" height="${alto}" viewBox="0 0 ${ancho} ${alto}" preserveAspectRatio="none" aria-hidden="true">
    <rect x="${c0}" y="0" width="${c1 - c0}" height="${alto}" fill="var(--covid)"/>
    <path d="${d}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
    ${sel ? `<circle cx="${x(sel[0])}" cy="${y(sel[1])}" r="3.2" fill="${color}" stroke="var(--surface-2)" stroke-width="1.5"/>` : ""}
  </svg>`;
}

export interface Punto { id: string; x: number; y: number; etiqueta: string; resaltado?: boolean }

let nClip = 0;

/** Dispersión con recta de regresión y punto resaltado. */
export function dispersion(el: HTMLElement, o: {
  puntos: Punto[]; ejeX: string; ejeY: string; recta?: { pendiente: number; ordenada: number };
  alto?: number; fmtX?: (x: number) => string; fmtY?: (y: number) => string; ticksX?: (x: number) => string;
  alPulsar?: (id: string) => void; apagado?: boolean;
}) {
  el.innerHTML = "";
  el.classList.add("chart");
  const W = anchoDe(el), H = o.alto ?? 280;
  const fx = o.fmtX ?? ((v: number) => compacto(v)), fy = o.fmtY ?? ((v: number) => compacto(v));
  const y0 = d3.scaleLinear().domain(d3.extent(o.puntos, (p) => p.y) as [number, number]).nice();
  // margen izquierdo según el número más largo del eje Y; el título del eje Y va en horizontal, encima
  const anchoTick = d3.max(y0.ticks(5), (t) => compacto(t).length * 7) ?? 28;
  const m = { t: 26, r: 14, b: 38, l: Math.max(34, anchoTick + 12) };
  const x = d3.scaleLinear().domain(d3.extent(o.puntos, (p) => p.x) as [number, number]).nice().range([m.l, W - m.r]);
  const y = y0.range([H - m.b, m.t]);
  const svg = d3.select(el).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("height", H);
  svg.append("g").attr("class", "grid").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(W - m.l - m.r)).tickFormat(() => ""));
  svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(0).tickPadding(6).tickFormat((d) => compacto(+d))).call((g) => g.select(".domain").remove());
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.min(6, Math.floor((W - m.l) / 70)))).tickSize(0).tickPadding(8).tickFormat((d) => (o.ticksX ?? compacto)(+d))).call((g) => g.select(".domain").attr("stroke", "var(--axis)"));
  const tituloEje = (t: string, xx: number, yy: number, ancla: "start" | "end") => {
    const max = Math.floor((W - 8) / 6.1);
    const corto = t.length > max ? t.slice(0, max - 1) + "…" : t;
    const el2 = svg.append("text").attr("x", xx).attr("y", yy).attr("text-anchor", ancla).attr("font-size", 11).attr("fill", "var(--muted)").text(corto);
    if (corto !== t) el2.append("title").text(t);
  };
  tituloEje(o.ejeX, W - m.r, H - 4, "end");
  tituloEje(`↑ ${o.ejeY}`, 2, 11, "start");
  // la recta no sale del área del gráfico aunque la pendiente la lleve fuera del rango de los puntos
  const idClip = `clip-disp-${++nClip}`;
  svg.append("clipPath").attr("id", idClip).append("rect").attr("x", m.l).attr("y", m.t).attr("width", W - m.l - m.r).attr("height", H - m.t - m.b);
  if (o.recta) {
    const [a, b] = x.domain();
    const c = (v: number) => o.recta!.ordenada + o.recta!.pendiente * v;
    svg.append("line").attr("x1", x(a)).attr("y1", y(c(a))).attr("x2", x(b)).attr("y2", y(c(b)))
      .attr("stroke", "#e9edf3").attr("stroke-opacity", 0.5).attr("stroke-width", 1.5).attr("stroke-dasharray", "6 4")
      .attr("clip-path", `url(#${idClip})`);
  }
  const ordenados = [...o.puntos].sort((p, q) => Number(!!p.resaltado) - Number(!!q.resaltado));
  svg.append("g").selectAll("circle").data(ordenados).join("circle")
    .attr("cx", (p) => x(p.x)).attr("cy", (p) => y(p.y)).attr("r", (p) => (p.resaltado ? 6 : 4))
    .attr("fill", (p) => (p.resaltado ? "#ffffff" : o.apagado ? "#5c6577" : "#338ced")).attr("fill-opacity", (p) => (p.resaltado ? 1 : 0.8))
    .attr("stroke", "var(--surface)").attr("stroke-width", 1.5)
    .style("cursor", o.alPulsar ? "pointer" : "default")
    .on("mousemove", (ev, p) => {
      mostrar(`<h4>${escapar(p.etiqueta)}</h4>${fila(escapar(o.ejeX), fx(p.x))}${fila(escapar(o.ejeY), fy(p.y))}`, ev);
      mover(ev);
    })
    .on("mouseleave", ocultar)
    .on("click", (_, p) => o.alPulsar?.(p.id));
  const r = o.puntos.find((p) => p.resaltado);
  if (r) svg.append("text").attr("x", x(r.x) + 9).attr("y", y(r.y) + 4).attr("class", "etiqueta fuerte").text(r.etiqueta);
}

/**
 * Perfil (M7): para cada indicador, dónde queda el municipio y el centro de cada perfil, en desviaciones
 * típicas respecto a la media de los 102 municipios (0 = media). Una fila por indicador, un solo eje.
 */
export function perfilZ(el: HTMLElement, o: {
  variables: { id: string; etiqueta: string }[];
  centroides: { nombre: string; color: string; z: Record<string, number>; propio: boolean }[];
  municipio: { nombre: string; color: string; z: Record<string, number> };
}) {
  el.innerHTML = "";
  el.classList.add("chart");
  const W = anchoDe(el), fh = 30, m = { l: 175, r: 14, t: 6, b: 40 };
  const H = o.variables.length * fh + m.t + m.b;
  const todos = o.variables.flatMap((v) => [o.municipio.z[v.id], ...o.centroides.map((c) => c.z[v.id])]).filter((z) => !esNulo(z));
  const lim = Math.max(2, Math.ceil(d3.max(todos, (z) => Math.abs(z)) ?? 2));
  const x = d3.scaleLinear().domain([-lim, lim]).range([m.l, W - m.r]);
  const svg = d3.select(el).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("height", H);
  const yFin = m.t + o.variables.length * fh;
  svg.append("g").attr("class", "grid").attr("transform", `translate(0,${yFin})`)
    .call(d3.axisBottom(x).ticks(lim * 2).tickSize(-(yFin - m.t)).tickFormat(() => ""));
  svg.append("line").attr("x1", x(0)).attr("x2", x(0)).attr("y1", m.t).attr("y2", yFin).attr("stroke", "var(--axis)").attr("stroke-width", 1.2);
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${yFin})`)
    .call(d3.axisBottom(x).ticks(lim * 2).tickSize(0).tickPadding(7).tickFormat((d) => (+d === 0 ? "media" : num(+d, 0, true))))
    .call((g) => g.select(".domain").remove());
  svg.append("text").attr("x", W - m.r).attr("y", H - 4).attr("text-anchor", "end").attr("font-size", 11).attr("fill", "var(--muted)")
    .text("desviaciones típicas frente a la media de los 102 municipios");
  const filas = svg.append("g").selectAll("g").data(o.variables).join("g").attr("transform", (_, i) => `translate(0,${m.t + i * fh})`);
  filas.append("text").attr("x", m.l - 10).attr("y", fh / 2).attr("text-anchor", "end").attr("dominant-baseline", "middle")
    .attr("font-size", 11.5).attr("fill", "var(--ink-2)").text((v) => v.etiqueta);
  // distancia entre el municipio y el centro de su perfil
  const propio = o.centroides.find((c) => c.propio);
  if (propio) filas.filter((v) => !esNulo(o.municipio.z[v.id]) && !esNulo(propio.z[v.id])).append("line")
    .attr("x1", (v) => x(propio.z[v.id])).attr("x2", (v) => x(o.municipio.z[v.id])).attr("y1", fh / 2).attr("y2", fh / 2)
    .attr("stroke", propio.color).attr("stroke-opacity", 0.45).attr("stroke-width", 2);
  for (const c of o.centroides) {
    filas.filter((v) => !esNulo(c.z[v.id])).append("circle").attr("cx", (v) => x(c.z[v.id])).attr("cy", fh / 2).attr("r", 4.5)
      .attr("fill", c.color).attr("fill-opacity", c.propio ? 1 : 0.55).attr("stroke", "var(--surface)").attr("stroke-width", 2);
  }
  filas.filter((v) => !esNulo(o.municipio.z[v.id])).append("circle").attr("cx", (v) => x(o.municipio.z[v.id])).attr("cy", fh / 2).attr("r", 6)
    .attr("fill", "#ffffff").attr("stroke", o.municipio.color).attr("stroke-width", 2.5);
  // zona de hover: toda la fila
  filas.append("rect").attr("x", 0).attr("width", W).attr("height", fh).attr("fill", "transparent")
    .on("mousemove", (ev, v) => {
      const f = (z: number | undefined) => (esNulo(z) ? "—" : num(z, 2, true));
      mostrar(`<h4>${escapar(v.etiqueta)}</h4>${fila(`<i class="sw" style="background:#fff;border:2px solid ${o.municipio.color}"></i>${escapar(o.municipio.nombre)}`, f(o.municipio.z[v.id]))}${
        o.centroides.map((c) => fila(`<i class="sw" style="background:${c.color}"></i>${escapar(c.nombre)}`, f(c.z[v.id]))).join("")}`, ev);
      mover(ev);
    })
    .on("mouseleave", ocultar);
}
