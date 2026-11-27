#!/usr/bin/env python3
# Pantalla de la importacion por USB.
# Muestra "Copiando..." mientras usb_watcher.sh copia las ROMs y despues el
# resultado con las opciones. Se maneja con el control (o con teclado).
#
# Uso: usb_dialog.py <reporte> <bandera_listo> <bandera_opcion> [juego_pausado]
#   Escribe "1" (continuar juego) o "2" (menu de titulos) en <bandera_opcion>.

import os
import sys

import pygame

REPORT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/roms_importadas.txt"
DONE_FLAG = sys.argv[2] if len(sys.argv) > 2 else "/tmp/usb_watcher_done"
CHOICE_FLAG = sys.argv[3] if len(sys.argv) > 3 else "/tmp/usb_watcher_choice"
GAME = sys.argv[4] if len(sys.argv) > 4 else ""

# Colores (mismo estilo morado/rosa del menu)
FONDO = (24, 8, 30)
PANEL = (52, 14, 60)
BORDE = (225, 40, 175)
BLANCO = (255, 255, 255)
GRIS = (200, 180, 210)
VERDE = (120, 255, 160)
ROJO = (255, 110, 120)
SELEC = (225, 40, 175)

MAX_LISTA = 8         # cuantos nombres de ROMs se muestran
ESPERA_ENTRADA = 600  # ms sin aceptar botones al mostrar el resultado


def elegir(opcion):
    with open(CHOICE_FLAG, "w") as f:
        f.write(opcion)


def leer_reporte():
    roms, avisos = [], []
    if os.path.isfile(REPORT):
        with open(REPORT, encoding="utf-8", errors="ignore") as f:
            for linea in f:
                linea = linea.strip()
                if linea.startswith("!"):
                    avisos.append(linea[1:])
                elif linea:
                    roms.append(linea)
    return roms, avisos


def texto(screen, fuente, msg, color, x, y, centro=False):
    surf = fuente.render(msg, True, color)
    if centro:
        x = x - surf.get_width() // 2
    screen.blit(surf, (x, y))
    return surf.get_height()


def main():
    try:
        pygame.display.init()   # solo video, fuentes y controles (el audio no se toca)
        pygame.font.init()
        pygame.joystick.init()
        mandos = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]
        for m in mandos:
            m.init()
        info = pygame.display.Info()
        w, h = info.current_w, info.current_h
        screen = pygame.display.set_mode((w, h), pygame.FULLSCREEN)
        pygame.mouse.set_visible(False)
    except pygame.error as e:
        print(f"usb_dialog: no se pudo abrir la pantalla: {e}")
        elegir("2")
        return

    escala = h / 720
    f_titulo = pygame.font.SysFont(None, int(64 * escala))
    f_normal = pygame.font.SysFont(None, int(40 * escala))
    f_chica = pygame.font.SysFont(None, int(30 * escala))
    clock = pygame.time.Clock()

    opciones = []
    if GAME:
        opciones.append(("1", "Continuar juego"))
    opciones.append(("2", "Regresar al menu de titulos"))

    sel = 0
    copiando = True
    roms, avisos = [], []
    listo_desde = 0
    eje_previo = 0

    while True:
        ahora = pygame.time.get_ticks()

        if copiando and os.path.exists(DONE_FLAG):
            copiando = False
            roms, avisos = leer_reporte()
            listo_desde = ahora

        mover = 0
        aceptar = False
        acepta_entrada = not copiando and ahora - listo_desde > ESPERA_ENTRADA

        for ev in pygame.event.get():
            if ev.type == pygame.JOYDEVICEADDED:
                m = pygame.joystick.Joystick(ev.device_index)
                m.init()
                mandos.append(m)
            elif ev.type == pygame.JOYHATMOTION and ev.value[1] != 0:
                mover = -ev.value[1]             # cruceta: arriba = -1, abajo = +1
            elif ev.type == pygame.JOYAXISMOTION and ev.axis == 1:
                eje = 0 if abs(ev.value) < 0.6 else (1 if ev.value > 0 else -1)
                if eje != eje_previo and eje != 0:
                    mover = eje                  # stick: solo al cruzar el umbral
                eje_previo = eje
            elif ev.type == pygame.JOYBUTTONDOWN and ev.button < 4:
                aceptar = True                   # A, B, X o Y eligen
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_UP:
                    mover = -1
                elif ev.key == pygame.K_DOWN:
                    mover = 1
                elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_LCTRL, pygame.K_LALT,
                                pygame.K_LSHIFT, pygame.K_1):
                    aceptar = True               # botones del control (via control_momichi.py)

        if acepta_entrada:
            if mover:
                sel = (sel + mover) % len(opciones)
            if aceptar:
                elegir(opciones[sel][0])
                pygame.quit()
                return

        # ---- Dibujo ----
        screen.fill(FONDO)
        mx, my = int(w * 0.12), int(h * 0.10)
        panel = pygame.Rect(mx, my, w - 2 * mx, h - 2 * my)
        pygame.draw.rect(screen, PANEL, panel, border_radius=int(14 * escala))
        pygame.draw.rect(screen, BORDE, panel, width=max(3, int(4 * escala)), border_radius=int(14 * escala))

        cx = w // 2
        y = panel.top + int(30 * escala)
        y += texto(screen, f_titulo, "MEMORIA USB DETECTADA", BLANCO, cx, y, True) + int(10 * escala)
        if GAME:
            y += texto(screen, f_chica, f"Juego en pausa: {GAME}", GRIS, cx, y, True) + int(20 * escala)
        else:
            y += int(20 * escala)

        if copiando:
            puntos = "." * (1 + (ahora // 400) % 3)
            texto(screen, f_normal, f"Copiando ROMs{puntos}", VERDE, cx, y + int(60 * escala), True)
            texto(screen, f_chica, "No retires la memoria", GRIS, cx, y + int(120 * escala), True)
        else:
            if roms:
                y += texto(screen, f_normal, f"ROMs nuevas copiadas: {len(roms)}", VERDE, cx, y, True) + int(8 * escala)
                for nombre in roms[:MAX_LISTA]:
                    y += texto(screen, f_chica, nombre, BLANCO, cx, y, True)
                if len(roms) > MAX_LISTA:
                    y += texto(screen, f_chica, f"... y {len(roms) - MAX_LISTA} mas", GRIS, cx, y, True)
            elif not avisos:
                y += texto(screen, f_normal, "No habia ROMs nuevas (ya estaban copiadas)", GRIS, cx, y, True)
            for a in avisos:
                y += texto(screen, f_chica, a, ROJO, cx, y + int(6 * escala), True)
            texto(screen, f_chica, "Ya puedes retirar la memoria", GRIS, cx, y + int(14 * escala), True)

            # Opciones al fondo del panel
            alto_op = int(56 * escala)
            ancho_op = int(w * 0.42)
            oy = panel.bottom - int(40 * escala) - alto_op * len(opciones)
            for i, (_, etiqueta) in enumerate(opciones):
                r = pygame.Rect(cx - ancho_op // 2, oy + i * alto_op, ancho_op, alto_op - int(8 * escala))
                if i == sel:
                    pygame.draw.rect(screen, SELEC, r, border_radius=int(8 * escala))
                texto(screen, f_normal, etiqueta, BLANCO, cx, r.top + int(10 * escala), True)

            texto(screen, f_chica, "Cruceta/Stick = Mover  |  A = Elegir", GRIS,
                  cx, panel.bottom + int(14 * escala), True)

        pygame.display.flip()
        clock.tick(30)


if __name__ == "__main__":
    main()
