// Variables que se pueden pintar en el mapa y ordenar en el ranking.
// Para provincias y CCAA solo variables "intensivas" (precios, tasas, %): sumar población de 1-3 ciudades
// no da el total de una provincia.
import { D, cargar, type Nivel, type Serie, serieDe, cambioDe } from "./data";
import { esNulo } from "./format";

export type TipoVar = "serie" | "cambio" | "zona" | "hipoteca" | "perfil";

/** Variables sin modo "frente al total" (categorías, índices o desviaciones ya relativas). */
export const sinFrenteMedia = (v: VarMapa) => v.tipo === "zona" || v.tipo === "perfil";
/** Variables categóricas: se colorean por categoría, no con una escala. */
export const esCategorica = (v: VarMapa) => v.tipo === "zona" || v.tipo === "perfil";

export interface VarMapa {
  id: string;
  tipo: TipoVar;
  etiqueta: string;
  unidad: string;
  dec: number;
  grupo: string;
  mayorEsPeor: boolean | null;
  divergente: boolean;            // centrada en 0 (cambios en puntos, brechas, desviaciones)
  niveles: Nivel[];
  anual: boolean;                 // depende del año elegido
  nota?: string;
}

const TODOS: Nivel[] = ["ccaa", "provincia", "municipio"];
const MUN: Nivel[] = ["municipio"];

function deMeta(id: string, grupo: string, niveles = TODOS, nota?: string): VarMapa {
  const v = D.meta.variables[id];
  return {
    id, tipo: "serie", etiqueta: v.etiqueta, unidad: v.unidad, dec: Math.min(v.decimales, 2), grupo,
    mayorEsPeor: v.mayor_es_peor, divergente: false, niveles, anual: true, nota,
  };
}

function cambio(id: string, etiqueta: string, unidad: string, grupo: string, mayorEsPeor: boolean | null, divergente = false): VarMapa {
  return { id, tipo: "cambio", etiqueta, unidad, dec: 1, grupo, mayorEsPeor, divergente, niveles: TODOS, anual: false };
}

export let VARS: VarMapa[] = [];
export const varPorId = (id: string) => VARS.find((v) => v.id === id)!;

export function iniciarVariables() {
  VARS = [
    deMeta("esfuerzo_pct", "Asequibilidad"),
    deMeta("esfuerzo_q1_pct", "Asequibilidad"),
    deMeta("anios_renta_compra", "Asequibilidad"),
    deMeta("precio_m2_vivienda", "Compra"),
    deMeta("precio_medio_vivienda", "Compra"),
    deMeta("alquiler_mensual_medio", "Alquiler"),
    deMeta("alquiler_anual_m2_medio", "Alquiler"),
    deMeta("alquiler_mensual_q1", "Alquiler"),
    deMeta("rentabilidad_bruta_alquiler", "Alquiler"),
    deMeta("renta_media_anual_hogar", "Socioeconómico"),
    deMeta("tasa_desempleo", "Socioeconómico"),
    deMeta("porcentaje_poblacion_extranjera", "Demografía"),
    deMeta("pct_hogares_unipersonales", "Demografía"),
    deMeta("poblacion", "Demografía", MUN),
    deMeta("pct_vivienda_turistica", "Otros", TODOS, "La estadística de vivienda turística empieza en 2020."),
    deMeta("pct_viviendas_vacias", "Otros", TODOS, "Dato censal: solo existe en 2021."),
    deMeta("tasa_infracciones_penales", "Otros"),
    cambio("crec_alquiler_2017_2024", "Subida del alquiler 2017-2024", "%", "Cambios 2017-2024", true),
    cambio("crec_precio_m2_2017_2024", "Subida del precio por m² 2017-2024", "%", "Cambios 2017-2024", true),
    cambio("crec_renta_2017_2024", "Subida de la renta 2017-2024", "%", "Cambios 2017-2024", false),
    cambio("crec_poblacion_2017_2024", "Crecimiento de la población 2017-2024", "%", "Cambios 2017-2024", null, true),
    cambio("brecha_alq_renta_2017_2024_pp", "Tijera: alquiler − renta 2017-2024", "pp", "Cambios 2017-2024", true, true),
    cambio("brecha_alq_renta_2021_2024_pp", "Tijera: alquiler − renta 2021-2024", "pp", "Cambios 2017-2024", true, true),
    cambio("dif_esfuerzo_2017_2024_pp", "Variación del esfuerzo 2017-2024", "pp", "Cambios 2017-2024", true, true),
    {
      id: "dif_cuota_alquiler", tipo: "hipoteca", etiqueta: "Hipoteca − alquiler (80 m², 25 años)", unidad: "€/mes", dec: 0,
      grupo: "Análisis", mayorEsPeor: null, divergente: true, niveles: TODOS, anual: true,
      nota: "Negativo: la cuota hipotecaria era menor que el alquiler de la misma vivienda.",
    },
    {
      id: "zona_tensionada", tipo: "zona", etiqueta: "Zona tensionada: criterio de esfuerzo", unidad: "", dec: 0,
      grupo: "Análisis", mayorEsPeor: true, divergente: false, niveles: MUN, anual: true,
      nota: "Simulación con la Ley 12/2023: coste de la vivienda > 30 % de la renta del hogar. La versión con alquiler es una cota inferior (no incluye suministros).",
    },
    ...(Object.keys(D.meta.perfiles ?? {}).length ? [{
      id: "perfil", tipo: "perfil" as TipoVar, etiqueta: "Perfil de municipio (2024)", unidad: "", dec: 0,
      grupo: "Análisis", mayorEsPeor: null, divergente: false, niveles: MUN, anual: false,
      nota: "Grupos de municipios parecidos (k-means sobre 9 indicadores de 2024).",
    }] : []),
  ];
}

// Datos de los módulos que el mapa necesita (se cargan bajo demanda)
export const EXTRA: { zona?: any; hipoteca?: any } = {};

/** Valor de una variable para una unidad y un año. */
export function valor(v: VarMapa, nivel: Nivel, cod: string, anio: number): number | null {
  switch (v.tipo) {
    case "serie": {
      const s: Serie | undefined = serieDe(nivel, cod, v.id);
      const x = s?.[String(anio)];
      return esNulo(x) ? null : x;
    }
    case "cambio": {
      const x = cambioDe(nivel, cod, v.id);
      return esNulo(x) ? null : x;
    }
    case "hipoteca": {
      const h = EXTRA.hipoteca;
      if (!h) return null;
      const bloque = nivel === "municipio" ? h.municipios[cod] : nivel === "ccaa" ? h.agregados.ccaa[cod] : h.agregados.provincias[cod];
      const x = bloque?.dif_cuota_alquiler?.[String(anio)];
      return esNulo(x) ? null : x;
    }
    case "perfil":
      return nivel === "municipio" ? D.terr.municipios[cod]?.perfil ?? null : null;
    case "zona": {
      const z = EXTRA.zona?.por_anio[cod]?.[String(anio)];
      if (!z) return null;
      // 2 = cumple con alquiler (y por tanto también cota inferior), 1 = solo con hipoteca, 0 = no
      return z.cumple_a_alquiler ? 2 : z.cumple_a_compra ? 1 : z.cumple_a_alquiler === null && z.cumple_a_compra === null ? null : 0;
    }
  }
}

/** Valor del total (102 municipios) para el modo "frente a la media". */
export function valorTotal(v: VarMapa, anio: number): number | null {
  if (v.tipo === "serie") return D.agr.total.series[v.id]?.[String(anio)] ?? null;
  if (v.tipo === "cambio") return D.agr.total.cambios[v.id] ?? null;
  if (v.tipo === "hipoteca") return EXTRA.hipoteca?.agregados.total.dif_cuota_alquiler?.[String(anio)] ?? null;
  return null;
}

export const esPorcentaje = (v: VarMapa) => v.unidad.startsWith("%") || v.unidad === "pp";

/** Diferencia frente al total: en puntos si la variable es un %, si no en % relativo. */
export function frenteMedia(v: VarMapa, x: number | null, total: number | null): number | null {
  if (x === null || total === null) return null;
  if (esPorcentaje(v) || v.divergente) return x - total;
  return total === 0 ? null : (x / total - 1) * 100;
}

export const unidadFrenteMedia = (v: VarMapa) => (esPorcentaje(v) || v.divergente ? (v.unidad === "€/mes" ? "€/mes" : "pp") : "%");

/** Años con algún dato para la variable (en municipios). */
export function aniosDisponibles(v: VarMapa): number[] {
  if (!v.anual) return [];
  if (v.tipo !== "serie") return D.meta.anios;
  return D.meta.anios.filter((a) => Object.values(D.series.municipios).some((m) => !esNulo(m[v.id]?.[String(a)])));
}

export async function asegurarExtra(v: VarMapa) {
  if (v.tipo === "zona" && !EXTRA.zona) EXTRA.zona = await cargar("zona_tensionada");
  if (v.tipo === "hipoteca" && !EXTRA.hipoteca) EXTRA.hipoteca = await cargar("comprar_alquilar");
}
