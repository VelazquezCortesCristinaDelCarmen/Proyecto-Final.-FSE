#!/usr/bin/env python3
# MomichiStation - menu de titulos
# Lista las ROMs con una etiqueta de color por consola, muestra la caratula del
# juego seleccionado y lo abre en Mednafen (consolas) o en MAME (arcade).
# Se maneja con el control (cruceta + botones, L/R para filtrar por consola).

import os
import shutil
import subprocess
import sys
import time

import pygame

# ---- Rutas ----
ROMS_DIR = "/home/embebidos/roms"            # aqui van TODAS las ROMs (la USB tambien copia aqui)
COVERS_DIRS = ["/home/embebidos/caratulas"]  # caratulas: <nombre de la rom>.png / .jpg
MAME_DIR = "/home/embebidos/mame"            # solo para juegos arcade (opcional)

# extension -> (clave, etiqueta, color de la etiqueta, emulador)
SISTEMAS = {
    ".nes": ("nes", "NES", (215, 40, 50), "mednafen"),
    ".sfc": ("snes", "SNES", (110, 70, 200), "mednafen"),
    ".smc": ("snes", "SNES", (110, 70, 200), "mednafen"),
    ".gba": ("gba", "GBA", (40, 110, 220), "mednafen"),
    ".gb": ("gb", "GB", (90, 140, 60), "mednafen"),
    ".gbc": ("gb", "GBC", (90, 140, 60), "mednafen"),
    ".md": ("md", "GENESIS", (40, 40, 40), "mednafen"),
    ".gen": ("md", "GENESIS", (40, 40, 40), "mednafen"),
    ".zip": ("arcade", "ARCADE", (230, 140, 20), "mame"),
    ".7z": ("arcade", "ARCADE", (230, 140, 20), "mame"),
}
NOMBRE_CORTO = {
    "nes": "NES", "snes": "SNES", "gba": "GBA", "gb": "Game Boy", "md": "Genesis", "arcade": "Arcade",
}
NOMBRE_CONSOLA = {
    "nes": "Nintendo (NES)", "snes": "Super Nintendo (SNES)", "gba": "Game Boy Advance",
    "gb": "Game Boy", "md": "Sega Genesis", "arcade": "Arcade",
}
ORDEN_FILTROS = ["nes", "snes", "gba", "gb", "md", "arcade"]

# ---- Colores ----
FONDO = (128, 16, 104)        # magenta de fondo
BARRA = (30, 8, 34)           # barras superior e inferior
PANEL_IZQ = (178, 32, 146)    # panel de la lista
PANEL_DER = (96, 12, 82)      # panel de la caratula
BORDE = (255, 205, 240)       # borde claro de los paneles
BLANCO = (255, 255, 255)
TEXTO_SEL = (60, 8, 52)       # texto del renglon seleccionado
GRIS = (235, 205, 230)
CAJA = (10, 6, 12)            # fondo del cuadro de la caratula
AVISO = (255, 225, 120)

REPETIR_INICIO = 350          # ms antes de repetir al dejar presionada una direccion
REPETIR_CADA = 90             # ms entre repeticiones

# Teclas que manda control_momichi.py (y las de un teclado normal)
K_JUGAR = (pygame.K_RETURN, pygame.K_SPACE, pygame.K_LCTRL, pygame.K_LALT,
           pygame.K_LSHIFT, pygame.K_1)
K_FILTRO_ANT = (pygame.K_z, pygame.K_PAGEUP)      # L
K_FILTRO_SIG = (pygame.K_x, pygame.K_PAGEDOWN)    # R


def sistema(rom):
    return SISTEMAS.get(os.path.splitext(rom)[1].lower())


def listar_roms():
    if not os.path.isdir(ROMS_DIR):
        return []
    roms = [f for f in os.listdir(ROMS_DIR)
            if sistema(f) and not f.startswith(".") and os.path.isfile(os.path.join(ROMS_DIR, f))]
    return sorted(roms, key=str.lower)


def ruta_mame():
    local = os.path.join(MAME_DIR, "mame")
    if os.path.isfile(local) and os.access(local, os.X_OK):
        return local
    return shutil.which("mame")


def comando(rom):
    """Comando para abrir la ROM. El juego siempre va al final (usb_watcher.sh lo usa)."""
    clave, _, _, emulador = sistema(rom)
    ruta = os.path.join(ROMS_DIR, rom)
    if emulador == "mednafen":
        cmd = ["mednafen"]
        if clave == "snes":
            cmd += ["-force_module", "snes_faust"]    # nucleo de SNES rapido para la Raspberry
        return cmd + [ruta], os.path.expanduser("~")
    mame = ruta_mame()
    if not mame:
        return None, None
    return [mame, "-rompath", ROMS_DIR, "-video", "soft", "-skip_gameinfo",
            os.path.splitext(rom)[0]], MAME_DIR


def abrir_juego(rom):
    """Abre el juego y espera a que se cierre. Regresa un aviso si fallo."""
    cmd, cwd = comando(rom)
    if not cmd:
        return "No se encontro MAME para abrir juegos arcade"
    pygame.quit()
    inicio = time.time()
    with open("/tmp/momichi_emulador.log", "a") as log:
        log.write(f"\n== {time.ctime()} {' '.join(cmd)}\n")
        log.flush()
        res = subprocess.run(cmd, cwd=cwd, check=False, stdout=log, stderr=log)
    if res.returncode not in (0, -15) and time.time() - inicio < 3:
        return f"No se pudo abrir {rom} (ver /tmp/momichi_emulador.log)"
    return ""


def buscar_caratula(rom):
    nombre = os.path.splitext(rom)[0]
    for carpeta in COVERS_DIRS:
        for ext in (".png", ".jpg", ".jpeg"):
            ruta = os.path.join(carpeta, nombre + ext)
            if os.path.isfile(ruta):
                return ruta
    return None


def fuente(tam, negrita=False):
    for nombre in ("dejavusans", "liberationsans", "freesans"):
        ruta = pygame.font.match_font(nombre, bold=negrita)
        if ruta:
            return pygame.font.Font(ruta, tam)
    return pygame.font.SysFont(None, int(tam * 1.3), bold=negrita)


def recortar(f, msg, ancho):
    if f.size(msg)[0] <= ancho:
        return msg
    while msg and f.size(msg + "...")[0] > ancho:
        msg = msg[:-1]
    return msg + "..."


def etiqueta(screen, f, texto, color, x, centro_y, e, desde_izquierda=False):
    """Dibuja la etiqueta de consola; x es su borde derecho (o izquierdo)."""
    t = f.render(texto, True, BLANCO)
    r = pygame.Rect(0, 0, t.get_width() + int(14 * e), t.get_height() + int(4 * e))
    if desde_izquierda:
        r.midleft = (x, centro_y)
    else:
        r.midright = (x, centro_y)
    pygame.draw.rect(screen, color, r, border_radius=int(6 * e))
    screen.blit(t, t.get_rect(center=r.center))
    return r.width


def menu(estado):
    """Muestra el menu; regresa la ROM elegida. 'estado' guarda filtro, seleccion y avisos."""
    pygame.display.init()
    pygame.font.init()
    pygame.joystick.init()
    info = pygame.display.Info()
    w, h = info.current_w, info.current_h
    screen = pygame.display.set_mode((w, h), pygame.FULLSCREEN)
    pygame.mouse.set_visible(False)
    clock = pygame.time.Clock()

    mandos = {}
    for i in range(pygame.joystick.get_count()):
        j = pygame.joystick.Joystick(i)
        j.init()
        mandos[j.get_instance_id()] = j

    e = h / 720                                   # escala segun la resolucion
    f_titulo = fuente(int(30 * e), True)
    f_lista = fuente(int(22 * e), True)
    f_chica = fuente(int(14 * e), True)
    f_tag = fuente(int(12 * e), True)
    f_cara = fuente(int(20 * e), True)

    todas = listar_roms()
    caratulas = {}
    dir_actual = 0
    siguiente_rep = 0
    eje_previo = 0
    ultimo_escaneo = pygame.time.get_ticks()
    inicio = pygame.time.get_ticks()
    pygame.event.clear()

    def filtros():
        presentes = {sistema(r)[0] for r in todas}
        return ["todas"] + [c for c in ORDEN_FILTROS if c in presentes]

    def visibles_lista():
        if estado["filtro"] == "todas":
            return todas
        return [r for r in todas if sistema(r)[0] == estado["filtro"]]

    while True:
        ahora = pygame.time.get_ticks()
        mover = 0
        cambio_filtro = 0
        jugar = False

        if ahora - ultimo_escaneo > 2000:           # ROMs nuevas (por ejemplo de la USB)
            todas = listar_roms()
            ultimo_escaneo = ahora

        if estado["filtro"] not in filtros():
            estado["filtro"] = "todas"
        roms = visibles_lista()
        if estado["rom"] in roms:
            sel = roms.index(estado["rom"])
        else:
            sel = min(estado.get("sel", 0), max(0, len(roms) - 1))

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit()
                sys.exit(0)
            elif ev.type == pygame.JOYDEVICEADDED:
                j = pygame.joystick.Joystick(ev.device_index)
                j.init()
                mandos[j.get_instance_id()] = j
            elif ev.type == pygame.JOYDEVICEREMOVED:
                mandos.pop(ev.instance_id, None)
            # Lectura directa del control (por si el servicio del control no esta corriendo)
            elif ev.type == pygame.JOYHATMOTION:
                dir_actual = -ev.value[1]
                if dir_actual:
                    mover = dir_actual
                    siguiente_rep = ahora + REPETIR_INICIO
            elif ev.type == pygame.JOYAXISMOTION and ev.axis == 1:
                eje = 0 if abs(ev.value) < 0.6 else (1 if ev.value > 0 else -1)
                if eje != eje_previo:
                    dir_actual = eje
                    if eje:
                        mover = eje
                        siguiente_rep = ahora + REPETIR_INICIO
                eje_previo = eje
            elif ev.type == pygame.JOYBUTTONDOWN:
                if ev.button == 4:
                    cambio_filtro = -1
                elif ev.button == 5:
                    cambio_filtro = 1
                elif ev.button < 4:
                    jugar = True
            # Teclado (lo que manda el servicio del control o un teclado real)
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_UP:
                    mover, dir_actual = -1, -1
                    siguiente_rep = ahora + REPETIR_INICIO
                elif ev.key == pygame.K_DOWN:
                    mover, dir_actual = 1, 1
                    siguiente_rep = ahora + REPETIR_INICIO
                elif ev.key in K_FILTRO_ANT:
                    cambio_filtro = -1
                elif ev.key in K_FILTRO_SIG:
                    cambio_filtro = 1
                elif ev.key in K_JUGAR:
                    jugar = True
            elif ev.type == pygame.KEYUP and ev.key in (pygame.K_UP, pygame.K_DOWN):
                dir_actual = 0

        if not mover and dir_actual and ahora >= siguiente_rep:
            mover = dir_actual
            siguiente_rep = ahora + REPETIR_CADA

        if cambio_filtro:
            lista_f = filtros()
            i = lista_f.index(estado["filtro"])
            estado["filtro"] = lista_f[(i + cambio_filtro) % len(lista_f)]
            roms = visibles_lista()
            sel = 0
            estado["rom"] = roms[0] if roms else None

        if roms:
            if mover:
                sel = (sel + mover) % len(roms)
            estado["rom"], estado["sel"] = roms[sel], sel
            if jugar and ahora - inicio > 400:     # evita abrir un juego con el boton que cerro el anterior
                estado["aviso"] = ""
                return roms[sel]

        # ---- Dibujo ----
        screen.fill(FONDO)

        # Barra superior
        alto_barra = int(58 * e)
        pygame.draw.rect(screen, BARRA, (0, 0, w, alto_barra))
        t = f_titulo.render("MOMICHISTATION", True, BLANCO)
        screen.blit(t, (int(24 * e), (alto_barra - t.get_height()) // 2))
        t = f_chica.render(f"Controles detectados: {len(mandos)}", True, BLANCO)
        screen.blit(t, (w - t.get_width() - int(20 * e), (alto_barra - t.get_height()) // 2))

        # Barra inferior
        alto_inf = int(34 * e)
        pygame.draw.rect(screen, BARRA, (0, h - alto_inf, w, alto_inf))
        if estado.get("aviso"):
            ayuda, color_ayuda = estado["aviso"], AVISO
        else:
            ayuda = ("Control: D-Pad / Stick = Mover  •  A = Jugar  •  L / R = Consola  •  "
                     "Select + Start = Salir del juego")
            color_ayuda = GRIS
        t = f_chica.render(recortar(f_chica, ayuda, w - int(40 * e)), True, color_ayuda)
        screen.blit(t, (int(20 * e), h - alto_inf + (alto_inf - t.get_height()) // 2))

        # Paneles
        m = int(16 * e)
        top = alto_barra + m
        alto = h - alto_inf - m - top
        ancho_izq = int(w * 0.55)
        izq = pygame.Rect(m, top, ancho_izq - m, alto)
        der = pygame.Rect(ancho_izq + m, top, w - ancho_izq - 2 * m, alto)
        radio = int(16 * e)
        grosor = max(2, int(3 * e))
        pygame.draw.rect(screen, PANEL_IZQ, izq, border_radius=radio)
        pygame.draw.rect(screen, BORDE, izq, width=grosor, border_radius=radio)
        pygame.draw.rect(screen, PANEL_DER, der, border_radius=radio)
        pygame.draw.rect(screen, BORDE, der, width=grosor, border_radius=radio)

        # Filtro de consola (arriba de la lista)
        pad = int(14 * e)
        nombre_filtro = "Juegos" if estado["filtro"] == "todas" else NOMBRE_CORTO[estado["filtro"]]
        t = f_chica.render(f"◄ L     {nombre_filtro} ({len(roms)})     R ►", True, BLANCO)
        screen.blit(t, t.get_rect(midtop=(izq.centerx, izq.y + int(10 * e))))
        y_lista = izq.y + int(10 * e) + t.get_height() + int(8 * e)
        pygame.draw.line(screen, BORDE, (izq.x + pad, y_lista - int(4 * e)),
                         (izq.right - pad, y_lista - int(4 * e)), 1)

        # Lista de juegos
        alto_reng = int(34 * e)
        visibles = max(1, (izq.bottom - pad - y_lista) // alto_reng)
        primero = min(max(0, sel - visibles // 2), max(0, len(roms) - visibles))
        if not roms:
            t = f_lista.render("No hay juegos todavia", True, BLANCO)
            screen.blit(t, (izq.x + pad, y_lista + pad))
            t = f_chica.render(f"Copia tus ROMs a {ROMS_DIR} o conecta una USB", True, GRIS)
            screen.blit(t, (izq.x + pad, y_lista + pad + alto_reng))
        for i, rom in enumerate(roms[primero:primero + visibles]):
            idx = primero + i
            y = y_lista + i * alto_reng
            _, tag, color_tag, _ = sistema(rom)
            seleccionado = idx == sel
            r = pygame.Rect(izq.x + pad // 2, y, izq.width - pad, alto_reng - int(4 * e))
            if seleccionado:
                pygame.draw.rect(screen, BLANCO, r, border_radius=int(6 * e))
            ancho_tag = etiqueta(screen, f_tag, tag, color_tag, r.right - int(8 * e), r.centery, e)
            nombre = recortar(f_lista, os.path.splitext(rom)[0], r.width - ancho_tag - 3 * pad)
            t = f_lista.render(nombre, True, TEXTO_SEL if seleccionado else BLANCO)
            screen.blit(t, (izq.x + pad, r.y + (r.height - t.get_height()) // 2))

        # Caratula del juego seleccionado
        if roms:
            rom = roms[sel]
            clave, tag, color_tag, _ = sistema(rom)
            nombre = os.path.splitext(rom)[0]
            t = f_cara.render(recortar(f_cara, nombre.upper(), der.width - 2 * pad), True, BLANCO)
            screen.blit(t, (der.x + pad, der.y + pad))
            caja = pygame.Rect(der.x + pad, der.y + pad * 2 + t.get_height(),
                               der.width - 2 * pad, der.height - pad * 4 - t.get_height() - int(26 * e))
            pygame.draw.rect(screen, CAJA, caja, border_radius=int(8 * e))

            if rom not in caratulas:
                ruta = buscar_caratula(rom)
                try:
                    caratulas[rom] = pygame.image.load(ruta).convert() if ruta else None
                except pygame.error:
                    caratulas[rom] = None
            img = caratulas[rom]
            if img:
                esc = min(caja.width / img.get_width(), caja.height / img.get_height())
                img = pygame.transform.smoothscale(img, (int(img.get_width() * esc), int(img.get_height() * esc)))
                screen.blit(img, img.get_rect(center=caja.center))
            else:
                t = f_cara.render(nombre, True, GRIS)
                screen.blit(t, t.get_rect(center=caja.center))

            yb = caja.bottom + int(8 * e)
            w_tag = etiqueta(screen, f_tag, tag, color_tag, der.x + pad, yb + int(9 * e), e, True)
            t = f_chica.render(NOMBRE_CONSOLA[clave], True, GRIS)
            screen.blit(t, (der.x + pad + w_tag + int(8 * e), yb + int(9 * e) - t.get_height() // 2))

        pygame.display.flip()
        clock.tick(30)


def main():
    estado = {"filtro": "todas", "rom": None, "sel": 0, "aviso": ""}
    while True:
        rom = menu(estado)
        estado["aviso"] = abrir_juego(rom)


if __name__ == "__main__":
    main()
