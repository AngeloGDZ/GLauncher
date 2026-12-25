# GLauncher

Launcher para Windows que reúne los juegos de Steam, Epic, GOG, Amazon, EA, Ubisoft y Riot en una sola ventana, con ficha, favoritos, excluidos, filtros y cambio de cuenta mediante [AccountSwitcher](https://github.com/AngeloGDZ/AccountSwitcher).

**Estado:** en separación de [Game Hub](https://github.com/AngeloGDZ/Game-Hub). Este repositorio contiene la ventana (`launcher.py`) y los módulos que usa, pero todavía no tiene un arranque propio. Por ahora se abre desde Game Hub, con `Abrir Juegos.bat`.

- `launcher.py`: ventana, lista, ficha y cuentas.
- `filters.py`: panel de filtros.
- `library.py`: lee las bibliotecas de archivos locales, sin conexión.
- `accounts.py`: cuentas de AccountSwitcher y apertura de juegos.
- `covers.py`: portadas y fotos de las cuentas.
- El resto son módulos compartidos con Game Hub.
