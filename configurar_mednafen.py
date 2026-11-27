#!/usr/bin/env python3
# MomichiStation - deja lista la configuracion de Mednafen
# (~/.mednafen/mednafen.cfg): pantalla completa, guardado automatico y los
# botones de cada consola asignados a las teclas que manda control_momichi.py.
# Se puede correr las veces que sea; solo cambia estas lineas.

import os

CFG = os.path.expanduser("~/.mednafen/mednafen.cfg")

# Codigos de tecla de Mednafen (scancodes de SDL)
ARRIBA, ABAJO, IZQ, DER = 82, 81, 80, 79
K_X, K_Z, K_S, K_A, K_Q, K_W, K_C, ENTER, ESC = 27, 29, 22, 4, 20, 26, 6, 40, 41


def tecla(codigo):
    return f"keyboard 0x0 {codigo}"


# Boton del control -> tecla (debe coincidir con TECLAS_MEDNAFEN de control_momichi.py)
#   A = X   B = Z   X = S   Y = A   L = Q   R = W   Select = C   Start = Enter
DIRECCIONES = {"up": ARRIBA, "down": ABAJO, "left": IZQ, "right": DER}

AJUSTES = {
    "autosave": "1",                     # guarda la partida al salir y la recupera al volver
    "video.fs": "1",                     # pantalla completa
    "video.driver": "sdl",               # salida de video compatible con la Raspberry sin escritorio
    "command.exit": tecla(ESC),          # Esc (Select+Start en el control) cierra el juego
    "command.input_config1": "keyboard 0x0 30+alt+shift",   # configurar control: solo Alt+Shift+1
}


def consola(prefijo, botones):
    for nombre, codigo in {**DIRECCIONES, **botones}.items():
        AJUSTES[f"{prefijo}.{nombre}"] = tecla(codigo)


consola("nes.input.port1.gamepad", {"a": K_X, "b": K_Z, "select": K_C, "start": ENTER})
consola("snes_faust.input.port1.gamepad", {"a": K_X, "b": K_Z, "x": K_S, "y": K_A,
                                          "l": K_Q, "r": K_W, "select": K_C, "start": ENTER})
consola("snes.input.port1.gamepad", {"a": K_X, "b": K_Z, "x": K_S, "y": K_A,
                                    "l": K_Q, "r": K_W, "select": K_C, "start": ENTER})
consola("gba.input.builtin.gamepad", {"a": K_X, "b": K_Z, "shoulder_l": K_Q, "shoulder_r": K_W,
                                     "select": K_C, "start": ENTER})
consola("gb.input.builtin.gamepad", {"a": K_X, "b": K_Z, "select": K_C, "start": ENTER})
consola("md.input.port1.gamepad", {"a": K_A, "b": K_Z, "c": K_X, "start": ENTER})


def main():
    os.makedirs(os.path.dirname(CFG), exist_ok=True)
    lineas = []
    if os.path.isfile(CFG):
        with open(CFG, encoding="utf-8", errors="ignore") as f:
            lineas = f.read().splitlines()

    pendientes = dict(AJUSTES)
    for i, linea in enumerate(lineas):
        clave = linea.split(" ", 1)[0]
        if clave in pendientes:
            lineas[i] = f"{clave} {pendientes.pop(clave)}"
    lineas += [f"{clave} {valor}" for clave, valor in pendientes.items()]

    with open(CFG, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    print(f"Configuracion de Mednafen lista: {CFG} ({len(AJUSTES)} ajustes)")


if __name__ == "__main__":
    main()
