// Captura de pantalla de la web en local (usa Microsoft Edge o Chrome instalados, sin descargar navegadores).
//   node scripts/shot.mjs <url> <salida.png> [ancho] [alto] [js a ejecutar antes]
import { chromium } from "playwright-core";
const [url = "http://localhost:5173/", out = "shot.png", w = "1600", h = "940", js = ""] = process.argv.slice(2);
const navegador = await chromium.launch({ channel: process.env.CANAL || "msedge" });
const page = await navegador.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 1 });
const errores = [];
page.on("console", (m) => m.type() === "error" && errores.push(m.text()));
page.on("pageerror", (e) => errores.push(String(e)));
await page.goto(url, { waitUntil: "networkidle" });
await page.waitForTimeout(900);
if (js) {
  await page.evaluate(js);
  await page.waitForTimeout(1200);
}
await page.screenshot({ path: out });
console.log(errores.length ? "ERRORES:\n" + errores.join("\n") : "sin errores de consola");
await navegador.close();
