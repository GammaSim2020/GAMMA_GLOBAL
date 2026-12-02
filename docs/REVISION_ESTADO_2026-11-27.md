# Revisión de estado — GammaSim unificado

**Fecha:** 27 de noviembre de 2026 · **Base:** `C:\GAMMA_GLOBAL`, rama `main` · **Versiones comparadas:** GAMMA_GLOBAL (unificada), `C:\GAMMA` (nacional), `C:\GAMMA_OSF_LEBL` (referencia)

Documento de situación de la unificación de las tres versiones de GammaSim: qué está hecho, qué queda por probar, plan de pruebas y relación completa de parámetros de escenario.

---

## 1. Resumen ejecutivo

- **El árbol unificado está sano**: los 25 módulos de `lib/` (incluidos `lib/osf/` y `lib/alertas/`) más `GAMMA.py` y `GAMMA_Start.py` compilan sin errores con Python 2.7.14.
- **Las fases 1, 2 y 3 parte 1 están probadas**. Las fases 3 parte 2, 4 (alertas, vehículos, rendimiento y retroceso por stand) y 5 están implementadas pero **sin validación formal**.
- **El riesgo principal hoy no es la unificación en sí, sino la divergencia con `C:\GAMMA`**: hay cuatro arreglos de fallos reales y una mejora del instalador que están allí y **no** en GAMMA_GLOBAL. Portarlos antes de empezar las pruebas evita repetir trabajo.
- **La parametrización por escenario está completa y es efectiva**: el log de la última ejecución muestra los 30 parámetros resueltos correctamente para un escenario que no trae ninguna fila nueva en su Excel.
- **Solo hay una modificación obligatoria pendiente en los Excel**: renombrar `csrr` por `cssr` en `LEST.xlsx`.

---

## 2. Salud del árbol de código

**Compilación.** Verificación hecha el 27-11-2026 con el intérprete real del proyecto (`C:\Python27\python.exe`, Python 2.7.14) sobre todos los `.py` de `lib/`, `lib/osf/`, `lib/alertas/`, más `GAMMA.py` y `GAMMA_Start.py`: **0 errores**. Existen `.pyc` recientes de todos los módulos, señal de que el árbol se está ejecutando de verdad y no solo editando.

**Última ejecución registrada** (`GAMMA.log`, 24-11-2026): escenario **LEGE**, ejercicio de pista 01 con IFR, CTOT y VFR. La carga es limpia y confirma tres cosas de la Fase 1:

- `Sheet 'OSF' not found in the workbook (escenario sin OSF)` — la hoja `OSF` es opcional de verdad (bloqueante B1 resuelto).
- `Parametros de escenario LEGE: {...}` con las 30 claves resueltas a sus valores por defecto, sin que el Excel traiga ninguna fila nueva.
- `AlertManager: sin zonas INCW, alertas desactivadas` — la autodetección de alertas no molesta a los escenarios que no las tienen.

**Ruido detectado en ese mismo log.** Unas cuarenta trazas `KeyError` en `UCS.b_show_hide_localmaps` con nombres de mapa como `DRONES.19.LINEAS`, `08VFR`, `05SIDS19`, `D.DIN.ACTIVAS`, `04STAR19`. Son mapas guardados en `gamma_settings.json` que ya no existen en la lista de mapas del escenario cargado. La excepción está capturada y no rompe nada, pero conviene que la restauración de estado ignore silenciosamente los mapas desconocidos en lugar de registrar una traza por cada uno.

**Estado del repositorio.** Rama `main`, dos commits. Sin consolidar: `CLAUDE.md`, `cambios.md` y `docs/ANALISIS_UNIFICACION.md` modificados, y `docs/HERRAMIENTAS_EDICION.md` sin añadir al índice.

---

## 3. Estado de las fases de unificación

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Carga multi-escenario: hoja `OSF` opcional, `zonesOSF`, velocidades de rodaje, normalización de sectores | Hecha y probada |
| 2 | Motor y protocolo: pista en uso multi-aeródromo, AUTODEP, `ias_blocked`, esperas, `insert_wp` con `fix_after` | Hecha y probada |
| 3 parte 1 | 21 parámetros de escenario y hoja `SectorSequence` | Hecha y probada |
| 3 parte 2 | Bahía de fichas data-driven, ventana USO PISTAS, Editor | Hecha, sin confirmar prueba |
| 4 bloque 1 | Alertas aeroportuarias INCW / CMAC / CATC | Hecha, sin probar |
| 4 bloque 2 | Vehículos con Plan de Vehículo (PVH) y cruce/entrada a pista CRU/ENT/LIB | Hecha, sin probar |
| 4 bloque 3 | Rendimiento: `refresco_aire`, previsualización de ruta, OSF sin redibujar en edición | Hecha, sin probar |
| 4 resto | Retroceso (push-back) por stand mediante la hoja `RetrocesosOSF` | Hecha, sin probar |
| 5 | `GAMMA_Start`, ConfMgr, codificación iso8859-15, datos BADA, retoques de interfaz | Hecha, sin probar |
| 6 | Validación por escenario | No empezada |

La sección de estado de `ANALISIS_UNIFICACION.md` está congelada el 5 de octubre. Desde entonces han aparecido entradas en `cambios.md` que proceden de uso real del simulador (frustrada en LEAS el 14-10, perfil de aproximación el 30-10, movimiento de puntos de ruta el 4-11, bahía de fichas el 24-11), de modo que **parte** de lo marcado como "pendiente de prueba" sí se ha ejercitado en vivo; lo que falta es dejar constancia de qué se da por bueno.

---

## 4. Deuda pendiente con `C:\GAMMA`

`C:\GAMMA` ha seguido avanzando con commits hasta el 20 de noviembre. Cinco cambios **no están en GAMMA_GLOBAL**, y cuatro de ellos corrigen fallos reales ya diagnosticados:

| # | Qué | Origen en `C:\GAMMA` | Riesgo |
|---|---|---|---|
| 1 | Filtros de visibilidad de la UCS (`lvl_ok`): un vuelo con `f.lvl` a `None` desaparecía del radar, el filtro de LEGR comparaba `vt.alt` con la cadena `'GND'`, y FALT tecleado a mano no se respetaba | `lib/UCS.py`, 20-11 | Alto: trazas que se esfuman |
| 2 | Perfil de velocidad en aproximación por escenario: claves `vel_APP` y `vel_1MN`, función `app_profile_ias()` y eliminación del `set_ias(app_tas)` forzado al capturar el LLZ | `lib/FIR.py`, `lib/Aircraft.py`, 5-11 | Alto: el pseudopiloto no puede mandar la velocidad en final |
| 3 | Puntos sintéticos con numeración única `P<n>` / `R<n>` y diccionario `proc_coords` (corrige la inserción de puntos en LERJ y la colisión de nombres `P000` en tierra) | `lib/FIR.py`, `lib/Aircraft.py`, 18-10 | Alto, y más aquí porque `LoadFirs()` fusiona varios FIR |
| 4 | Relleno del mapa "sector" invisible: era negro sobre un lienzo `gray3`; pasa a `#16222e` con `alpha=0` | `lib/RaDisplay.py`, 3-11 | Medio |
| 5 | `GAMMA_Start.py` con copia verificada y barra de progreso (426 líneas frente a las 198 de GAMMA_GLOBAL) | 22-10 | Medio, afecta al despliegue |

En `lib/FIR.py` de GAMMA_GLOBAL, `findfix()` conserva la firma antigua (`rte, points, geo2NM, i, flag, string`), lo que confirma que el punto 3 no se ha portado.

**Lo que sí está sincronizado:** `bada.txt` y `Modelos_avo.txt` son idénticos en ambos árboles (mismo md5, 20-11). Es decir, las estelas RECAT-EU de 128 tipos y la bajada de `Velocidad_aprox` a Vref+5 en 143 tipos **ya están** en GAMMA_GLOBAL, aunque no figuren en su `cambios.md`. Conviene anotarlo para que en la próxima revisión no parezca que faltan.

---

## 5. Qué falta por probar

Agrupado por bloque funcional, con el criterio de aceptación de cada uno.

**Bahía de fichas de papel (Fase 3 parte 2).** Es el bloque con más superficie de cambio: pasó de código con nombres de aeropuerto escritos a mano a tablas de datos. Verificar que aparecen fichas en las torres de los escenarios PICT (antes el filtro "solo LEST" las ocultaba en todos), que LEGR abre con sus cuatro fijos de imagen y que una posición multisector no deja la bahía vacía.

**Ventana USO PISTAS y mapas de pista cerrada.** Los pares de pista y la tabla de mapas eran fijos de LEBL y ahora son parámetros. Comprobar en LEBL y LEPA que el comportamiento es el de antes.

**Alertas INCW / CMAC / CATC (Fase 4 bloque 1).** Es el bloque más grande y el menos ejercitado. Incluye un arreglo que no existía en la versión de origen: el `AlertManager` se recrea también en `reload_exercise()`, así que las alertas deben seguir saliendo tras reiniciar el ejercicio.

**Vehículos PVH y cruce/entrada a pista (Fase 4 bloque 2).** Flujo completo de entrada y de cruce, con REVOCAR en cada paso, y la corrección de que editar anotaciones ya no cambia la fase del vehículo.

**Retroceso por stand.** Cambia el menú de S/U en GCLP, GCTS, GCXO, LEST, LERS y LEMG: antes ofrecía SOLICITUD P/B, SOLICITUD TAX y AUTORIZACIÓN TAX; ahora ofrece SOLICITUD P/B, AUTORIZACIÓN P/W, AUTORIZACIÓN P/E y AUTORIZACIÓN TAX. Es un cambio visible para el instructor y conviene validarlo con él.

**Secuencia de sectores.** Las reglas pasaron de `GTA.load_flight` a la hoja opcional `SectorSequence`. Ningún Excel vigente trae esa hoja, así que todos usan las reglas por defecto; hay que confirmar que las transferencias ocurren donde ocurrían antes.

**Rendimiento y empaquetado (Fases 4 bloque 3 y 5).** `refresco_aire`, previsualización de ruta en el pseudopiloto, OSF que no se redibuja con un campo en edición, arranque desde otra carpeta, Editor recibiendo informes de piloto y `GAMMA_Start.py` sin red.

---

## 6. Plan de acción de pruebas

Ordenado por riesgo, no por número de fase. Cada paso indica escenario concreto y criterio de aceptación.

### Paso 0 — Antes de probar nada (trabajo de código)

Portar desde `C:\GAMMA` los puntos 1 a 4 de la sección 4. Probar la unificación sobre una base a la que le faltan arreglos ya conocidos obliga a repetir las pruebas después. Es trabajo de una sesión.

### Paso 1 — Regresión de lo que ya funcionaba (escenarios PICT, sin OSF)

Escenarios: **LEGE** (ya validado), **LEAM** o **LEMH**, **LEGR**.

- La bahía de fichas abre y ahora sí hay fichas en las posiciones de torre.
- LEGR abre con sus cuatro fijos de imagen.
- Una posición con sector combinado no da `KeyError` ni deja la bahía vacía.
- Preimpresión de fichas a 30 minutos, STCA activo, tabulares auxiliares visibles.
- F7 sobre un vuelo seleccionado imprime ficha; el botón SEP enciende y apaga la separación de etiquetas; al cerrar y reabrir, la bahía recupera posición y visibilidad.

### Paso 2 — Escenarios OSF en formato GAMMA_GLOBAL

Escenarios: **LEST (LECG)** y **GCLP**.

- Menú ACCIONES en S/U con la nueva secuencia (SOLICITUD P/B, AUTORIZACIÓN P/W, AUTORIZACIÓN P/E, AUTORIZACIÓN TAX). Si no se quiere ese comportamiento, se rellena la hoja `RetrocesosOSF` del escenario.
- LEST: botón SMR, tabular de No Correlados, botón central del plot sobre salidas, y en torre solo fichas de LEST.
- Ficha extendida GND de salida local: comprobar el campo `cssr` (requiere el renombrado en el Excel, sección 8).
- No debe aparecer el botón VEH ni las opciones de cruce: estos escenarios no tienen `pvh`.

### Paso 3 — Secuencia de sectores y transferencias

Escenarios: **Canarias (GCXO, GCTS, GCLP)** con posición de torre pura y con aproximación; **LEST + LECO + LEVX** como ejercicio multi-Excel que usa `Add_fir`.

Criterio: las transferencias se producen exactamente donde se producían antes de la parametrización.

### Paso 4 — LEBL con alertas

- Aparecen los mapas `INCW NO-LVP`, `INCW LVP` e `INCW ALIN`.
- Tras pulsar EJECUTAR en USO PISTAS, un avión que rueda hacia la pista sin autorización genera WNG/VIO sobre la etiqueta, alitas W/V en la ficha OSF y líneas entre los pares en conflicto.
- Clic izquierdo sobre el texto de la alerta la asume y deja de parpadear **en todas las posiciones**; clic derecho abre la ventana del móvil; el triángulo abre la tabular de alertas.
- Reiniciar el ejercicio y comprobar que las alertas vuelven a salir.
- Una pista sin operación asignada debe quedar como NO EN USO.

### Paso 5 — Vehículos PVH y cruce/entrada a pista (LEBL, posición GND)

- Botón VEH: crear un PVH produce ficha azul y etiqueta con fase y anotaciones.
- Entrada a pista: SOLICITUD ENT, elegir cabecera (ENR), PISTA ENTRADA, ENT, anotación RWY LIBRE (LIB), AUTORIZACIÓN TAX, con REVOCAR en cada paso.
- Cruce sobre un avión rodando: SOLICITUD CRU, cabecera, CRR, CRU, LIB, TAX. REVOCAR en CRR devuelve a TAX.
- Editar anotaciones del vehículo no debe cambiar su fase.
- TERMINAR PVH y ELIMINAR PVH.
- Con alertas activas: comprobar CMAC y CATC de cruce y entrada (CRU_NA, ENT_NA) con vehículos.

### Paso 6 — LEPA

LEPA trae las hojas INCW, CMAC y CATC sin haberlas pedido, de modo que **las alertas se le activan solas**. Hay que decidir si se quieren; si no, añadir la fila `alertas | 0` en su hoja `Escenario`. Además, validar la tabular SOB y una ventana OSF por cada sector LCL.

### Paso 7 — Rendimiento y empaquetado

- Ejercicio largo con mucho tráfico y la fila `refresco_aire | 3`: los móviles en tierra se mueven cada segundo y los del aire cada tres.
- Pseudopiloto: arrastrar un punto de ruta con el botón central dejando que el avión lo rebase; el punto no debe perderse ni quedar línea amarilla en pantalla.
- OSF: escribir en un campo libre mientras llegan fichas nuevas; el campo no debe cerrarse ni moverse.
- `python GAMMA.py` desde otra carpeta; Editor recibiendo un informe de piloto; `GAMMA_Start.py` sin red debe arrancar la versión local.

---

## 7. Parámetros de escenario

La regla de fondo no cambia: **si no se toca ningún Excel, cada escenario se comporta como antes**. Los valores por defecto viven en un solo sitio, `lib/FIR.py`, funciones `_default_params()`, `_default_bahia_fijos()` y la lista `_DEFAULT_SECTOR_SEQ_RULES`. Al cargar, el log escribe la línea `Parametros de escenario <nombre>: {...}` con los valores efectivos: es la forma de comprobar que lo que se ha puesto en el Excel se ha leído.

### 7.1 Claves que todo escenario necesita (hoja `Escenario`)

Son las de siempre, no cambian con la unificación. Columna A = clave, columna B = valor.

| Clave | Columnas | Qué es |
|---|---|---|
| `aeropuerto` | B | Código OACI. Una fila por aeródromo |
| `pistas` | B | Pistas separadas por comas |
| `elevaciones` | B | Elevación del campo, en pies |
| `field_up` | B | Orientación de la vista FIELD |
| `dec_magnetica` | B | Declinación magnética |
| `puertas` | B | Puertas de entrada al TMA, separadas por comas |
| `hp` | B = pista, C = lista | Holding points de esa pista |
| `cob_radar_inf` | B | Cobertura radar inferior |

Además, las celdas `C2` a `F2` de esa hoja llevan el origen de coordenadas (`x0`, `y0`, `Cx0`, `Cy0`).

### 7.2 Hojas del libro

**Obligatorias:** `Escenario`, `Sector`, `SACTA`, `Procedimientos`, `Stands`, `Rodaje`, `Puntos rodaje`, `Lado aire`, `Lado tierra`, `Linea costa`, `LLZ`, `Esperas`.

**Opcionales:** `OSF`, `OSF_Layout`, `Velocidades`, `RetrocesosOSF`, `BahiaFijos`, `SectorSequence`, y las trece hojas de alertas `INCW*`, `CMAC*`, `CATC*`.

Aviso sobre dos de ellas: si el libro trae `SectorSequence` o `BahiaFijos`, **sus filas sustituyen por completo** a las reglas por defecto, no se suman a ellas. Para añadir una regla a un escenario que hoy usa los valores por defecto hay que copiar primero las que le afecten.

### 7.3 Velocidades y motor de vuelo

| Clave | Por defecto | Notas |
|---|---|---|
| `ifr_taxi_ias` (sinónimo `taxi_ias`) | 15.0 | Velocidad de rodaje IFR. Nunca se escribe a mano en el código: se usa `Aircraft.get_taxi_ias(fir)` |
| `vfr_taxi_ias` | la de IFR | Velocidad de rodaje VFR |
| `ret_ias` | 4.0 | Velocidad de retroceso |
| `auto_map` | 0, desactivada | Frustrada automática al llegar alto al umbral |
| `auto_map_alt` | 200 | Pies por encima de la senda que disparan la frustrada automática |
| `app_max_rod` | 0, sin límite | Límite del régimen de descenso en la senda, en pies por minuto |
| `decel_aterrizaje` | `*` 7, LESO 8, LEBL 4 | Por aeródromo, columna C en kt/s |
| `acel_despegue` | `*` 5, GEML 9, LESO 8 | Por aeródromo, columna C en kt/s |

`auto_map`, `auto_map_alt` y `app_max_rod` se añadieron el 30 de octubre y **todavía no figuran** en `PARAMETROS_ESCENARIO.md`; hay que documentarlas allí.

Las claves `vel_APP` y `vel_1MN` (perfil de velocidad en aproximación, con columna aparte para la estela L) existen en `C:\GAMMA` pero **aún no en GAMMA_GLOBAL**: entran con el porte del punto 2 de la sección 4.

### 7.4 Parámetros de la unificación

Todos son opcionales y su valor por defecto reproduce el comportamiento anterior del escenario.

| Grupo | Claves |
|---|---|
| Radar y tabulares | `stca`, `separar_etiquetas`, `tabulares_aux`, `tabulares_aux_actualizar`, `prevdesp_actualizar_ficha`, `sob_tabular`, `smr_ad`, `orientaciones`, `min_alt_visible` (por sector), `osf_lcl_por_sector`, `refresco_aire` |
| Pseudopiloto | `pp_arrastre_pantalla`, `pp_asumir_arranca`, `pp_asumir_rodaje_salvo` |
| Planes de vuelo y fichas | `preimpresion_arr`, `preimpresion_dep`, `ads_sin_fichas_fijo`, `tfl_dep_local`, `tfl_defecto`, `tfl_fijo` (por fijo) |
| Bahía de fichas de papel | `bahia_torre_ads`, `alias_ads`, `ficha_borde_salida_ads`, `ficha_freq_teclado`, `ficha_pistas_config` |
| Ventana USO PISTAS | `uso_pistas`, `mapas_pista_cerrada` |
| Editor | `editor_mapas_reducidos` |
| Alertas | `alertas` |
| Vehículos | `pvh` |
| Zonas OSF | `zonasOSF`, o `zonesOSF` (ambas se aceptan) |

Notas de uso:

- `alertas` solo tiene efecto si el libro trae la hoja `INCWareaIncur` con zonas del aeródromo. Sin esa hoja no hay alertas, valga lo que valga la clave.
- `pvh` viene activo únicamente en LEBL. Para habilitar vehículos en otro escenario OSF basta la fila `pvh | 1`.
- El parámetro `ficha_formato_lemd` **ya no existe**: se eliminó el 24 de noviembre al retirar el formato de ficha de Barajas, y `alias_ads` pasó a tener valor por defecto vacío.

### 7.5 Formato de los valores

- **Sí/No**: `1` o `0`, y también `SI` o `NO`.
- **Lista**: valores separados por comas en la columna B, por ejemplo `NORTH,FIELD`.
- **Por elemento**: una fila por elemento, con la columna B indicando aeródromo, sector, fijo o pista, y la columna C el valor. Una fila con la columna C vacía elimina el valor por defecto de ese elemento. En las claves por aeródromo, un `*` en la columna B es el valor general.

---

## 8. Modificaciones pendientes en los Excel

Sigue abierta la lista de `docs/MODIFICACIONES_EXCEL.md`. Lo relevante ahora:

| Prioridad | Escenario | Hoja | Qué hacer | Por qué |
|---|---|---|---|---|
| **Obligatorio** | LEST | `OSF_Layout` | Renombrar el campo `csrr` por `cssr` | Con el nombre antiguo el campo no se pinta en la ficha extendida GND de salida local |
| Decisión | LEPA | `Escenario` | Fila `alertas` \| `0` | Su Excel trae las hojas de alertas y se activarían solas |
| Decisión | LEST | `Escenario` | Filas `ficha_borde_salida_ads` \| `LPPR` y `ficha_freq_teclado` \| `1` | Estaban pensadas para LECG pero nunca llegaron a aplicarse por un nombre de escenario que no existe |
| Opcional | LEBL | `Escenario` | Fila `ifr_taxi_ias` \| `20` | La versión de LEBL sugería 20 kt. Ojo: también cambia la velocidad de rodaje automática del motor |
| Opcional | LEPA, LEMD | `Escenario` | Fila `pvh` \| `1` | Activar vehículos con plan de vehículo |
| Opcional | Escenarios OSF | `RetrocesosOSF` | Una fila por stand | Decidir el retroceso stand a stand en lugar de la regla general |
| Opcional | Ejercicios largos | `Escenario` | Fila `refresco_aire` \| `3` | Aligerar el refresco del radar con mucho tráfico |

---

## 9. Riesgos y observaciones

**Divergencia entre árboles.** Es el riesgo vivo más serio. Mientras `C:\GAMMA` siga recibiendo arreglos que no se replican, la versión unificada acumula regresiones respecto a una versión que ya está en producción. Conviene fijar una regla: todo arreglo nuevo entra primero en GAMMA_GLOBAL, o se replica el mismo día.

**Documentación desfasada.** La sección de estado de `ANALISIS_UNIFICACION.md` lleva congelada desde el 5 de octubre, mientras que `cambios.md` sí está al día. Tres claves de escenario (`auto_map`, `auto_map_alt`, `app_max_rod`) no están en la guía de parámetros, y la sincronización de `bada.txt` y `Modelos_avo.txt` no está anotada en el registro de cambios.

**Restauración de mapas.** Los `KeyError` de `b_show_hide_localmaps` indican que la configuración guardada puede referirse a mapas que el escenario ya no tiene. No es grave, pero es ruido que enmascara errores reales en el log.

**Escenarios fuera de alcance.** `LECM` usa un formato antiguo, sin hojas `Sector`, `LLZ` ni `Esperas` ni fila `aeropuerto`, y queda fuera de la unificación salvo decisión en contra.

**Hardcodes que quedan a propósito.** En `Aircraft.get_rot()` se mantiene el giro a 9 grados por segundo de los ATR salvo en GCXO, GCTS, LEST, LEBB y LEMG (decisión 2 de la unificación: se deja sin parametrizar).

---

## 10. Orden de trabajo propuesto

1. **Portar desde `C:\GAMMA`** los cuatro arreglos de código de la sección 4 (filtros de visibilidad de la UCS, perfil de velocidad en aproximación, puntos sintéticos únicos y relleno del mapa de sector).
2. **Poner al día la documentación**: sección de estado de `ANALISIS_UNIFICACION.md`, entrada en `cambios.md` por la sincronización de los datos BADA, y las tres claves que faltan en `PARAMETROS_ESCENARIO.md`.
3. **Corregir el Excel de LEST** (`csrr` por `cssr`), que es la única modificación obligatoria.
4. **Empezar las pruebas por el paso 4**, LEBL con alertas: es el bloque más grande, el más nuevo y el menos ejercitado.
5. **Cerrar las decisiones abiertas** sobre LEPA (alertas sí o no) y sobre el retroceso por stand en los escenarios de Canarias.
