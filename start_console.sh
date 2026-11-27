#!/usr/bin/env bash
# Arranque de la consola: intro, vigilante de USB y menu de juegos
VIDEO_PATH="/home/embebidos/splash/intro.mp4"
SCRIPTS="/home/embebidos/scripts"

PAUSE_FLAG="/tmp/usb_watcher_pause"   # existe mientras se atiende una USB
EXIT_FLAG="/tmp/usb_watcher_exit"     # le indica al vigilante que termine

export TERM="${TERM:-linux}"
export SDL_VIDEODRIVER="${SDL_VIDEODRIVER:-kmsdrm}"

setterm -cursor off 2>/dev/null || true
clear

# Limpia banderas que pudieron quedar de un apagado anterior
rm -f "$PAUSE_FLAG" "$EXIT_FLAG" /tmp/usb_watcher_menu /tmp/usb_watcher_choice /tmp/usb_watcher_done

if [ -f "$VIDEO_PATH" ]; then
    if command -v mpv >/dev/null 2>&1; then
        mpv --fullscreen --really-quiet --no-terminal "$VIDEO_PATH" >/dev/null 2>&1 || true
    elif command -v ffplay >/dev/null 2>&1; then
        ffplay -fs -nodisp -autoexit -loglevel quiet "$VIDEO_PATH" >/dev/null 2>&1 || true
    fi
fi

# El vigilante de USB arranca despues de la intro para no encimarse con el video
bash "$SCRIPTS/usb_watcher.sh" >/dev/null 2>&1 &
WATCHER_PID=$!
trap 'touch "$EXIT_FLAG"; kill "$WATCHER_PID" 2>/dev/null || true' EXIT

while true; do
    # Mientras se copia una USB (o se reanuda un juego) el menu no se abre
    while [ -f "$PAUSE_FLAG" ]; do
        sleep 0.5
    done
    setterm -cursor off 2>/dev/null || true
    python3 "$SCRIPTS/menu_ui.py" >> /tmp/menu_ui.log 2>&1
    sleep 0.5
done
