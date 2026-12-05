// Menú lateral: navegación, filtros (CCAA, provincia, buscador) y ranking.
import * as d3 from "d3";
import { D, nombreDe, type Nivel } from "./data";
import { S, set, seleccionar, suscribir } from "./state";
import { varPorId, valor, asegurarExtra, sinFrenteMedia } from "./variables";
import { colorPerfil } from "./scales";
import { valorMostrado, escalaPara } from "./map";
import { conUnidad, escapar } from "./format";

export function iniciarSidebar(el: HTMLElement) {
  el.innerHTML = `
    <div class="brand">
      <h1><span class="dot"></span>Vivienda en España</h1>
      <p>102 municipios · 2017–2024 · precio, alquiler y renta</p>
    </div>
    <nav class="nav" aria-label="Secciones">
      <a href="#/mapa" data-vista="mapa">Mapa</a>
      <a href="#/relaciones" data-vista="relaciones">Relaciones</a>
      <a href="#/metodologia" data-vista="metodologia">Metodología</a>
    </nav>
    <div class="side-tabs" role="tablist">
      <button role="tab" data-panel="filtros">Filtros</button>
      <button role="tab" data-panel="ranking">Ranking</button>
    </div>
    <div class="side-body" id="side-body"></div>
    <div class="side-foot">Datos ${D.meta.generado} · v${D.meta.version}. Las medias de provincia y CCAA son de los municipios analizados, no de todo el territorio.</div>`;

  el.querySelector(".side-tabs")!.addEventListener("click", (e) => {
    const b = (e.target as HTMLElement).closest("button");
    if (b?.dataset.panel) set({ panelLateral: b.dataset.panel as typeof S.panelLateral });
  });
  const cuerpo = el.querySelector<HTMLElement>("#side-body")!;
  cuerpo.addEventListener("click", alPulsar);
  cuerpo.addEventListener("change", alCambiar);
  cuerpo.addEventListener("input", alEntrada);
  cuerpo.addEventListener("keydown", alTecla);

  suscribir((c) => {
    if (c.has("vista")) marcarNav();
    if (c.has("sidebarAbierta")) document.getElementById("app")!.classList.toggle("sidebar-cerrada", !S.sidebarAbierta);
    const redibujar =
      c.has("panelLateral") || c.has("filtroCcaa") || c.has("filtroProv") ||
      (S.panelLateral === "ranking" && (c.has("nivel") || c.has("variable") || c.has("anio") || c.has("escala") || c.has("ordenRanking") || c.has("sel")));
    if (redibujar) render();
  });
  marcarNav();
  render();
}

function marcarNav() {
  document.querySelectorAll<HTMLAnchorElement>(".nav a").forEach((a) => a.setAttribute("aria-current", a.dataset.vista === S.vista ? "page" : "false"));
}

async function render() {
  document.querySelectorAll<HTMLButtonElement>(".side-tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.panel === S.panelLateral)));
  const cuerpo = document.getElementById("side-body")!;
  if (S.panelLateral === "filtros") cuerpo.innerHTML = htmlFiltros();
  else cuerpo.innerHTML = await htmlRanking();
}

// ------------------------------------------------------------------ filtros
function htmlFiltros(): string {
  const ccaa = Object.entries(D.terr.ccaa).sort((a, b) => a[1].nombre.localeCompare(b[1].nombre, "es"));
  const provs = Object.entries(D.terr.provincias)
    .filter(([, p]) => !S.filtroCcaa || p.cod_ccaa === S.filtroCcaa)
    .sort((a, b) => a[1].nombre.localeCompare(b[1].nombre, "es"));
  const muns = Object.values(D.terr.municipios)
    .filter((m) => (!S.filtroCcaa || m.cod_ccaa === S.filtroCcaa) && (!S.filtroProv || m.cod_provincia === S.filtroProv))
    .sort((a, b) => a.municipio.localeCompare(b.municipio, "es"));
  const unidad = S.filtroProv ? (["provincia", S.filtroProv] as const) : S.filtroCcaa ? (["ccaa", S.filtroCcaa] as const) : null;
  return `
    <label class="field search"><span>Buscar municipio</span>
      <input class="input" id="buscador" type="search" placeholder="Madrid, Vigo, Eivissa…" autocomplete="off" aria-autocomplete="list" />
      <div class="search-results" id="resultados" hidden></div>
    </label>
    <label class="field"><span>Comunidad autónoma</span>
      <select class="select" id="f-ccaa">
        <option value="">Toda España</option>
        ${ccaa.map(([c, x]) => `<option value="${c}" ${S.filtroCcaa === c ? "selected" : ""}>${escapar(x.nombre)} (${x.n_municipios})</option>`).join("")}
      </select>
    </label>
    <label class="field"><span>Provincia</span>
      <select class="select" id="f-prov">
        <option value="">Todas</option>
        ${provs.map(([c, p]) => `<option value="${c}" ${S.filtroProv === c ? "selected" : ""} ${p.n_municipios ? "" : "disabled"}>${escapar(p.nombre)} ${p.n_municipios ? `(${p.n_municipios})` : "— sin datos"}</option>`).join("")}
      </select>
    </label>
    ${S.filtroCcaa || S.filtroProv ? `<div style="display:flex;gap:6px;margin:-4px 0 6px">
      ${unidad ? `<button class="btn primary" data-abrir="${unidad[0]}:${unidad[1]}">Ver análisis de ${escapar(nombreDe(unidad[0], unidad[1]))}</button>` : ""}
      <button class="btn" data-limpiar="1">Quitar filtros</button></div>` : ""}
    <div class="section-title"><span>Municipios ${S.filtroCcaa || S.filtroProv ? "en el filtro" : "analizados"}</span><span class="num">${muns.length}</span></div>
    <ul class="rank-list">
      ${muns.map((m) => `<li><button data-mun="${m.cod_municipio}" class="${S.sel?.cod === m.cod_municipio ? "sel" : ""}" style="grid-template-columns:1fr auto">
        <span class="nm">${escapar(m.municipio)}<small>${escapar(m.provincia)}</small></span>
        <span class="val faint">${m.cod_municipio}</span></button></li>`).join("")}
    </ul>
    <div class="note">Cada provincia y comunidad se resume con la <b>media de sus municipios analizados</b> (en muchas solo está la capital). ${sinMuestra()}</div>`;
}

function sinMuestra(): string {
  const p = Object.values(D.terr.provincias).filter((x) => x.n_municipios === 0).map((x) => x.nombre).sort((a, b) => a.localeCompare(b, "es"));
  if (!p.length) return "";
  const lista = p.length > 1 ? `${p.slice(0, -1).join(", ")} y ${p[p.length - 1]}` : p[0];
  return ` ${escapar(lista)} no ${p.length > 1 ? "tienen" : "tiene"} ningún municipio en la muestra.`;
}

let activo = -1;
function alEntrada(e: Event) {
  const t = e.target as HTMLInputElement;
  if (t.id !== "buscador") return;
  const q = t.value.trim().toLocaleLowerCase("es").normalize("NFD").replace(/\p{Diacritic}/gu, "");
  const res = document.getElementById("resultados")!;
  activo = -1;
  if (!q) {
    res.hidden = true;
    return;
  }
  const norm = (s: string) => s.toLocaleLowerCase("es").normalize("NFD").replace(/\p{Diacritic}/gu, "");
  const hits = Object.values(D.terr.municipios)
    .filter((m) => norm(m.municipio).includes(q) || norm(m.provincia).includes(q))
    .sort((a, b) => Number(!norm(a.municipio).startsWith(q)) - Number(!norm(b.municipio).startsWith(q)) || a.municipio.localeCompare(b.municipio, "es"))
    .slice(0, 10);
  res.innerHTML = hits.length
    ? hits.map((m) => `<button data-mun="${m.cod_municipio}">${escapar(m.municipio)}<small>${escapar(m.provincia)}</small></button>`).join("")
    : `<div class="empty" style="padding:10px">Sin resultados entre los 102 municipios</div>`;
  res.hidden = false;
}

function alTecla(e: KeyboardEvent) {
  const t = e.target as HTMLElement;
  if (t.id !== "buscador") return;
  const botones = [...document.querySelectorAll<HTMLButtonElement>("#resultados button")];
  if (!botones.length) return;
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    activo = (activo + (e.key === "ArrowDown" ? 1 : -1) + botones.length) % botones.length;
    botones.forEach((b, i) => b.classList.toggle("activo", i === activo));
  } else if (e.key === "Enter") {
    (botones[Math.max(0, activo)]).click();
  } else if (e.key === "Escape") {
    document.getElementById("resultados")!.hidden = true;
  }
}

function alCambiar(e: Event) {
  const t = e.target as HTMLSelectElement;
  if (t.id === "f-ccaa") set({ filtroCcaa: t.value || null, filtroProv: null });
  if (t.id === "f-prov") {
    const cc = t.value ? D.terr.provincias[t.value].cod_ccaa : S.filtroCcaa;
    set({ filtroProv: t.value || null, filtroCcaa: cc });
  }
  if (t.dataset.peso) {
    /* gestionado en alEntradaRango */
  }
}

function alPulsar(e: Event) {
  const b = (e.target as HTMLElement).closest<HTMLElement>("button");
  if (!b) return;
  if (b.dataset.mun) {
    const m = D.terr.municipios[b.dataset.mun];
    if (S.nivel !== "municipio") set({ nivel: "municipio" });
    seleccionar("municipio", m.cod_municipio);
    const r = document.getElementById("resultados");
    if (r) r.hidden = true;
  }
  if (b.dataset.unidad) {
    const [n, c] = b.dataset.unidad.split(":");
    seleccionar(n as Nivel, c);
  }
  if (b.dataset.abrir) {
    const [n, c] = b.dataset.abrir.split(":");
    seleccionar(n as Nivel, c);
  }
  if (b.dataset.limpiar) set({ filtroCcaa: null, filtroProv: null });
  if (b.dataset.orden) set({ ordenRanking: b.dataset.orden as "asc" | "desc" });
}

// ------------------------------------------------------------------ ranking
async function htmlRanking(): Promise<string> {
  const v = varPorId(S.variable);
  await asegurarExtra(v);
  const nivel = S.nivel;
  const cods = nivel === "municipio" ? Object.keys(D.terr.municipios) : Object.keys(nivel === "ccaa" ? D.agr.ccaa : D.agr.provincias);
  const dentro = cods.filter((c) => {
    if (nivel === "municipio") {
      const m = D.terr.municipios[c];
      return (!S.filtroCcaa || m.cod_ccaa === S.filtroCcaa) && (!S.filtroProv || m.cod_provincia === S.filtroProv);
    }
    if (nivel === "provincia") return (!S.filtroCcaa || D.terr.provincias[c].cod_ccaa === S.filtroCcaa) && (!S.filtroProv || c === S.filtroProv);
    return !S.filtroCcaa || c === S.filtroCcaa;
  });
  if (v.tipo === "perfil") {
    // Categorías: no hay orden de mayor a menor; se listan los municipios de cada perfil
    return `<div class="faint" style="font-size:11.5px;margin-bottom:8px">Municipios de cada perfil${S.filtroCcaa || S.filtroProv ? " (en el filtro)" : ""}. Los perfiles agrupan municipios parecidos; no son un orden.</div>
      ${Object.entries(D.meta.perfiles).map(([p, nombre]) => {
        const ms = dentro.filter((c) => String(D.terr.municipios[c].perfil) === p).sort((a, b) => nombreDe("municipio", a).localeCompare(nombreDe("municipio", b), "es"));
        return `<div class="section-title" style="margin-top:12px"><span><i class="dot" style="background:${colorPerfil(+p)}"></i>${escapar(nombre)}</span><span class="num">${ms.length}</span></div>
          <ol class="rank-list plano">${ms.map((c) => `<li><button data-mun="${c}" class="${S.sel?.cod === c ? "sel" : ""}"><span class="nm">${escapar(nombreDe("municipio", c))}<small>${escapar(D.terr.municipios[c].provincia)}</small></span></button></li>`).join("")}</ol>`;
      }).join("")}`;
  }
  const filas = dentro.map((c) => ({ c, x: valorMostrado(v, nivel, c) }));
  const con = filas.filter((f) => f.x !== null) as { c: string; x: number }[];
  const sin = filas.filter((f) => f.x === null);
  con.sort((a, b) => (S.ordenRanking === "desc" ? b.x - a.x : a.x - b.x));
  const esc = escalaPara(v, nivel);
  const ext = d3.extent(con, (f) => f.x) as [number, number];
  const ancho = (x: number) => (v.divergente || S.escala === "media" ? (Math.abs(x) / Math.max(Math.abs(ext[0] ?? 0), Math.abs(ext[1] ?? 0), 1e-9)) * 100 : ((x - Math.min(0, ext[0])) / (ext[1] - Math.min(0, ext[0]) || 1)) * 100);
  const media = S.escala === "media" && !sinFrenteMedia(v);
  const fmt = (x: number) => (v.tipo === "perfil" ? "" : v.tipo === "zona" ? (x === 2 ? "alquiler e hipoteca" : x === 1 ? "hipoteca" : "no") : conUnidad(x, media ? (v.unidad.startsWith("%") || v.divergente ? "pp" : "%") : v.unidad, media ? 1 : v.dec, media || v.divergente));
  const nivelTxt = nivel === "municipio" ? "municipios" : nivel === "ccaa" ? "comunidades" : "provincias";
  const sub = (c: string) => {
    if (nivel === "municipio") return D.terr.municipios[c].provincia;
    const a = nivel === "ccaa" ? D.agr.ccaa[c] : D.agr.provincias[c];
    return a.n_municipios === 1 ? `1 municipio: ${nombreDe("municipio", a.municipios[0])}` : `media de ${a.n_municipios} municipios`;
  };
  return `
    <div class="rank-head">
      <span class="lbl">${escapar(v.etiqueta)}${v.anual ? ` · ${S.anio}` : ""}${media ? " · frente al total" : ""}</span>
      <div class="seg" role="group" aria-label="Orden">
        <button data-orden="desc" aria-pressed="${S.ordenRanking === "desc"}" title="De mayor a menor">↓ Mayor</button>
        <button data-orden="asc" aria-pressed="${S.ordenRanking === "asc"}" title="De menor a mayor">↑ Menor</button>
      </div>
    </div>
    <div class="faint" style="font-size:11.5px;margin-bottom:8px">${con.length} ${nivelTxt}${S.filtroCcaa || S.filtroProv ? " en el filtro" : ""}. Cambia la variable, el año o el nivel arriba.</div>
    <ol class="rank-list">
      ${con.map((f, i) => `<li><button data-${nivel === "municipio" ? "mun" : "unidad"}="${nivel === "municipio" ? f.c : `${nivel}:${f.c}`}" class="${S.sel?.cod === f.c && S.sel?.nivel === nivel ? "sel" : ""}">
        <span class="pos">${i + 1}</span>
        <span class="nm">${escapar(nombreDe(nivel, f.c))}<small>${escapar(sub(f.c))}</small>
          <div class="rank-bar"><i style="width:${Math.max(2, ancho(f.x)).toFixed(1)}%;background:${v.tipo === "zona" ? "#dd5352" : esc?.color(f.x) ?? "#338ced"}"></i></div></span>
        <span class="val">${fmt(f.x)}</span></button></li>`).join("")}
    </ol>
    ${sin.length ? `<div class="note">Sin dato: ${sin.map((f) => escapar(nombreDe(nivel, f.c))).join(", ")}.</div>` : ""}`;
}

export { valor };
