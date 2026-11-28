# Historial de cambios

Todos los cambios relevantes de salvi. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y la versión sigue
[SemVer](https://semver.org/lang/es/).

## [0.3.0] - 2026-11-28

### Añadido

- Este `CHANGELOG.md` con el historial de cada versión.

### Cambiado

- El catálogo de paquetes de soso vive en [`paquetes/`](paquetes/) de este
  repositorio: `soso-pkg` lo consulta por defecto y el workflow de release sube
  el paquete y el índice a `main` en cada tag.
- Una versión ya publicada no se puede cambiar: si el paquete generado difiere
  del que hay en el catálogo, el empaquetado falla y hay que subir la versión.

## [0.2.0] - 2026-11-28

### Añadido

- Ajuste de línea a la pantalla, activado por defecto como en vi: las líneas
  largas se pintan en varios tramos y el cursor se mueve por columnas de
  pantalla. `:set nowrap` vuelve al desplazamiento horizontal.
- Repintado al cambiar el tamaño de la terminal: el editor vuelve a medirla al
  agotarse la espera de la próxima tecla, recoloca el cursor y repinta.
- En soso el tamaño se pide a la consola con `SYS_TTY_SIZE`, con `LINES`/
  `COLUMNS` o 80×24 como respaldo.
- `tests/soso_qemu.py` reutiliza los casos de `run_tests.py` y añade los que
  sólo tienen sentido en la consola de soso (Home/End/Supr, flechas partidas,
  `+N`, Ctrl-H, emoji, `:x`, `:w` sobre un buffer nuevo, reinstalación del
  paquete). Nuevo `-k` para filtrar por nombre de caso.

### Cambiado

- La versión del paquete sale del tag: el workflow reescribe `SALVI_VERSION`
  en su copia de soso y falla si no coincide con el tag.

## [0.1.0] - 2026-11-16

### Añadido

- Primera versión de salvi, un vi escrito en sal que corre en Linux y en soso.
- Modos normal, inserción (`i a I A o O`), reemplazo (`R`), visual (`v`, `V`),
  órdenes (`:`) y búsqueda (`/ ?`).
- Movimientos de vi (`hjkl` y flechas, `w b e W B E`, `0 ^ $ |`, `gg G`,
  `f F t T ; ,`, `%`, `{ }`, `H M L`, `+ -`), operadores (`d c y > <` con
  movimientos, dobles, cuentas), órdenes de edición (`x X D C s S Y p P J gJ
  r ~ u Ctrl-R .`) y desplazamiento por pantalla.
- Órdenes de `:`: `w`, `q`, `wq`, `x`, `e`, `r`, `N`, `$`, rangos, `s` sin
  expresiones regulares, `d`, `y`, `j`, `set` y `help`, con `:set` de
  numeración (`nu`), tabuladores (`ts`, `sw`, `et`), sangrado automático
  (`ai`) y tamaño de pantalla (`lines`, `columns`).
- Texto en UTF-8 con el cursor sobre caracteres completos, tabuladores y
  deshacer ilimitado.
- Terminal: modo crudo y pantalla alternativa en Linux, consola ya cruda en
  soso, y espera de 25 ms en Linux para distinguir Esc de una secuencia.
- Empaquetado para soso (`soso-pkg instalar salvi`) y pruebas en una pty de
  Linux más una suite en soso bajo QEMU.
- CI en cada push y PR, y release automática al subir un tag `v*` con los
  paquetes de Linux y de soso.

[0.3.0]: https://github.com/demonodojo/salvi/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/demonodojo/salvi/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/demonodojo/salvi/releases/tag/v0.1.0
