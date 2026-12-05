// Formato de cifras en español (separador de miles con punto, decimales con coma).
const cacheFmt = new Map<string, Intl.NumberFormat>();
function nf(dec: number, signo = false): Intl.NumberFormat {
  const k = `${dec}|${signo}`;
  if (!cacheFmt.has(k))
    cacheFmt.set(k, new Intl.NumberFormat("es-ES", {
      minimumFractionDigits: dec, maximumFractionDigits: dec, useGrouping: true,
      signDisplay: signo ? "exceptZero" : "auto",
    }));
  return cacheFmt.get(k)!;
}

export const esNulo = (v: unknown): v is null | undefined => v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v));

/** Número con `dec` decimales; "—" si es nulo. Los miles se agrupan también con 4 cifras (1.234). */
export function num(v: number | null | undefined, dec = 0, signo = false): string {
  if (esNulo(v)) return "—";
  // un valor que se redondea a 0 se muestra sin signo ("0,00", no "-0,00")
  if (Math.abs(v) < 0.5 * 10 ** -dec) v = 0;
  const s = nf(dec, signo).format(v);
  // es-ES no agrupa números de 4 cifras: forzarlo para cifras como 1.234 €
  return Math.abs(v) >= 1000 && Math.abs(v) < 10000 && !s.includes(".") ? s.replace(/^(-|\+|−)?(\d)(\d{3})/, "$1$2.$3") : s;
}

/** Unidad corta para mostrar junto al valor. */
export function unidadCorta(u: string): string {
  return ({ "% de la renta": "%", "€/mes": "€/mes", "€/año": "€/año", "€/m² al año": "€/m²·año", habitantes: "hab.", "por 1.000 hab.": "‰ hab." } as Record<string, string>)[u] ?? u;
}

export function conUnidad(v: number | null | undefined, unidad: string, dec = 0, signo = false): string {
  if (esNulo(v)) return "—";
  const u = unidadCorta(unidad);
  if (u === "%" || u === "pp") return `${num(v, dec, signo)} ${u === "pp" ? "pp" : "%"}`;
  if (u === "€") return `${num(v, dec, signo)} €`;
  return `${num(v, dec, signo)} ${u}`;
}

/** Número compacto para ejes: 1,2 M · 230 mil. */
export function compacto(v: number): string {
  const a = Math.abs(v);
  if (a >= 1e6) return `${num(v / 1e6, 1)} M`;
  if (a >= 1e4) return `${num(v / 1e3, 0)} mil`;
  if (a >= 100) return num(v, 0);
  if (a >= 10) return num(v, 1).replace(/,0$/, "");
  return num(v, 2).replace(/,?0+$/, "") || "0";
}

export const escapar = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
