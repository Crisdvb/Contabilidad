# Guía de Contexto del Proyecto (`Contabilidad`)

## Grafo de Conocimiento (Graphify)
Este proyecto usa **Graphify** (`graphifyy`) para mantener un grafo de conocimiento actualizado en `graphify-out/`.

Antes de modificar archivos o proponer cambios que afecten múltiples módulos:
1. Consulta primero el reporte o índice generado en `graphify-out/` (por ejemplo `GRAPH_REPORT.md` o los archivos de grafo allí disponibles) para entender la arquitectura, dependencias y relaciones entre `apps/empresas`, `apps/cuentas`, `apps/comprobantes`, `apps/core` y `config/`.
2. Evita releer innecesariamente todo el repositorio cuando el grafo ya responda qué archivos están involucrados.
3. Tras cambios estructurales importantes (nuevos modelos, servicios, vistas o dependencias), recuerda regenerar o actualizar el grafo con:
   ```powershell
   .\venv\Scripts\graphify.exe update .
   ```
