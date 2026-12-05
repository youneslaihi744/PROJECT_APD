// Tooltip único para mapa y gráficos.
const el = () => document.getElementById("tooltip")!;

export function mostrar(html: string, ev: { clientX: number; clientY: number }) {
  const t = el();
  t.innerHTML = html;
  t.hidden = false;
  mover(ev);
}

export function mover(ev: { clientX: number; clientY: number }) {
  const t = el();
  const r = t.getBoundingClientRect();
  let x = ev.clientX + 14;
  let y = ev.clientY + 14;
  if (x + r.width > window.innerWidth - 8) x = ev.clientX - r.width - 14;
  if (y + r.height > window.innerHeight - 8) y = ev.clientY - r.height - 14;
  t.style.left = `${Math.max(8, x)}px`;
  t.style.top = `${Math.max(8, y)}px`;
}

export function ocultar() {
  el().hidden = true;
}

export const fila = (k: string, v: string, color?: string) =>
  `<div class="row"><span>${color ? `<i class="sw" style="background:${color}"></i>` : ""}${k}</span><span>${v}</span></div>`;
