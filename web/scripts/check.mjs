// Comprueba que los cálculos que la web rehace en el navegador (src/calc.ts) reproducen los JSON de Python:
//   1) cuota hipotecaria a 25 años = comprar_alquilar.cuota (municipios y agregados, todos los años)
//   2) esfuerzo de compra recalculado = comprar_alquilar.esfuerzo_compra_pct
// Uso: npm run check   (Node ≥ 22.18 ejecuta TypeScript sin compilar)
import { readFileSync } from "node:fs";
import { cuotaHipoteca } from "../src/calc.ts";

const leer = (n) => JSON.parse(readFileSync(new URL(`../public/data/${n}.json`, import.meta.url), "utf-8"));
let fallos = 0;

const ca = leer("comprar_alquilar");
const bloques = [
  ...Object.entries(ca.municipios),
  ["total", ca.agregados.total],
  ...Object.entries(ca.agregados.ccaa).map(([c, b]) => [`ccaa ${c}`, b]),
  ...Object.entries(ca.agregados.provincias).map(([c, b]) => [`prov ${c}`, b]),
];
let n = 0;
for (const [cod, b] of bloques)
  for (const [a, pr] of Object.entries(b.prestamo)) {
    if (pr === null) continue;
    n++;
    const web = Math.round(cuotaHipoteca(pr, ca.tipo_interes[a], ca.parametros.plazo_anios));
    if (Math.abs(web - b.cuota[a]) > 1) {
      fallos++;
      console.log(`cuota ${cod} ${a}: web ${web} ≠ python ${b.cuota[a]}`);
    }
  }
console.log(`Cuota hipotecaria: ${n} comprobaciones`);

// Esfuerzo de compra recalculado (la web lo rehace así con 20 y 30 años) frente al de Python a 25 años
const series = leer("series_municipios"), agr = leer("agregados");
const renta = (cod, a) => cod === "total" ? agr.total.series.renta_media_anual_hogar[a]
  : cod.startsWith("ccaa ") ? agr.ccaa[cod.slice(5)].series.renta_media_anual_hogar[a]
  : cod.startsWith("prov ") ? agr.provincias[cod.slice(5)].series.renta_media_anual_hogar[a]
  : series.municipios[cod].renta_media_anual_hogar[a];
let ne = 0, difE = 0;
for (const [cod, b] of bloques)
  for (const [a, pr] of Object.entries(b.prestamo)) {
    const r = renta(cod, a);
    if (pr === null || r === null || b.esfuerzo_compra_pct[a] === null) continue;
    ne++;
    const web = (cuotaHipoteca(pr, ca.tipo_interes[a], ca.parametros.plazo_anios) * 12) / r * 100;
    difE = Math.max(difE, Math.abs(web - b.esfuerzo_compra_pct[a]));
  }
if (difE > 0.06) fallos++;
console.log(`Esfuerzo de compra: ${ne} comprobaciones, diferencia máxima ${difE.toFixed(3)} pp`);

console.log(fallos ? `FALLOS: ${fallos}` : "OK: la web reproduce los cálculos de Python");
process.exit(fallos ? 1 : 0);
