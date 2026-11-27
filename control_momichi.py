#!/usr/bin/env python3
# MomichiStation - servicio del control
#
# Lee los gamepads conectados (USB o Bluetooth) y los convierte en teclas de un
# teclado virtual. Asi el menu, Mednafen y MAME
# funcionan con cualquier control sin configurar nada en cada emulador.
#
#   - Select + Start (o el boton Home) = salir del juego (tecla Esc)
#
# Corre como servicio de systemd (necesita permisos para /dev/uinput).
# Para ver que boton detecta cada vez que se presiona:
#   sudo systemctl stop momichi-control
#   sudo python3 /home/embebidos/scripts/control_momichi.py --debug

import asyncio
import os
import sys

try:
    import evdev
    from evdev import ecodes as e
except ImportError:          # permite probar la logica sin python3-evdev
    evdev = None
    e = None

NOMBRE_VIRTUAL = "MomichiStation teclado virtual"
DEBUG = "--debug" in sys.argv

BOTONES = ("up", "down", "left", "right", "a", "b", "x", "y", "l", "r", "select", "start")

# Teclas que se mandan segun lo que este en pantalla.
# Menu y MAME: teclas por defecto de MAME (Ctrl/Alt/Espacio, 5 = moneda, 1 = start).
# Mednafen: teclas sin modificadores, que coinciden con configurar_mednafen.py.
TECLAS_MENU = {
    "up": "KEY_UP", "down": "KEY_DOWN", "left": "KEY_LEFT", "right": "KEY_RIGHT",
    "a": "KEY_LEFTCTRL", "b": "KEY_LEFTALT", "y": "KEY_SPACE", "x": "KEY_LEFTSHIFT",
    "l": "KEY_Z", "r": "KEY_X", "select": "KEY_5", "start": "KEY_1",
}
TECLAS_MEDNAFEN = {
    "up": "KEY_UP", "down": "KEY_DOWN", "left": "KEY_LEFT", "right": "KEY_RIGHT",
    "a": "KEY_X", "b": "KEY_Z", "x": "KEY_S", "y": "KEY_A",
    "l": "KEY_Q", "r": "KEY_W", "select": "KEY_C", "start": "KEY_ENTER",
}
TECLA_SALIR = "KEY_ESC"


def mednafen_abierto():
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                with open(f"/proc/{pid}/comm") as f:
                    if f.read().strip() == "mednafen":
                        return True
            except OSError:
                pass
    return False


class Mezclador:
    """Junta los botones de todos los controles y decide que teclas mandar."""

    def __init__(self, enviar):
        self.enviar = enviar                 # funcion(tecla, valor) 1 = presionar, 0 = soltar
        self.fuentes = {}                    # fuente -> conjunto de botones presionados
        self.teclas = TECLAS_MENU
        self.activas = {}                    # boton -> tecla presionada
        self.ignorar = set()                 # botones que ya estaban presionados al cambiar de modo
        self.combo = False

    def presionados(self):
        total = set()
        for s in self.fuentes.values():
            total |= s
        return total

    def cambiar_modo(self, en_mednafen):
        nuevo = TECLAS_MEDNAFEN if en_mednafen else TECLAS_MENU
        if nuevo is not self.teclas:
            for tecla in self.activas.values():
                self.enviar(tecla, 0)
            self.activas.clear()
            self.teclas = nuevo
            # Lo que siga presionado no cuenta hasta soltarlo (evita abrir otro juego sin querer)
            self.ignorar = self.presionados()

    def boton(self, fuente, nombre, presionado):
        s = self.fuentes.setdefault(fuente, set())
        if presionado:
            s.add(nombre)
        else:
            s.discard(nombre)
        if DEBUG:
            print(f"{fuente}: {nombre} {'presionado' if presionado else 'soltado'}", flush=True)
        self.actualizar()

    def salir(self):
        self.enviar(TECLA_SALIR, 1)
        self.enviar(TECLA_SALIR, 0)

    def quitar_fuente(self, fuente):
        self.fuentes.pop(fuente, None)
        self.actualizar()

    def actualizar(self):
        total = self.presionados()
        combo = "select" in total and "start" in total
        if combo and not self.combo:
            self.salir()
        self.combo = combo
        self.ignorar &= total
        for nombre in BOTONES:
            quiere = nombre in total and nombre not in self.ignorar
            tiene = nombre in self.activas
            if quiere and not tiene:
                self.activas[nombre] = self.teclas[nombre]
                self.enviar(self.teclas[nombre], 1)
            elif tiene and not quiere:
                self.enviar(self.activas.pop(nombre), 0)


# ---------------------------------------------------------------- gamepads

def mapa_botones():
    m = {
        e.BTN_SOUTH: "b", e.BTN_EAST: "a", e.BTN_NORTH: "x", e.BTN_WEST: "y",
        e.BTN_TL: "l", e.BTN_TR: "r", e.BTN_TL2: "l", e.BTN_TR2: "r",
        e.BTN_SELECT: "select", e.BTN_START: "start",
        e.BTN_DPAD_UP: "up", e.BTN_DPAD_DOWN: "down",
        e.BTN_DPAD_LEFT: "left", e.BTN_DPAD_RIGHT: "right",
    }
    return m


def es_gamepad(dev):
    teclas = dev.capabilities().get(e.EV_KEY, [])
    return dev.name != NOMBRE_VIRTUAL and (e.BTN_SOUTH in teclas or e.BTN_START in teclas)


async def leer_gamepad(dev, mez, abiertos):
    fuente = f"{dev.name} ({dev.path})"
    botones = mapa_botones()
    ejes = {}
    for codigo, info in dev.capabilities(absinfo=True).get(e.EV_ABS, []):
        ejes[codigo] = info
    try:
        dev.grab()          # el control solo llega como teclado (evita entradas dobles)
    except OSError:
        pass
    print(f"Control conectado: {fuente}", flush=True)

    def direccion(codigo, valor, neg, pos):
        info = ejes.get(codigo)
        if codigo in (e.ABS_HAT0X, e.ABS_HAT0Y) or info is None:
            umbral_n, umbral_p = -1, 1
        else:
            centro = (info.min + info.max) / 2
            rango = (info.max - info.min) / 2 or 1
            umbral_n, umbral_p = centro - rango * 0.5, centro + rango * 0.5
        mez.boton(fuente, neg, valor <= umbral_n)
        mez.boton(fuente, pos, valor >= umbral_p)

    try:
        async for ev in dev.async_read_loop():
            if ev.type == e.EV_KEY:
                if ev.code == e.BTN_MODE and ev.value == 1:
                    mez.salir()                         # boton Home = salir del juego
                elif ev.code in botones and ev.value in (0, 1):
                    mez.boton(fuente, botones[ev.code], ev.value == 1)
                elif DEBUG and ev.value == 1:
                    print(f"{fuente}: boton sin asignar {ev.code}", flush=True)
            elif ev.type == e.EV_ABS:
                if ev.code in (e.ABS_HAT0X, e.ABS_X):
                    direccion(ev.code, ev.value, "left", "right")
                elif ev.code in (e.ABS_HAT0Y, e.ABS_Y):
                    direccion(ev.code, ev.value, "up", "down")
    except OSError:
        pass
    finally:
        print(f"Control desconectado: {fuente}", flush=True)
        mez.quitar_fuente(fuente)
        abiertos.discard(dev.path)


async def buscar_gamepads(mez):
    abiertos = set()
    while True:
        for ruta in evdev.list_devices():
            if ruta in abiertos:
                continue
            try:
                dev = evdev.InputDevice(ruta)
            except OSError:
                continue
            if es_gamepad(dev):
                abiertos.add(ruta)
                asyncio.ensure_future(leer_gamepad(dev, mez, abiertos))
            else:
                dev.close()
        await asyncio.sleep(2)


async def vigilar_modo(mez):
    while True:
        mez.cambiar_modo(mednafen_abierto())
        await asyncio.sleep(0.5)


# -------------------------------------------------------------------- main

def main():
    if evdev is None:
        sys.exit("Falta python3-evdev: sudo apt install python3-evdev")
    teclas = sorted({getattr(e, t) for t in list(TECLAS_MENU.values()) + list(TECLAS_MEDNAFEN.values()) + [TECLA_SALIR]}
                    | {e.KEY_ENTER})
    teclado = evdev.UInput({e.EV_KEY: teclas}, name=NOMBRE_VIRTUAL)

    def enviar(tecla, valor):
        teclado.write(e.EV_KEY, getattr(e, tecla), valor)
        teclado.syn()

    mez = Mezclador(enviar)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.create_task(buscar_gamepads(mez))
    loop.create_task(vigilar_modo(mez))
    loop.run_forever()


if __name__ == "__main__":
    main()
