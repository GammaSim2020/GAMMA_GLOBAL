# -*- coding: iso8859-15 -*-
"""Arranque de GammaSim: comprueba si hay version nueva en la carpeta de red,
la copia sobre la instalacion local y lanza GAMMA.py.

Version unificada (Fase 5) + copia verificada (A6 del inventario del 02-12,
portada de C:\GAMMA y C:\Versiones-OSF\GAMMA_TWRAPS):

- La carpeta de red se lee de GAMMA.ini ([Global] update_dir / update_dir_alt);
  si no esta, se usan las de GAMMA_GLOBAL (ConfMgr._DEFAULT_UPDATE_DIRS).
- La carpeta local es la de este script (antes fija C:/GAMMA_TWRAPS, C:/GAMMA...).
- No se copian ficheros propios de cada puesto (configuracion de usuario, logs...).
- Sin red/VPN (o sin GAMMA.ini remoto) se arranca la version local.
- La copia se hace fichero a fichero con reintentos y se verifica despues: si
  algo falla NO se escribe la version nueva, NO se arranca GAMMA.py y la
  pantalla se queda mostrando que ficheros fallaron.
- 'ver' se escribe en el GAMMA.ini local solo tras una copia completa, y de paso
  se sincronizan update_dir / update_dir_alt con los de la carpeta de red (asi
  se puede mover la carpeta de produccion sin visitar los puestos).
"""
import logging
import os
import shutil
import sys
import time

# Trabajar siempre en la carpeta del programa (rutas relativas: img/, lib/, GAMMA.ini...)
DST_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(DST_DIR)
sys.path.append(os.path.join(DST_DIR, "lib"))

import Tkinter as tk
from PIL import Image, ImageTk

try:
    import ConfMgr
except Exception:
    logging.exception("Error loading program modules")
    sys.exit(1)

# El log va aparte del de GAMMA.py: ese se abre en modo 'w' al arrancar el
# simulador y se llevaria por delante el detalle de la actualizacion.
LOG_DIR = os.path.join(DST_DIR, "log")
LOG_FILE = os.path.join(LOG_DIR, "GAMMA_Start.log")

# Ficheros y carpetas que NO se copian al actualizar (son de cada puesto o se regeneran).
# GAMMA.ini esta excluido a proposito: la version se escribe al final, solo si la
# copia ha ido bien (ver actualizar_ini_local).
EXCLUDE_FILES = ('GAMMA.ini', 'gamma_settings.json', 'gamma_settings.json.tmp',
                 'Thumbs.db', 'desktop.ini')
EXCLUDE_EXT = ('.pyc', '.pyo', '.log', '.bak', '.tmp')
EXCLUDE_DIRS = ('log', 'Edit', '.git', '.idea', '.vscode', '.claude', '__pycache__')

COPY_ATTEMPTS = 3  # Reintentos por fichero antes de darlo por fallido


def setup_logging():
    try:
        if not os.path.isdir(LOG_DIR):
            os.makedirs(LOG_DIR)
        logging.basicConfig(level=logging.DEBUG,
                            format='%(asctime)s %(levelname)s %(message)s',
                            filename=LOG_FILE,
                            filemode='w')
    except Exception:
        pass  # Sin log no se deja de arrancar


def say(msg):
    print(msg)
    sys.stdout.flush()


def check_dir():
    """Primera carpeta de red accesible de las configuradas en GAMMA.ini (o None)."""
    for d in ConfMgr.update_dirs():
        try:
            if d and os.path.isdir(d):
                return d
        except Exception:
            pass
    return None


def ver_num(v):
    try:
        return int(str(v).strip().replace('.', ''))
    except ValueError:
        return None


def excluded(rel_path):
    parts = rel_path.replace('\\', '/').split('/')
    if any(p in EXCLUDE_DIRS for p in parts[:-1]):
        return True
    name = parts[-1]
    return name in EXCLUDE_FILES or os.path.splitext(name)[1].lower() in EXCLUDE_EXT


def build_file_list():
    """Lista [(src, dst, rel)] del arbol origen, aplicando las exclusiones."""
    file_list = []
    for dirpath, dirnames, filenames in os.walk(scr_dir):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for filename in filenames:
            src_file = os.path.join(dirpath, filename)
            rel = os.path.relpath(src_file, scr_dir)
            if excluded(rel):
                logging.info("Excluded: %s", rel)
                continue
            file_list.append((src_file, os.path.join(DST_DIR, rel), rel))
    return file_list


def copy_one(src, dst, attempts=COPY_ATTEMPTS):
    """Copia un fichero y comprueba su tamanio en destino.

    Devuelve None si fue bien, o el texto del error del ultimo intento.
    Captura Exception y no solo OSError: shutil.copy2 lanza tambien IOError,
    shutil.Error y WindowsError segun el caso.
    """
    last_error = "error desconocido"
    for attempt in range(attempts):
        try:
            dest_dir = os.path.dirname(dst)
            if dest_dir and not os.path.isdir(dest_dir):
                os.makedirs(dest_dir)
            shutil.copy2(src, dst)
            src_size = os.path.getsize(src)
            dst_size = os.path.getsize(dst)
            if dst_size != src_size:
                raise IOError("tamanio distinto: origen %s / destino %s" % (src_size, dst_size))
            return None
        except Exception as e:
            last_error = str(e) or repr(e)
            logging.warning("Copy attempt %s of %s failed for %s: %s",
                            attempt + 1, attempts, src, last_error)
            if attempt < attempts - 1:
                time.sleep(1)
    return last_error


def verify_tree(file_list):
    """Segunda pasada sobre el destino: [(rel, motivo)] de lo que no cuadra.

    Se compara por tamanio y no por hash: un MD5 sobre miles de ficheros en red
    dispararia el tiempo de actualizacion. Si hiciera falta integridad fuerte,
    se cambia aqui y en copy_one, y en ningun otro sitio.
    """
    problems = []
    for src, dst, rel in file_list:
        try:
            if not os.path.exists(dst):
                problems.append((rel, "no existe en destino"))
            elif os.path.getsize(dst) != os.path.getsize(src):
                problems.append((rel, "tamanio distinto"))
        except Exception as e:
            problems.append((rel, str(e) or repr(e)))
    return problems


def update():
    """Copia el arbol de red sobre la instalacion local.

    Devuelve (failed, total), donde failed es [(rel, motivo)]. Un fallo no
    aborta el bucle: se acumulan todos para que el usuario vea de una vez los
    ficheros problematicos y no solo el primero.
    """
    if not scr_dir or not os.path.isdir(scr_dir):
        logging.error("Source directory does not exist: %s", scr_dir)
        return [("(origen)", "directorio no accesible")], 0

    try:
        file_list = build_file_list()
    except Exception as e:
        logging.error("Could not list the source tree: %s", e)
        return [("(origen)", "no se pudo listar el arbol: %s" % e)], 0

    total = len(file_list)
    if total == 0:
        logging.error("No files to copy in the source directory.")
        return [("(origen)", "el arbol origen esta vacio")], 0

    failed = []
    copied = 0
    set_progress(0, "")
    for src, dst, rel in file_list:
        error = copy_one(src, dst)
        if error is None:
            copied += 1
            logging.info("Copied: %s", rel)
        else:
            failed.append((rel, error))
            logging.error("Could not copy %s: %s", rel, error)
        # El porcentaje va sobre ficheros COPIADOS, no intentados: si hay
        # fallos nunca llega al 100%.
        progress = (copied / float(total)) * 100
        sys.stdout.write("\rActualizando... %.2f%% - %s de %s - %s" % (progress, copied, total, rel))
        sys.stdout.flush()
        set_progress(progress, rel)
    say("")

    # Garantia final: aunque copy2 no lanzase nada, el fichero tiene que estar
    # en destino y con el mismo tamanio.
    already = set(rel for rel, _ in failed)
    for rel, reason in verify_tree(file_list):
        if rel not in already:
            failed.append((rel, reason))
            logging.error("Verification failed for %s: %s", rel, reason)

    if failed:
        say("Update incomplete: %s de %s ficheros han fallado" % (len(failed), total))
    else:
        set_progress(100, "")
        say("Directory successfully copied from %s to %s" % (scr_dir, DST_DIR))
    return failed, total


def actualizar_ini_local(version):
    """Escribe 'ver' en el GAMMA.ini local y sincroniza las carpetas de red.

    Solo se llama tras una copia completa. GAMMA.ini no se copia como un fichero
    mas porque entonces la version quedaria escrita aunque la copia fallase a
    medias. En su lugar se traen aqui las claves de [Global] del ini de red (las
    carpetas de actualizacion entre ellas, para poder mover la carpeta de
    produccion sin visitar los puestos) y se escribe 'ver' al final. Las claves
    que solo existan en el ini local se conservan.
    """
    import ConfigParser
    local_ini = os.path.join(DST_DIR, "GAMMA.ini")
    try:
        cfg = ConfigParser.RawConfigParser()
        cfg.read(local_ini)
        if not cfg.has_section('Global'):
            cfg.add_section('Global')

        remoto = ConfigParser.RawConfigParser()
        remoto.read(os.path.join(scr_dir, "GAMMA.ini"))
        if remoto.has_section('Global'):
            for opcion, valor in remoto.items('Global'):
                if opcion == 'ver':
                    continue  # se escribe al final, con la version comprobada
                if valor is not None and str(valor).strip():
                    cfg.set('Global', opcion, str(valor).strip())

        cfg.set('Global', 'ver', str(version))
        with open(local_ini, "w") as f:
            cfg.write(f)
        say("Updated version to " + str(version))
    except Exception as e:
        logging.exception("Error updating %s", local_ini)
        say("Error updating " + local_ini + ": " + str(e))


# --- Comprobacion de version ---
setup_logging()
conf = ConfMgr.GammaConfig()
crr_ver = conf.ver
scr_dir = check_dir()
new_ver = ""
if scr_dir:
    new_ver = ConfMgr.GammaConfNew(os.path.join(scr_dir, "GAMMA.ini")).ver

say("Directorio de origen (PRODUCCION): " + str(scr_dir))
say("Directorio local GAMMA: " + str(DST_DIR))
say("Searching for updates...")
say("System GammaSim version: " + str(new_ver))
say("Current GammaSim version: " + str(crr_ver))

flag = False
if not scr_dir or ver_num(new_ver) is None:
    say("Carpeta de red no disponible o sin version: se arranca la version local")
elif ver_num(new_ver) != ver_num(crr_ver):
    say("New version exists: " + str(new_ver))
    say("Updating... " + str(new_ver))
    flag = True
else:
    say("System updated")

# --- Ventana de arranque ---
root = tk.Tk()
x_window = 800
y_window = 400
x_screen = (root.winfo_screenwidth() / 2) - (x_window / 2)
y_screen = (root.winfo_screenheight() / 2) - (y_window / 2)
root.geometry(str(x_window) + "x" + str(y_window) + "+" + str(x_screen) + "+" + str(y_screen))
root.overrideredirect(True)


def img(name):
    return ImageTk.PhotoImage(Image.open(os.path.join(DST_DIR, "img", name)))


fondo11 = img("background_sup_1.png")
fondo12 = img("background_sup_2.png")
fondo13 = img("background_sup_3.png")
fondo21 = img("background_med_1.png")
fondo221 = img("background_med_2.png")    # Searching for updates
fondo222 = img("background_med_2_2.png")  # No updates available
fondo223 = img("background_med_2_3.png")  # System updated
fondo224 = img("background_med_2_4.png")  # Starting GAMMA
fondo225 = img("background_med_2_5.png")  # System update available
fondo226 = img("background_med_2_6.png")  # Updating. Please, wait
fondo23 = img("background_med_3.png")
fondo31 = img("background_bajo_1.png")
fondo32 = img("background_bajo_2.png")
fondo33 = img("background_bajo_3.png")
tk.Label(root, image=fondo11, borderwidth=0).place(x=0, y=0)
tk.Label(root, image=fondo12, borderwidth=0).place(x=150, y=0)
tk.Label(root, image=fondo13, borderwidth=0).place(x=650, y=0)
tk.Label(root, image=fondo21, borderwidth=0).place(x=0, y=300)
tk.Label(root, image=fondo23, borderwidth=0).place(x=650, y=300)
tk.Label(root, image=fondo31, borderwidth=0).place(x=0, y=329)
# Banda inferior: Canvas en vez de Label para poder dibujar la barra de progreso
# sobre el degradado. Un Label con color de fondo plano se veria como un recuadro
# pegado, porque background_bajo_2.png es un degradado.
bk32 = tk.Canvas(root, width=500, height=71, highlightthickness=0, bd=0)
bk32.place(x=150, y=329)
bk32.create_image(0, 0, anchor="nw", image=fondo32)
tk.Label(root, image=fondo33, borderwidth=0).place(x=650, y=329)

PROG_X1, PROG_Y1, PROG_X2, PROG_Y2 = 20, 20, 400, 36
prog_items = []
prog_items.append(bk32.create_rectangle(
    PROG_X1, PROG_Y1, PROG_X2, PROG_Y2,
    fill="#5C7489", outline="#44586B", state="hidden"))
prog_fill = bk32.create_rectangle(
    PROG_X1, PROG_Y1, PROG_X1, PROG_Y2,
    fill="#F2F7FC", outline="", state="hidden")
prog_pct = bk32.create_text(
    480, 28, anchor="e", text="", fill="#22323F",
    font=("Segoe UI", 9, "bold"), state="hidden")
prog_file = bk32.create_text(
    20, 52, anchor="w", text="", fill="#22323F",
    font=("Segoe UI", 8), state="hidden")
prog_items += [prog_fill, prog_pct, prog_file]
last_pct = -1


def set_progress(pct, rel=""):
    """Pinta la barra de progreso en la banda inferior.

    Solo repinta cuando cambia el entero del porcentaje: con miles de ficheros,
    repintar en cada uno penalizaria mas que la propia copia. Usa
    update_idletasks() y no update(), que volveria a entrar en los callbacks
    pendientes (img_yes) en mitad de la copia.
    """
    global last_pct
    pct = int(pct)
    if pct == last_pct:
        return
    if last_pct < 0:
        for item in prog_items:
            bk32.itemconfigure(item, state="normal")
    last_pct = pct
    ancho = int((PROG_X2 - PROG_X1) * pct / 100.0)
    bk32.coords(prog_fill, PROG_X1, PROG_Y1, PROG_X1 + ancho, PROG_Y2)
    bk32.itemconfigure(prog_pct, text="%d%%" % pct)
    rel = str(rel)
    if len(rel) > 60:
        rel = "..." + rel[-57:]
    bk32.itemconfigure(prog_file, text=rel)
    root.update_idletasks()


def close_window(event=None):
    root.destroy()


def show_update_error(failed, total):
    """Muestra en la banda inferior los ficheros que no se pudieron copiar.

    La ventana usa overrideredirect(True) y no tiene aspa, asi que hace falta
    una salida explicita: ESC, clic o autocierre a los 60 s. Si no, el puesto
    se queda con una ventana que no se puede cerrar.
    """
    for item in prog_items:
        bk32.itemconfigure(item, state="hidden")
    bk32.create_text(
        250, 11, anchor="center", fill="#6B1616", font=("Segoe UI", 9, "bold"),
        text="%d de %d ficheros no se pudieron copiar. NO se arranca GAMMA." % (len(failed), total))
    for n, (rel, reason) in enumerate(failed[:3]):
        detalle = "%s  (%s)" % (rel, reason)
        if len(detalle) > 72:
            detalle = detalle[:69] + "..."
        bk32.create_text(
            250, 25 + n * 10, anchor="center", fill="#22323F",
            font=("Segoe UI", 7), text=detalle)
    bk32.create_text(
        250, 59, anchor="center", fill="#22323F", font=("Segoe UI", 7),
        text="Detalle en log/GAMMA_Start.log.  Pulse ESC o haga clic para cerrar.")
    root.bind("<Escape>", close_window)
    root.bind("<Button-1>", close_window)
    root.after(60000, close_window)
    root.focus_force()


# Images list selection, update and start GAMMA.py
yes_list = [fondo221, fondo225, fondo226, fondo224]
not_list = [fondo221, fondo223, fondo224]
count = 0


def start_gamma():
    root.destroy()
    os.chdir(DST_DIR)
    os.system('GAMMA.py')


def img_not():
    global count
    if count < 3:
        tk.Label(root, image=not_list[count], borderwidth=0).place(x=150, y=300)
        count += 1
        root.after(3000, img_not)
    else:
        start_gamma()


def img_yes():
    global count
    if count < 4:
        tk.Label(root, image=yes_list[count], borderwidth=0).place(x=150, y=300)
        count += 1
        if count == 3:
            # Se copia ANTES de programar el siguiente frame: si algo falla no se
            # escribe ver, no se arranca GAMMA.py y la pantalla se queda con el error.
            failed, total = update()
            if failed:
                show_update_error(failed, total)
                return
            actualizar_ini_local(new_ver)
            say("System updated")
        root.after(3000, img_yes)
    else:
        start_gamma()


def main():
    if flag:
        img_yes()
    else:
        img_not()


main()
root.mainloop()
