// Exporta a PNG los gráficos de la web para la presentación: figuras/MXX_<pregunta>/*.png (raíz del proyecto).
// Uso: npm run figuras        (requiere Microsoft Edge o Chrome instalados; no hace falta `npm run dev`)
//
// 1) Compila la web en una carpeta temporal (con el acceso de pruebas window.__app activado).
// 2) La abre en un navegador sin ventana, sirviendo los archivos directamente (sin servidor).
// 3) Para cada figura pone el estado (nivel, variable, año, municipio, pestaña) y recorta el gráfico.
// Qué municipios se exportan y por qué: figuras/README.md.
import { build } from "vite";
import { chromium } from "playwright-core";
import { mkdtemp, mkdir, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const WEB = resolve(fileURLToPath(new URL("..", import.meta.url)));
const SALIDA = resolve(WEB, "..", "figuras");
const ESCALA = 2;                       // PNG a doble resolución (nítido en diapositivas)

// ------------------------------------------------------------------ qué se exporta
// Municipios: Madrid 28079, Sevilla 41091, València 46250, Málaga 29067, Donostia 20069. CCAA: 13 Madrid, 01 Andalucía.
const MAPAS = [
  ["M01_asequibilidad", "mapa_esfuerzo_alquiler_municipios_2024", { nivel: "municipio", variable: "esfuerzo_pct", anio: 2024 }],
  ["M01_asequibilidad", "mapa_esfuerzo_alquiler_ccaa_frente_al_total_2024", { nivel: "ccaa", variable: "esfuerzo_pct", anio: 2024, escala: "media" }],
  ["M01_asequibilidad", "mapa_anios_renta_para_comprar_municipios_2024", { nivel: "municipio", variable: "anios_renta_compra", anio: 2024 }],
  ["M02_comprar_o_alquilar", "mapa_hipoteca_menos_alquiler_2021", { nivel: "municipio", variable: "dif_cuota_alquiler", anio: 2021 }],
  ["M02_comprar_o_alquilar", "mapa_hipoteca_menos_alquiler_2024", { nivel: "municipio", variable: "dif_cuota_alquiler", anio: 2024 }],
  ["M03_tijera", "mapa_tijera_alquiler_menos_renta_2017_2024", { nivel: "municipio", variable: "brecha_alq_renta_2017_2024_pp", anio: 2024 }],
  ["M04_zona_tensionada", "mapa_criterio_esfuerzo_2024", { nivel: "municipio", variable: "zona_tensionada", anio: 2024 }],
  ["M07_perfiles", "mapa_perfiles", { nivel: "municipio", variable: "perfil", anio: 2024 }],
];
// [carpeta, archivo, nivel, código, pestaña, ids de los gráficos (con su título), título de la figura]
const PANELES = [
  ["M02_comprar_o_alquilar", "madrid_cuota_frente_alquiler", "municipio", "28079", "comprar", ["g-comprar"], "Madrid · ¿Comprar o alquilar?"],
  ["M03_tijera", "valencia_tijera", "municipio", "46250", "tijera", ["g-tijera"], "València · Tijera alquiler–renta"],
  ["M03_tijera", "sevilla_tijera", "municipio", "41091", "tijera", ["g-tijera"], "Sevilla · Tijera alquiler–renta"],
  ["M04_zona_tensionada", "madrid_esfuerzo_frente_umbral", "municipio", "28079", "zona", ["g-zona"], "Madrid · Coste de la vivienda frente al umbral del 30 %"],
  ["M04_zona_tensionada", "donostia_esfuerzo_frente_umbral", "municipio", "20069", "zona", ["g-zona"], "Donostia/San Sebastián · Coste de la vivienda frente al umbral del 30 %"],
  ["M07_perfiles", "perfil_madrid", "municipio", "28079", "perfil", ["g-perfil"], "Madrid · Grandes áreas metropolitanas ricas"],
  ["M07_perfiles", "perfil_valencia", "municipio", "46250", "perfil", ["g-perfil"], "València · Costa mediterránea y turística en ebullición"],
  ["M07_perfiles", "perfil_sevilla", "municipio", "41091", "perfil", ["g-perfil"], "Sevilla · Ciudades medias del interior, sur y noroeste"],
  ["M09_mercado_alquiler", "malaga_cuartiles", "municipio", "29067", "alquiler", ["g-cuartiles", "g-ratio"], "Málaga · El alquiler caro sube más que el barato"],
  ["M09_mercado_alquiler", "sevilla_cuartiles", "municipio", "41091", "alquiler", ["g-cuartiles", "g-ratio"], "Sevilla · El alquiler barato sube más que el caro"],
  ["M12_ccaa", "madrid_personas_por_vivienda", "ccaa", "13", "construccion", ["g-ratio"], "Comunidad de Madrid · Personas nuevas por vivienda terminada"],
  ["M12_ccaa", "madrid_ipv_frente_salario", "ccaa", "13", "construccion", ["g-ipv"], "Comunidad de Madrid · Precio de la vivienda y salario"],
  ["M12_ccaa", "andalucia_personas_por_vivienda", "ccaa", "01", "construccion", ["g-ratio"], "Andalucía · Personas nuevas por vivienda terminada"],
  ["M12_ccaa", "andalucia_ipv_frente_salario", "ccaa", "01", "construccion", ["g-ipv"], "Andalucía · Precio de la vivienda y salario"],
];

// ------------------------------------------------------------------ 1) compilación temporal
const dist = await mkdtemp(join(tmpdir(), "vivienda-figuras-"));
await build({
  root: WEB, base: "./", logLevel: "warn",
  define: { "import.meta.env.DEV": "true" },          // activa window.__app (estado de la web)
  build: { outDir: dist, emptyOutDir: true, target: "es2022" },
});

// ------------------------------------------------------------------ 2) navegador
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".woff2": "font/woff2", ".woff": "font/woff" };
const navegador = await chromium.launch({ channel: process.env.CANAL || "msedge" });
const errores = [];
async function nuevaPagina(ancho, alto, anchoPanel) {
  const page = await navegador.newPage({ viewport: { width: ancho, height: alto }, deviceScaleFactor: ESCALA });
  page.on("pageerror", (e) => errores.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errores.push(m.text()));
  await page.route("http://figuras/**", async (r) => {
    let p = new URL(r.request().url()).pathname;
    if (p === "/") p = "/index.html";
    try { await r.fulfill({ body: await readFile(join(dist, decodeURIComponent(p))), contentType: TIPOS[extname(p)] ?? "application/octet-stream" }); }
    catch { await r.fulfill({ status: 404 }); }
  });
  await page.addInitScript((a) => { localStorage.clear(); if (a) localStorage.setItem("drawerAncho", String(a)); }, anchoPanel);
  await page.goto("http://figuras/#/mapa", { waitUntil: "networkidle" });
  await page.waitForTimeout(800);
  return page;
}
const estado = (page, cambios) => page.evaluate((c) => window.__app.set(c), cambios);
const esperar = (page, ms = 1100) => page.waitForTimeout(ms);
let n = 0;
const guardar = async (carpeta, archivo, fn) => {
  await mkdir(join(SALIDA, carpeta), { recursive: true });
  await fn(join(SALIDA, carpeta, `${archivo}.png`));
  n++;
  console.log(`  ${carpeta}/${archivo}.png`);
};

// ------------------------------------------------------------------ 3a) mapas (sin menú ni panel)
let page = await nuevaPagina(1500, 950);
await estado(page, { sidebarAbierta: false });
for (const [carpeta, archivo, cambios] of MAPAS) {
  await estado(page, { escala: "valor", ...cambios });
  await esperar(page);
  await guardar(carpeta, archivo, (ruta) => page.screenshot({ path: ruta }));
}
await page.close();

// ------------------------------------------------------------------ 3b) gráficos del panel
page = await nuevaPagina(1700, 1400, 880);
for (const [carpeta, archivo, nivel, cod, pestana, ids, titulo] of PANELES) {
  await page.evaluate(([n, c, p]) => { window.__app.seleccionar(n, c); window.__app.set({ pestana: p }); }, [nivel, cod, pestana]);
  await esperar(page, 1300);
  // Se juntan en un recuadro el título de la figura y, de cada gráfico, su título (h3), lo que haya hasta él y el gráfico
  await page.evaluate(([ids, titulo]) => {
    document.getElementById("fig-recorte")?.remove();
    const caja = document.createElement("div");
    caja.id = "fig-recorte";
    caja.style.cssText = "padding:18px 22px 16px;background:var(--surface);";
    const cab = document.createElement("div");
    cab.textContent = titulo;
    cab.style.cssText = "font-size:16px;font-weight:600;color:var(--ink);margin-bottom:6px";
    caja.appendChild(cab);
    const primero = document.getElementById(ids[0]);
    const h3 = (el) => { let p = el.previousElementSibling; while (p && p.tagName !== "H3") p = p.previousElementSibling; return p; };
    const inicio = h3(primero) ?? primero;
    inicio.parentElement.insertBefore(caja, inicio);
    // se mueve todo lo que hay entre el título (h3) y el gráfico: leyendas o frases que lo explican
    for (const id of ids) {
      const g = document.getElementById(id), t = h3(g);
      let el = t && !caja.contains(t) ? t : g;
      while (el) {
        const sig = el.nextElementSibling;
        caja.appendChild(el);
        if (el === g) break;
        el = sig;
      }
    }
  }, [ids, titulo]);
  await guardar(carpeta, archivo, (ruta) => page.locator("#fig-recorte").screenshot({ path: ruta }));
  await estado(page, { pestana: "general" });
}
await page.close();

// ------------------------------------------------------------------ 3c) Relaciones (M5 y M10)
page = await nuevaPagina(1500, 1000);
await estado(page, { vista: "relaciones" });
await esperar(page, 1500);
const destacadas = ["poblacion", "renta", "turisticas_nivel", "centros_sanitarios_parcial", "turisticas_variacion"];
const cajas = page.locator(".grid-3 .box");
for (let i = 0; i < (await cajas.count()); i++)
  await guardar("M05_correlaciones", `destacada_${i + 1}_${destacadas[i] ?? i}`, (ruta) => cajas.nth(i).screenshot({ path: ruta }));
const conv = page.locator(".grid-2 .box");
for (const [i, k] of ["alquiler", "precio_m2"].entries())
  await guardar("M10_convergencia", `convergencia_${k}`, (ruta) => conv.nth(i).screenshot({ path: ruta }));
await page.close();

await navegador.close();
await rm(dist, { recursive: true, force: true });
console.log(`${n} figuras en ${SALIDA}`);
if (errores.length) {
  console.log("Errores en la página:\n" + errores.join("\n"));
  process.exit(1);
}
