# GLauncher

Launcher para Windows que reúne en una ventana los juegos de Steam, Epic, GOG, Amazon, EA, Ubisoft
y Riot, también los de varias cuentas.

## Abrir

Necesita Windows 10 u 11 y Python 3.11 o superior.

```powershell
pip install -r requirements.txt
```

Después, doble clic en `Abrir GLauncher.bat`. Si ya está abierto, pasa al frente. Al cerrar la
ventana, la aplicación termina.

Desde la primera vez se abre también al iniciar Windows. Para quitarlo: Configuración de Windows →
Aplicaciones → Inicio.

## Qué hace

- **Biblioteca:** instalados, no instalados, favoritos, todos y excluidos, por tienda y por cuenta.
- **Buscar y ordenar:** busca en todas las bibliotecas (`Ctrl+F`); ordena por recientes, nombre,
  tiempo de juego, logros, año o nota, en los dos sentidos.
- **Al azar:** recorre los juegos de la lista y se detiene en uno.
- **Filtros:** quitar los gratis de Steam, género, tema, año, nota, tiempo jugado, última vez, logros, desarrollador y editora.
- **Jugar:** doble clic, `Intro` o el botón. La ficha permite elegir con qué cuenta se abre.
- **Mientras juegas:** la aplicación se cierra para no gastar memoria y queda solo un proceso mínimo
  (`waiting.py`), que la vuelve a abrir al cerrar el juego. Si el juego no llega a abrirse en 5
  minutos, también vuelve.
- **Cuentas:** el recuadro inferior muestra la cuenta en uso y permite cambiarla.
- **Logros:** progreso de cada juego, los que faltan y búsqueda de guías en el navegador.
- **Excluir:** oculta un juego sin desinstalarlo.
- **Letra:** la placa superior muestra la línea que suena en YouTube Music.

`F5` vuelve a leer las bibliotecas.

## De dónde salen los datos

- De los archivos que cada tienda guarda en el PC. Las bibliotecas completas, los géneros y las
  notas salen de **GOG Galaxy**, con las tiendas conectadas en él.
- Para cambiar de cuenta usa [AccountSwitcher](https://github.com/AngeloGDZ/AccountSwitcher). Sin
  él, los juegos se abren con la cuenta activa.
- La letra se pide a [LRCLIB](https://lrclib.net), que recibe el título, el artista y la duración.
- Las preferencias se guardan en `%APPDATA%\GLauncher`.

## Archivos

| Archivo | Contenido |
| --- | --- |
| `main.py` | Arranque e icono |
| `launcher.py` | Ventana principal: cuadrícula, ficha y cuentas |
| `frame.py` | Ventana sin marco y armazón del diseño |
| `hud.py` | Colores, botones e iconos |
| `filters.py` | Panel de filtros |
| `achievementsview.py`, `achievements.py` | Logros |
| `library.py`, `accounts.py`, `steamdata.py` | Lectura de tiendas y cuentas |
| `covers.py` | Portadas y fotos de perfil |
| `nowplaying.py`, `media.py`, `lyrics.py` | Letra de la canción |
| `waiting.py` | Espera a que acabe el juego |
| `startup.py` | Inicio con Windows |
| `config.py` | Preferencias |
