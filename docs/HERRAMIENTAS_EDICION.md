# Herramientas de edición y verificación usadas en la unificación

Se ejecutan con `py -3` (3.14) en el equipo del usuario, desde `GAMMA_GLOBAL/lib`.

**Corrección (02-12-2026):** el equipo **sí tiene Python 2.7** (`C:\Python27\python.exe`, 2.7.14, con openpyxl 2.5.2). Para comprobar sintaxis conviene usarlo directamente (`C:\Python27\python.exe -m py_compile Fichero.py`) en vez de `check27.py`, que además ya no funciona: `lib2to3` desapareció de Python 3.13. Con el intérprete real también se puede cargar un escenario de verdad (`FIR.FIR(ruta_xlsx)`) y probar funciones sueltas sin arrancar el simulador. Guardarlas en el directorio temporal de la sesión (no en la carpeta del programa). Antes de editar, copiar los ficheros originales al mismo directorio temporal.

## patch.py — sustitución exacta de bloques (conserva CRLF y bytes iso8859-15)

Uso: `python3 patch.py Fichero.py spec.py`, donde `spec.py` define `PATCHES = [(texto_viejo, texto_nuevo), ...]`. Exige una única coincidencia por bloque. Para ficheros UTF-8 (CLAUDE.md, cambios.md) cambiar `latin-1` por `utf-8`.

```python
# -*- coding: utf-8 -*-
import sys
path, spec = sys.argv[1], sys.argv[2]
ns = {}
exec(open(spec, encoding='utf-8').read(), ns)
data = open(path, 'rb').read()
crlf = b'\r\n' in data
for i, (old, new) in enumerate(ns['PATCHES']):
    o = old.encode('latin-1'); n = new.encode('latin-1')
    if crlf:
        o = o.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        n = n.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    c = data.count(o)
    if c != 1:
        print('ERROR patch %d: %d coincidencias' % (i, c)); print(old[:200]); sys.exit(1)
    data = data.replace(o, n)
open(path + '.f3tmp', 'wb').write(data)
import os; os.replace(path + '.f3tmp', path)
print('OK', path, len(ns['PATCHES']), 'cambios')
```

## check27.py — sintaxis Python 2.7 con la gramática de lib2to3

Uso: `python3 check27.py FIR.py GTA.py ...`

```python
import sys, warnings
warnings.filterwarnings('ignore')
from lib2to3 import pygram, pytree
from lib2to3.pgen2 import driver
for p in sys.argv[1:]:
    src = open(p, 'rb').read().decode('latin-1').replace('\r\n', '\n')
    if not src.endswith('\n'): src += '\n'
    errs = []
    for g in (pygram.python_grammar, pygram.python_grammar_no_print_statement):
        try:
            driver.Driver(g, convert=pytree.convert).parse_string(src); errs = None; break
        except Exception as e:
            errs = e
    print(p, 'OK' if errs is None else 'ERROR %s' % errs)
```

## Comprobación de finales de línea (no debe haber LF sueltos)

```bash
python3 -c "import re,sys;d=open(sys.argv[1],'rb').read();print(len(re.findall(rb'(?<!\r)\n',d)))" Fichero.py
```

## Probar la lectura de parámetros sin el simulador

Se ejecuta con `exec` el trozo de `FIR.py` entre `# Normalizacion de nombres de sector` y `class ESCENARIO:` (o hasta la siguiente clase para incluir `ESCENARIO`), sustituyendo `from MathUtil import *` por `import logging` y definiendo `builtins.long = int`, `builtins.basestring = str` y `sys.modules['ConfigParser'] = configparser`. openpyxl 3.1.5 disponible en el equipo.
