# Vivienda en España — web

Web estática (Vite + TypeScript + D3) que muestra los resultados de `analysis/` sobre un mapa de España.

## Uso

```bash
cd web
npm install
npm run dev        # http://localhost:5173
npm run build      # genera dist/ (lo que publica Vercel)
npm run check      # comprueba que los cálculos del navegador reproducen los JSON de Python
npm run figuras    # exporta los gráficos a PNG en figuras/ (ver figuras/README.md)
```

## Datos
`public/data/*.json`
`public/geo/espana.json`

## Estructura

| Archivo | Qué hace |
|---|---|
| `src/main.ts` | Arranque, carga inicial (meta, municipios, agregados, series, geometría) y rutas `#/mapa`, `#/relaciones`, `#/metodologia` |
| `src/state.ts` | Estado (nivel, variable, año, filtros, selección, plazo…) con suscriptores |
| `src/map.ts` | Mapa: cónica conforme para la península, Baleares, Ceuta y Melilla; recuadro propio para Canarias; coropletas de CCAA y provincias (rayado = sin municipios analizados) y puntos de municipios (tamaño = población) |
| `src/variables.ts` | Variables que se pueden pintar (solo intensivas en provincias y CCAA) |
| `src/scales.ts` | Escalas de color por cuantiles (6 clases) y divergente centrada en 0; rampas validadas con el validador de la skill dataviz sobre `#131824` |
| `src/topbar.ts`, `src/sidebar.ts` | Barra superior (nivel, variable, año, valor o frente al total) y menú lateral (filtros y ranking) |
| `src/drawer.ts`, `src/tabs.ts` | Panel de análisis desplegable y de ancho ajustable, con sus pestañas (General con medidas a elegir, M2, M3, M4, M7, M9, M12) |
| `src/charts.ts` | Gráficos SVG: líneas con cruz y tooltip, sparklines, dispersión y perfil (z) |
| `src/calc.ts` | Cálculos que se rehacen en el navegador (cuota hipotecaria con otro plazo) |
| `src/views/` | Vistas de Relaciones (M5, M10) y Metodología |
