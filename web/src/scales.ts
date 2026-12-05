// Escalas de color del mapa. Rampas validadas con dataviz/scripts/validate_palette.js sobre #131824:
//   secuencial (6 clases, un tono, oscuro → claro = menos → más): todas las comprobaciones OK
//   divergente: dos brazos de 3 pasos (azul / rojo) con gris neutro en el centro; cada brazo OK
import * as d3 from "d3";

export const SECUENCIAL = ["#1f4f8a", "#2768b8", "#338ced", "#5aa6f0", "#8cc2f5", "#c4e0fb"];
export const AZUL = ["#245397", "#3383de", "#86bdf4"];      // de cerca de 0 a extremo
export const ROJO = ["#97333a", "#dd5352", "#f6a08f"];
export const NEUTRO = "#3a4150";
export const SIN_DATO = "#1a2030";
export const ZONA = { no: "#3a4150", compra: "#dd5352", alquiler: "#f6a08f" };
// Perfiles (M7): categórica en orden fijo, validada sobre #131824 (todas las comprobaciones OK)
export const PERFIL = ["#338ced", "#e76624", "#00a888", "#d28e05"];
export const colorPerfil = (p: number | null | undefined) => (p ? PERFIL[(p - 1) % PERFIL.length] : SIN_DATO);

export interface Escala {
  color: (x: number | null) => string;
  clases: { color: string; desde: number | null; hasta: number | null }[];
  divergente: boolean;
}

/** Cuantiles (6 clases) sobre los valores observados: robusto a extremos como Eivissa o Donostia. */
export function escalaSecuencial(valores: number[]): Escala {
  const v = valores.filter(Number.isFinite).sort(d3.ascending);
  if (v.length < 2) return { color: () => SECUENCIAL[2], clases: [], divergente: false };
  const k = Math.min(SECUENCIAL.length, new Set(v).size);
  const rampa = k === SECUENCIAL.length ? SECUENCIAL : d3.quantize(d3.interpolateRgb(SECUENCIAL[0], SECUENCIAL[5]), k);
  let cortes = d3.range(1, k).map((i) => d3.quantileSorted(v, i / k)!);
  cortes = cortes.filter((c, i) => i === 0 || c > cortes[i - 1]);
  const esc = d3.scaleThreshold<number, string>().domain(cortes).range(rampa.slice(0, cortes.length + 1));
  const lim = [v[0], ...cortes, v[v.length - 1]];
  return {
    color: (x) => (x === null ? SIN_DATO : esc(x)),
    clases: esc.range().map((c, i) => ({ color: c, desde: lim[i], hasta: lim[i + 1] })),
    divergente: false,
  };
}

/**
 * Divergente centrada en 0. Umbrales simétricos a partir de |x| (percentiles 25/60/90).
 * `positivoMalo`: true → valores > 0 en rojo; false → en azul; null → rojo (sin juicio, solo "por encima").
 */
export function escalaDivergente(valores: number[], positivoMalo: boolean | null): Escala {
  const abs = valores.filter(Number.isFinite).map(Math.abs).sort(d3.ascending);
  if (!abs.length) return { color: () => NEUTRO, clases: [], divergente: true };
  const redondear = (x: number) => {
    if (x === 0) return 0;
    const p = Math.pow(10, Math.floor(Math.log10(x)));
    return Math.round((x / p) * 2) / 2 * p || p;
  };
  let t = [0.25, 0.6, 0.9].map((q) => redondear(d3.quantileSorted(abs, q)!));
  t = t.map((x, i) => (i && x <= t[i - 1] ? t[i - 1] * 1.5 : x));
  const pos = positivoMalo === false ? AZUL : ROJO;
  const neg = positivoMalo === false ? ROJO : AZUL;
  const dominio = [-t[2], -t[1], -t[0], t[0], t[1], t[2]];
  const rango = [neg[2], neg[1], neg[0], NEUTRO, pos[0], pos[1], pos[2]];
  const esc = d3.scaleThreshold<number, string>().domain(dominio).range(rango);
  const lim = [null, ...dominio, null];
  return {
    color: (x) => (x === null ? SIN_DATO : esc(x)),
    clases: rango.map((c, i) => ({ color: c, desde: lim[i], hasta: lim[i + 1] })),
    divergente: true,
  };
}
