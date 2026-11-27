import hashlib
import os
import shutil
import sys

USB_DIR = sys.argv[1] if len(sys.argv) > 1 else "/mnt/usb"
ROMS_DIR = sys.argv[2] if len(sys.argv) > 2 else "/home/embebidos/roms"
REPORT_FILE = sys.argv[3] if len(sys.argv) > 3 else "/tmp/roms_importadas.txt"

# Cartuchos de consola (Mednafen) y arcade (MAME)
EXTS = (".nes", ".sfc", ".smc", ".gba", ".gb", ".gbc", ".md", ".gen",
        ".zip", ".7z")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def es_rom(fname):
    # Los archivos "._algo" los crea macOS en las memorias; no son ROMs
    return fname.lower().endswith(EXTS) and not fname.startswith(".")


os.makedirs(ROMS_DIR, exist_ok=True)

existing_hashes = set()
existing_names = set()

for fname in os.listdir(ROMS_DIR):
    fpath = os.path.join(ROMS_DIR, fname)
    if os.path.isfile(fpath) and es_rom(fname):
        existing_names.add(fname.lower())
        existing_hashes.add(sha256_file(fpath))

copied = []
errors = 0

for root, dirs, files in os.walk(USB_DIR):
    # No entra a carpetas ocultas ni de sistema (.Trashes, System Volume Information...)
    dirs[:] = [d for d in dirs if not d.startswith(".") and d != "System Volume Information"]
    for fname in sorted(files):
        if not es_rom(fname):
            continue

        src = os.path.join(root, fname)
        try:
            fhash = sha256_file(src)

            if fname.lower() in existing_names or fhash in existing_hashes:
                continue

            # Se copia con otro nombre y luego se renombra, para que el menu
            # nunca vea un archivo a medio copiar
            dst = os.path.join(ROMS_DIR, fname)
            tmp = dst + ".copiando"
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)
        except OSError as e:
            print(f"No se pudo copiar {fname}: {e}")
            errors += 1
            continue

        existing_names.add(fname.lower())
        existing_hashes.add(fhash)
        copied.append(fname)

os.sync()

with open(REPORT_FILE, "a", encoding="utf-8") as out:
    for item in copied:
        out.write(item + "\n")
    if errors:
        out.write(f"!{errors} archivo(s) no se pudieron copiar.\n")

print(f"ROMs nuevas importadas: {len(copied)}")
