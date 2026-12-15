# !/usr/bin/env python
# -*- coding:iso8859-15 -*-
# $Id: BADA.py 2256 2006-05-01 19:27:15Z toledo $

#
#
# This file is part of GAMMA.
#
# GAMMA is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# GAMMA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with GAMMA; if not, write to the Free Software
# Foundation, Inc., 51 Franklin St, Fifth Floor, Boston, MA  02110-1301  USA

"""This module handles aircraft data from Eurocontrol's BADA (Database of aircraft data)"""

import re
import logging
from math import *
import ConfigParser
from StringIO import StringIO

equiv = {}

# Constants
AIRCRAFT_FILE = "Modelos_avo.txt"  # It's loaded in the global config parser acft_cp
BADA_FILE = "bada.txt"
PFDB_FILE = "atc_pfdb.txt"  # ATC Performance Database (EUROCONTROL Learning Zone)


def load_equiv():
    global equiv
    cp = acft_cp
    for e, tl in cp.items('equivalences'):
        for t in tl.split(","):
            if t != "":
                equiv[t.upper()] = e.upper()

# TODO We are currently loading data from two diferent files, and
# use an equivalence list only for BADA
# The equivalence list should be use for both, and the format of
# AIRCRAFT_FILE should be cleaned up


# Motivo de la velocidad objetivo que sale de la PFDB. Se muestra en la
# etiqueta del pseudopiloto para que se vea por que va a esa velocidad.
IAS_WHY_CLB = 'CLB'   # tramo de ascenso
IAS_WHY_CRZ = 'CRZ'   # crucero / nivelado
IAS_WHY_DES = 'DES'   # descent_ias
IAS_WHY_APP = 'APP'   # approach_ias (250 por debajo de FL100)
IAS_WHY_MCH = 'MCH'   # manda el MACH del tramo, no la IAS

pfdb_types = {}   # tipo OACI -> ATCPerformance
pfdb_equiv = {}   # tipo sin datos -> tipo con datos
_pfdb_atm = None  # Atmosphere perezosa (la clase se define mas abajo)


def _pfdb_atmosphere():
    global _pfdb_atm
    if _pfdb_atm is None:
        _pfdb_atm = Atmosphere()
    return _pfdb_atm


class ATCPerformance:
    """Velocidades por fase de vuelo de la ATC Performance Database.

    BADA describe lo que el avion puede hacer; esta tabla describe lo que el
    controlador espera que haga. Por eso las velocidades vienen en IAS por
    tramo, con MCS (minimum clean speed) y Vat, que es justo lo que falta en
    las tablas de BADA para volar una aproximacion con velocidades creibles.
    """

    # Limites de los tramos, en FL. Son los que usa la propia base de datos;
    # estan aqui como atributos por si algun tipo necesitase otros.
    initial_climb_top = 50.   # 5000 ft
    climb150_top = 150.
    climb240_top = 240.
    approach_top = 100.

    # Campos numericos que se leen del fichero (None si el tipo no los trae)
    _fields = ('v2', 'takeoff_dist', 'mtow',
               'initial_climb_ias', 'initial_climb_roc',
               'climb150_ias', 'climb150_roc',
               'climb240_ias', 'climb240_roc',
               'mach_climb', 'mach_climb_roc',
               'cruise_tas', 'cruise_mach', 'ceiling', 'range',
               'initial_descent_mach', 'initial_descent_rod',
               'descent_ias', 'descent_rod',
               'approach_ias', 'approach_rod', 'mcs',
               'vat', 'landing_dist')
    _text_fields = ('wtc', 'recat', 'apc')

    def __init__(self, type, cp, section):
        self.type = type.upper()
        for name in self._fields:
            value = None
            try:
                raw = cp.get(section, name)
                if raw is not None and str(raw).strip() != '':
                    value = float(raw)
            except:
                value = None
            setattr(self, name, value)
        for name in self._text_fields:
            try:
                setattr(self, name, str(cp.get(section, name)).strip())
            except:
                setattr(self, name, '')

    def _mach_as_ias(self, mach, fl):
        """El MACH del tramo, expresado como IAS al nivel dado."""
        if mach is None:
            return None
        a = _pfdb_atmosphere()
        return a.get_cas_from_tas(a.get_tas_from_mach(mach, fl * 100), fl * 100)

    def _schedule(self, ias, mach, fl, why):
        """(IAS, motivo) de volar 'ias' hasta el crossover y luego 'mach'.

        Es como se vuela de verdad y como lo publica la base de datos: se
        mantiene la IAS mientras sea la mas restrictiva y a partir del
        crossover manda el MACH. El motivo dice cual de los dos ha mandado,
        que es justo lo que no se puede deducir mirando la cifra.
        """
        m_ias = self._mach_as_ias(mach, fl)
        if ias is None:
            return (m_ias, IAS_WHY_MCH if m_ias is not None else None)
        if m_ias is None:
            return (ias, why)
        if m_ias < ias:
            return (m_ias, IAS_WHY_MCH)
        return (ias, why)

    def std_ias(self, fl, phase):
        """(IAS objetivo en kt, motivo) para el nivel y la fase.

        phase: 'climb', 'descent' o 'level'. Devuelve (None, None) si el tipo
        no trae datos para ese tramo.
        """
        if phase == 'climb':
            if fl <= self.initial_climb_top:
                return (self.initial_climb_ias, IAS_WHY_CLB)
            if fl <= self.climb150_top:
                ias = self.climb150_ias
            else:
                # Por encima de FL240 la base de datos da MACH, pero el avion no
                # pasa a MACH hasta el crossover: hasta ahi sigue mandando la IAS
                # del ultimo tramo. De eso se encarga el min() de _schedule.
                ias = self.climb240_ias or self.climb150_ias
            return self._schedule(ias, self.mach_climb, fl, IAS_WHY_CLB)
        # Descenso y vuelo nivelado comparten tabla: por debajo del crucero lo
        # que manda es el tramo en el que esta el avion, no si baja o se
        # mantiene. Antes un avion nivelado en TMA cogia la tabla de crucero
        # de BADA, que no baja de FL30, y se quedaba a 200 kt a 1000 ft.
        if fl <= self.approach_top:
            return (self.approach_ias, IAS_WHY_APP)
        ias = self.descent_ias  # por encima de FL240 manda el crossover (ver arriba)
        if phase == 'level':
            mach = self.cruise_mach
            why = IAS_WHY_CRZ
        else:
            mach = self.initial_descent_mach
            why = IAS_WHY_DES
        return self._schedule(ias, mach, fl, why)

    def std_rocd(self, fl, phase):
        """ROC/ROD (ft/min, siempre positivo) del tramo, o None."""
        if phase == 'climb':
            if fl <= self.initial_climb_top:
                return self.initial_climb_roc
            if fl <= self.climb150_top:
                return self.climb150_roc
            if fl <= self.climb240_top:
                return self.climb240_roc
            return self.mach_climb_roc
        if fl <= self.approach_top:
            return self.approach_rod
        if fl <= self.climb240_top:
            return self.descent_rod
        return self.initial_descent_rod


def load_pfdb(filename=PFDB_FILE):
    """Carga atc_pfdb.txt. Si no existe no pasa nada: se vuela con BADA."""
    global pfdb_types, pfdb_equiv
    pfdb_types = {}
    pfdb_equiv = {}
    cp = ConfigParser.ConfigParser()
    datos = None
    for ruta in (filename, "../" + filename):
        try:
            datos = open(ruta, "rb").read()
            break
        except IOError:
            continue
    if datos is None:
        logging.info("No hay fichero %s: se usan solo las tablas de BADA" % filename)
        return
    # El fichero ESTA. A partir de aqui cualquier problema se dice como lo que
    # es: antes un error de lectura se reportaba como "no hay fichero" y mandaba
    # a buscar el fallo donde no estaba.
    if "\x00" in datos:
        logging.error("%s tiene bytes nulos: esta escrito en UTF-16, no en texto "
                      "plano. Suele pasar al generarlo con '>>' desde PowerShell. "
                      "Se vuela solo con BADA hasta que se convierta." % ruta)
        return
    try:
        cp.readfp(StringIO(datos))
    except Exception, e:
        logging.error("%s existe pero no se puede leer (%s). Se vuela solo con "
                      "BADA." % (ruta, e))
        return
    for section in cp.sections():
        if section.lower() == 'equivalences':
            continue
        try:
            pfdb_types[section.upper()] = ATCPerformance(section, cp, section)
        except:
            logging.warning("No se pudo leer el tipo %s de %s" % (section, filename), exc_info=True)
    if cp.has_section('equivalences'):
        for master, tl in cp.items('equivalences'):
            for t in tl.split(","):
                t = t.strip().upper()
                if t != "":
                    pfdb_equiv[t] = master.upper()
    logging.info("ATC PFDB: %d tipos, %d equivalencias" % (len(pfdb_types), len(pfdb_equiv)))


def get_pfdb(type):
    """Datos PFDB del tipo (o de su equivalente), o None si no los hay."""
    if type is None:
        return None
    type = type.upper()
    if type in pfdb_types:
        return pfdb_types[type]
    master = pfdb_equiv.get(type)
    if master is not None and master in pfdb_types:
        return pfdb_types[master]
    return None


class Performance:
    """Performance data for a specific aircraft type
    
    Data is loaded both from the AIRCRAFT_FILE file and
    the BADA file."""
    # GAMMA.py loads basic performance data for all known
    # aircraft to be used on the exercise editor
    def __init__(self, type, aircraft_file=AIRCRAFT_FILE, use_bada=True, bada_file=BADA_FILE):

        # Look for the type in the AIRCRAFT_FILE
        cp = acft_cp  # acft_cp is global
        type = type.lower()
        try:
            data = cp.get("performances", type)
        except:
            raise(type.upper()+" not found in "+AIRCRAFT_FILE)
            return

        self.type = type.upper()
        data = data.split(',')
        #self.wtc = data[0][0].upper()  # Only the first letter
        self.wtc = data[0].upper()
        self.max_fl = int(data[1])
        # TODO We should really store this with its natural units, that is, fpm
        self.max_roc = float(data[2])/100*60  # levels per hour
        self.std_roc = float(data[3])/100*60
        self.max_rod = float(data[4])/100*60
        self.std_rod = float(data[5])/100*60
        self.cruise_tas = int(data[6])  # Knots
        self.max_tas = int(data[7])
        self.tma_tas = int(data[8])
        self.app_tas = int(data[9])
        # Velocidades de la ATC Performance Database, si el tipo las tiene.
        # None = el tipo no esta en atc_pfdb.txt y se vuela con BADA.
        self.pfdb = get_pfdb(self.type)
        self.bada = False  # Initially consider BADA info is not available
        
        if not use_bada:
            return
        
        try:
            f = open(bada_file, "r")
        except:
            raise("Unable to open bada file while loading perfomance data")

        # This here just for reference of the attributes this class has
        # self.climb_cas_low = self.climb_cas_high = self.climb_mach = None
        # self.cruise_cas_low = self.cruise_cas_high = self.cruise_mach = None
        # self.descent_cas_low = self.descent_cas_high = self.descent_mach = None
        # self.mass_low = self.mass_nominal = self.mass_high = None
        self.altitude_max = None
        
        # The index for each table are the flight levels for which there is info
        self.cruise_tas_table = {}
        self.cruise_ff_low_table = {}
        self.cruise_ff_nominal_table = {}
        self.cruise_ff_high_table = {}
        self.climb_tas_table = {}
        self.climb_roc_low_table = {}
        self.climb_roc_nominal_table = {}
        self.climb_roc_high_table = {}
        self.climb_ff_table = {}
        self.descent_tas_table = {}
        self.descent_rod_table = {}
        self.descent_ff_table = {}

        # Check whether the type exists in the database
        type = type.upper()
        while True:
            h = f.readline()
            d = f.readline()
            if h == "" or d == "":
                logging.warning("Aircraft type %s not found in BADA. Please add to equiv list." % type)
                return
            master = re.match(".*Type: ([^_ ]+)", h).group(1)
            # equiv is global
            if type == master or (equiv.has_key(type) and equiv[type] == master):
                self.type = type
                break

        l = re.match(".*climb - (.*) cruise", d).group(1)  # 250/300 0.79 low - 104400
        v = re.match("(.*)/(.*) (.*) low[ -]+(.*)", l).groups()
        (self.climb_cas_low, self.climb_cas_high, self.climb_mach, self.mass_low) = (int(v[0]), int(v[1]), float(v[2]), int(v[3]))
        l = re.match(".*cruise - (.*) descent", d).group(1)  # 250/310 0.79 nominal - 140000 Max Alt. [ft]: 41000
        v = re.match("(.*)/(.*) (.*) nominal[ -]+(.*) Max Alt. .*: (.*)", l).groups()

        (self.cruise_cas_low, self.cruise_cas_high, self.cruise_mach, self.mass_nominal, self.altitude_max) = (int(v[0]),
                                                                                                                int(v[1]),
                                                                                                               float(v[2]),
                                                                                                               int(v[3]),
                                                                                                               int(v[4]))
        
        l = re.match(".*descent - (.*?) =", d).group(1)  # 250/300 0.79 high - 104400
        v = re.match("(.*)/(.*) (.*) high[ -]+(.*)", l).groups()
        (self.descent_cas_low, self.descent_cas_high, self.descent_mach, self.mass_high) = (int(v[0]), int(v[1]), float(v[2]),
                                                                                            int(v[3]))
        
        t = re.match(".* nom =* (.*) =*.*", d).group(1)  # Data table
        cont = True
        while cont:
            try:
                l = re.match(r" *(.*?\|.*?\|.*?\|.*?\|.*?\|.*?\|).*", t).group(1)  # 0| | 157 2210 1990 1620 270.3 | 131 760 97.2 | | |
            except:
                break
            try:
                fl = int(re.match(r"(\d+) *|.*", l).group(1))
            except:
                break
            # l is either of the following formats
            # 10 | | 129 2650 2750 2270 104.6 | 114 880 19.4 | | |
            # 140 | 306 20.0 21.4 26.6 | 330 3890 3410 2490 75.1 | 342 1810 18.6 | | |
            try:
                v = re.match(r"(\d+) *\| (\d+) (\d+\.*\d*) (\d+\.*\d*) (\d+\.*\d*) \| (\d+) (\d+) (\d+) (\d+) (\d+\.*\d*) \| (\d+) (\d+) (\d+\.*\d*) .*", l).groups()
                (self.cruise_tas_table[fl], self.cruise_ff_low_table[fl],
                 self.cruise_ff_nominal_table[fl], self.cruise_ff_high_table[fl],
                 self.climb_tas_table[fl], self.climb_roc_low_table[fl],
                 self.climb_roc_nominal_table[fl], self.climb_roc_high_table[fl],
                 self.climb_ff_table[fl], self.descent_tas_table[fl],
                 self.descent_rod_table[fl], self.descent_ff_table[fl]) = (int(v[1]), float(v[2]), float(v[3]), float(v[4]),
                                                                           int(v[5]), int(v[6]), int(v[7]), int(v[8]),
                                                                           float(v[9]), int(v[10]), int(v[11]), float(v[12]))
            except:
                try:
                    v = re.match(r"(\d+) *\|.*?\| (\d+) (\d+) (\d+) (\d+) (\d+\.*\d*) \| (\d+) (\d+) (\d+\.*\d*) .*", l).groups()
                    (self.climb_tas_table[fl], self.climb_roc_low_table[fl],
                     self.climb_roc_nominal_table[fl], self.climb_roc_high_table[fl],
                     self.climb_ff_table[fl], self.descent_tas_table[fl],
                     self.descent_rod_table[fl], self.descent_ff_table[fl]) = (int(v[1]), int(v[2]), int(v[3]), int(v[4]),
                                                                               float(v[5]), int(v[6]), int(v[7]), float(v[8]))
                except:
                    logging.warning("Unable to read data from table line "+str(l), exc_info=True)
            t = t[len(l)+1:]
        
        f.close()
        self.max_fl = self.altitude_max / 100.
        self.bada = True  # Mark the fact that BADA info is available

    def get_cruise_perf(self, level):
        # return (self.interpolate(self.cruise_tas_table, level),
        #        self.interpolate(self.cruise_ff_low_table, level),
        #        self.interpolate(self.cruise_ff_nominal_table, level),
        #        self.interpolate(self.cruise_ff_high_table, level))
        return (self.interpolate(self.cruise_tas_table, level),
                0,
                0,
                0)

    def usar_pfdb(self, type):
        """Engancha la ficha PFDB de 'type' y los datos de resumen que la base
        publica con ese mismo significado. Devuelve True si habia ficha.

        Hace falta sobre todo cuando el tipo NO esta en Modelos_avo.txt: ahi
        GAMMA lo vuela con un sustituto por categoria de estela (un CRJX como
        A320, un A359 como B743), pero la ficha que le toca es la SUYA.

        Lo que NO se copia, y conviene que siga sin copiarse:

        - 'wtc'. Modelos_avo.txt marca los helicopteros con '*L' / '*M' y GAMMA
          los trata aparte por esa marca (HELI_WVC en Aircraft.py: no aplica la
          toma por debajo de 10 ft, suben sin estar en FLYING, operan en campos
          sin pista IFR). La base publica la categoria OACI pelada, 'L' o 'M',
          asi que copiarla convertiria un EC35 en una avioneta.

        - 'max_tas'. La base da la TAS de crucero, que no es la maxima.
        """
        pf = get_pfdb(type)
        if pf is None:
            return False
        self.pfdb = pf
        if pf.ceiling:
            # El techo si es el mismo dato, y es el que limita la autorizacion
            # de nivel (Aircraft.set_cfl). Hoy un A359 vuela con el techo del
            # B743 y un C172 con FL150, al que no llega.
            self.max_fl = int(pf.ceiling)
        if pf.cruise_tas:
            self.cruise_tas = int(pf.cruise_tas)
            if self.max_tas < self.cruise_tas:
                self.max_tas = self.cruise_tas
        return True

    def get_climb_perf(self, level):
        # return (self.interpolate(self.climb_tas_table, level),
        #        self.interpolate(self.climb_roc_low_table, level),
        #        self.interpolate(self.climb_roc_nominal_table, level),
        #        self.interpolate(self.climb_roc_high_table, level),
        #        self.interpolate(self.climb_ff_table, level))
        return (self.interpolate(self.climb_tas_table, level),
                0,
                self.interpolate(self.climb_roc_nominal_table, level),
                0,
                0)

    def get_descent_perf(self, level):
        # return (self.interpolate(self.descent_tas_table, level),
        #        self.interpolate(self.descent_rod_table, level),
        #        self.interpolate(self.descent_ff_table, level))
        return (self.interpolate(self.descent_tas_table, level),
                self.interpolate(self.descent_rod_table, level),
                0)

    def interpolate(self, dict, level):
        if level < min(dict.keys()):
            return dict[min(dict.keys())]
        if level > max(dict.keys()):
            return dict[max(dict.keys())]
        if level in dict.keys():
            return dict[level]
        m_level = max([l for l in dict.keys() if l < level])
        M_level = min([l for l in dict.keys() if l > level])
        ratio = (float(level)-m_level)/(M_level-m_level)
        low, high = dict[m_level], dict[M_level]
        return low*(1-ratio)+high*ratio


def load_types():
    """Loads basic performance information from AIRCRAFT_FILE"""
    types = {}
    cp = acft_cp  # acft_cp is global
    for typename in cp.options('performances'):
        try:
            type = Performance(typename, use_bada=False)
            types[typename.upper()] = type
        except:
            logging.warning("Unable to parse aircraft type "+typename, exc_info=True)
    return types


def load_bada(filename=BADA_FILE):
    """ Given an ascii file containig aircraft performance summary data, return a dictionary
    with the results.
    
    The file is created from the openly published Aircraft Perfomance Summary Data
    pdf file, after having passed it through the unix pdf2text filter. Namely...
    
    $> pdftotext EEC_note_2004_12.pdf
    $> egrep "AC/Type:|^Speeds:" EEC_note_2004_12.txt > bada.txt
    """
    
    f = open(filename)
    bada = {}
    
    while (True):
            
        h = f.readline()
        d = f.readline()
        if (h == "" or d == ""): break  # Finished reading the file
        
        type = re.match(".*Type: ([^_ ]+)", h).group(1)
        bada[type] = Performance(type, filename)

    return bada


class Atmosphere:
    def __init__(self, t0=288.15):
        self.t0 = t0  # Temperature at sea level in Kelvins
        self.t0_isa = 288.15  # Isa t0 in Kelvins
        self.rho0_isa = 1.225  # Air density at sea level in kg/m^3
        self.P0_isa = 101320  # Air pressure at sea level in Pa
        pass
    
    def get_tropopause(self):
        """Returns the height of the tropopause in meters"""
        return 11000 + 1000 * (self.t0-self.t0_isa) / 6.5
    
    def get_temperature(self, h):
        """Returns the atmosphere's temperature (Kelvins) at a given h (m)"""
        if h > self.get_tropopause():
            return 216.65
        else:
            return self.t0 - 6.5 * h/1000
        
    def get_density(self, h):
        """Returns density in kg/m^3 given a height (m)"""
        t = self.get_temperature(h)
        rho0 = self.rho0_isa * self.t0_isa / self.t0
        if h <= self.get_tropopause():
            return rho0 * (t/self.t0)**4.25864
        else:
            rho_trop = self.get_density(self.get_tropopause())
            return rho_trop * exp(-0.0001577494641342362*(h - self.get_tropopause()))
    
    def get_sound_speed(self, h):
        """Returns the speed of sound in m/s given a height (m)"""
        if h > self.get_tropopause():
            return 295.07
        else:
            return 340.29 * sqrt(self.get_temperature(h)/self.t0_isa)
    
    def get_pressure(self, h):
        """Returns pressure in Pa given a height (m)"""
        t = self.get_temperature(h)
        if h <= self.get_tropopause():
            return self.P0_isa * (t/self.t0)**5.25791
        else:
            P_trop = self.get_pressure(self.get_tropopause())
            return P_trop * exp(-0.0001577494641342362*(h - self.get_tropopause()))

    def get_tas_from_cas(self, cas, h):
        """Returns a TAS (kt), given a CAS (kt) and a height(feet)"""
        cas = 0.514444444 * cas  # Turn it into m/s
        h = 0.3048 * h
        
        P = self.get_pressure(h)
        rho = self.get_density(h)
        mu = 1 / 3.5
        aux = (mu*self.rho0_isa*cas**2)/(2*self.P0_isa)
        aux = 1+aux
        aux = aux**(1/mu)
        aux = aux - 1
        aux = 1 + self.P0_isa*aux/P
        aux = aux**mu
        aux = aux - 1
        aux = 2 * P * aux / (mu * rho)
        tas = sqrt(aux)
        tas = tas / 0.514444444  # Turn it into knots
        return tas

    def get_cas_from_tas(self, tas, h):
        """Returns a CAS (kt), given a TAS (kt) and a height(feet)"""
        if tas == 0:
            cas = 0
        else:
            tas = 0.514444444 * tas  # Turn it into m/s
            h = 0.3048 * h  # Turn it into m
            P = self.get_pressure(h)
            rho = self.get_density(h)
            mu = 1 / 3.5
            aux = 1 + mu * rho * tas**2 / (2*P)
            aux = aux ** (1/mu)
            aux = aux - 1
            aux = 1 + P * aux / self.P0_isa
            aux = aux ** mu
            aux = aux - 1
            aux = 2 * self.P0_isa * aux / (mu * self.rho0_isa)
            cas = sqrt(aux)
            cas = cas / 0.514444444  # Turn it into knots
        return cas
    
    def get_tas_from_mach(self, mach, h):
        """returns a TAS speed (Knots), given a MACH number and Height(feet)"""
        h = 0.3048 * h  # Turn it into m
        T = self.get_temperature(h)
        tas = mach * sqrt(1.4 * 287.04 * T)
        tas = tas / 0.514444444  # Turn it into knots
        return tas
    
    def get_mach_from_tas(self, tas, h):
        """returns a MACH number, given a tas (knots) and a Height (feet)"""
        h = 0.3048 * h  # Turn it into m
        T = self.get_temperature(h)
        tas = tas * 0.514444444  # Turn into m/s
        mach = tas / sqrt(1.4 * 287.04 * T)
        return mach


# Basic loading
acft_cp = ConfigParser.ConfigParser()
try:
    acft_cp.readfp(open(AIRCRAFT_FILE, "r"))
except:
    acft_cp.readfp(open("../"+AIRCRAFT_FILE, "r"))
load_equiv()
load_pfdb()

        
if __name__ == '__main__':
    a = Atmosphere()
    for h in (0, 3000, 6000, a.get_tropopause(), a.get_tropopause()+3000):
        print ("Height", h)
        print ("Density", a.get_density(h))
        print ("Pressure", a.get_pressure(h))
        print ("Sound speed", a.get_sound_speed(h))
        print ("TAS", a.get_tas_from_cas(200, h))
        print ("CAS", a.get_cas_from_tas(a.get_tas_from_cas(200, h), h))
        print ("MACH", a.get_mach_from_tas(a.get_tas_from_cas(200, h), h))
