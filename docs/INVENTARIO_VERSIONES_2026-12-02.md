# Inventario de las cuatro versiones — qué falta en GAMMA_GLOBAL

**Fecha:** 2026-12-02 · **Decisión de partida:** GAMMA_GLOBAL pasa a ser la **única** versión.
Todo lo que exista en las otras tres y siga siendo válido tiene que acabar aquí.

Árboles comparados:

| Clave | Ruta | Último `.py` tocado | Papel |
|---|---|---|---|
| **GLOBAL** | `C:\GAMMA_GLOBAL` | 24-11-2026 | Destino único |
| **GAMMA** | `C:\GAMMA` | 20-11-2026 | Versión de producción "clásica" (torre simple) |
| **LEBL** | `C:\Versiones-OSF\GAMMA_OSF_LEBL` | 29-10-2026 | OSF de Barcelona + alertas |
| **TWRAPS** | `C:\Versiones-OSF\GAMMA_TWRAPS` | 23-11-2026 | Torre + Aproximación |

Esta revisión **amplía** la de `docs/REVISION_ESTADO_2026-11-27.md`, que solo miraba la deuda
con `C:\GAMMA` (5 puntos). Aquí entran también TWRAPS y LEBL, que aportan siete cosas más.

---

## 0. Método y límites de lo que aquí se afirma

Cuatro barridos automáticos sobre los cuatro árboles (scripts en el directorio temporal de la sesión):

1. **Inventario de ficheros** (excluyendo `.pyc`, `log/`, `.git`): qué ficheros existen fuera de GLOBAL.
2. **Diferencia de símbolos**: todas las `class` / `def` (con su clase contenedora) de cada versión
   que no existen con ese nombre en GLOBAL.
3. **Diferencia de literales de cadena** (normalizando acentos, porque los árboles mezclan
   iso8859-15 y UTF-8): textos de interfaz, mensajes de log y claves de diccionario presentes en
   otra versión y en ningún sitio de GLOBAL. Es el detector que encuentra funcionalidad escondida
   dentro de funciones que sí existen.
4. **Diferencia de cuerpos**: para cada función con el mismo nombre en las dos versiones, parecido
   del cuerpo normalizado (sin comentarios, sin indentación), para medir dónde queda trabajo.

**Lo que este método NO ve**, y por tanto queda para la revisión manual del bloque final: cambios
de lógica o de constantes dentro de funciones homónimas que no añaden textos nuevos (un `>` que
pasa a `>=`, un valor por defecto distinto, un orden de llamadas). El recuento de la sección 6 dice
cuántas funciones están en esa situación y en qué módulos.

---

## 1. Resumen

- **No falta ningún comando de simulación.** Las tablas de despacho de `GTA` suman 81 tipos de
  mensaje en GLOBAL, 61 en GAMMA, 81 en LEBL y 73 en TWRAPS: **GLOBAL es superconjunto de las tres**.
  Lo que falta no son órdenes del controlador, sino comportamiento dentro de ellas.
- **Faltan 12 cosas con entidad propia** (sección 2). Cinco ya estaban identificadas el 27-11 frente
  a `C:\GAMMA`; **siete son nuevas** y vienen de TWRAPS y de LEBL.
- **Dos de ellas son fallos**, no mejoras: el filtro de visibilidad sin guarda de `f.lvl is None`
  (trazas que desaparecen) y los puntos sintéticos sin `proc_coords`.
- **Nada de lo que falta está en `img/`, `bada.txt` ni `Modelos_avo.txt`**: los datos están
  sincronizados o GLOBAL va por delante.
- Lo descartable está acotado: módulos muertos de LEBL, backups de trabajo y los dos ficheros de
  interfaz ya retirados a propósito.

---

## 2. Lo que falta en GLOBAL y hay que portar

Ordenado por riesgo. "Origen" indica de qué árboles se puede copiar (si hay dos, conviene mirar los
dos: suelen diferir).

### A1 · Guarda de nivel en los filtros de visibilidad de la UCS *(fallo)*

**Origen:** GAMMA `lib/UCS.py` (20-11). **Riesgo: alto.**
GAMMA calcula `lvl_ok = f.lvl is not None` y lo exige en los cuatro filtros (cobertura radar
inferior, FALT mínimo, FALT máximo, mínima altitud visible). GLOBAL compara directamente
`f.lvl < self.select_FALT_varmin.get()` (`lib/UCS.py:1296`): con `f.lvl` a `None` el vuelo
desaparece del radar o revienta la comparación. Incluye además el arreglo de LEGR, que comparaba
`vt.alt` con la cadena `'GND'`, y el respeto al FALT tecleado a mano.

### A2 · Perfil de velocidad en aproximación por escenario (`vel_APP` / `vel_1MN`)

**Origen:** TWRAPS y GAMMA (`lib/FIR.py`, `lib/Aircraft.py`). **Riesgo: alto.**
Dos claves nuevas de la hoja `Escenario`, **con dos columnas cada una** (columna B = estelas M/H/J,
columna C = estela L): velocidad a la que tiende el avión al entrar en aproximación y dentro de la
última milla al umbral. En TWRAPS son `fir.vel_app`, `fir.vel_app_l`, `fir.vel_1mn`, `fir.vel_1mn_l`
(0 = sin perfil → tablas BADA de siempre) más `Aircraft.app_profile_ias()`, que mira la primera letra
de la estela (las etiquetas RECAT traen sufijo: `M-`, `H+`) y exige LLZ capturado antes de fiarse de
`dist_thr`. Va acompañado de quitar el `set_ias(app_tas)` forzado al capturar el localizador.
En GLOBAL no existe ninguna de las cuatro variables. **Hay que documentar las dos claves nuevas** en
`PARAMETROS_ESCENARIO.md` y anotarlas en `MODIFICACIONES_EXCEL.md`.

### A3 · Puntos sintéticos y `proc_coords` *(fallo)*

**Origen:** GAMMA `lib/FIR.py`, `lib/Aircraft.py` (18-10). **Riesgo: alto.**
GAMMA numera los puntos sintéticos `P<n>` / `R<n>` de forma única y guarda sus coordenadas en
`FIR.proc_coords` mediante `register_procedure_points()`, que `GetPointCoordinates()` consulta antes
de rendirse. GLOBAL no tiene `proc_coords` en ningún módulo: un punto de procedimiento que no esté en
la hoja del escenario termina en `RuntimeError: Point %s not found`. Pesa más aquí que en GAMMA
porque `LoadFirs()` fusiona varios FIR y multiplica la colisión de nombres (`P000` en tierra).

### A4 · Historial de horas de acción (`hacc_hist`)

**Origen:** TWRAPS y LEBL (`lib/Aircraft.py`, `lib/GTA.py`, `lib/osf/OSF.py`). **Riesgo: medio.**
GLOBAL tiene el campo `hacc` de la ficha y `Aircraft.set_hacc()`, pero no el **historial por fase
OSF**: `Aircraft.set_hacc_hist(osf_pof, hacc)`, el sellado en `GTA._stamp_hacc()` (LEBL) y
`OSF._hacc_for_action(f, label)` con su tabla `HACC_POF_BY_ACTION`, que es lo que pinta en los popups
de ACCIONES/OTROS la hora de la última vez que se ejecutó cada acción (en `HH:MM`, guardada en
`HH:MM:SS`). Se indexa por fase y no por etiqueta porque la misma acción se lanza desde tres sitios.

### A5 · Accesores del display principal en `RaDisplay`

**Origen:** TWRAPS y GAMMA (`lib/RaDisplay.py`). **Riesgo: medio.**
`_get_main_display_attr(attr)` + `get_atc_bahia()` (y en GAMMA también `get_fichas_tabular()` y
`get_predesp_tabular()`): resuelven el atributo en el display 1 recorriendo `self.master.display`
cuando se llama desde un display secundario. Es exactamente la regla que `CLAUDE.md` describe como
*invariante multi-display* y que hoy en GLOBAL se cumple a base de `hasattr` repartidos. Portarlo
convierte una convención en una función.

### A6 · `GAMMA_Start.py` con copia verificada

**Origen:** GAMMA y TWRAPS (ambos, noviembre). **Riesgo: medio — es el instalador.**
Frente a las 198 líneas de GLOBAL, las 426 de GAMMA/TWRAPS traen: lista previa del árbol origen con
exclusiones, copia fichero a fichero con **reintentos**, verificación posterior (`verify_tree`:
existe y tamaño igual), ventana de error con detalle, **no arrancar GAMMA si falló alguna copia**,
barra de progreso real y `update_ini_parameter()` para escribir `ver` en el `GAMMA.ini` local.
Hay que fusionarlo con lo bueno de GLOBAL (carpeta local = la del script, `update_dir` /
`update_dir_alt` leídos del ini, arranque sin red). **Prerrequisito del despliegue único.**

### A7 · Teclados de la ficha: texto libre rojo y ruta de rodaje

**Origen:** las tres (`lib/RaElements.py`, `ATCBahia`). **Riesgo: medio.**
`openRedFreeTextKeyboard()` y `openTaxiKeyboard()` no existen en GLOBAL, que solo conserva
`openFreeTextKeyboard()` (`lib/RaElements.py:2274`). Con ellos desaparecen los campos `RedfreeText`
y `taxiText` de la ficha. Al estar en las tres versiones, no parece una poda deliberada de la
unificación sino una pérdida al reescribir `insertar_ficha()`.

### A8 · Carreteo, ruta de remolque y manejo ampliado de fichas de obstáculo

**Origen:** GAMMA (`RaBahia` en `lib/RaElements.py`) y LEBL (`lib/osf/vfve_osf.py`). **Riesgo: medio.**
GLOBAL tiene fichas de obstáculo en `osf/OSF.py` (`_add_obstaculo_strip`), pero no `CREAR CARRETEO`
(`CCARR`), ni `RUTA REMOLQUE`, ni `TRASLADAR`/`COPIAR` de fichas, ni `BORRAR FICHA OBSTACULO`.
Ojo: en GAMMA esto vive en `RaBahia`, una bahía de tierra **alternativa** a `osf/OSF.py` —
GAMMA no tiene el paquete `lib/osf/` — así que no se copia la clase, se traslada la funcionalidad.

### A9 · Pseudopiloto: solicitar / cancelar cruce de pista (CRU)

**Origen:** LEBL (`lib/Pseudopilot.py`). **Riesgo: medio.**
`PpDisplay._show_cru_menu()` y `_get_runway_pairs()`: menú contextual del pseudopiloto para pedir y
cancelar el cruce. GLOBAL tiene todo el flujo CRR/CRU/LIB en `Aircraft`, `OSF` y los motores de
alertas, y el parámetro `pvh`, pero la palabra `CRU` **no aparece en `Pseudopilot.py`**: el piloto
virtual no puede generar la solicitud que el resto del sistema ya sabe tratar.

### A10 · Robustez de `Aircraft` en espera, pasada baja y edición de ruta

**Origen:** TWRAPS, parte también en GAMMA. **Riesgo: medio-bajo.**
Cuatro detalles sueltos que hoy acaban en traza o en comportamiento raro:
`hold_pos` (posición de entrada en espera, para que el waypoint de la espera no se recoloque solo),
`Error al salir de la espera hacia APP`, `PASADA BAJA sin datos de LLZ, se mantiene el CFL actual`,
y los avisos de "no encontrado" al cambiar push-back, parada o al borrar un punto de la ruta.

### A11 · Ejercicio sin fila `Inicio`

**Origen:** TWRAPS (`lib/Exercise.py`, `lib/GTA.py`). **Riesgo: bajo.**
`No Inicio row found for exercise %s, start_time left empty` + `Invalid or missing start_time %r in
exercise %s, using current time`: el ejercicio arranca con la hora actual en vez de caerse. GLOBAL no
tiene ninguno de los dos caminos.

### A12 · Relleno del mapa de sector

**Origen:** GAMMA `lib/RaDisplay.py` (3-11). **Riesgo: bajo.**
El relleno era negro sobre lienzo `gray3` (invisible); pasa a `#16222e` con `alpha=0`. El literal
`#16222e` no está en GLOBAL.

---

## 3. Diferencias que hay que decidir, no portar sin más

### D1 · Botonera de la UCS: "torre simple" (3 filas) frente a SACTA (4 filas)

GLOBAL y TWRAPS llevan `Nueva botonera tipo SACTA (4 filas)`. GAMMA tiene otra distinta,
`Botonera estilo torre simple (3 filas)` (20-11), con botones que **no existen en GLOBAL**: `BRILLOS`,
`VAEROD`, `OJEO`, `PRUM`, `PVs`, `LIN 2`/`LIN 3`/`LIN 4`, `MEC COUNT`, `PLOTS SSR`,
`AAEES INACTIVAS`, `EXP+`/`EXP-`, popup de tamaño de etiqueta (`label_size_popup`, `set_label_size`),
movimiento de etiquetas en diagonal y `select_orient`.
**Decisión necesaria:** ¿la torre simple desaparece y todos van a SACTA, o conviven y se elige por
parámetro de escenario (p. ej. `botonera = sacta|torre`)? Es la mayor divergencia de interfaz entre
los dos árboles y condiciona cuánto de `UCS.py` hay que tocar.

### D2 · Orden de mensajes y aislamiento de errores en el servidor

GAMMA reescribió `GTA`/`RemoteClient` con número de secuencia (`_seq`, `_next_seq`, `_failed_seqs`),
`on_error` por mensaje y `_advance_errors` para no inundar el log cuando un vuelo falla al avanzar.
GLOBAL ya tiene `try/except` por handler **y** etiquetas de histórico que GAMMA no tiene. No es
"falta A o falta B": son dos refactores paralelos sobre las mismas 99 funciones. Hay que decidir cuál
es la base y qué se trae del otro (recomendación: base GLOBAL + `_seq` y `_advance_errors`).

### D3 · Documentación y material de referencia de LEBL

`docs/` de LEBL trae los PDF de alertas CMAC/CATC/INCW, el diseño de las alertas y notas de pruebas
(`pruebas_cmac.md`) que no están aquí. Si LEBL deja de existir como carpeta, ese material se pierde.
**Decisión:** ¿se copia `docs/pdf_refs/` y los dos planes a GLOBAL, o se archivan aparte?

### D4 · Perfil de posición en `load_flight` (TWRAPS)

TWRAPS tiene `atc_profile_roles()`, `is_twr_only()`, `is_local_arrival()` y `_is_app_sector()`, y su
`load_flight` ocupa 112 líneas frente a las 77 de GLOBAL. GLOBAL cubre lo mismo por datos, con las
reglas de `SectorSequence` (`fir.sector_seq_rules`). Probablemente **ya está cubierto**, pero hay que
comprobar caso a caso que las reglas por defecto reproducen el bloque de Canarias y el mensaje
`Perfil sin APP: sector_sequence de %s pasa de %s a %s`. Es verificación, no porte.

---

## 4. Lo que NO hay que portar (ya cubierto en GLOBAL)

| Lo que aparece "ausente" | Por qué no se porta |
|---|---|
| `ATCBahia.insertar_ficha_LEMD`, `leftclicked_LEMD`, `insertar_ficha_estandar` | Unificadas en `insertar_ficha()` / `leftclicked()` (Fase 3 parte 2) |
| `ATCBahia.update_fijos` (515 líneas en TWRAPS) e `insert_fijo` (242) | Ahora son datos: hoja `BahiaFijos` + `_default_bahia_fijos()` |
| Nombres de mapa `ARR_06L`, `MIXTO_24R`, `02_ARR`… (LEBL, TWRAPS) | GLOBAL los busca por patrón para cualquier pista |
| `uso_pistas` y mapas de pista cerrada fijos de LEBL | Parámetros de escenario |
| `CRUREQ` / `ENTREQ` como literales | Renombrados a `CRR` / `ENR` en `Aircraft.py` y motores de alertas |
| Tabla de despacho de `GTA` | GLOBAL ya es superconjunto (81 comandos) |
| `lib/alertas/*` | Idénticos símbolo a símbolo en LEBL y GLOBAL |
| `bada.txt`, `Modelos_avo.txt`, `img/` | Sincronizados (mismo md5) o más completos en GLOBAL |
| `Edit/Edit.xlsx` (GAMMA) | `Pantalla.py` crea la carpeta y el fichero al exportar |

## 5. Lo que hay que descartar explícitamente

- `lib/vfve_osf.py`, `lib/osf/vfve_osf.py`, `lib/osf/vfve_osf - copia.py`, `lib/osf/osfredimscrollmove.py`
  (LEBL): **muertos**, el único `import` que queda está comentado en `RaDisplay.py:30`. Antes de
  borrar la carpeta, rescatar de ahí lo de A8 (carreteo / remolque).
- Backups de trabajo: `Aircraft.py.backup_profiling`, `Aircraft.py_preHRLS`, `GTA.py.backup`,
  `GTA.py.backup_before_parallel`, `RaDisplay.py_`, `RemoteClient.py.backup`,
  `UCS.py.anterior_botonera_nueva`, `UCS.py.mioNoJoserra`.
- `GAMMA_interface/jsonOSF.json`, `GAMMA_interface/flightstrips.txt` y sus escritores
  (`write_json_file`, `jsonDefault`, `write_flightstrips_file`): retirados a propósito (commit 3a0b484).
- `GAMMA_interface/Nuevo documento de texto.txt`, `img_comprimido.zip`, `MathUtil.deg_sen`
  (sin uso), `FIR.find_path` (solo lo llama `LoadFirs` de GAMMA para localizar la carpeta de
  escenarios; comprobar antes de descartar si GLOBAL resuelve esa ruta de otra forma).

---

## 6. Cuánto queda por revisar a mano

Funciones que existen en las dos versiones con el **cuerpo distinto** (parecido < 0,995), y entre
paréntesis las muy distintas (< 0,75), que son las que de verdad hay que leer:

| Módulo | GAMMA | LEBL | TWRAPS |
|---|---|---|---|
| `GTA.py` | 76 (63) | 24 (5) | 20 (7) |
| `RaElements.py` | 68 (25) | 25 (9) | 31 (10) |
| `UCS.py` | 37 (25) | 27 (8) | 20 (3) |
| `Pseudopilot.py` | 21 (2) | 33 (6) | 23 (2) |
| `Aircraft.py` | 17 (2) | 15 (2) | 16 (1) |
| `FIR.py` | 17 (5) | 4 (1) | 4 (2) |
| `osf/OSF.py` | — | 38 (10) | 20 (8) |
| `RaDisplay.py` | 12 (3) | 11 (1) | 10 (0) |
| `ConfMgr.py` | 6 (3) | 9 (9) | 6 (3) |
| `TLPV.py` | 6 (2) | 5 (1) | 2 (1) |

Lectura: el grueso del trabajo fino está en `GTA.py` frente a GAMMA (refactor paralelo, ver D2),
en `osf/OSF.py` frente a LEBL y en `UCS.py` frente a GAMMA (botonera distinta, ver D1).
`Editor.py`, `Route.py`, `Timeline.py`, `BADA.py`, `Pantalla.py` y `Exercise.py` están prácticamente
alineados: ahí no hay deuda.

---

## 7. Plan propuesto

| Bloque | Contenido | Por qué en ese orden |
|---|---|---|
| **1. Fallos** | A1, A3 | Son fallos vivos; además A3 es más grave aquí que en el origen |
| **2. Instalador** | A6 | Sin él no hay despliegue único fiable |
| **3. Escenario** | A2 (+ documentar claves), A11 | Toca FIR/Aircraft y los Excel; conviene cerrarlo antes de las pruebas |
| **4. Fichas y OSF** | A4, A7, A8 | Todo cae en `RaElements`/`osf`, mejor de una vez |
| **5. Multi-display y pseudopiloto** | A5, A9, A10, A12 | Cambios acotados |
| **6. Decisiones** | D1, D2, D3, D4 | Necesitan decisión antes de tocar código |
| **7. Revisión fina** | Tabla de la sección 6, módulo a módulo | Es lo que ningún barrido automático puede cerrar |

Tras cada bloque: `cambios.md`, y al terminar el 3 actualizar `PARAMETROS_ESCENARIO.md` y
`MODIFICACIONES_EXCEL.md`.

---

## 8. Nota sobre el entorno

El equipo **sí tiene Python 2.7** (`C:\Python27\python.exe`, 2.7.14) además de Python 3.14
(`py -3`). `docs/HERRAMIENTAS_EDICION.md` dice que no hay intérprete 2.7; conviene corregirlo,
porque permite comprobar sintaxis y arranque de verdad en vez de con `lib2to3` (que además ya no
existe en 3.14).

---

## 9. Estado de ejecución

| Punto | Estado | Fecha |
|---|---|---|
| **D1** Botonera: parámetro `botonera_ext` + `redraw_torre()` portado | Hecho, sin probar en el simulador | 02-12 |
| **A2** Perfil `vel_APP` / `vel_1MN` | Hecho, sin probar en el simulador | 02-12 |
| **A1** Guardas de nivel en los filtros de visibilidad | Hecho, sin probar en el simulador | 02-12 |
| **A3** Puntos sintéticos `P<n>`/`R<n>` + `proc_coords` | Hecho, sin probar en el simulador | 02-12 |
| **A6** Instalador `GAMMA_Start.py` con copia verificada | Hecho, sin probar en un puesto | 02-12 |
| Estela RECAT: `Aircraft.wake_cat()` | Hecho, sin probar en el simulador | 02-12 |
| A4, A5, A7–A12, D2–D4 | Pendientes | |

Escenario de pruebas acordado: `C:\03 ESCENARIOS\DRNA_CN\LECG\ESCENARIO VIGENTE\LEST.xlsx`
(LEST, sectores LCL/APP/GND, con `vel_APP` 160/100 y `vel_1MN` 120/70 ya en la hoja).

Encontrado de camino:

- **Resuelto el 02-12**: la categoría de estela ignoraba el sufijo RECAT en `get_rot()`, en OSF y en
  la etiqueta del radar. Decisión del usuario: los signos `+`/`-` son solo de representación, así que
  `L+` y `L-` son `L`. Se centraliza en `Aircraft.wake_cat()`.
- **Pendiente**: el escenario de pruebas declara `zonasOSF` con la clave compuesta `GND+LCL` (con
  `+`), mientras el resto del código parte los sectores compuestos por coma.
