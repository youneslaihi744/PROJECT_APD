// Vista "Metodología": qué responde cada análisis, supuestos, diccionario de variables y fuentes.
import { D, cargar } from "../data";
import { num, escapar } from "../format";

/* eslint-disable @typescript-eslint/no-explicit-any */
const PARAMS: Record<string, string> = {
  financiacion: "Parte del precio que presta el banco",
  gastos_compra: "Impuestos y gastos de compra sobre el precio",
  plazo_anios: "Plazo de la hipoteca (años) para comparar años entre sí",
  superficie_tipo_m2: "Vivienda tipo (m²) para comparar compra y alquiler",
  tasa_ahorro: "Parte de la renta que ahorra un hogar",
  umbral_esfuerzo_ley: "Umbral de esfuerzo de la Ley 12/2023 (zona tensionada)",
  incluir_suministros: "¿El criterio de esfuerzo incluye suministros? (si no, es una cota inferior)",
  n_similares: "Municipios parecidos que se muestran",
};

const fecha = (iso: string) => {
  const [a, mes, d] = iso.split("-");
  return a && mes && d ? `${d}/${mes}/${a}` : iso;
};

export async function vistaMetodologia(el: HTMLElement) {
  const dq = await cargar("data_quality");
  const m = D.meta;
  const val = (v: any) => (typeof v === "boolean" ? (v ? "sí" : "no") : typeof v === "number" ? (v < 1 && v > 0 ? `${num(v * 100, 0)} %` : num(v, Number.isInteger(v) ? 0 : 2)) : Array.isArray(v) ? v.join(", ") : escapar(JSON.stringify(v)));
  el.innerHTML = `<div class="page"><div class="page-inner">
    <h2>Metodología</h2>
    <p class="lead">Análisis de la vivienda en ${dq.resumen.municipios} municipios españoles entre ${m.anios[0]} y ${m.anios[m.anios.length - 1]} (comunidades autónomas: ${m.anios_ccaa[0]}–${m.anios_ccaa[m.anios_ccaa.length - 1]}). Los cálculos los hace un pipeline de Python a partir de los CSV procesados; la web solo los muestra (y rehace en el navegador la cuota hipotecaria con otro plazo).</p>

    <h3>Periodos marcados en los gráficos</h3>
    <ul class="prose"><li>${escapar(m.textos_marcas.covid)}</li><li>${escapar(m.textos_marcas.ley_vivienda)}</li></ul>

    <h3>Qué responde cada análisis</h3>
    <div class="grid-3">${Object.entries(m.metodologia).map(([k, x]) => `<div class="box"><div class="meta">${k.toUpperCase()}</div><h4>${escapar(x.titulo)}</h4><p class="meta" style="margin:4px 0 0">${escapar(x.pregunta)}</p></div>`).join("")}</div>

    <h3>Medias de provincia, comunidad y total</h3>
    <p class="prose">${escapar(m.agregacion.descripcion)}</p>

    <h3>Supuestos</h3>
    <table class="table" style="max-width:820px"><tbody>
      ${Object.entries(PARAMS).filter(([k]) => k in m.parametros).map(([k, t]) => `<tr><td>${escapar(t)}</td><td class="n">${val(m.parametros[k])}</td></tr>`).join("")}
      <tr><td>Plazos que se pueden elegir en la web</td><td class="n">${m.parametros.plazos_web.join(", ")} años</td></tr>
      <tr><td>Tipo de interés medio de las hipotecas (BdE)</td><td class="n">${Object.entries(m.tipo_interes).map(([a, t]) => `${a}: ${num(t, 2)} %`).join(" · ")}</td></tr>
    </tbody></table>

    <h3>Diccionario de variables</h3>
    <table class="table"><thead><tr><th>Variable</th><th>Unidad</th><th>Descripción</th></tr></thead><tbody>
      ${Object.entries(m.variables).map(([k, v]) => `<tr><td><b>${escapar(v.etiqueta)}</b><br><span class="num faint" style="font-size:11px">${k}</span></td><td>${escapar(v.unidad)}</td><td class="muted">${escapar(v.descripcion)}</td></tr>`).join("")}
    </tbody></table>

    <h3>Fuentes</h3>
    <table class="table" style="max-width:820px"><tbody>
      ${(m.fuentes ?? []).map((f) => `<tr><td><a href="${escapar(f.url)}" target="_blank" rel="noopener noreferrer">${escapar(f.nombre)}</a></td><td class="muted">${escapar(f.organismo)}</td></tr>`).join("")}
    </tbody></table>
    <p class="meta" style="margin-top:20px">${fecha(m.generado)} · versión ${m.version}. Geometrías: Instituto Geográfico Nacional (es-atlas) y Natural Earth (world-atlas).</p>
  </div></div>`;
}
