// Copia a static/vendor los recursos de terceros (fuentes e íconos) desde node_modules,
// para servirlos desde el propio proyecto con versión fija (sin CDN).
// Uso: npm run vendor
import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..");
const destino = join(raiz, "static", "vendor");

const archivos = [
  ["node_modules/lucide/dist/umd/lucide.min.js", "lucide/lucide.min.js"],
  ...[400, 500, 600, 700].flatMap((peso) => [
    [`node_modules/@fontsource/inter/files/inter-latin-${peso}-normal.woff2`, `fonts/inter-latin-${peso}-normal.woff2`],
    [`node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-${peso}-normal.woff2`, `fonts/jetbrains-mono-latin-${peso}-normal.woff2`],
  ]),
];

for (const [origen, rel] of archivos) {
  const salida = join(destino, rel);
  mkdirSync(dirname(salida), { recursive: true });
  copyFileSync(join(raiz, origen), salida);
}
console.log(`${archivos.length} archivos copiados a static/vendor`);
