<p align="center"><img src="banner.jpg" width="640" alt="GLauncher"></p>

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

- **Biblioteca:** todos, instalados, no instalados, favoritos y excluidos. El clic
  izquierdo elige una tienda o cuenta; el derecho suma otras o las quita.
- **Buscar y ordenar:** busca en todas las bibliotecas (`Ctrl+F`); ordena por recientes, nombre,
  tiempo de juego, logros, año o nota, en los dos sentidos.
- **Al azar:** recorre los juegos de la lista y se detiene en uno.
- **Filtros:** quitar los gratis de Steam, género, tema, año, nota, tiempo jugado, última vez, logros, desarrollador y editora.
- **Jugar:** doble clic, `Intro` o el botón. La ficha permite elegir con qué cuenta se abre.
- **Descargar:** abre la instalación del juego en el programa de su tienda, donde se confirma.
- **Mientras juegas:** la aplicación se cierra para no gastar memoria y queda solo un proceso mínimo
  (`waiting.py`), que la vuelve a abrir al cerrar el juego. Si el juego no llega a abrirse en 5
  minutos, también vuelve.
- **Cuentas:** el recuadro inferior muestra la cuenta en uso y permite cambiarla. «Añadir cuenta»
  abre el inicio de sesión de Steam o el programa de otra tienda; la contraseña se escribe allí.
- **Celular:** «Vincular celular» muestra una dirección y un código para GB Personal, que así puede
  cambiar las notificaciones del reloj mientras juegas. El celular pregunta por la red de la casa si
  se está jugando (puerto 48620) y solo recibe un sí o un no. Un juego abierto fuera de GLauncher se
  detecta solo con GLauncher abierto. Si el router cambia la dirección, hay que vincular de nuevo.
- **Logros:** progreso de cada juego, los que faltan y búsqueda de guías en el navegador.
- **Excluir:** oculta un juego sin desinstalarlo.
- **Letra:** la barra superior muestra la línea que suena en YouTube Music.

`F5` vuelve a leer las bibliotecas.

## De dónde salen los datos

- De los archivos que cada tienda guarda en el PC. Las bibliotecas completas, los géneros y las
  notas salen de **GOG Galaxy**, con las tiendas conectadas en él.
- Las cuentas de Steam son las que han iniciado sesión en este PC. Para cambiar entre ellas,
  GLauncher reinicia Steam con la elegida (`AutoLoginUser` y `loginusers.vdf`, con copia `.bak`).
- Para cambiar entre cuentas de Epic usa
  [AccountSwitcher](https://github.com/AngeloGDZ/AccountSwitcher). Sin él, sus juegos se abren con
  la cuenta activa.
- La nota es la de Metacritic, que se pide a Steam con el número del juego o su título. Si no la
  tiene, la de GOG Galaxy o el porcentaje de reseñas positivas de Steam.
- La letra se pide a [LRCLIB](https://lrclib.net), que recibe el título, el artista y la duración.
- Las preferencias se guardan en `%APPDATA%\GLauncher`.

## Archivos

| Archivo | Contenido |
| --- | --- |
| `main.py` | Arranque e icono |
| `launcher.py` | Ventana principal: cuadrícula, ficha y cuentas |
| `frame.py` | Ventana sin marco y barra de título |
| `hud.py` | Colores, botones e iconos |
| `scores.py` | Nota de cada juego |
| `theme.py` | Colores de la ficha según la portada |
| `filters.py` | Panel de filtros |
| `achievementsview.py`, `achievements.py` | Logros |
| `library.py`, `accounts.py`, `steamdata.py` | Lectura de tiendas y cuentas |
| `steamlogin.py` | Reinicio de Steam con otra cuenta |
| `covers.py` | Portadas y fotos de perfil |
| `nowplaying.py`, `media.py`, `lyrics.py` | Letra de la canción |
| `waiting.py` | Espera a que acabe el juego |
| `playstatus.py` | Respuesta al celular vinculado |
| `startup.py` | Inicio con Windows |
| `config.py` | Preferencias |
