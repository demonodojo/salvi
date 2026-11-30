# salvi

Un vi escrito en [sal](https://github.com/demonodojo/sal) que corre en Linux y en [soso](https://github.com/demonodojo/soso).

```sh
./build.sh                    # ./salvi (Linux) y ./salvi-soso (soso)
./salvi [+N] [fichero]
```

En soso se distribuye como paquete de aplicación: no va en la imagen, lo
instala el usuario.

```sh
soso-pkg instalar salvi      # dentro de soso; queda en /var/paquetes/salvi
salvi nota.txt
```

El paquete se publica en el catálogo de este repositorio, [`paquetes/`](paquetes/),
que `soso-pkg` consulta por defecto
(`https://raw.githubusercontent.com/demonodojo/salvi/main/paquetes`). Al empujar
un tag `vX.Y.Z`, el workflow de release compila el paquete con la receta de soso,
lo cuelga de la release y sube `paquetes/salvi/X.Y.Z/` y el índice a `main`: desde
ese momento `soso-pkg actualizar` lo instala. No hay que tocar soso.

Para empaquetar a mano, pon la versión en `SALVI_VERSION`
(`../soso/xtask/src/pkg_pack.rs`) y ejecuta en soso `cargo xtask pkg-pack salvi`:
compila con `./build.sh soso`, deja el paquete en `paquetes/salvi/<versión>/` de
este repositorio y rehace `paquetes/indice.txt`. Una versión ya publicada no se
puede cambiar: si el contenido difiere, falla y hay que subir la versión.

## Qué hay

| | |
|---|---|
| Modos | normal, inserción (`i a I A o O`), reemplazo (`R`), visual (`v`, `V`), órdenes (`:`), búsqueda (`/ ?`) |
| Movimientos | `h j k l` y flechas, `w b e W B E`, `0 ^ $ \|`, `gg G` con cuenta, `f F t T ; ,`, `%`, `{ }`, `H M L`, `+ - Intro` |
| Operadores | `d c y > <` con cualquier movimiento, dobles (`dd cc yy >> <<`), cuentas (`2d3w`) |
| Órdenes | `x X D C s S Y p P J gJ r ~ u Ctrl-R .` |
| Visual | `d x y c s > < ~ u U J p :` y `o` para cambiar de extremo |
| Desplazamiento | `Ctrl-F Ctrl-B Ctrl-D Ctrl-U Ctrl-E Ctrl-Y`, RePág/AvPág |
| Búsqueda | `/` `?` `n` `N` `*` `#` (texto literal; `*` y `#` por palabra entera) |
| `:` | `w [f]`, `q[!]`, `wq`, `x`, `ZZ`, `ZQ`, `e[!] [f]`, `r f`, `N`, `$`, rangos `N,M` `%` `.`, `s/pat/rep/[g]`, `d`, `y`, `j`, `set`, `help` |
| `:set` | `nu`/`nonu`, `ts=N`, `sw=N`, `et`/`noet`, `ai`/`noai`, `wrap`/`nowrap`, `lines=N`, `columns=N` |
| Texto | UTF-8 (el cursor salta caracteres completos), tabuladores, deshacer ilimitado |
| Líneas largas | se ajustan a la pantalla, como en vi; `:set nowrap` vuelve al desplazamiento horizontal |

## Cómo funciona en cada sistema

- **Linux**: la tty se pasa a modo crudo con `stty raw -echo` y se restaura
  con lo que guardó `stty -g`; el tamaño sale de `stty size`. Usa la pantalla
  alternativa del terminal.
- **soso**: la tty ya entrega los bytes sin eco ni línea, así que no hace
  falta `stty` (si no se puede lanzar, se asume consola cruda). El tamaño se
  pide con `SYS_TTY_SIZE`, que devuelve el de la consola o de la pty del
  escritorio; si no responde, se usan `LINES`/`COLUMNS` o 80×24, y se puede
  cambiar con `:set lines=N columns=N`. La tty de soso convierte Ctrl-D en
  un `read` de 0 bytes: salvi lo vuelve a tratar como Ctrl-D. Ctrl-C manda
  SIGINT y soso no tiene manejadores: mata el editor.
- Una tecla Esc se distingue de una secuencia (flechas…) porque la secuencia
  llega en la misma lectura; en Linux además se espera 25 ms.

## Límites conocidos

- Búsqueda y `:s` sin expresiones regulares (soso no tiene `regcomp`).
- Un solo buffer y un solo registro sin nombre; sin marcas, macros ni `:!`.
- La cuenta no repite inserciones (`3ia<Esc>` inserta una `a`).
- Caracteres anchos (CJK, emoji) cuentan como una columna.
- Fichero con bytes NUL: se corta en el primero (las cadenas de sal son C).

## Pruebas

```sh
python3 tests/run_tests.py ./salvi        # 83 casos en una pty de Linux
python3 tests/soso_qemu.py               # la misma suite y extras en soso (QEMU)
python3 tests/soso_qemu.py -k flecha     # sólo los casos cuyo nombre contiene «flecha»
```

`soso_qemu.py` monta su propio rootfs en `target/soso-test` con utilidades de
`../soso/rootfs/bin` (incluido `soso-pkg`) y un repositorio local con el
paquete de `../soso/rootfs/share/paquetes/salvi/`; dentro de soso ejecuta
`soso-pkg instalar salvi --origen /share/paquetes` y luego `salvi`. No
modifica el árbol de soso.

Corre los 83 casos de `run_tests.py` y añade los que sólo tienen sentido en la
consola de soso: flechas y teclas especiales (Home/End/Supr), una flecha
partida en dos lecturas, `+N`, Ctrl-H, UTF-8 con emoji, `:x`, ruta relativa,
`:w` sobre un buffer nuevo y la reinstalación del paquete.

## CI y releases

`.github/workflows/ci.yml` compila en cada push y en cada PR y pasa
`tests/run_tests.py` sobre el binario de Linux. El compilador `sal` no se
construye: lo baja de su última release con `scripts/obtener-sal.sh`.

Ese binario lleva grabadas en compilación las rutas de `std/` y `runtime/` de
la máquina donde se construyó, así que `scripts/preparar-sal.sh` clona `sal`
en `../sal`, exporta `SAL_STD=../sal/std` y enlaza `runtime/` en la raíz del
proyecto. Sin eso fallan `sal install` («… is not a directory (set
SAL_STD)») y la compilación («…/runtime/sal_runtime.c: No such file or
directory»).

El caché se invalida con lo que de verdad cambia: el compilador se guarda
bajo la etiqueta resuelta de la release de `sal` (no bajo `latest`) y el
build de soso bajo el commit de `SOSO_REF`, con el build anterior como
respaldo para recompilar solo lo necesario.

Para publicar una versión, sube un tag `v*`:

```sh
git tag v0.3.0 && git push origin v0.3.0
```

`.github/workflows/release.yml` compila salvi, pasa las pruebas, clona
`../soso`, prepara Sal con `cargo xtask sal-build` (la versión publicada que
fija `config/sal-version` de soso),
fija `SALVI_VERSION` en ese checkout al del tag, trae `paquetes/` de `main`,
ejecuta `cargo xtask pkg-pack salvi` (que escribe en ese `paquetes/` y rehace
el índice) y publica una release con `salvi-<versión>-x86_64-linux.tar.gz` y
`salvi-<versión>-soso.tar.gz` (`paquete.txt` y `paquete.pack`). Después sube
`paquetes/` a `main` en un commit «Paquete soso <versión>»; las prerreleases
(`v1.0.0-rc1`) no llegan al catálogo.

Variables de repositorio opcionales (Settings → Variables):

| Variable | Por defecto | Uso |
|---|---|---|
| `SAL_REPO` | `<dueño>/sal` | Repositorio del compilador |
| `SAL_VERSION` | `latest` | Tag de la release de `sal` a usar |
| `SOSO_REPO` | `<dueño>/soso` | Repositorio de soso, para el paquete |
| `SOSO_REF` | `main` | Rama de soso con la que empaquetar |

La versión del paquete sale del tag: el workflow reescribe `SALVI_VERSION` en
el checkout de soso antes de empaquetar y falla si el paquete generado no
coincide con el tag. `soso` solo necesita su `SALVI_VERSION` para empaquetar
en local.

## Código

| Ruta | Contenido |
|---|---|
| `src/salvi.sal` | argumentos y arranque |
| `src/term/` | terminal (modo crudo, tamaño, escritura) y lectura de teclas |
| `src/text/` | buffer de líneas, UTF-8 y movimientos de vi |
| `src/editor/editor.sal` | estado del editor y todos los modos |
| `src/editor/render.sal`, `ex.sal` | pintado de líneas y ayudas de `:` |

Fallos de sal encontrados por el camino: [docs/bugs-sal.md](docs/bugs-sal.md).

## Licencia

MIT. Ver [LICENSE](LICENSE).
