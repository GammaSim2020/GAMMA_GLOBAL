# !/usr/bin/env python
# -*- coding: iso8859-15 -*-
"""Convierte una ficha de la ATC Performance Database en una seccion de atc_pfdb.txt.

La ficha es lo que se ve en
  https://learningzone.eurocontrol.int/ilp/customs/ATCPFDB/details.aspx?ICAO=XXXX
seleccionando la tabla de la pagina y copiandola tal cual a un fichero de texto.

Uso:
    python pfdb_import.py A20N ficha.txt >> atc_pfdb.txt
    python pfdb_import.py A20N < ficha.txt

Varias fichas de una vez, en ficheros distintos:
    python pfdb_import.py A20N a20n.txt B77W b77w.txt --anadir atc_pfdb.txt

CUIDADO con '>>' en PowerShell: escribe en UTF-16 y deja el fichero ilegible
para el simulador, que entonces vuela solo con BADA. Por eso esta '--anadir',
que escribe el fichero el propio script y ademas avisa si el tipo ya estaba.

O varias pegadas en el mismo fichero, separandolas con una marca por ficha:
    ### A20N
    (ficha pegada)
    ### B77W
    (ficha pegada)

    python pfdb_import.py varias.txt --anadir atc_pfdb.txt

Si se mezclan dos fichas en el mismo texto SIN marca, el script lo detecta y
aborta: antes se quedaba con los datos de la ultima y los escribia bajo el
tipo que se le hubiera pedido, sin avisar.

Si falla cualquier ficha no se escribe NADA, porque la salida se suele
redirigir con >> sobre atc_pfdb.txt y media tanda dentro es peor que ninguna.

Lo que salga hay que revisarlo antes de pegarlo: si la pagina cambia de formato
algun campo saldra vacio, y un campo vacio simplemente no se usa (ese tramo
sigue volandose con BADA).
"""

import os
import re
import sys

# (regex de la cabecera de seccion, {etiqueta: clave})
# El orden importa: 'initial climb' y 'mach climb' se comprueban antes que 'climb'.
SECTIONS = [
    (r'^take.?off',            {'V2': 'v2', 'DISTANCE': 'takeoff_dist', 'WTC': 'wtc',
                                'RECAT-EU': 'recat', 'MTOW': 'mtow'}),
    (r'^initial climb',        {'IAS': 'initial_climb_ias', 'ROC': 'initial_climb_roc'}),
    (r'^mach climb',           {'MACH': 'mach_climb', 'ROC': 'mach_climb_roc'}),
    (r'^climb.*fl ?150',       {'IAS': 'climb150_ias', 'ROC': 'climb150_roc'}),
    (r'^climb.*fl ?240',       {'IAS': 'climb240_ias', 'ROC': 'climb240_roc'}),
    (r'^cruise',               {'TAS': 'cruise_tas', 'MACH': 'cruise_mach',
                                'CEILING': 'ceiling', 'RANGE': 'range'}),
    (r'^initial descent',      {'MACH': 'initial_descent_mach', 'ROD': 'initial_descent_rod'}),
    (r'^descent',              {'IAS': 'descent_ias', 'ROD': 'descent_rod'}),
    (r'^approach',             {'IAS': 'approach_ias', 'ROD': 'approach_rod', 'MCS': 'mcs'}),
    (r'^landing',              {'VAT': 'vat', 'DISTANCE': 'landing_dist', 'APC': 'apc'}),
]

# Orden en el que se escribe la seccion, con el comentario de cada bloque
LAYOUT = [
    ('# Take-off', ['v2', 'takeoff_dist', 'wtc', 'recat', 'mtow']),
    ('# Initial climb (to 5000ft)', ['initial_climb_ias', 'initial_climb_roc']),
    ('# Climb (to FL150)', ['climb150_ias', 'climb150_roc']),
    ('# Climb (to FL240)', ['climb240_ias', 'climb240_roc']),
    ('# MACH climb', ['mach_climb', 'mach_climb_roc']),
    ('# Cruise', ['cruise_tas', 'cruise_mach', 'ceiling', 'range']),
    ('# Initial Descent (to FL240)', ['initial_descent_mach', 'initial_descent_rod']),
    ('# Descent (to FL100)', ['descent_ias', 'descent_rod']),
    ('# Approach', ['approach_ias', 'approach_rod', 'mcs']),
    ('# Landing', ['vat', 'landing_dist', 'apc']),
]

TEXT_KEYS = ('wtc', 'recat', 'apc')

# Marca que separa fichas dentro de un mismo fichero: '### A20N'
MARCA = re.compile(r'^\s*#{2,}\s*([A-Za-z0-9]{2,4})\s*$')


# Fichero de tipos del simulador. Importar la ficha de un tipo que no este
# aqui no sirve de nada: el avion no se puede ni crear.
ACFT_FILE = 'Modelos_avo.txt'


def tipos_conocidos():
    """Tipos que el simulador sabe crear, o None si no se encuentra el fichero."""
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), ACFT_FILE)
    if not os.path.exists(ruta):
        return None
    tipos = set()
    for line in open(ruta):
        m = re.match(r'^([A-Z0-9]{2,4}):', line.strip())
        if m:
            tipos.add(m.group(1).upper())
    return tipos or None


class FichasMezcladas(Exception):
    """Dos fichas en el mismo texto sin marca que las separe."""


def partir_fichas(text, icao_defecto=None):
    """Parte el texto en [(icao, trozo)] usando las marcas '### TIPO'.

    Sin marcas, todo el texto es una sola ficha y el tipo es el que venga de
    la linea de ordenes.
    """
    fichas = []
    actual = icao_defecto
    buf = []
    for line in text.splitlines():
        m = MARCA.match(line)
        if m:
            if buf:
                fichas.append((actual, '\n'.join(buf)))
                buf = []
            actual = m.group(1).upper()
            continue
        buf.append(line)
    if buf:
        fichas.append((actual, '\n'.join(buf)))
    return [(i, t) for (i, t) in fichas if t.strip()]


def _section_of(line):
    low = line.strip().lower()
    for pattern, labels in SECTIONS:
        if re.match(pattern, low):
            return labels
    return None


def parse(text):
    """Devuelve {clave: valor} a partir del texto copiado de la pagina."""
    out = {}
    labels = None
    for line in text.splitlines():
        line = line.strip()
        if line == '':
            continue
        new = _section_of(line)
        if new is not None:
            labels = new
            # Las cabeceras no llevan valor, salvo que la copia junte
            # cabecera y primer dato en la misma linea.
            continue
        if labels is None:
            continue
        # "V2 (IAS) 145 kts" -> etiqueta "V2 (IAS)", valor "145 kts"
        m = re.match(r'([A-Za-z0-9\-]+(?:\s*\([^)]*\))?)\s+(.*)$', line)
        if not m:
            continue
        label = re.sub(r'\s*\(.*\)', '', m.group(1)).strip().upper()
        rest = m.group(2).strip()
        key = labels.get(label)
        if key is None:
            continue
        if key in TEXT_KEYS:
            valor = re.sub(r'\s+', ' ', rest)
        else:
            # "FL 390" -> 390 ; "79000 kg" -> 79000 ; "0.78" -> 0.78
            n = re.search(r'(\d+(?:\.\d+)?)', rest.replace('FL', ' '))
            if n is None:
                continue
            valor = n.group(1)
        # Red de seguridad: un valor que ya estaba y cambia solo puede venir de
        # una segunda ficha pegada detras. Antes ganaba la ultima en silencio.
        if key in out and out[key] != valor:
            raise FichasMezcladas(
                "'%s' vale %s y mas abajo %s. Parece que hay mas de una ficha "
                "en el mismo texto: separalas con una linea '### TIPO' delante "
                "de cada una, o pasalas en ficheros distintos."
                % (key, out[key], valor))
        out[key] = valor
    return out


def render(icao, data):
    lines = ['[%s]' % icao.upper()]
    for comment, keys in LAYOUT:
        block = [(k, data[k]) for k in keys if k in data]
        if not block:
            continue
        lines.append(comment)
        for k, value in block:
            lines.append('%s = %s' % (k, value))
    return '\n'.join(lines) + '\n'


def _trabajos(args):
    """Convierte los argumentos en [(icao_por_defecto, texto)].

    - sin argumentos:            la entrada estandar, con marcas dentro
    - un argumento:              TIPO y la entrada estandar, o un fichero con marcas
    - argumentos por parejas:    TIPO fichero [TIPO fichero ...]
    """
    if not args:
        return [(None, sys.stdin.read())]
    if len(args) == 1:
        if os.path.exists(args[0]):
            return [(None, open(args[0]).read())]   # fichero con marcas dentro
        return [(args[0], sys.stdin.read())]        # TIPO y entrada estandar
    if len(args) % 2:
        raise ValueError('los argumentos van por parejas: TIPO fichero '
                         '[TIPO fichero ...]')
    return [(args[i], open(args[i + 1]).read()) for i in range(0, len(args), 2)]


def secciones_de(ruta):
    """Tipos que ya tiene el fichero de destino. None si no existe."""
    if not os.path.exists(ruta):
        return None
    datos = open(ruta, 'rb').read()
    if '\x00' in datos:
        raise ValueError("%s tiene bytes nulos: esta en UTF-16 y el simulador "
                         "no puede leerlo. Conviertelo a texto plano antes de "
                         "anadirle nada." % ruta)
    return set(re.findall(r'(?m)^\s*\[([^\]]+)\]', datos))


def main():
    args = sys.argv[1:]
    destino = None
    for opcion in ('--anadir', '-o'):
        if opcion in args:
            i = args.index(opcion)
            if i + 1 >= len(args):
                print >> sys.stderr, 'ERROR: %s necesita el fichero de destino.' % opcion
                return 2
            destino = args[i + 1]
            args = args[:i] + args[i + 2:]
    if args and args[0] in ('-h', '--help'):
        print __doc__
        return 0
    try:
        trabajos = _trabajos(args)
    except (ValueError, IOError), e:
        print >> sys.stderr, 'ERROR: %s' % e
        return 2

    fichas = []
    for (icao, text) in trabajos:
        fichas.extend(partir_fichas(text, icao))
    if not fichas:
        print >> sys.stderr, 'ERROR: no hay ninguna ficha que leer.'
        return 2

    expected = [k for _, keys in LAYOUT for k in keys]
    conocidos = tipos_conocidos()
    try:
        ya_estan = secciones_de(destino) if destino else None
    except ValueError, e:
        print >> sys.stderr, 'ERROR: %s' % e
        return 2
    salida = []
    errores = 0
    vistos = {}
    for (icao, trozo) in fichas:
        if icao is None:
            print >> sys.stderr, ('ERROR: hay una ficha sin tipo. Ponle delante '
                                  'una linea "### TIPO", o pasa el tipo como '
                                  'primer argumento.')
            errores += 1
            continue
        icao = icao.upper()
        if icao in vistos:
            print >> sys.stderr, ('ERROR: %s aparece dos veces en la misma tanda.'
                                  % icao)
            errores += 1
            continue
        vistos[icao] = True
        if ya_estan is not None and icao in ya_estan:
            # ConfigParser funde las secciones repetidas en silencio y gana la
            # ultima, asi que esto no se puede dejar pasar.
            print >> sys.stderr, ('ERROR: %s ya esta en %s. Quita la seccion '
                                  'vieja antes de volver a importarlo.'
                                  % (icao, destino))
            errores += 1
            continue
        try:
            data = parse(trozo)
        except FichasMezcladas, e:
            print >> sys.stderr, 'ERROR %s: %s' % (icao, e)
            errores += 1
            continue
        if conocidos is not None and icao not in conocidos:
            # Solo aviso: la ficha se escribe igual, pero sin entrada en
            # Modelos_avo.txt el simulador no puede crear ese avion.
            print >> sys.stderr, ('AVISO %s: no esta en %s, asi que el simulador '
                                  'todavia no puede volarlo.' % (icao, ACFT_FILE))
        missing = [k for k in expected if k not in data]
        if missing:
            print >> sys.stderr, 'AVISO %s: sin leer -> %s' % (icao, ', '.join(missing))
        salida.append(render(icao, data))

    if errores:
        # Todo o nada: media tanda dentro de atc_pfdb.txt es peor que ninguna.
        print >> sys.stderr, ('No se escribe nada: %d ficha(s) con error de %d.'
                              % (errores, len(fichas)))
        return 1
    texto = ''.join(salida)
    if destino:
        # Lo escribe el script, en texto plano. Con '>>' desde PowerShell
        # saldria en UTF-16 y el simulador no podria leerlo.
        f = open(destino, 'ab')
        try:
            if os.path.getsize(destino) > 0:
                f.write('\n')
            f.write(texto)
        finally:
            f.close()
        print >> sys.stderr, ('Anadidos %d tipo(s) a %s: %s'
                              % (len(salida), destino, ', '.join(sorted(vistos))))
    else:
        sys.stdout.write(texto)
    return 0


if __name__ == '__main__':
    sys.exit(main())
