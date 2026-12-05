// Cálculos que la web rehace en el navegador. Sin dependencias: scripts/check.mjs los importa con Node
// y comprueba que reproducen exactamente los valores exportados por Python.

/** Cuota mensual de un préstamo francés. tipoPct en % anual, plazo en años. */
export function cuotaHipoteca(prestamo: number, tipoPct: number, plazoAnios: number): number {
  const i = tipoPct / 100 / 12;
  const n = plazoAnios * 12;
  if (i === 0) return prestamo / n;
  return (prestamo * i) / (1 - Math.pow(1 + i, -n));
}
