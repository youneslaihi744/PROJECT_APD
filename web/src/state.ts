// Estado de la aplicación: un objeto y una lista de suscriptores. La URL (hash) guarda la vista.
import type { Nivel } from "./data";

export type Vista = "mapa" | "relaciones" | "metodologia";
export type Escala = "valor" | "media";

export interface Estado {
  vista: Vista;
  nivel: Nivel;
  variable: string;
  anio: number;
  escala: Escala;
  filtroCcaa: string | null;
  filtroProv: string | null;
  sel: { nivel: Nivel; cod: string } | null;
  pestana: string;
  panelLateral: "filtros" | "ranking";
  ordenRanking: "desc" | "asc";
  medidas: string[];
  plazo: number;
  sidebarAbierta: boolean;
}

const MEDIDAS_DEFECTO = [
  "precio_m2_vivienda",
  "alquiler_mensual_medio",
  "renta_media_anual_hogar",
  "esfuerzo_pct",
  "anios_renta_compra",
  "tasa_desempleo",
];

function medidasGuardadas(): string[] {
  try {
    const m = JSON.parse(localStorage.getItem("medidas_v2") ?? "null");
    if (Array.isArray(m) && m.length) return m;
  } catch {
    /* sin almacenamiento */
  }
  return MEDIDAS_DEFECTO;
}

export const S: Estado = {
  vista: "mapa",
  nivel: "municipio",
  variable: "esfuerzo_pct",
  anio: 2024,
  escala: "valor",
  filtroCcaa: null,
  filtroProv: null,
  sel: null,
  pestana: "general",
  panelLateral: "filtros",
  ordenRanking: "desc",
  medidas: medidasGuardadas(),
  plazo: 25,
  sidebarAbierta: true,
};

type Oyente = (cambios: Set<keyof Estado>) => void;
const oyentes: Oyente[] = [];
let pendientes = new Set<keyof Estado>();
let programado = false;

export function suscribir(f: Oyente) {
  oyentes.push(f);
}

export function set(parcial: Partial<Estado>) {
  for (const [k, v] of Object.entries(parcial) as [keyof Estado, unknown][]) {
    if (JSON.stringify(S[k]) !== JSON.stringify(v)) {
      (S as unknown as Record<string, unknown>)[k] = v;
      pendientes.add(k);
    }
  }
  if (parcial.medidas) localStorage.setItem("medidas_v2", JSON.stringify(parcial.medidas));
  if (!programado && pendientes.size) {
    programado = true;
    queueMicrotask(() => {
      const c = pendientes;
      pendientes = new Set();
      programado = false;
      oyentes.forEach((f) => f(c));
    });
  }
}

export function seleccionar(nivel: Nivel, cod: string | null) {
  if (!cod) return set({ sel: null });
  const mismaClase = S.sel?.nivel === nivel;
  set({ sel: { nivel, cod }, pestana: mismaClase ? S.pestana : "general" });
}
