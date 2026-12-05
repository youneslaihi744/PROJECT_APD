// Prepara la geometría ligera del mapa a partir de los TopoJSON descargados.
//   Entrada: analysis/data/geo/municipalities.json (es-atlas 0.6.0, IGN, códigos INE)
//            analysis/data/geo/countries-50m.json  (world-atlas 2.0.2, Natural Earth)
//   Salida:  web/public/geo/espana.json  (TopoJSON: ccaa, provincias, municipios analizados, vecinos)
// Uso: npm run geo
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import * as client from "topojson-client";
import { topology } from "topojson-server";
import { presimplify, simplify, quantile } from "topojson-simplify";

const WEB = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const GEO = resolve(WEB, "../analysis/data/geo");
const leer = (p) => JSON.parse(readFileSync(p, "utf-8"));

const es = leer(resolve(GEO, "municipalities.json"));
const mundo = leer(resolve(GEO, "countries-50m.json"));
const analizados = new Set(Object.keys(leer(resolve(WEB, "public/data/municipios.json")).municipios));

const props = (f, extra = {}) => ({ type: "Feature", id: String(f.id), properties: extra, geometry: f.geometry });
const coleccion = (fs) => ({ type: "FeatureCollection", features: fs });

const ccaa = client.feature(es, es.objects.autonomous_regions).features.filter((f) => f.id !== "20").map((f) => props(f));
const provincias = client.feature(es, es.objects.provinces).features.filter((f) => f.id !== "54").map((f) => props(f));
const municipios = client.feature(es, es.objects.municipalities).features
  .filter((f) => analizados.has(String(f.id))).map((f) => props(f));
if (municipios.length !== analizados.size) throw new Error(`Faltan municipios: ${municipios.length}/${analizados.size}`);

// Vecinos: solo los polígonos que caen cerca de la península (se descartan p. ej. territorios de ultramar)
const VECINOS = { "250": "Francia", "620": "Portugal", "020": "Andorra", "504": "Marruecos", "012": "Argelia" };
const CAJA = [-13.5, 33.5, 6.5, 46.5];
const dentro = (anillo) => anillo.some(([x, y]) => x >= CAJA[0] && x <= CAJA[2] && y >= CAJA[1] && y <= CAJA[3]);
const vecinos = client.feature(mundo, mundo.objects.countries).features
  .filter((f) => VECINOS[f.id])
  .map((f) => {
    const polys = f.geometry.type === "Polygon" ? [f.geometry.coordinates] : f.geometry.coordinates;
    const keep = polys.filter((p) => dentro(p[0]));
    return { type: "Feature", id: f.id, properties: { nombre: VECINOS[f.id] }, geometry: { type: "MultiPolygon", coordinates: keep } };
  })
  .filter((f) => f.geometry.coordinates.length);

let topo = topology({
  ccaa: coleccion(ccaa), provincias: coleccion(provincias), municipios: coleccion(municipios), vecinos: coleccion(vecinos),
}, 1e5);  // cuantización: coordenadas enteras sobre una rejilla de 100.000 × 100.000
topo = presimplify(topo);
topo = simplify(topo, quantile(topo, 0.22));
mkdirSync(resolve(WEB, "public/geo"), { recursive: true });
const texto = JSON.stringify(topo);
writeFileSync(resolve(WEB, "public/geo/espana.json"), texto);
console.log(`espana.json: ${(texto.length / 1024).toFixed(0)} KB · ccaa ${ccaa.length} · provincias ${provincias.length} · municipios ${municipios.length} · vecinos ${vecinos.length}`);
