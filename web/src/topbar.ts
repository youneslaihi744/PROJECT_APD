// Barra superior del mapa: nivel, variable, año (con covid y ley de vivienda marcados) y escala.
import { D, type Nivel } from "./data";
import { S, set, suscribir } from "./state";
import { VARS, varPorId, aniosDisponibles, sinFrenteMedia } from "./variables";
import { zoomPor, zoomReset } from "./map";
import { escapar, num, conUnidad } from "./format";

const NIVELES: [Nivel, string][] = [["ccaa", "Comunidades"], ["provincia", "Provincias"], ["municipio", "Municipios"]];

export function iniciarTopbar(cont: HTMLElement) {
  const bar = document.createElement("div");
  bar.className = "topbar";
  cont.appendChild(bar);

  const controles = document.createElement("div");
  controles.className = "map-controls";
  controles.innerHTML = `<div class="panel">
      <button class="icon-btn" data-z="in" aria-label="Acercar" title="Acercar">${svgIcon("plus")}</button>
      <button class="icon-btn" data-z="out" aria-label="Alejar" title="Alejar">${svgIcon("minus")}</button>
      <button class="icon-btn" data-z="reset" aria-label="Ver toda España" title="Ver toda España">${svgIcon("frame")}</button>
    </div>`;
  cont.appendChild(controles);
  controles.addEventListener("click", (e) => {
    const b = (e.target as HTMLElement).closest("button");
    if (!b) return;
    if (b.dataset.z === "in") zoomPor(1.6);
    else if (b.dataset.z === "out") zoomPor(1 / 1.6);
    else zoomReset();
  });

  const leyenda = document.createElement("div");
  leyenda.className = "legend panel";
  leyenda.id = "leyenda";
  cont.appendChild(leyenda);

  const kpis = document.createElement("div");
  kpis.className = "kpis panel";
  kpis.id = "kpis";
  cont.appendChild(kpis);

  new ResizeObserver(() => window.dispatchEvent(new Event("topbar-resize"))).observe(bar);
  const render = () => {
    const v = varPorId(S.variable);
    const anios = aniosDisponibles(v);
    const grupos = [...new Set(VARS.filter((x) => x.niveles.includes(S.nivel)).map((x) => x.grupo))];
    bar.innerHTML = `
      <div class="panel">
        <button class="icon-btn" data-accion="sidebar" aria-label="Mostrar u ocultar el menú" title="Menú">${svgIcon("menu")}</button>
        <div class="seg" role="group" aria-label="Nivel territorial">
          ${NIVELES.map(([n, t]) => `<button data-nivel="${n}" aria-pressed="${S.nivel === n}">${t}</button>`).join("")}
        </div>
      </div>
      <div class="panel">
        <label class="sr-only" for="sel-variable">Variable</label>
        <select id="sel-variable" class="select">
          ${grupos.map((g) => `<optgroup label="${escapar(g)}">${VARS.filter((x) => x.grupo === g && x.niveles.includes(S.nivel))
            .map((x) => `<option value="${x.id}" ${x.id === S.variable ? "selected" : ""}>${escapar(x.etiqueta)}</option>`).join("")}</optgroup>`).join("")}
        </select>
        ${!sinFrenteMedia(v) ? `<div class="seg" role="group" aria-label="Escala">
          <button data-escala="valor" aria-pressed="${S.escala === "valor"}" title="Colorear por el valor">Valor</button>
          <button data-escala="media" aria-pressed="${S.escala === "media"}" title="Colorear por la diferencia frente al total de 102 municipios">Frente al total</button>
        </div>` : ""}
      </div>
      <div class="panel" title="${escapar(D.meta.textos_marcas.covid)} ${escapar(D.meta.textos_marcas.ley_vivienda)}">
        <div class="years" role="group" aria-label="Año">
          ${D.meta.anios.map((a) => {
            const cls = [D.meta.marcas.covid.includes(a) ? "covid" : "", D.meta.marcas.ley_vivienda.includes(a) ? "ley" : ""].join(" ");
            const ok = v.anual && anios.includes(a);
            return `<button class="${cls}" data-anio="${a}" aria-pressed="${v.anual && S.anio === a}" ${ok ? "" : "disabled"}>${a}</button>`;
          }).join("")}
        </div>
        <div class="years-legend"><span><i style="background:var(--covid-line)"></i>Covid 2019–2022</span><span><i style="background:rgba(90,185,252,.55)"></i>Ley de vivienda</span></div>
      </div>`;
    renderKpis();
  };

  bar.addEventListener("click", (e) => {
    const b = (e.target as HTMLElement).closest("button");
    if (!b) return;
    if (b.dataset.nivel) set({ nivel: b.dataset.nivel as Nivel });
    if (b.dataset.escala) set({ escala: b.dataset.escala as "valor" | "media" });
    if (b.dataset.anio) set({ anio: +b.dataset.anio });
    if (b.dataset.accion === "sidebar") {
      const app = document.getElementById("app")!;
      if (matchMedia("(max-width: 900px)").matches) app.classList.toggle("sidebar-abierta-movil");
      else set({ sidebarAbierta: !S.sidebarAbierta });
    }
  });
  bar.addEventListener("change", (e) => {
    const t = e.target as HTMLSelectElement;
    if (t.id === "sel-variable") {
      const v = varPorId(t.value);
      const anios = aniosDisponibles(v);
      set({ variable: t.value, anio: v.anual && !anios.includes(S.anio) ? anios[anios.length - 1] : S.anio });
    }
  });
  suscribir((c) => {
    if (c.has("nivel") || c.has("variable") || c.has("anio") || c.has("escala")) render();
    if (c.has("filtroCcaa") || c.has("filtroProv")) renderKpis();
  });
  render();
}

/** Cifras de contexto (abajo a la derecha): total de los 102 municipios para el año elegido. */
function renderKpis() {
  const el = document.getElementById("kpis")!;
  const a = String(S.anio);
  const t = D.agr.total.series;
  el.innerHTML = `
    <div><b>102</b><span>municipios analizados</span></div>
    <div><b>${conUnidad(t.alquiler_mensual_medio[a], "€", 0)}</b><span>alquiler medio · ${a}</span></div>
    <div><b>${num(t.esfuerzo_pct[a], 1)} %</b><span>esfuerzo del alquiler</span></div>
    <div><b>${num(t.anios_renta_compra[a], 1)}</b><span>años de renta para comprar</span></div>`;
}

export function svgIcon(n: string): string {
  const p: Record<string, string> = {
    plus: "M12 5v14M5 12h14",
    minus: "M5 12h14",
    frame: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5",
    menu: "M4 7h16M4 12h16M4 17h16",
    close: "M6 6l12 12M18 6L6 18",
  };
  return `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${p[n]}"/></svg>`;
}
