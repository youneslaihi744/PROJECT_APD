// Vista "Relaciones": relaciones destacadas (M5), explorador de dispersión y convergencia (M10).
import { D, cargar, nombreDe } from "../data";
import { set, seleccionar } from "../state";
import { dispersion, type Punto } from "../charts";
import { num, escapar } from "../format";

/* eslint-disable @typescript-eslint/no-explicit-any */
let C: any;

const ALTO_EXPLORADOR = 500;
/** Pearson y Spearman en texto sencillo (sin contrastes estadísticos). */
const coefs = (x: any) => `Pearson <b>${num(x.pearson.r, 2)}</b> · Spearman <b>${num(x.spearman.r, 2)}</b> · ${x.n} municipios`;
const irA = (cod: string) => {
  set({ vista: "mapa", nivel: "municipio" });
  setTimeout(() => seleccionar("municipio", cod), 50);
};

function puntosDe(bloqueX: string, x: string, bloqueY: string, y: string): Punto[] {
  const px = C.puntos[bloqueX][x] ?? {}, py = C.puntos[bloqueY][y] ?? {};
  return Object.keys(px).filter((c) => py[c] !== undefined).map((c) => ({ id: c, x: px[c], y: py[c], etiqueta: nombreDe("municipio", c) }));
}

const BLOQUE_DE: Record<string, [string, string]> = {
  cambios: ["cambios", "cambios"],
  niveles: ["niveles", "niveles"],
  parcial: ["parciales", "parciales"],
  cambio_frente_a_nivel: ["cambios", "niveles"],
};

export async function vistaRelaciones(el: HTMLElement) {
  C = await cargar("correlaciones");
  const conv = await cargar("convergencia");
  const et = (v: string) => C.etiquetas[v] ?? D.meta.variables[v]?.etiqueta ?? v;
  const destacadas = [...C.destacadas].sort((a: any, b: any) => Number(b.principal) - Number(a.principal));
  el.innerHTML = `<div class="page"><div class="page-inner">
    <h2>Relaciones entre variables</h2>
    <p class="lead">${escapar(D.meta.metodologia.m05.pregunta)} Cada punto es un municipio; la línea discontinua es la recta de ajuste. ${escapar(C.notas[0])}</p>
    <p class="prose" style="margin-top:0"><b>Pearson (r)</b>: correlación lineal entre los valores, de −1 a +1. <b>Spearman</b>: correlación entre los puestos del ranking, menos sensible a valores extremos.</p>

    <h3>Relaciones destacadas</h3>
    <div class="grid-3">${destacadas.map((d: any, i: number) => `
      <div class="box ${d.principal ? "principal" : ""}">
        <div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start">
          <h4>${escapar(d.titulo)}</h4>
          ${d.principal ? "" : '<span class="badge">secundaria</span>'}
        </div>
        <div style="display:flex;align-items:baseline;gap:10px;margin:6px 0 2px"><span class="r">r = ${num(d.pearson.r, 2)}</span>
          <span class="meta">Spearman ${num(d.spearman.r, 2)} · ${d.n} municipios</span></div>
        ${d.nota ? `<div class="meta">${escapar(d.nota)}</div>` : ""}
        <div id="dest-${i}"></div>
      </div>`).join("")}
    </div>

    <h3>Explorador</h3>
    <div class="box explorer">
      <div class="ctrl">
        <label class="field"><span>Tipo de relación</span>
          <select class="select" id="ex-bloque">
            <option value="niveles">Niveles ${C.anio}</option>
            <option value="cambios">Cambios 2017–2024</option>
            <option value="parciales">Parciales ${C.anio} (descontando el tamaño)</option>
          </select></label>
        <label class="field"><span>Eje horizontal</span><select class="select" id="ex-x"></select></label>
        <label class="field"><span>Eje vertical</span><select class="select" id="ex-y"></select></label>
        <div id="ex-stats"></div>
        <div class="section-title" style="margin-top:16px"><span>Relaciones más fuertes</span></div>
        <div id="ex-top"></div>
      </div>
      <div><div id="ex-graf"></div><p class="meta" id="ex-pie"></p></div>
    </div>

    <h3>Convergencia: ¿se encarece más lo barato?</h3>
    <p class="lead" style="margin-bottom:10px">${escapar(D.meta.metodologia.m10.pregunta)} Nivel de 2017 (escala logarítmica) frente a la subida 2017–2024. r &lt; −0,1: <b>convergencia</b>; r &gt; 0,1: <b>divergencia</b>.</p>
    <div class="grid-2">${(["alquiler", "precio_m2"] as const).map((k) => `
      <div class="box"><h4>${k === "alquiler" ? "Alquiler mensual" : "Precio por m²"}</h4>
        <div class="meta">${coefs(conv[k])} · lectura: <b>${escapar(conv[k].lectura)}</b></div>
        <div id="conv-${k}"></div></div>`).join("")}
    </div>

  </div></div>`;

  destacadas.forEach((d: any, i: number) => {
    const [bx, by] = BLOQUE_DE[d.tipo];
    dispersion(el.querySelector(`#dest-${i}`)!, {
      puntos: puntosDe(bx, d.x, by, d.y), ejeX: (d.tipo === "parcial" ? "residuo: " : "") + et(d.x), ejeY: (d.tipo === "parcial" ? "residuo: " : "") + et(d.y),
      recta: { pendiente: d.pendiente, ordenada: d.ordenada }, alto: 230, alPulsar: irA,
    });
  });
  for (const k of ["alquiler", "precio_m2"]) {
    const c = conv[k];
    dispersion(el.querySelector(`#conv-${k}`)!, {
      puntos: Object.entries<any>(c.puntos).map(([cod, p]) => ({ id: cod, x: p.log_nivel_inicial, y: p.crec, etiqueta: nombreDe("municipio", cod) })),
      ejeX: `${k === "alquiler" ? "Alquiler mensual (€)" : "Precio por m² (€)"} en 2017 · escala logarítmica`, ejeY: "Subida 2017-2024 (%)",
      recta: { pendiente: c.pendiente, ordenada: c.ordenada }, alto: 260, alPulsar: irA,
      fmtX: (v) => `${num(Math.exp(v), 0)} €`, fmtY: (v) => `${num(v, 1)} %`, ticksX: (v) => num(Math.exp(v), 0),
    });
  }
  // ---------------------------------------------------------------- explorador
  const selB = el.querySelector<HTMLSelectElement>("#ex-bloque")!;
  const selX = el.querySelector<HTMLSelectElement>("#ex-x")!;
  const selY = el.querySelector<HTMLSelectElement>("#ex-y")!;
  const llenar = (x?: string, y?: string) => {
    const vs: string[] = C.variables[selB.value];
    const opts = vs.map((v) => `<option value="${v}">${escapar(et(v))}</option>`).join("");
    selX.innerHTML = opts;
    selY.innerHTML = opts;
    selX.value = x ?? vs[0];
    selY.value = y ?? vs[1];
  };
  const dibujar = () => {
    const b = selB.value, x = selX.value, y = selY.value;
    const par = C.pares[b].find((p: any) => (p.x === x && p.y === y) || (p.x === y && p.y === x));
    const stats = el.querySelector("#ex-stats")!;
    const graf = el.querySelector<HTMLElement>("#ex-graf")!;
    if (x === y || !par) {
      stats.innerHTML = `<div class="note">Elige dos variables distintas.</div>`;
      graf.innerHTML = "";
      return;
    }
    const invertido = par.x !== x;
    // la recta se calculó como y ~ x del par: si se invierte, se recalcula por mínimos cuadrados en el gráfico
    const puntos = puntosDe(b, x, b, y);
    let recta = { pendiente: par.pendiente, ordenada: par.ordenada };
    if (invertido) {
      const n = puntos.length, mx = puntos.reduce((s, p) => s + p.x, 0) / n, my = puntos.reduce((s, p) => s + p.y, 0) / n;
      const sxy = puntos.reduce((s, p) => s + (p.x - mx) * (p.y - my), 0), sxx = puntos.reduce((s, p) => s + (p.x - mx) ** 2, 0);
      recta = { pendiente: sxy / sxx, ordenada: my - (sxy / sxx) * mx };
    }
    stats.innerHTML = `<div class="r" style="font-family:var(--mono);font-size:26px">r = ${num(par.pearson.r, 2)}</div>
      <div class="meta">Pearson · Spearman ${num(par.spearman.r, 2)} · ${par.n} municipios</div>
      ${par.mecanica ? `<div class="mecanica-aviso" style="margin-top:6px">⚠ Relación mecánica: una variable se calcula a partir de la otra, así que parte de la correlación es aritmética.</div>` : ""}`;
    el.querySelector("#ex-pie")!.textContent = b === "parciales"
      ? "Residuos de cada variable tras ajustarla por log(población): 0 = valor esperado para su tamaño."
      : b === "cambios" ? "Crecimientos en % y variaciones en puntos entre 2017 y 2024 (vivienda turística: 2020–2024)." : `Valores de ${C.anio}.`;
    const top = [...C.pares[b]].filter((p: any) => !p.mecanica).sort((p: any, q: any) => Math.abs(q.pearson.r) - Math.abs(p.pearson.r)).slice(0, 8);
    el.querySelector("#ex-top")!.innerHTML = `<table class="table"><tbody>${top.map((p: any) => `<tr class="click" data-x="${p.x}" data-y="${p.y}"><td style="font-size:12px">${escapar(et(p.x))} · ${escapar(et(p.y))}</td><td class="n">${num(p.pearson.r, 2)}</td></tr>`).join("")}</tbody></table>`;
    // altura fija: el bloque no cambia de tamaño al cambiar de variables (en una sola columna, más bajo)
    const ctrl = el.querySelector<HTMLElement>(".explorer .ctrl")!;
    const alto = ctrl.offsetTop !== graf.parentElement!.offsetTop ? 380 : ALTO_EXPLORADOR;
    dispersion(graf, {
      puntos, ejeX: (b === "parciales" ? "residuo: " : "") + et(x), ejeY: (b === "parciales" ? "residuo: " : "") + et(y),
      recta, alto, alPulsar: irA, apagado: par.mecanica,
    });
  };
  selB.addEventListener("change", () => {
    llenar();
    dibujar();
  });
  selX.addEventListener("change", dibujar);
  selY.addEventListener("change", dibujar);
  el.querySelector("#ex-top")!.addEventListener("click", (e) => {
    const tr = (e.target as HTMLElement).closest<HTMLElement>("tr[data-x]");
    if (!tr) return;
    selX.value = tr.dataset.x!;
    selY.value = tr.dataset.y!;
    dibujar();
  });
  llenar("renta_media_anual_hogar", "alquiler_mensual_medio");
  dibujar();
}
