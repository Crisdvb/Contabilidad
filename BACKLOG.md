# Backlog y Mejoras Técnicas — `Contabilidad`

Archivo vivo para registrar deuda técnica, correcciones, refactorizaciones y funcionalidades pendientes.
**Formato recomendado:** Markdown (`.md`) porque se versiona con Git, se lee bien en cualquier editor/GitHub y tanto tú como Antigravity pueden actualizarlo directamente sin herramientas extra.

---

## Convenciones

- **Prioridad:** `P0` (crítico) · `P1` (alta) · `P2` (media) · `P3` (baja / idea)
- **Estado:** `[ ]` Pendiente · `[~]` En progreso · `[x]` Completado
- **Regla práctica:** Tras cerrar un cambio estructural, actualizar el grafo con `.\venv\Scripts\graphify.exe update .`.

---

## 1. Arquitectura y Calidad de Código

- [ ] **P1 — Revisar concurrencia en numeración y cierre de períodos** (`apps/comprobantes/services.py`, `apps/empresas/services.py`)
  - Verificar que `_siguiente_consecutivo()` y `cerrar_periodo()` usen bloqueos adecuados (`select_for_update()`) y constraints únicos en base de datos para evitar condiciones de carrera.
- [ ] **P2 — Mantener delgados `comprobantes/views.py` y el núcleo `Cuenta`** (`apps/comprobantes/`, `apps/cuentas/`)
  - El grafo inicial reporta cohesión baja en `Cuenta` (`0.06`) y `comprobantes/views.py` (`0.06`).
  - Al agregar nuevos filtros o reportes, extraer consultas complejas a módulos `selectors.py`.
- [ ] **P2 — Sincronizar formato de moneda `ves()` cliente/servidor** (`apps/core/templatetags/ui.py` ↔ `static/js/comprobante_form.js`)
  - Asegurar que ambos usen las mismas reglas de redondeo y separadores para evitar diferencias entre la vista previa JS y el valor renderizado por Django.

---

## 2. Módulos Contables Pendientes

- [ ] **P1 — Reportes y libros legales**
  - Libro Diario
  - Libro Mayor
  - Balance de Comprobación
  - Estado de Resultados y Balance General
- [ ] **P2 — Cierre de ejercicio**
  - Generación automática del asiento de cierre y apertura del siguiente ejercicio.
- [ ] **P2 — Auditoría y trazabilidad**
  - Registro detallado de quién creó, anuló o cerró comprobantes y períodos (más allá de `TimeStampedModel`).
- [ ] **P3 — Multimoneda / tasas de cambio**
  - Soporte para VES/USD y tasa de cambio por fecha o comprobante.

---

## 3. Operación, Pruebas e Infraestructura

- [ ] **P2 — Mantener pruebas de aislamiento multi-empresa y casos límite**
  - Cada nuevo módulo o reporte debe incluir tests que garanticen que una empresa no pueda leer ni modificar datos de otra.
- [ ] **P3 — Documentación operativa básica (`README.md`)**
  - Pasos de instalación en un equipo nuevo (`venv`, `.env`, `migrate`, `crear_datos_demo`, `graphify update .`).
- [ ] **P3 — Automatizar checks básicos (CI / pre-commit)**
  - Ejecutar `manage.py test` y validaciones de estilo antes de integrar cambios.

---

## 4. Completados

- [x] **2027-01-01 — Integración de Graphify (`graphifyy==0.9.140`)**
  - Agregado a `requirements.txt`, ignorado `venv/` y `graphify-out/` en `.gitignore`, creado `AGENTS.md` y generado grafo inicial (599 nodos, 1,222 aristas, 0 ciclos).
- [x] **2027-01-01 — Configuración de entorno local**
  - Creado `.env`, base de datos PostgreSQL `contabilidad`, migraciones aplicadas y datos demo cargados (`crear_datos_demo --superusuario`).
