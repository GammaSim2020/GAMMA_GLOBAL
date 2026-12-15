# !/usr/bin/env python
# -*- coding: iso8859-15 -*-
"""Baja fichas de la ATC Performance Database de EUROCONTROL a un Excel.

Hermano de pfdb_import.py: aquel convierte UNA ficha pegada a mano; este baja
muchas de una vez y las deja en una hoja de calculo para revisarlas.

    python pfdb_download.py                    (lee pfdb_tipos.txt)
    python pfdb_download.py --salida perf.xlsx
    python pfdb_download.py A20N B738 CRJX     (solo esos tipos)
    python pfdb_download.py --atc-pfdb          (ademas, escribe atc_pfdb.txt)
    python pfdb_download.py --atc-pfdb otro.txt (a otro fichero)

La lista de tipos esta en pfdb_tipos.txt, con una nota de donde sale cada uno.

QUE ESCRIBE --atc-pfdb
El fichero que lee el simulador, con una seccion por tipo. De lo que hubiera
alli conserva DOS cosas, porque las escribe una persona y no salen de la base:
la cabecera y la seccion [equivalences]. Lo demas se reescribe entero, asi que
no edites a mano el resultado: las correcciones van en pfdb_correcciones.txt,
con su motivo al lado, y se aplican en cada ejecucion.
Los ceros no se escriben: un 0 en la ficha quiere decir "este tramo no aplica"
(una avioneta no tiene subida a FL240), no "cero".

POR QUE UN EXCEL Y NO atc_pfdb.txt DIRECTAMENTE
La base de datos publica valores imposibles de vez en cuando: se han visto un
MCS de 1500 kt (C25A), un descenso a 400 kt IAS (C680) y una Vat de 5 kt
(EC35). Si eso entra solo en el simulador, un alumno ve un Citation a 1500 kt.
El Excel es el sitio donde una persona mira la columna REVISAR, decide, y de
ahi sale atc_pfdb.txt. No te saltes ese paso: --atc-pfdb escribe los dos de una
vez, asi que usalo solo cuando ya hayas revisado el Excel de la vuelta anterior
o sepas que la columna REVISAR sale vacia.

La columna REVISAR marca lo que no supera las comprobaciones de LIMITES, mas
la Vat que sale por encima del MCS. Que este vacia no quiere decir que el dato
sea bueno, solo que no es absurdo.

CORTESIA CON EL SERVIDOR
Una peticion por segundo (--espera lo cambia) y las paginas se guardan en
cache_pfdb/ : al repetir no se vuelve a pedir nada. Para forzar, --sin-cache.

AVISO DE EUROCONTROL, al pie de cada ficha:
    "All data presented is only indicative and should not be used
     operationally."
    "Copyright permission must be sought from EUROCONTROL."
Un simulador de entrenamiento no es uso operativo, pero lo segundo conviene
tenerlo hablado con ellos antes de bajar la base entera.
"""

import os
import re
import sys
import time
import urllib2

URL = 'https://learningzone.eurocontrol.int/ilp/customs/ATCPFDB/details.aspx?ICAO=%s'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; GAMMA-pfdb-download/1.0)'}
AQUI = os.path.dirname(os.path.abspath(__file__))
PFDB_SALIDA = 'atc_pfdb.txt'
TIPOS = os.path.join(AQUI, 'pfdb_tipos.txt')
CORRECCIONES = os.path.join(AQUI, 'pfdb_correcciones.txt')
CACHE = os.path.join(AQUI, 'cache_pfdb')

# Lo que la pagina publica, en el orden en que se ve la ficha.
# (id del span, titulo de la columna, unidad, minimo, maximo)
# El minimo y el maximo son solo para la columna REVISAR; None = no se mira.
CAMPOS = [
    ('Tipo',       'Designador',         '',       None, None),
    ('WTC',        'Estela',             '',       None, None),
    ('RECAT',      'RECAT-EU',           '',       None, None),
    ('APC',        'APC',                '',       None, None),
    ('MTOW',       'MTOW',               'kg',      300, 700000),
    ('V2',         'V2 despegue',        'kt',       50, 220),
    ('FARTO',      'Dist. despegue',     'm',       100, 6000),
    ('INVCL',      'Subida ini. IAS',    'kt',       50, 350),
    ('INROC',      'Subida ini. ROC',    'ft/min',  100, 8000),
    ('IASVCL',     'Subida IAS',         'kt',       50, 380),
    ('IASROC',     'Subida ROC FL150',   'ft/min',  100, 8000),
    ('IASROC2',    'Subida ROC FL240',   'ft/min',  100, 8000),
    ('MACHVCL',    'Subida Mach',        '',       None, None),
    ('MACHROC',    'Subida Mach ROC',    'ft/min',  100, 8000),
    ('VCSknots',   'Crucero TAS',        'kt',       60, 600),
    ('VCSmach',    'Crucero Mach',       '',       None, None),
    ('Ceiling',    'Techo',              'FL',       30, 600),
    ('Range',      'Alcance',            'NM',       50, 12000),
    ('MACHVDESC',  'Desc. ini. Mach',    '',       None, None),
    ('MACHROD',    'Desc. ini. ROD',     'ft/min',  100, 8000),
    ('IASVDESC',   'Descenso IAS',       'kt',       50, 350),
    ('IASROD',     'Descenso ROD',       'ft/min',  100, 8000),
    ('BelowVDESC', 'Aproximacion IAS',   'kt',       40, 320),
    ('BelowROD',   'Aproximacion ROD',   'ft/min',  100, 6000),
    ('MCS',        'MCS',                'kt',       40, 320),
    ('VTH',        'Vat',                'kt',       20, 200),
    ('FARLD',      'Dist. aterrizaje',   'm',       100, 5000),
]

# Como se llama cada dato de la ficha en atc_pfdb.txt, y bajo que comentario
# va. El orden es el de la ficha, que es como lo escribe pfdb_import.py.
A_PFDB = [
    ('# Take-off',                  None),
    (None,                          ('v2', 'V2')),
    (None,                          ('takeoff_dist', 'FARTO')),
    (None,                          ('wtc', 'WTC')),
    (None,                          ('recat', 'RECAT')),
    (None,                          ('mtow', 'MTOW')),
    ('# Initial climb (to 5000ft)', None),
    (None,                          ('initial_climb_ias', 'INVCL')),
    (None,                          ('initial_climb_roc', 'INROC')),
    ('# Climb (to FL150)',          None),
    (None,                          ('climb150_ias', 'IASVCL')),
    (None,                          ('climb150_roc', 'IASROC')),
    ('# Climb (to FL240)',          None),
    (None,                          ('climb240_ias', 'IASVCL')),
    (None,                          ('climb240_roc', 'IASROC2')),
    ('# MACH climb',                None),
    (None,                          ('mach_climb', 'MACHVCL')),
    (None,                          ('mach_climb_roc', 'MACHROC')),
    ('# Cruise',                    None),
    (None,                          ('cruise_tas', 'VCSknots')),
    (None,                          ('cruise_mach', 'VCSmach')),
    (None,                          ('ceiling', 'Ceiling')),
    (None,                          ('range', 'Range')),
    ('# Initial Descent (to FL240)', None),
    (None,                          ('initial_descent_mach', 'MACHVDESC')),
    (None,                          ('initial_descent_rod', 'MACHROD')),
    ('# Descent (to FL100)',        None),
    (None,                          ('descent_ias', 'IASVDESC')),
    (None,                          ('descent_rod', 'IASROD')),
    ('# Approach',                  None),
    (None,                          ('approach_ias', 'BelowVDESC')),
    (None,                          ('approach_rod', 'BelowROD')),
    (None,                          ('mcs', 'MCS')),
    ('# Landing',                   None),
    (None,                          ('vat', 'VTH')),
    (None,                          ('landing_dist', 'FARLD')),
    (None,                          ('apc', 'APC')),
]

RE_CAMPO = re.compile(r'id="ws(\w+?)Literal"[^>]*>([^<]*)<')
RE_TIPO = re.compile(r'id="MainContent_wsTypeLabel"[^>]*>([^<]*)<')
VACIOS = ('', '-', 'no data', 'No data', 'N/A')


def leer_tipos(ruta):
    """Los tipos de pfdb_tipos.txt, en orden y sin repetir."""
    tipos = []
    f = open(ruta)
    try:
        for linea in f:
            linea = linea.split('#')[0].strip()
            if not linea:
                continue
            t = linea.split()[0].upper()
            if t not in tipos:
                tipos.append(t)
    finally:
        f.close()
    return tipos


def leer_correcciones(ruta):
    """Las correcciones de pfdb_correcciones.txt: {(tipo, campo): (valor, motivo)}."""
    corr = {}
    if not os.path.exists(ruta):
        return corr
    f = open(ruta)
    try:
        for linea in f:
            linea = linea.split('#')[0].strip()
            if not linea:
                continue
            trozos = linea.split(None, 3)
            if len(trozos) < 3:
                continue
            (tipo, campo, valor) = trozos[:3]
            motivo = trozos[3].strip() if len(trozos) > 3 else ''
            corr[(tipo.upper(), campo)] = (valor, motivo)
    finally:
        f.close()
    return corr


def corregir(icao, d, corr):
    """Arregla la ficha y devuelve la lista de lo tocado, para la columna
    CORREGIDO. Primero lo que se puede deducir solo, luego lo del fichero,
    que manda sobre lo anterior."""
    hechas = []
    # El techo viene rotulado 'FL' y algunas fichas lo traen en pies. Ningun
    # tipo de la base pasa de FL600 (el mayor es el F-18, FL500), asi que por
    # encima de eso son pies sin ninguna duda.
    techo = numero(d.get('Ceiling'))
    if techo is not None and techo > 600:
        d['Ceiling'] = '%g' % (techo / 100.)
        hechas.append('Techo %g ft -> FL%g (automatico)' % (techo, techo / 100.))
    for ((tipo, campo), (valor, motivo)) in corr.items():
        if tipo != icao:
            continue
        antes = d.get(campo, '-')
        if valor == '-':
            if campo in d:
                del d[campo]
            hechas.append('%s %s -> sin dato: %s' % (campo, antes, motivo))
        elif str(antes) != str(valor):
            d[campo] = valor
            hechas.append('%s %s -> %s: %s' % (campo, antes, valor, motivo))
    return hechas


def bajar(icao, espera=1.0, usar_cache=True):
    """El HTML de la ficha. Lo guarda en cache_pfdb/ para no volver a pedirlo."""
    if usar_cache:
        if not os.path.isdir(CACHE):
            os.makedirs(CACHE)
        guardado = os.path.join(CACHE, '%s.html' % icao)
        if os.path.exists(guardado):
            f = open(guardado, 'rb')
            try:
                return f.read(), True
            finally:
                f.close()
    pet = urllib2.Request(URL % icao, headers=UA)
    html = urllib2.urlopen(pet, timeout=60).read()
    if usar_cache:
        f = open(os.path.join(CACHE, '%s.html' % icao), 'wb')
        try:
            f.write(html)
        finally:
            f.close()
    time.sleep(espera)
    return html, False


def campos(html):
    """Los valores de la ficha, por el id de su span."""
    d = {}
    for (nombre, valor) in RE_CAMPO.findall(html):
        v = valor.strip().replace('&nbsp;', ' ').strip()
        if v not in VACIOS:
            d[nombre] = v
    m = RE_TIPO.search(html)
    if m and m.group(1).strip() not in VACIOS:
        # Designador OACI: 1a letra la clase (L avion terrestre, H helicoptero,
        # G autogiro, T convertiplano, A anfibio, S hidro), 2a el numero de
        # motores y 3a el tipo (J reactor, T turbohelice, P piston, E electrico).
        d['Tipo'] = m.group(1).strip()
    return d


def categoria(d):
    """'rotor', 'ligera' o 'transporte'. Las reglas de REVISAR no son las
    mismas: un helicoptero se para en el aire y no tiene configuracion limpia,
    y una avioneta no llega a los niveles altos, asi que ahi el 0 de la ficha
    quiere decir 'no aplica' y no 'dato malo'."""
    des = str(d.get('Tipo', ''))
    if des[:1] in ('H', 'G', 'T'):
        return 'rotor'
    if des[2:3] in ('P', 'E') or (numero(d.get('VCSknots')) or 999) < 250:
        return 'ligera'
    return 'transporte'


def numero(v):
    """El valor como numero, o None si no lo es."""
    try:
        return float(str(v).replace(',', '.').split()[0])
    except (ValueError, IndexError, AttributeError):
        return None


# Ojo con los dos regimenes de subida: en la ficha 'IASROC' es el tramo hasta
# FL150 e 'IASROC2' el de FL150 a FL240, no al reves.
# Campos que en un helicoptero o en una avioneta no significan nada, y que
# la base rellena con 0: no son errores.
NO_APLICA = {
    'rotor': ('FARTO', 'FARLD', 'MCS', 'IASROC2', 'IASROC', 'MACHROC',
              'MACHVCL', 'MACHVDESC', 'MACHROD', 'VCSmach'),
    'ligera': ('IASROC2', 'IASROC', 'MACHROC', 'MACHVCL', 'MACHVDESC',
               'MACHROD', 'VCSmach', 'MCS'),
    'transporte': (),
}
# Margen de la categoria sobre los limites de CAMPOS (multiplica el maximo).
HOLGURA = {'rotor': 1.0, 'ligera': 1.0, 'transporte': 5.0}
# Limites propios de la categoria, que sustituyen a los de CAMPOS.
# Un helicoptero se queda parado en el aire: su velocidad de umbral puede ser
# de 5 o 15 kt y no es un error (EC135, NH90, R44). GAMMA ya los trata aparte,
# por HELI_WVC en Aircraft.py.
PROPIOS = {'rotor': {'VTH': (0, 120), 'BelowVDESC': (0, 200), 'IASVDESC': (0, 220)}}


def revisar(d):
    """Lo que no cuadra en la ficha, para la columna REVISAR.

    Las reglas van por categoria. Con las de un avion de linea saltaban trece
    fichas y solo tres eran datos malos de verdad: un F-18 sube a 30000 ft/min
    y eso es correcto, y el 0 de una avioneta en la subida a FL150 quiere decir
    que no llega, no que falte el dato.
    """
    avisos = []
    cat = categoria(d)
    nap = NO_APLICA[cat]
    for (ident, titulo, unidad, lo, hi) in CAMPOS:
        if ident not in d or lo is None or ident in nap:
            continue
        n = numero(d[ident])
        if n is None:
            avisos.append('%s no es un numero' % titulo)
            continue
        if n == 0:
            continue          # la base escribe 0 donde no hay dato
        (blo, bhi) = PROPIOS.get(cat, {}).get(ident, (lo, hi))
        tope = bhi * HOLGURA[cat] if unidad == 'ft/min' else bhi
        if ident == 'Ceiling':
            continue          # lo mira la comprobacion de abajo, con su motivo
        if n < blo or n > tope:
            avisos.append('%s=%s fuera de %g-%g' % (titulo, d[ident], blo, tope))
    # El techo viene rotulado 'FL' pero en algunas fichas trae pies (A109: 19600)
    techo = numero(d.get('Ceiling'))
    if techo is not None and techo > 600:
        avisos.append('Techo=%g rotulado FL pero son pies' % techo)
    # La minima limpia solo tiene sentido donde hay configuracion limpia
    if cat == 'transporte':
        vat, mcs = numero(d.get('VTH')), numero(d.get('MCS'))
        if vat is not None and mcs is not None and 0 < mcs < vat:
            avisos.append('Vat=%g por encima del MCS=%g' % (vat, mcs))
    des, app = numero(d.get('IASVDESC')), numero(d.get('BelowVDESC'))
    if des and app and app > des:
        avisos.append('Aproximacion=%g por encima del descenso=%g' % (app, des))
    return '; '.join(avisos)


def a_excel(filas, ruta):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook()
    ws = wb.active
    ws.title = 'PFDB'
    cab = ['TIPO'] + ['%s%s' % (t, ' (%s)' % u if u else '')
                      for (_, t, u, _, _) in CAMPOS] + ['CORREGIDO', 'REVISAR']
    negrita = Font(bold=True)
    gris = PatternFill('solid', fgColor='DDDDDD')
    for (j, t) in enumerate(cab, 1):
        c = ws.cell(row=1, column=j, value=t)
        c.font = negrita
        c.fill = gris
        c.alignment = Alignment(wrap_text=True, vertical='top')
    rojo = Font(color='CC0000', bold=True)
    azul = Font(color='0055AA')
    for (i, (icao, d, aviso, hechas)) in enumerate(filas, 2):
        ws.cell(row=i, column=1, value=icao).font = negrita
        for (j, (ident, _, _, _, _)) in enumerate(CAMPOS, 2):
            v = d.get(ident)
            n = numero(v) if v is not None else None
            ws.cell(row=i, column=j, value=(n if n is not None else v))
        if hechas:
            ws.cell(row=i, column=len(cab) - 1,
                    value='; '.join(hechas)).font = azul
        if aviso:
            ws.cell(row=i, column=len(cab), value=aviso).font = rojo
    ws.freeze_panes = 'B2'
    ws.column_dimensions['A'].width = 8
    for j in range(2, len(cab)):
        ws.cell(row=1, column=j).alignment = Alignment(wrap_text=True, vertical='top')
    wb.save(ruta)


def equivalencias_de(ruta):
    """Las lineas de [equivalences] del atc_pfdb.txt que ya hubiera.

    Se conservan tal cual: las ha puesto una persona decidiendo que tipo se
    parece a cual, y eso no sale de la base de datos.
    """
    if not os.path.exists(ruta):
        return []
    lineas, dentro = [], False
    f = open(ruta)
    try:
        for linea in f:
            desnuda = linea.strip()
            if desnuda.startswith('['):
                dentro = (desnuda.lower() == '[equivalences]')
                continue
            if dentro and desnuda and not desnuda.startswith('#'):
                lineas.append(desnuda)
    finally:
        f.close()
    return lineas


def a_atc_pfdb(filas, ruta):
    """Escribe atc_pfdb.txt, que es lo que lee el simulador.

    El Excel es para mirarlo; esto es lo que vuela. Se conserva la cabecera del
    fichero que hubiera y sus equivalencias, porque las ha escrito una persona.
    """
    equivs = equivalencias_de(ruta)
    cabecera = []
    if os.path.exists(ruta):
        f = open(ruta)
        try:
            for linea in f:
                if linea.strip().startswith('['):
                    break
                cabecera.append(linea.rstrip('\r\n'))
        finally:
            f.close()
    if not cabecera:
        cabecera = ['# ATC Performance Database (EUROCONTROL)']
    cabecera.append('#')
    cabecera.append('# GENERADO por pfdb_download.py el %s a partir de la base de'
                    % time.strftime('%d-%m-%Y'))
    cabecera.append('# datos de EUROCONTROL. No editar a mano: lo que se corrija aqui lo')
    cabecera.append('# pisa la siguiente ejecucion. Las correcciones van en')
    cabecera.append('# pfdb_correcciones.txt, con su motivo.')
    cabecera.append('# Las equivalencias del final SI se conservan entre ejecuciones.')

    sal = list(cabecera)
    for (icao, d, _, _) in filas:
        # La seccion se monta aparte y se limpia aparte. Si se limpiase la
        # lista entera en cada vuelta, la cabecera del fichero (que son todo
        # lineas de comentario seguidas) desapareceria.
        seccion = ['', '[%s]' % icao]
        for (comentario, par) in A_PFDB:
            if comentario is not None:
                seccion.append(comentario)
                continue
            (nombre, ident) = par
            v = d.get(ident)
            if v is None:
                continue
            n = numero(v)
            if n is not None and n == 0:
                continue      # 0 en la ficha es 'no aplica', mejor sin dato
            seccion.append('%s = %s' % (nombre, v))
        # Un comentario de tramo sin ningun dato debajo sobra
        limpio = []
        for (i, linea) in enumerate(seccion):
            if linea.startswith('# ') and (i + 1 >= len(seccion)
                                           or seccion[i + 1].startswith(('#', '['))
                                           or seccion[i + 1] == ''):
                continue
            limpio.append(linea)
        sal.extend(limpio)
    sal.append('')
    sal.append('[equivalences]')
    sal.append('# tipo_con_datos: tipos que usan esos datos')
    sal.extend(equivs)
    sal.append('')
    f = open(ruta, 'wb')
    try:
        f.write('\n'.join(sal))
    finally:
        f.close()
    return (len(filas), len(equivs))


def main(argv):
    espera, usar_cache, salida, pedidos, atc = 1.0, True, None, [], None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ('-h', '--help', '--ayuda'):
            print __doc__
            return 0
        elif a == '--espera':
            i += 1
            espera = float(argv[i])
        elif a == '--sin-cache':
            usar_cache = False
        elif a == '--salida':
            i += 1
            salida = argv[i]
        elif a == '--atc-pfdb':
            i += 1
            atc = argv[i] if i < len(argv) and not argv[i].startswith('-') else PFDB_SALIDA
            if atc is PFDB_SALIDA:
                i -= 1
        elif a.startswith('-'):
            print >> sys.stderr, 'ERROR: opcion desconocida %s' % a
            return 2
        else:
            pedidos.append(a.upper())
        i += 1

    tipos = pedidos or leer_tipos(TIPOS)
    if not tipos:
        print >> sys.stderr, 'ERROR: no hay ningun tipo que consultar.'
        return 2
    if salida is None:
        salida = os.path.join(AQUI, 'pfdb_%s.xlsx' % time.strftime('%Y%m%d'))

    corr = leer_correcciones(CORRECCIONES)
    filas, sin_ficha, fallos, decache = [], [], [], 0
    for (n, icao) in enumerate(tipos, 1):
        try:
            (html, venia) = bajar(icao, espera, usar_cache)
        except Exception, e:
            fallos.append('%s (%s)' % (icao, e))
            continue
        if venia:
            decache += 1
        d = campos(html)
        if not (d.get('VTH') or d.get('MCS') or d.get('V2')):
            sin_ficha.append(icao)
            continue
        hechas = corregir(icao, d, corr)
        filas.append((icao, d, revisar(d), hechas))
        if n % 20 == 0:
            print '  %d/%d' % (n, len(tipos))
            sys.stdout.flush()

    if not filas:
        print >> sys.stderr, 'ERROR: no se ha podido leer ninguna ficha.'
        return 1
    a_excel(filas, salida)
    escrito_atc = a_atc_pfdb(filas, atc) if atc else None

    conaviso = [f for f in filas if f[2]]
    concorr = [f for f in filas if f[3]]
    print
    print 'Escrito %s' % salida
    if escrito_atc:
        print 'Escrito %s  (%d tipos, %d equivalencias conservadas)' % (
            (atc,) + escrito_atc)
    print '  fichas leidas .......... %d de %d  (%d de la cache)' % (
        len(filas), len(tipos), decache)
    print '  corregidas ............. %d  (pfdb_correcciones.txt y techo)' % len(concorr)
    print '  con algo que REVISAR ... %d' % len(conaviso)
    if sin_ficha:
        print '  sin ficha en la base ... %d: %s' % (len(sin_ficha), ' '.join(sin_ficha))
    if fallos:
        print '  fallos de descarga ..... %d: %s' % (len(fallos), ' '.join(fallos))
    if conaviso:
        print
        print 'Revisa estos antes de usarlos:'
        for (icao, _, aviso, _) in conaviso:
            print '  %-6s %s' % (icao, aviso)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
