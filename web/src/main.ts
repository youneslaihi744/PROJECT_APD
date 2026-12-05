import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./styles.css";
import { cargarInicial } from "./data";
import { S, set, suscribir, seleccionar, type Vista } from "./state";
import { iniciarVariables } from "./variables";
import { iniciarMapa, zoomPor } from "./map";
import { iniciarTopbar } from "./topbar";
import { iniciarSidebar } from "./sidebar";
import { iniciarDrawer } from "./drawer";

const VISTAS: Vista[] = ["mapa", "relaciones", "metodologia"];

async function arrancar() {
  const main = document.getElementById("main")!;
  main.innerHTML = `<div class="page"><div class="page-inner muted">Cargando datos…</div></div>`;
  try {
    await cargarInicial();
  } catch (e) {
    main.innerHTML = `<div class="page"><div class="page-inner"><h2>No se pudieron cargar los datos</h2><p class="lead">${String(e)}</p>
      <p class="muted">Ejecuta <code>python analysis/run_all.py</code> y <code>npm run geo</code> para generar web/public/data y web/public/geo.</p></div></div>`;
    return;
  }
  iniciarVariables();
  main.innerHTML = "";
  const vistaMapa = document.createElement("div");
  vistaMapa.id = "vista-mapa";
  vistaMapa.style.cssText = "position:absolute;inset:0";
  const vistaPagina = document.createElement("div");
  vistaPagina.id = "vista-pagina";
  main.append(vistaMapa, vistaPagina);

  iniciarSidebar(document.getElementById("sidebar")!);
  iniciarMapa(vistaMapa);
  iniciarTopbar(vistaMapa);
  iniciarDrawer(document.getElementById("drawer")!);

  const leerHash = () => {
    const v = location.hash.replace(/^#\/?/, "").split("/")[0] as Vista;
    set({ vista: VISTAS.includes(v) ? v : "mapa" });
  };
  window.addEventListener("hashchange", leerHash);
  suscribir(async (c) => {
    if (!c.has("vista")) return;
    if (location.hash !== `#/${S.vista}`) history.replaceState(null, "", `#/${S.vista}`);
    await mostrarVista();
  });
  leerHash();
  await mostrarVista();
  // Acceso para las capturas automáticas (scripts/shot.mjs); solo en desarrollo
  if (import.meta.env.DEV) (window as unknown as Record<string, unknown>).__app = { S, set, seleccionar, zoomPor };
}

async function mostrarVista() {
  const mapa = document.getElementById("vista-mapa")!;
  const pagina = document.getElementById("vista-pagina")!;
  mapa.style.visibility = S.vista === "mapa" ? "visible" : "hidden";
  pagina.innerHTML = "";
  if (S.vista === "relaciones") {
    set({ sel: null });
    const { vistaRelaciones } = await import("./views/relaciones");
    await vistaRelaciones(pagina);
  } else if (S.vista === "metodologia") {
    set({ sel: null });
    const { vistaMetodologia } = await import("./views/metodologia");
    await vistaMetodologia(pagina);
  }
}

arrancar();
