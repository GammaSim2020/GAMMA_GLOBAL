# Hoja `Escenario` — referencia completa

Todo lo que se puede configurar desde la hoja **`Escenario`** del Excel de escenario, con el tipo
de dato que espera cada clave. Es la referencia del formato; el *para qué sirve* de las claves de
la unificación está desarrollado en [`PARAMETROS_ESCENARIO.md`](PARAMETROS_ESCENARIO.md).

Alcance: **solo la hoja `Escenario`**. Las demás hojas (`OSF`, `OSF_Layout`, `Velocidades`,
`RetrocesosOSF`, `BahiaFijos`, `SectorSequence`, `INCW*`, `CMAC*`, `CATC*`...) quedan fuera.

Código que lo lee: `lib/FIR.py`, clase `ESCENARIO.__init__()` (bucle sobre las filas de la hoja),
`_apply_param_rows()` y `_default_params()`.

---

## 1. Cómo se lee la hoja

- La hoja se recorre **fila a fila**: la **columna A es la clave** y las columnas B, C, D, E el valor.
- **El orden de las filas no importa** y puede haber filas vacías o filas con claves desconocidas:
  lo que no se reconoce **se ignora en silencio**.
- Las **celdas C2, D2, E2 y F2** son una excepción: no llevan clave en A y se leen por posición
  (ver §2.1).
- Si una clave **no aparece**, se usa su valor por defecto. Los Excel que ya existen siguen
  funcionando igual sin tocar nada.
- Al cargar el escenario, `GAMMA.log` escribe `Parametros de escenario <nombre>: {...}` con los
  valores efectivos de las claves de la §4. Es la forma de comprobar que el Excel se ha leído bien.
- Un valor mal escrito **no impide cargar el escenario**: se registra el error en el log y esa fila
  se descarta.

### Mayúsculas y espacios en la clave (columna A)

Tres grupos, según cómo compara el código. Es la causa más habitual de que una fila "no haga nada":

| Grupo | Claves | Regla |
|---|---|---|
| Comparación **exacta** | `aeropuerto`, `pistas`, `elevaciones`, `field_up`, `dec_magnetica`, `puertas`, `hp`, `cob_radar_inf`, `taxi_ias`, `ifr_taxi_ias`, `vfr_taxi_ias`, `ret_ias`, `auto_map`, `auto_map_alt`, `app_max_rod`, `zonasOSF`, `zonesOSF` | Tal cual, **respetando mayúsculas y sin espacios** delante ni detrás |
| Sin distinguir mayúsculas | `vel_APP`, `vel_1MN`, `obs` (o `obstaculo`) | Da igual la grafía; se quitan los espacios |
| Claves de parámetro (§4) | Las 34 de `_PARAM_KEYS` | Se quitan los espacios, pero **van en minúsculas** tal como se listan |

### Filas repetidas

| Comportamiento | Claves |
|---|---|
| **Se acumulan** (una fila por elemento) | `aeropuerto`, `pistas`, `puertas`, `obs`, y las claves *Por elemento* de la §4 |
| **Gana la primera** | `hp`, `zonasOSF` (por pista / por bahía) |
| **Gana la última** | Todas las demás |

---

## 2. Tipos de dato

| Tipo | Cómo se escribe | Detalle |
|---|---|---|
| **Sí/No** | `1` o `0` en la columna B | También valen `SI`, `S`, `TRUE`, `YES`, `Y`, `ON`, `X` (en cualquier grafía) y cualquier número distinto de cero. Celda vacía = No |
| **Número** | Número en la columna B | Se lee como decimal. La unidad va indicada en cada clave |
| **Texto** | Texto en la columna B | Se pasa a MAYÚSCULAS y se le quitan los espacios |
| **Lista** | Valores separados por comas en la columna B: `NORTH,FIELD` | Se pasan a MAYÚSCULAS. Celda vacía = lista vacía |
| **Por elemento** | Una fila por elemento: **B = elemento** (aeródromo, sector, fijo, pista...), **C = valor** | `*` (o `TODOS` / `ALL`) en B es el valor general. **Columna C vacía = borra** el valor por defecto de ese elemento |
| **Multicolumna** | Claves con formato propio: `hp`, `zonasOSF`, `vel_APP`, `vel_1MN`, `obs` | Ver la ficha de cada una |

### 2.1 Celdas fijas C2:F2 — referencia geográfica

No llevan clave en la columna A; se leen por posición y **son obligatorias**: sin ellas el escenario
no se dibuja en su sitio.

| Celda | Contenido | Tipo |
|---|---|---|
| `C2` | Longitud del punto de referencia | Número (grados) |
| `D2` | Latitud del punto de referencia | Número (grados) |
| `E2` | Escala longitud → NM en esa latitud | Número |
| `F2` | Escala latitud → NM (1 minuto de arco = 1 NM) | Número |

---

## 3. Claves de estructura del aeródromo

| Clave | Tipo | Columnas | Unidad / valores | Por defecto |
|---|---|---|---|---|
| `aeropuerto` | Texto | B | Indicativo OACI (`LEST`). **Una fila por aeródromo**; el primero es el principal | Ninguno |
| `pistas` | Lista | B | `06L,24R`. Varias filas se acumulan | Ninguna |
| `elevaciones` | Número | B | **Cientos de pies** (`3.7` = 370 ft). Se aplica a todos los aeródromos del Excel | 0 |
| `field_up` | Número | B | Grados; giro de la imagen en la vista FIELD (radar de superficie) | 0 |
| `dec_magnetica` | Número | B | Grados de declinación magnética | 0 |
| `puertas` | Lista | B | Puertas de entrada/salida del espacio aéreo | Ninguna |
| `hp` | Multicolumna | **B = pista**, C = lista de puntos de espera separados por comas | Una fila por pista; si se repite la pista **manda la primera** | Ninguno |
| `cob_radar_inf` | Número | B | Nivel de vuelo (cientos de pies) por debajo del cual la traza **no se ve** en el radar. `0` = sin límite inferior | 0 |

---

## 4. Claves de comportamiento

Las 34 claves de `_PARAM_KEYS`. Se listan aquí con su tipo; el detalle de qué hace cada una, con
ejemplos y los valores por defecto por escenario, está en
[`PARAMETROS_ESCENARIO.md`](PARAMETROS_ESCENARIO.md) §1.

### 4.1 Sí/No (14)

| Clave | Qué activa | Por defecto |
|---|---|---|
| `stca` | Alertas STCA | Sí (no en LEMD/LEBL) |
| `separar_etiquetas` | Separación automática de etiquetas | Sí (no en LEMD/LEBL) |
| `tabulares_aux` | Tabulares COOR / PREACT / ACT | Sí (no en LEMD/LEBL) |
| `tabulares_aux_actualizar` | Actualización de esas tabulares | Sí (no en LEMD) |
| `prevdesp_actualizar_ficha` | PrevDesp recibe cada ficha actualizada | Sí (no en LEMD/LEBL) |
| `sob_tabular` | Tabular SOB | Solo si el escenario tiene LEPA |
| `osf_lcl_por_sector` | Una ventana OSF por cada sector LCL | Solo LEPA |
| `pp_arrastre_pantalla` | Pseudopiloto: arrastrar la imagen con el botón 1 | Sí (no en LEMD) |
| `pp_asumir_arranca` | Al asumir un vuelo en PREPARING pasa a S/U | Solo LEMD/LEBL |
| `ficha_freq_teclado` | Teclado en el campo frecuencia de la ficha | No |
| `editor_mapas_reducidos` | Editor sin rutas/puntos/sectores | Solo LECB |
| `alertas` | Alertas INCW/CMAC/CATC (`0` las desactiva aunque estén las hojas) | Sí |
| `pvh` | Vehículos (PVH) y cruce/entrada a pista | Solo LEBL |
| `botonera_ext` | Botonera extendida de 4 filas en vez de la simple de torre | Sí |

### 4.2 Número (5)

| Clave | Unidad | Por defecto |
|---|---|---|
| `preimpresion_arr` | Minutos de antelación de la ficha de llegada | 30 (10 en LEMD/LEBL/BarcelonaTWR) |
| `preimpresion_dep` | Minutos de antelación de la ficha de salida | 30 (2 en LEMD/LEBL/BarcelonaTWR) |
| `tfl_dep_local` | Nivel de vuelo inicial de las salidas locales | 240 |
| `tfl_defecto` | Nivel de vuelo inicial del resto | 250 |
| `refresco_aire` | Segundos entre refrescos de los móviles en vuelo. `0` = en cada ciclo | 0 |

### 4.3 Texto (1)

| Clave | Valores | Por defecto |
|---|---|---|
| `smr_ad` | Aeródromo del SMR (activa el botón SMR y la tabular de No Correlados). Vacío = sin SMR | LEST si el escenario tiene LEST |

### 4.4 Lista (7)

| Clave | Contenido | Por defecto |
|---|---|---|
| `orientaciones` | Orientaciones del botón GEOSTANDAR: `NORTH`, `FIELD`, `EAST`, `SOUTH`, `WEST` | `NORTH,FIELD` (las cinco en LEMD) |
| `pp_asumir_rodaje_salvo` | Sectores que **no** pasan a TAX al asumirlos | Vacío (`GND ES,GND EN` en LEMD) |
| `activacion_manual_ads` | Aeródromos cuyas salidas hay que **activar a mano** (simula falta de cobertura radar); afecta a las tabulares PREACT y ACT | Vacío (`LEGR` en el escenario GRANADA) |
| `ads_sin_fichas_fijo` | Aeródromos cuyas salidas locales no generan fichas de fijo | `LEAM,LEGR` |
| `bahia_torre_ads` | En torre, solo fichas de estos aeródromos. Vacío = todas | Vacío (`LEST` en LEST/LECO/LEVX) |
| `ficha_borde_salida_ads` | Borde azul de salida para estos aeródromos aunque no sean locales | Vacío |
| `uso_pistas` | Pares de pistas de la ventana USO PISTAS: `02/20,06L/24R` | Las cuatro de LEBL |

### 4.5 Por elemento (7)

Una fila por elemento: **B = elemento, C = valor**. `*` en B = valor general; **C vacía borra** el
valor por defecto de ese elemento.

| Clave | B | C | Por defecto |
|---|---|---|---|
| `decel_aterrizaje` | Aeródromo | kt/s de frenada por encima de 50 kt | `*` 7, LESO 8, LEBL 4 |
| `acel_despegue` | Aeródromo | kt/s en la carrera de despegue | `*` 5, GEML 9, LESO 8 |
| `min_alt_visible` | Sector | Cientos de pies por debajo de los cuales se ocultan las trazas | LEGR → 50 |
| `tfl_fijo` | Fijo | `local,resto` (niveles) o un único valor | PEKOP → 130,150 |
| `alias_ads` | Aeródromo | Aeródromo que se escribe en la ficha | Vacío |
| `ficha_pistas_config` | `AD CONFIG` (`LEBL WRL`) | `salidas,llegadas` (`25L,25R`) | Solo el escenario `Barcelona` |
| `mapas_pista_cerrada` | Pista | Mapas a activar al cerrarla, separados por comas | Tabla de LEBL |

---

## 5. Claves del motor de vuelo (formato propio)

| Clave | Tipo | Columnas | Unidad / valores | Por defecto |
|---|---|---|---|---|
| `ifr_taxi_ias` (o `taxi_ias`) | Número | B | kt de rodaje de los IFR | 15 |
| `vfr_taxi_ias` | Número | B | kt de rodaje de los VFR | El de `ifr_taxi_ias` |
| `ret_ias` | Número | B | kt del retroceso (pushback) | 4 |
| `auto_map` | Interruptor numérico | B | `0` = frustrada solo por orden del controlador; cualquier otro número = frustrada automática | 0 |
| `auto_map_alt` | Número | B | Pies por encima de la senda que disparan la frustrada automática | 200 |
| `app_max_rod` | Número | B | Límite del régimen de descenso en aproximación, ft/min. `0` = sin límite | 0 |
| `vel_APP` | Multicolumna | **B = estelas M/H/J, C = estela L** y helicópteros | IAS (kt) a la que tiende el avión en aproximación autorizada. `0` o fila ausente = perfil BADA de siempre | 0 |
| `vel_1MN` | Multicolumna | Igual que `vel_APP` | IAS (kt) en la última milla al umbral | 0 |

El perfil `vel_APP` / `vel_1MN` solo actúa en **velocidad estándar**: cualquier velocidad ordenada
por el controlador o el pseudopiloto manda sobre él.

---

## 6. Claves de la ventana OSF (formato propio)

### `zonasOSF` (también admite la grafía `zonesOSF`)

Número de zonas de cada bahía OSF. **B = bahía, C = número de zonas.** Una fila por bahía; si se
repite la bahía manda la primera.

```
zonasOSF | GND     | 5
zonasOSF | GND+LCL | 6
```

La bahía `CLR` **siempre tiene 4 zonas**, esté o no en el Excel. Si un puesto reúne varios roles su
ventana es combinada (`GND+LCL`, `GND+CLR`) y necesita **su propia fila**, con el `+`; si falta, esa
ventana sale con 4 zonas y queda el aviso en el log. Los nombres de bahía se normalizan
(`TWR`→`LCL`, `GMC`→`GND`, `CLD`→`CLR`).

### `obs` (también `obstaculo`) — fichas de obstáculo iniciales

Una fila por ficha; **cinco columnas**:

| Columna | Contenido | Obligatorio |
|---|---|---|
| A | `obs` | Sí |
| B | Bahía: `LCL`, `GND` o `CLR`. Vacío = todas. Una ventana combinada acepta las filas de cualquiera de sus roles | No |
| C | Zona, **empezando en 1** | Sí |
| D | Texto (se pasa a mayúsculas y se corta a 20 caracteres) | Sí |
| E | Color: `BLANCO`, `AZUL`, `ROJO`, `AMARILLO` o `#rrggbb`. Vacío = blanco | No |

```
obs | LCL | 2 | Pista04   | azul
obs | GND | 1 | WIP TWY B | #ff3333
```

Detalle completo en [`PARAMETROS_ESCENARIO.md`](PARAMETROS_ESCENARIO.md) §1.11.

---

## 7. Añadir una clave nueva

1. Declararla en `lib/FIR.py` en el grupo que corresponda: `_PARAM_BOOL`, `_PARAM_NUM`,
   `_PARAM_LIST`, `_PARAM_STR` o `_PARAM_MAP`.
2. Darle valor por defecto en `_default_params()` **reproduciendo el comportamiento actual**, para
   que los Excel existentes no cambien de conducta.
3. Leerla con `fir.param('clave', default)`. Nunca `if fir.name == 'LEMD'`.
4. Si el escenario puede traer varios Excel, comprobar `Add_fir()`.
5. El `fir` se serializa (pickle) a los clientes: el valor tiene que ser **dato plano**
   (número, texto, lista o diccionario).
6. Documentarla aquí y en `PARAMETROS_ESCENARIO.md`, y anotar en `docs/MODIFICACIONES_EXCEL.md` si
   algún Excel tiene que cambiar.
