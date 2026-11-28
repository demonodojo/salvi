# Paquetes de salvi para soso

Catálogo de [soso](https://github.com/demonodojo/soso) servido tal cual por
`raw.githubusercontent.com`:

```text
https://raw.githubusercontent.com/demonodojo/salvi/main/paquetes
```

`soso-pkg` lo consulta por defecto junto a los de soso y Sal (`ORIGEN_SALVI`).
Las versiones anteriores a la 0.2.0 están en el catálogo de soso.

- `indice.txt` — índice `SOSOPKG indice v1`.
- `salvi/<versión>/paquete.txt` y `paquete.pack` — manifiesto y contenido.

No se edita a mano: lo escribe el workflow de release al empujar un tag, o
`cargo xtask pkg-pack salvi` desde soso (ver el README). El índice se rehace con
`cargo xtask pkg-indice ../salvi/paquetes`.
