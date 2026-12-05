// Carga de los JSON que genera analysis/run_all.py (web/public/data) y la geometría (web/public/geo).
// meta, municipios, agregados, series y geometría se cargan al arrancar; el resto, la primera vez que se usa.

/* eslint-disable @typescript-eslint/no-explicit-any */
export type Serie = Record<string, number | null>;
export type Nivel = "ccaa" | "provincia" | "municipio";

export interface VariableMeta {
  etiqueta: string;
  unidad: string;
  descripcion: string;
  grupo: string;
  mayor_es_peor: boolean | null;
  decimales: number;
  agregacion: string | null;
  derivada: boolean;
}

export interface Meta {
  anios: number[];
  anios_ccaa: number[];
  marcas: { covid: number[]; ley_vivienda: number[] };
  textos_marcas: { covid: string; ley_vivienda: string };
  parametros: Record<string, any>;
  tipo_interes: Serie;
  variables: Record<string, VariableMeta>;
  metodologia: Record<string, { titulo: string; archivo: string; pregunta: string }>;
  referencias: Record<string, any>;
  notas: string[];
  fuentes: { nombre: string; organismo: string; url: string }[];
  perfiles: Record<string, string>;
  agregacion: { descripcion: string };
  nomenclatura: Record<string, string>;
  generado: string;
  version: string;
}

export interface Municipio {
  cod_municipio: string;
  municipio: string;
  cod_provincia: string;
  provincia: string;
  cod_ccaa: string;
  ccaa: string;
  regimen_foral: boolean;
  lat: number | null;
  lon: number | null;
  perfil?: number;
}

export interface Territorios {
  municipios: Record<string, Municipio>;
  provincias: Record<string, { nombre: string; cod_ccaa: string; n_municipios: number }>;
  ccaa: Record<string, { nombre: string; regimen_foral: boolean; n_municipios: number }>;
}

export interface UnidadAgregada {
  nombre: string;
  n_municipios: number;
  municipios: string[];
  series: Record<string, Serie>;
  cambios: Record<string, number | null>;
  cobertura?: Record<string, Serie>;
  cobertura_cambios?: Record<string, number>;
}

export interface Agregados {
  total: UnidadAgregada;
  ccaa: Record<string, UnidadAgregada>;
  provincias: Record<string, UnidadAgregada>;
}

export interface SeriesMunicipios {
  anios: number[];
  variables: string[];
  municipios: Record<string, Record<string, Serie>>;
  cambios: Record<string, Record<string, number | null>>;
}

const BASE = import.meta.env.BASE_URL;
const cache = new Map<string, Promise<any>>();

export function cargar<T = any>(nombre: string): Promise<T> {
  if (!cache.has(nombre)) {
    const ruta = nombre.includes("/") ? nombre : `data/${nombre}.json`;
    cache.set(
      nombre,
      fetch(BASE + ruta).then((r) => {
        if (!r.ok) throw new Error(`No se pudo cargar ${ruta} (${r.status})`);
        return r.json();
      }),
    );
  }
  return cache.get(nombre)!;
}

export interface Datos {
  meta: Meta;
  terr: Territorios;
  agr: Agregados;
  series: SeriesMunicipios;
  geo: any;
}

export let D: Datos;

export async function cargarInicial(): Promise<Datos> {
  const [meta, terr, agr, series, geo] = await Promise.all([
    cargar<Meta>("meta"),
    cargar<Territorios>("municipios"),
    cargar<Agregados>("agregados"),
    cargar<SeriesMunicipios>("series_municipios"),
    cargar("geo/espana.json"),
  ]);
  D = { meta, terr, agr, series, geo };
  return D;
}

// ------------------------------------------------------------------ utilidades de acceso
export const nombreDe = (nivel: Nivel, cod: string): string =>
  nivel === "municipio"
    ? D.terr.municipios[cod]?.municipio ?? cod
    : nivel === "provincia"
      ? D.terr.provincias[cod]?.nombre ?? cod
      : D.terr.ccaa[cod]?.nombre ?? cod;

export const agregadoDe = (nivel: Nivel, cod: string): UnidadAgregada | undefined =>
  nivel === "ccaa" ? D.agr.ccaa[cod] : nivel === "provincia" ? D.agr.provincias[cod] : undefined;

/** Serie de una variable para cualquier unidad (municipio o agregado). */
export function serieDe(nivel: Nivel | "total", cod: string, variable: string): Serie | undefined {
  if (nivel === "municipio") return D.series.municipios[cod]?.[variable];
  if (nivel === "total") return D.agr.total.series[variable];
  return agregadoDe(nivel, cod)?.series[variable];
}

export function cambioDe(nivel: Nivel | "total", cod: string, clave: string): number | null | undefined {
  if (nivel === "municipio") return D.series.cambios[cod]?.[clave];
  if (nivel === "total") return D.agr.total.cambios[clave];
  return agregadoDe(nivel, cod)?.cambios[clave];
}

export const municipiosDe = (nivel: Nivel, cod: string): string[] =>
  Object.values(D.terr.municipios)
    .filter((m) => (nivel === "ccaa" ? m.cod_ccaa === cod : nivel === "provincia" ? m.cod_provincia === cod : m.cod_municipio === cod))
    .map((m) => m.cod_municipio);
