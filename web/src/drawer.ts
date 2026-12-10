// Panel desplegable (derecha) con el análisis de la unidad seleccionada: municipio, provincia o comunidad.
import { D, nombreDe, agregadoDe, type Nivel } from "./data";
import { S, set, seleccionar, suscribir } from "./state";
import { escapar } from "./format";
import { svgIcon } from "./topbar";
import * as T from "./tabs";

interface Pestana { id: string; titulo: string; render: (el: HTMLElement, nivel: Nivel, cod: string) => void | Promise<void> }

const PESTANAS: Record<Nivel, Pestana[]> = {
  municipio: [
    { id: "general", titulo: "General", render: T.general },
    { id: "comprar", titulo: "¿Comprar o alquilar?", render: T.comprar },
    { id: "tijera", titulo: "Tijera", render: T.tijera },
    { id: "zona", titulo: "Zona tensionada", render: T.zona },
  ],
  provincia: [
    { id: "general", titulo: "General", render: T.general },
    { id: "municipios", titulo: "Municipios", render: T.municipios },
    { id: "comprar", titulo: "¿Comprar o alquilar?", render: T.comprar },
    { id: "tijera", titulo: "Tijera", render: T.tijera },
  ],
  ccaa: [
    { id: "general", titulo: "General", render: T.general },
    { id: "municipios", titulo: "Municipios", render: T.municipios },
    { id: "comprar", titulo: "¿Comprar o alquilar?", render: T.comprar },
    { id: "tijera", titulo: "Tijera", render: T.tijera },
  ],
};

let drawer: HTMLElement;

// ------------------------------------------------------------------ ancho ajustable
// El borde izquierdo del panel se arrastra para ensancharlo o estrecharlo (en escritorio). El ancho se
// guarda en el navegador; doble clic en el borde vuelve al ancho inicial. Al soltar, el mapa se
// reencuadra en el espacio libre y los gráficos se vuelven a dibujar con el nuevo ancho.
const ANCHO_INICIAL = 468;
const ANCHO_MIN = 380;
const movil = () => matchMedia("(max-width: 900px)").matches;
let ancho = Number(localStorage.getItem("drawerAncho")) || ANCHO_INICIAL;

function anchoMax(): number {
  const lateral = S.sidebarAbierta ? document.getElementById("sidebar")?.offsetWidth ?? 0 : 0;
  return Math.max(ANCHO_MIN, window.innerWidth - lateral - 280);
}

function aplicarAncho(w: number) {
  const app = document.getElementById("app")!;
  if (movil()) {
    app.style.removeProperty("--drawer-w");
    return;
  }
  ancho = Math.round(Math.min(anchoMax(), Math.max(ANCHO_MIN, w)));
  app.style.setProperty("--drawer-w", `${ancho}px`);
  const h = drawer.querySelector(".drawer-resize");
  h?.setAttribute("aria-valuenow", String(ancho));
}

function finAjuste() {
  localStorage.setItem("drawerAncho", String(ancho));
  window.dispatchEvent(new Event("drawer-resize"));
  if (S.sel) cuerpo(true);
}

function iniciarAjuste() {
  let x0 = 0, w0 = 0, arrastrando = false;
  drawer.addEventListener("pointerdown", (e) => {
    const h = (e.target as HTMLElement).closest<HTMLElement>(".drawer-resize");
    if (!h || movil()) return;
    e.preventDefault();
    h.setPointerCapture(e.pointerId);
    x0 = e.clientX;
    w0 = drawer.offsetWidth;
    arrastrando = true;
    document.getElementById("app")!.classList.add("ajustando");
  });
  drawer.addEventListener("pointermove", (e) => {
    if (arrastrando) aplicarAncho(w0 + (x0 - e.clientX));
  });
  const soltar = () => {
    if (!arrastrando) return;
    arrastrando = false;
    document.getElementById("app")!.classList.remove("ajustando");
    finAjuste();
  };
  drawer.addEventListener("pointerup", soltar);
  drawer.addEventListener("pointercancel", soltar);
  drawer.addEventListener("dblclick", (e) => {
    if (!(e.target as HTMLElement).closest(".drawer-resize")) return;
    aplicarAncho(ANCHO_INICIAL);
    finAjuste();
  });
  let t: number | undefined;
  drawer.addEventListener("keydown", (e) => {
    if (!(e.target as HTMLElement).closest(".drawer-resize") || (e.key !== "ArrowLeft" && e.key !== "ArrowRight")) return;
    e.preventDefault();
    aplicarAncho(ancho + (e.key === "ArrowLeft" ? 40 : -40));
    clearTimeout(t);
    t = window.setTimeout(finAjuste, 250);
  });
  matchMedia("(max-width: 900px)").addEventListener("change", () => aplicarAncho(ancho));
  // Al abrir el menú lateral cambia el ancho máximo: se recorta el panel si hace falta
  suscribir((c) => {
    if (!c.has("sidebarAbierta")) return;
    const antes = ancho;
    aplicarAncho(ancho);
    if (ancho !== antes) {
      window.dispatchEvent(new Event("drawer-resize"));
      if (S.sel) cuerpo(true);
    }
  });
  let tv: number | undefined;
  window.addEventListener("resize", () => {
    clearTimeout(tv);
    tv = window.setTimeout(() => {
      aplicarAncho(ancho);
      if (S.sel) cuerpo(true);   // el alto de los gráficos también depende del alto de la ventana
    }, 200);
  });
  aplicarAncho(ancho);
}

export function iniciarDrawer(el: HTMLElement) {
  drawer = el;
  iniciarAjuste();
  suscribir((c) => {
    if (c.has("sel")) {
      drawer.classList.toggle("abierto", !!S.sel);
      document.getElementById("app")!.classList.toggle("drawer-abierto", !!S.sel);
      drawer.setAttribute("aria-hidden", String(!S.sel));
      if (S.sel) render();
    } else if (S.sel && (c.has("pestana") || c.has("medidas") || c.has("plazo") || (c.has("anio") && ["general", "comprar", "zona"].includes(S.pestana)))) {
      cuerpo();
    }
  });
  drawer.addEventListener("click", (e) => {
    const t = e.target as HTMLElement;
    if (t.closest("[data-cerrar]")) return set({ sel: null });
    const tab = t.closest<HTMLElement>("[data-tab]");
    if (tab) return set({ pestana: tab.dataset.tab! });
    const ir = t.closest<HTMLElement>("[data-ir]");
    if (ir) {
      e.preventDefault();
      const [n, c] = ir.dataset.ir!.split(":");
      if (n === "municipio" && S.nivel !== "municipio") set({ nivel: "municipio" });
      return seleccionar(n as Nivel, c);
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && S.sel) set({ sel: null });
  });
}

function render() {
  const { nivel, cod } = S.sel!;
  const tabs = PESTANAS[nivel];
  if (!tabs.some((t) => t.id === S.pestana)) S.pestana = "general";
  const kicker = nivel === "municipio" ? "Municipio" : nivel === "provincia" ? "Provincia" : "Comunidad autónoma";
  let crumbs = "";
  if (nivel === "municipio") {
    const m = D.terr.municipios[cod];
    const p = D.agr.provincias[m.cod_provincia];
    crumbs = `${p && p.n_municipios > 1 ? `<button data-ir="provincia:${m.cod_provincia}">${escapar(m.provincia)}</button>` : escapar(m.provincia)} · <button data-ir="ccaa:${m.cod_ccaa}">${escapar(m.ccaa)}</button> · INE ${cod}`;
  } else {
    const a = agregadoDe(nivel, cod)!;
    const padre = nivel === "provincia" ? D.terr.provincias[cod].cod_ccaa : null;
    crumbs = `${padre ? `<button data-ir="ccaa:${padre}">${escapar(nombreDe("ccaa", padre))}</button> · ` : ""}${
      a.n_municipios === 1 ? `Solo 1 municipio analizado: <button data-ir="municipio:${a.municipios[0]}">${escapar(nombreDe("municipio", a.municipios[0]))}</button>` : `Media de ${a.n_municipios} municipios analizados`}`;
  }
  drawer.innerHTML = `
    <div class="drawer-resize" role="separator" aria-orientation="vertical" aria-label="Ancho del panel (arrastra o usa las flechas; doble clic para el ancho inicial)"
      title="Arrastra para cambiar el ancho · doble clic: ancho inicial" tabindex="0" aria-valuemin="${ANCHO_MIN}" aria-valuemax="${anchoMax()}" aria-valuenow="${ancho}"></div>
    <div class="drawer-head">
      <div class="top">
        <div><div class="kicker">${kicker}</div><h2>${escapar(nombreDe(nivel, cod))}</h2><div class="crumbs">${crumbs}</div></div>
        <button class="icon-btn" data-cerrar aria-label="Cerrar panel" title="Cerrar (Esc)">${svgIcon("close")}</button>
      </div>
      <div class="tabs" role="tablist">${tabs.map((t) => `<button role="tab" data-tab="${t.id}" aria-selected="${t.id === S.pestana}">${t.titulo}</button>`).join("")}</div>
    </div>
    <div class="drawer-body" id="drawer-body"></div>`;
  cuerpo();
}

async function cuerpo(redibujar = false) {
  const { nivel, cod } = S.sel!;
  drawer.querySelectorAll<HTMLButtonElement>(".tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === S.pestana)));
  const el = drawer.querySelector<HTMLElement>("#drawer-body")!;
  const p = PESTANAS[nivel].find((t) => t.id === S.pestana) ?? PESTANAS[nivel][0];
  const scroll = el.scrollTop;
  if (!redibujar) el.innerHTML = `<div class="muted">Cargando…</div>`;
  try {
    if (redibujar) {
      // mismo contenido con otro ancho: se dibuja aparte y se cambia de golpe, sin parpadeo.
      // El contenedor nuevo pasa a ser el cuerpo del panel (no se copian sus nodos): así lo que la
      // pestaña hace después (clics, avisos que se cargan más tarde) sigue apuntando al cuerpo visible.
      const nuevo = document.createElement("div");
      nuevo.style.cssText = `position:absolute;visibility:hidden;width:${el.clientWidth}px`;
      nuevo.className = el.className.replace(/\bfade-in\b/, "").trim();
      el.parentElement!.appendChild(nuevo);
      await p.render(nuevo, nivel, cod);
      if (!el.isConnected) {          // mientras tanto se ha vuelto a dibujar el panel
        nuevo.remove();
        return;
      }
      nuevo.removeAttribute("style");
      nuevo.id = "drawer-body";
      el.replaceWith(nuevo);
      nuevo.scrollTop = scroll;
      return;
    }
    await p.render(el, nivel, cod);
    el.classList.remove("fade-in");
    void el.offsetWidth;
    el.classList.add("fade-in");
    el.scrollTop = scroll;
  } catch (e) {
    el.innerHTML = `<div class="note warn">No se pudo mostrar esta pestaña: ${escapar(String(e))}</div>`;
    console.error(e);
  }
}
