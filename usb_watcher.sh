#!/bin/bash
# USB: al conectar una memoria pausa el juego, copia las ROMs
# nuevas y muestra en pantalla el resultado con las opciones para seguir.

# ---- Rutas ----
SCRIPTS="/home/embebidos/scripts"
DEST="/home/embebidos/roms"               # carpeta unica de ROMs (la misma que usa el menu)
SCRIPT="$SCRIPTS/sync_usb_roms.py"
DIALOG="$SCRIPTS/usb_dialog.py"
REPORT="/tmp/roms_importadas.txt"
LOG="/home/embebidos/logs/usb_watcher.log"
MNT_MANUAL="/mnt/usb_import_mnt"           # se usa solo si udisksctl no puede montar

# ---- Banderas ----
EXIT_FLAG="/tmp/usb_watcher_exit"
PAUSE_FLAG="/tmp/usb_watcher_pause"
MENU_FLAG="/tmp/usb_watcher_menu"
CHOICE_FLAG="/tmp/usb_watcher_choice"
DONE_FLAG="/tmp/usb_watcher_done"
RESUME_CMD="/tmp/usb_watcher_resume_cmd"
RESUME_CWD="/tmp/usb_watcher_resume_cwd"

mkdir -p "$(dirname "$LOG")" "$DEST"

LAST_DEV=""

log() {
	echo "$(date '+%F %T') $*" >> "$LOG"
}

# Primera particion de la primera memoria USB; si no tiene particiones, el disco
find_usb_part() {
	local disk part
	disk=$(lsblk -nrpo NAME,TYPE,TRAN | awk '$2=="disk" && $3=="usb" {print $1; exit}')
	[ -z "$disk" ] && return 0
	part=$(lsblk -nrpo NAME,TYPE "$disk" | awk '$2=="part" {print $1; exit}')
	echo "${part:-$disk}"
}

# Cierra un proceso de forma normal y, si no responde en 5 s, lo fuerza
stop_proc() {
	local pid="$1"
	kill -TERM "$pid" 2>/dev/null || return 0
	for _ in {1..20}; do
		kill -0 "$pid" 2>/dev/null || return 0
		sleep 0.25
	done
	kill -KILL "$pid" 2>/dev/null || true
}

# Si hay un juego abierto (Mednafen o MAME), guarda su comando para reanudarlo
# y lo cierra de forma normal (asi guarda la partida). Imprime el nombre del juego.
pause_game() {
	local pid arg name=""
	rm -f "$RESUME_CMD" "$RESUME_CWD"
	pid=$(pgrep -x 'mednafen|mame' | tail -n 1)
	[ -z "$pid" ] && return 0

	cp "/proc/$pid/cmdline" "$RESUME_CMD" 2>/dev/null
	readlink "/proc/$pid/cwd" > "$RESUME_CWD" 2>/dev/null
	# El menu siempre pone el juego como ultimo argumento
	while IFS= read -r -d '' arg; do
		name="$arg"
	done < "$RESUME_CMD"

	log "Pausando juego (pid $pid): $name"
	stop_proc "$pid"
	name=$(basename "$name")
	echo "${name%.*}"
}

# Cierra el menu para liberar la pantalla (start_console.sh no lo reabre
# mientras exista la bandera de pausa)
close_menu() {
	local pid
	for pid in $(pgrep -f "$SCRIPTS/menu_ui.py"); do
		stop_proc "$pid"
	done
}

# Vuelve a abrir el juego con el mismo comando, en segundo plano; al salir
# del juego se quita la pausa y el menu regresa solo
resume_game() {
	local cwd args
	cwd=$(cat "$RESUME_CWD" 2>/dev/null)
	mapfile -d '' -t args < "$RESUME_CMD"
	log "Reanudando: ${args[*]}"
	(
		cd "${cwd:-/home/embebidos}" || exit 1
		"${args[@]}" >> /tmp/momichi_emulador.log 2>&1
		rm -f "$PAUSE_FLAG"
	) &
}

MOUNT_MODE=""

mount_usb() {
	local dev="$1" mnt
	if udisksctl mount -b "$dev" -o ro >> "$LOG" 2>&1; then
		MOUNT_MODE="udisks"
	elif sudo -n mkdir -p "$MNT_MANUAL" && sudo -n mount -o ro "$dev" "$MNT_MANUAL" >> "$LOG" 2>&1; then
		MOUNT_MODE="manual"
	else
		return 1
	fi
	mnt=$(lsblk -nrpo MOUNTPOINT "$dev" | head -n 1)
	[ -n "$mnt" ] && [ -d "$mnt" ] && echo "$mnt"
}

umount_usb() {
	local dev="$1"
	if [ "$MOUNT_MODE" = "udisks" ]; then
		udisksctl unmount -b "$dev" >> "$LOG" 2>&1 || true
	elif [ "$MOUNT_MODE" = "manual" ]; then
		sudo -n umount "$MNT_MANUAL" >> "$LOG" 2>&1 || true
	fi
	MOUNT_MODE=""
}

handle_usb() {
	local dev="$1" game mnt dpid option

	touch "$PAUSE_FLAG"
	game=$(pause_game)
	close_menu

	rm -f "$REPORT" "$DONE_FLAG" "$CHOICE_FLAG"
	touch "$MENU_FLAG"

	# Pantalla de copia y despues el resultado con las opciones
	python3 "$DIALOG" "$REPORT" "$DONE_FLAG" "$CHOICE_FLAG" "$game" >> "$LOG" 2>&1 &
	dpid=$!

	if mnt=$(mount_usb "$dev") && [ -n "$mnt" ]; then
		log "Importando ROMs desde $mnt hacia $DEST"
		python3 "$SCRIPT" "$mnt" "$DEST" "$REPORT" >> "$LOG" 2>&1 \
			|| echo "!El importador reporto un error." >> "$REPORT"
		umount_usb "$dev"
	else
		log "ERROR: no se pudo montar $dev"
		echo "!No se pudo leer la memoria USB." > "$REPORT"
	fi
	touch "$DONE_FLAG"

	# Espera a que se elija una opcion; si la pantalla falla, regresa al menu
	wait "$dpid"
	option=$(cat "$CHOICE_FLAG" 2>/dev/null)
	rm -f "$CHOICE_FLAG" "$MENU_FLAG" "$DONE_FLAG"

	if [ "$option" = "1" ] && [ -s "$RESUME_CMD" ]; then
		resume_game
	else
		log "Regresando al menu de titulos"
		rm -f "$PAUSE_FLAG"
	fi
}

while true; do
	[ -f "$EXIT_FLAG" ] && exit 0
	DEV=$(find_usb_part 2>/dev/null || true)
	if [ -n "$DEV" ] && [ -b "$DEV" ]; then
		if [ "$DEV" != "$LAST_DEV" ]; then
			LAST_DEV="$DEV"
			log "USB detectada: $DEV"
			handle_usb "$DEV"
		fi
	else
		LAST_DEV=""
	fi
	sleep 1
done
