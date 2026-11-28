#!/usr/bin/env python3
"""Prueba de salvi dentro de soso, en QEMU, por la consola serie.

Monta un rootfs propio en target/soso-test (no toca el árbol de soso) con
las utilidades mínimas de soso, `soso-pkg` y un repositorio local de paquetes
con salvi. Dentro de soso instala salvi con `soso-pkg instalar salvi --origen`
(no va en /bin: sosh lo encuentra por /var/paquetes/comandos) y edita
ficheros tecleando por la consola serie.

    python3 tests/soso_qemu.py [directorio-del-paquete] [-k filtro]

Los casos son los mismos de `run_tests.py` (la suite de Linux) más unos
cuantos que sólo tienen sentido en la consola de soso: flechas y teclas
especiales, `+N`, Ctrl-H, UTF-8 con emoji y reinstalación del paquete.

El paquete por defecto es ../soso/rootfs/share/paquetes/salvi/<versión más
reciente> (`cargo xtask pkg-pack salvi`). Necesita en ../soso:
target/soso-uefi.img, target/release/mkfs-soso y rootfs/bin con init, sosh,
cat y soso-pkg; y OVMF en /usr/share/OVMF.
"""
import os
import pathlib
import re
import selectors
import shutil
import subprocess
import sys
import time

from run_tests import CASES as CASOS_LINUX

HERE = pathlib.Path(__file__).resolve().parents[1]
SOSO = pathlib.Path(os.environ.get("SOSO_DIR", HERE.parent / "soso"))
OUT = HERE / "target/soso-test"
ROOT = OUT / "rootfs"
ESC = "\x1b"

# Además de la suite de Linux, lo que sólo se puede probar en soso:
# (nombre, texto inicial, teclas, texto esperado, opciones)
CASOS_SOSO = [
    ("flechas con home/end/supr", "abc\ndef\n", "\x1b[Fx\x1b[Hx\x1b[B\x1b[3~:wq\r", "b\nef\n", {}),
    ("supr", "abc\n", "\x1b[3~:wq\r", "bc\n", {}),
    ("+N abre en la línea N", "1\n2\n3\n4\n5\n", "x:wq\r", "1\n2\n\n4\n5\n", {"argv": "+3"}),
    ("utf8 emoji x", "a\U0001f600b\n", "lx:wq\r", "ab\n", {}),
    ("ctrl-h borra", "", "iab\x08c" + ESC + ":wq\r", "ac\n", {}),
    ("salir con :x", "a\n", "x:x\r", "\n", {}),
    ("ruta relativa", "uno\ndos\n", "x:wq\r", "no\ndos\n", {"dir": "/pruebas", "fichero": "relativo.txt"}),
    ("guardar buffer nuevo con :w", None, "inuevo" + ESC + ":w {path}\r:q\r", "nuevo\n", {"sin_fichero": True}),
    # Si la secuencia de flecha llega partida (ESC en una lectura y «[B» en
    # la siguiente, dentro de los 25 ms de margen), salvi no debe tomarla por
    # un Esc seguido de teclas.
    ("flecha partida en dos lecturas", "uno\ndos\n", "\x1b[Bx:wq\r", "uno\nos\n", {"separar_esc": True}),
]


def casos():
    """La suite de Linux (4-tuplas) y los extras, todos con opciones."""
    todos = [(n, t, k, w, {}) for n, t, k, w in CASOS_LINUX]
    nombres = {n for n, _, _, _, _ in todos}
    for caso in CASOS_SOSO:
        if caso[0] not in nombres:
            todos.append(caso)
    return todos


def teclas_en_trozos(keys):
    """Trocea las teclas dejando entera cada secuencia CSI/SS3.

    Un ESC suelto va solo (si no, se confundiría con una secuencia); las
    flechas y demás van en un solo write, como llegan de una terminal real.
    """
    trozos = []
    i = 0
    while i < len(keys):
        if keys[i] == ESC and i + 1 < len(keys) and keys[i + 1] in "[O":
            j = i + 2
            if keys[i + 1] == "[":
                while j < len(keys) and not ("@" <= keys[j] <= "~"):
                    j += 1
                j = min(j + 1, len(keys))
            else:
                j = min(j + 1, len(keys))
            trozos.append(keys[i:j])
            i = j
        else:
            trozos.append(keys[i])
            i += 1
    return trozos


def teclas_partidas(keys):
    """Parte sólo el ESC inicial de su secuencia; el resto va en un write.

    Así se simula el corte real (ESC en una lectura y «[B» en la siguiente)
    sin separar además «[» de «B», que llegaría fuera del margen de 25 ms.
    """
    trozos = teclas_en_trozos(keys)
    if trozos and trozos[0].startswith(ESC) and len(trozos[0]) > 1:
        trozos = [ESC, trozos[0][1:]] + trozos[1:]
    return trozos


def paquete_por_defecto():
    base = SOSO / "rootfs/share/paquetes/salvi"
    versiones = sorted((d for d in base.iterdir() if d.is_dir()),
                       key=lambda d: [int(x) for x in d.name.split(".")])
    return versiones[-1]


def preparar(paquete, lista):
    """`lista` son pares (índice original, caso)."""
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for d in ["bin", "etc", "tmp", "var/paquetes", "pruebas"]:
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    (ROOT / "etc/soso-release").write_text("salvi-test\n")
    for name in ["init", "sosh", "echo", "cat", "rm", "halt", "soso-pkg"]:
        src = SOSO / "rootfs/bin" / name
        if src.exists():
            shutil.copy2(src, ROOT / "bin" / name)
    # Repositorio local con solo salvi, en el formato del índice publicado.
    repo = ROOT / "share/paquetes"
    destino = repo / "salvi" / paquete.name
    destino.mkdir(parents=True)
    for f in ["paquete.txt", "paquete.pack"]:
        shutil.copy2(paquete / f, destino / f)
    filas = [l for l in (paquete.parents[1] / "indice.txt").read_text().splitlines()
             if l.startswith(f"p salvi {paquete.name} ")]
    if not filas:
        raise SystemExit(f"indice.txt no lista salvi {paquete.name}; ejecuta cargo xtask pkg-pack salvi")
    (repo / "indice.txt").write_text("SOSOPKG indice v1\n" + filas[0] + "\n")
    for i, (_, text, _, _, opts) in lista:
        if text is not None:
            nombre = opts.get("fichero", f"c{i}.txt")
            (ROOT / "pruebas" / nombre).write_bytes(text.encode())
    (ROOT / "pruebas/otro.txt").write_text("leido\n")
    subprocess.run([str(SOSO / "target/release/mkfs-soso"), str(ROOT), str(OUT / "data.img"), "256"],
                   check=True, stdout=subprocess.DEVNULL)


def main():
    args = sys.argv[1:]
    filt = None
    if "-k" in args:
        i = args.index("-k")
        filt = args[i + 1]
        del args[i:i + 2]
    paquete = pathlib.Path(args[0]).resolve() if args else paquete_por_defecto()
    lista = [(i, c) for i, c in enumerate(casos()) if not filt or filt in c[0]]
    OUT.mkdir(parents=True, exist_ok=True)
    preparar(paquete, lista)
    shutil.copy2(SOSO / "target/soso-uefi.img", OUT / "boot.img")
    shutil.copy2("/usr/share/OVMF/OVMF_VARS_4M.fd", OUT / "vars.fd")
    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    cmd = ["qemu-system-x86_64", "-machine", "q35", "-cpu", "max", "-m", "1024", "-smp", "2",
           "-accel", "kvm" if kvm else "tcg",
           "-drive", "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
           "-drive", f"if=pflash,format=raw,file={OUT}/vars.fd",
           "-drive", f"format=raw,file={OUT}/boot.img",
           "-drive", f"if=none,id=root,format=raw,file={OUT}/data.img",
           "-device", "virtio-blk-pci,drive=root", "-nic", "none", "-display", "none",
           "-serial", "stdio", "-monitor", "none", "-no-reboot"]
    log = open(OUT / "serial.log", "wb")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    sel = selectors.DefaultSelector()
    sel.register(proc.stdout, selectors.EVENT_READ)
    total = bytearray()

    def leer(segundos):
        end = time.monotonic() + segundos
        while time.monotonic() < end:
            for key, _ in sel.select(0.05):
                data = os.read(key.fd, 65536)
                if not data:
                    raise RuntimeError(f"QEMU terminó: {proc.poll()}")
                log.write(data)
                log.flush()
                total.extend(data)

    def esperar(pattern, timeout=120):
        start = len(total)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            m = re.search(pattern, total[start:])
            if m:
                return bytes(total[start:]).decode("utf8", "replace")
            leer(0.2)
        raise RuntimeError(f"timeout esperando {pattern!r}; ver {OUT}/serial.log")

    def escribir(s):
        proc.stdin.write(s.encode())
        proc.stdin.flush()

    def teclear(keys, separar_esc=False):
        trozos = teclas_partidas(keys) if separar_esc else teclas_en_trozos(keys)
        for trozo in trozos:
            escribir(trozo)
            # Un ESC solo necesita margen para no pegarse al byte siguiente.
            # Al forzar el corte se usa menos de los 25 ms que salvi espera.
            if trozo == ESC:
                if separar_esc:
                    # `leer` puede bloquear hasta 50 ms en el select; aquí hace
                    # falta un corte corto de verdad, dentro de los 25 ms.
                    time.sleep(0.005)
                else:
                    leer(0.08)
            else:
                leer(0.02)

    def recuperar():
        """Mata salvi con Ctrl-C y espera el prompt otra vez."""
        escribir("\x03")
        leer(0.3)
        escribir("\r")
        try:
            esperar(rb"\$ ", 10)
            return True
        except RuntimeError:
            return False

    fallos = 0
    total_casos = 0
    try:
        esperar(rb"\$ ", 180)
        escribir("soso-pkg instalar salvi --origen /share/paquetes\n")
        escribir("echo FIN_INSTALAR\n")
        out = esperar(rb"\nFIN_INSTALAR\r?\n", 60)
        print(re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out).replace("\r", "").strip(), flush=True)
        if (ROOT / "bin/salvi").exists():
            raise SystemExit("salvi no debería estar en /bin del rootfs de prueba")
        for i, (name, _, keys, want, opts) in lista:
            total_casos += 1
            path = f"/pruebas/c{i}.txt"
            if "fichero" in opts:
                path = f"{opts['dir']}/{opts['fichero']}"
            argv = opts.get("argv", "")
            nombre_fichero = path.rsplit("/", 1)[-1]
            if opts.get("sin_fichero"):
                comando = f"salvi {argv}" if argv else "salvi"
            else:
                fichero = nombre_fichero if opts.get("dir") else path
                comando = f"salvi {argv} {fichero}" if argv else f"salvi {fichero}"
            keys = keys.replace("{other}", "/pruebas/otro.txt").replace("{path}", path)
            try:
                if opts.get("dir"):
                    escribir(f"cd {opts['dir']}\n")
                escribir(comando + "\n")
                esperar(rb"\x1b\[\?25h", 30)  # primer pintado
                leer(0.3)
                teclear(keys, opts.get("separar_esc", False))
                if opts.get("dir"):
                    escribir("cd /\n")
                marca = f"FIN_{i}"
                escribir(f"cat {path}\n")
                escribir(f"echo {marca}\n")
                out = esperar(rf"\n{marca}\r?\n".encode(), 30)
                out = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out).replace("\r", "")
                # Lo que hay entre el eco de `cat …` y el siguiente indicador `$ `.
                got = out.split(f"cat {path}\n", 1)[-1].split("$ echo", 1)[0]
                ok = got == want
                if not ok:
                    fallos += 1
                    print(f"FALLO {name}: esperado {want!r}, obtenido {got!r}", flush=True)
                else:
                    print(f"ok    {name}", flush=True)
            except Exception as e:  # noqa: BLE001 - se informa y se sigue con el resto
                fallos += 1
                print(f"FALLO {name}: {e}", flush=True)
                if not recuperar():
                    print("no pude recuperar la consola; paro el resto", flush=True)
                    break
        # El paquete se puede reinstalar y el binario sigue funcionando.
        total_casos += 1
        escritura = "x"
        escribir("soso-pkg instalar salvi --origen /share/paquetes --forzar\n")
        escribir("echo FIN_REINSTALAR\n")
        try:
            esperar(rb"\nFIN_REINSTALAR\r?\n", 60)
            escribir("salvi /pruebas/otro.txt\n")
            esperar(rb"\x1b\[\?25h", 30)
            leer(0.3)
            teclear(escritura + ":wq\r")
            escribir("cat /pruebas/otro.txt\n")
            escribir("echo FIN_REINSTALADO\n")
            out = esperar(rb"\nFIN_REINSTALADO\r?\n", 30)
            out = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out).replace("\r", "")
            got = out.split("cat /pruebas/otro.txt\n", 1)[-1].split("$ echo", 1)[0]
            if got != "eido\n":
                fallos += 1
                print(f"FALLO reinstalar el paquete: esperado 'eido\\n', obtenido {got!r}", flush=True)
            else:
                print("ok    reinstalar el paquete", flush=True)
        except Exception as e:  # noqa: BLE001
            fallos += 1
            print(f"FALLO reinstalar el paquete: {e}", flush=True)
        print(f"\n{total_casos - fallos}/{total_casos} correctos en soso", flush=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        sel.close()
        log.close()
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
