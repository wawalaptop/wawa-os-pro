# WAWA OS Pro

Sistema operativo de **WAWA Laptop** y **WAWA Box** para jóvenes de **16 años en adelante**, estudiantes técnicos y universitarios, y para cualquier uso en casa, en la escuela o en la comunidad. Está hecho para la Raspberry Pi 4 (4 u 8 GB) y una microSD de **64 GB**.

Es la hermana mayor de [WAWA OS](https://github.com/wawalaptop/wawa-os), la versión de 9 a 15 años. Comparten la base (Raspberry Pi OS **Trixie** de 64 bits, construida con **pi-gen**), EDUCAT IA y la Biblioteca. Lo que cambia es el escritorio, que es más sobrio, y los programas, que son profesionales. No trae juegos infantiles, ni Wawabot, ni la ventana de inicio.

## v0.0.2c: salida de sonido y calendario

- **Sonido**: en *Ajustes › Sonido* y en el Centro de control (flecha › junto al volumen, o clic derecho en el volumen de la barra) se elige por dónde sale el sonido: **HDMI 1, HDMI 2, jack de 3,5 mm, tarjetas USB (UAC) o Bluetooth**, y qué micrófono usar. Si la salida está apagada, se enciende sola; lo que ya suena se pasa a la nueva salida. Botón **Probar sonido**.
- **Calendario**: al tocar la fecha y hora de la barra se abre un calendario en español (semana desde el lunes, hoy en magenta, flechas de mes y "Hoy").

Parche: `curl -fsSL https://raw.githubusercontent.com/wawalaptop/wawa-os-pro/main/parches/v0.0.2c.sh | sudo bash` y reiniciar. Incluye todo lo de la 0.0.2b.

## v0.0.2b: Barra WAWA y paneles que abren al instante

| Qué | Detalle |
|---|---|
| **Barra WAWA** | Barra nueva hecha con [Waybar](https://github.com/Alexays/Waybar), en oscuro y claro. W del Menú WAWA, apps fijas, ventanas abiertas con nombre (solo ícono en pantallas de menos de 1280 px), **píldora** con Wi-Fi, volumen y batería que abre el Centro de control, reloj en español y campana de notificaciones. La rueda del mouse sobre el volumen lo sube o baja |
| **Avisos en la barra** | Solo aparecen cuando hacen falta: rayo amarillo de **voltaje bajo**, expulsar **memoria USB**, **micrófono en uso** y **actualizaciones** del sistema |
| **Respaldo** | Si la Barra WAWA se cae 3 veces seguidas, vuelve sola la barra de Raspberry Pi. Se cambia en **Ajustes › General** o con `wawa-barra probar` / `wawa-barra clasica`, sin reiniciar. Cerrar sesión o apagar no cuenta como fallo |
| **Notificaciones WAWA** | Con [mako](https://github.com/emersion/mako), en los colores del tema; las urgentes con borde amarillo. Quedan en la lista del Centro de control |
| **Paneles rápidos** | El Menú WAWA y el Centro de control quedan cargados al iniciar sesión y la W solo los muestra: abren al instante. El menú ya no rehace la cuadrícula al buscar o pasar el mouse por las categorías |
| **Centro de control** | Se abre pegado a la barra, abajo a la derecha. Muestra el aviso de **voltaje bajo** y las últimas notificaciones; en pantallas bajas se desplaza |
| **Menú ordenado** | Un solo "Centro de control" (el de Raspberry Pi pasa a ser "Configuración de Raspberry Pi"), sin "Apagar" ni "Cerrar sesión" sueltos, sin "Add / Remove Software" ni programas "(as root)", y nombres en español. **Raspberry Pi Connect** sale de la barra |
| **Actualizaciones** | Un temporizador las cuenta dos veces al día; Software WAWA las instala con la clave del personal |

Para actualizar un equipo con la 0.0.1 o la 0.0.2, **sin volver a grabar la microSD**:

```bash
curl -fsSL https://raw.githubusercontent.com/wawalaptop/wawa-os-pro/main/parches/v0.0.2b.sh | sudo bash
sudo reboot
```

Si algo no se ve bien: `wawa-diagnostico` (sin sudo) muestra la barra, los paneles y la energía.

## v0.0.2: Menú WAWA, Centro de control, Software WAWA y Ajustes (oscuro y claro)

Todo sigue las maquetas v5 y funciona en **tema oscuro y claro**.

| Qué | Detalle |
|---|---|
| **Menú WAWA** | La W de la barra abre el menú de la maqueta: buscador (si no encuentra un programa, Enter le pregunta a EDUCAT IA), usuario, categorías, cuadrícula de programas, archivos recientes y barra con Ayuda WAWA, Ajustes y Apagar. Reemplaza al menú de Raspberry Pi |
| **Centro de control** | Panel a la derecha con baldosas: Wi-Fi (redes y contraseña), Red mesh (se activa en la 0.0.3), EDUCAT IA, Bluetooth (buscar y vincular), Modo oscuro y Micrófono. Debajo: brillo (si la pantalla lo permite), volumen, batería y notificaciones |
| **Software WAWA** | Destacados con la colección "Taller de impresión 3D", categorías, buscador y panel de detalle con origen y lo que necesita. Instala con la **clave del personal WAWA** (root); sin ella se puede **dejar el pedido**, que aparece en Destacados para la próxima visita |
| **Ajustes** | General (tema, "oscuro de noche, claro de día", datos del equipo), Fondo de escritorio (Andes, Espacio, Abstractos, Mis imágenes, "cambiar cada día", "usar una foto mía"), Pantalla, Sonido, Red, Red mesh, Energía y EDUCAT IA |
| **Bienvenida** | Recorrido de 6 pasos la primera vez que se entra |
| **Apagar** | Ventana con la W y el aviso "Apagando WAWA OS Pro…", en lugar de "Opciones de apagado" |
| **Barra** | Íconos WAWA en la bandeja; VS Code, Thonny, Software WAWA y Centro de control como accesos |

Para actualizar un equipo con la 0.0.1, **sin volver a grabar la microSD** (pide la contraseña de root y necesita internet):

```bash
curl -fsSL https://raw.githubusercontent.com/wawalaptop/wawa-os-pro/main/parches/v0.0.2.sh | sudo bash
sudo reboot
```

Si después el tema no se ve oscuro, ejecuta `wawa-diagnostico` (sin sudo) y envía lo que muestra.

## v0.0.1: primera versión

| Qué | Detalle |
|---|---|
| **Escritorio** | Barra abajo con la **W de WAWA** como botón de menú (opción A, rellena). Accesos directos: archivos, Chromium, terminal, EDUCAT IA, VS Code, Writer y Thonny |
| **Tema** | **Oscuro por defecto** (grafito cálido con acentos magenta y verde) y **claro** opcional. Se cambia en *Preferencias → WAWA Apariencia* o con `wawa-apariencia --tema claro` |
| **Íconos** | [Tela](https://github.com/vinceliuice/Tela-icon-theme) (GPL-3.0) teñido de magenta WAWA `#E7287B`, más íconos propios: EDUCAT IA, Biblioteca, Celular Android, tabla periódica y Thonny |
| **Fondos** | 12 fondos sobrios en `/usr/share/wawa/fondos`: Cordillera noche (por defecto), Cordillera día, Grafito W, Diagonales, Andenes, Cosmos, Vía láctea, Planeta, Bruma, Topográfico, Dunas y Lago. Se eligen en *WAWA Apariencia* |
| **Arranque** | Pantalla grafito con la W, el nombre "WAWA OS Pro" y una barra fina: verde al encender, magenta al apagar |
| **EDUCAT IA** | Igual que WAWA OS 0.7: NOVA en línea, o el modelo local (Qwen 3.5 0.8B) sin internet, con voz y Wikipedia |
| **Sin hardware extra** | Arranca y funciona sin el módulo Meshtastic (RAK6421), sin micrófono y sin pantalla táctil. Nada de la 0.0.1 depende de ellos |

### Programas

| Área | Programas |
|---|---|
| Oficina | LibreOffice (Writer, Calc, Impress, Draw), Okular, Xournal++, Thunderbird |
| Internet | Chromium, Firefox, EDUCAT IA |
| Diseño | GIMP, Inkscape, Krita |
| Video y audio | VLC, Audacity, MuseScore, grabador de pantalla |
| Ciencia | Kalzium (tabla periódica), KAlgebra, LabPlot, Stellarium, Biblioteca/Wikipedia |
| Ingeniería | OpenSCAD, LibreCAD, PrusaSlicer |
| Electrónica | Fritzing, Arduino IDE |
| Programación | VS Code, Thonny, Python (pip, venv), Jupyter, Git, Wireshark, terminal |
| Herramientas | Celular Android (**scrcpy**, desde trixie-backports), KeePassXC, compresor de archivos, monitor del sistema, Discos, captura de pantalla |
| Solo personal WAWA | GParted, Timeshift, BleachBit (piden la contraseña de root) |

Los programas grandes (QGIS, KiCad, FreeCAD, Kdenlive, LMMS y Octave) **no van en la imagen**, para que la construcción en GitHub sea más rápida. Para incluirlos, pon `WAWA_PAQUETES_PESADOS=1` en `config`. También se pueden instalar después con la cuenta root, por ejemplo `apt install qgis`.

Los paquetes que falten en Debian no detienen la construcción. Quedan anotados en `/etc/wawa/paquetes-faltantes.txt` dentro de la imagen.

**Quedan por pedido** (no van en la imagen): QGIS, KiCad, FreeCAD, Kdenlive, LMMS, Octave, GeoGebra (su licencia no permite uso comercial), Godot, OBS, Blender (no corre bien en la GPU de la Pi 4), OnlyOffice (necesita de 4 a 8 GB de RAM libres), Scratch 3, Processing y GitHub Desktop.

## Construir la imagen en GitHub (recomendado)

1. Crea el repositorio `wawalaptop/wawa-os-pro` (público, para usar gratis el runner arm64) y sube el contenido del zip **excepto la carpeta `github-workflow`**.
   - El archivo del workflow debe quedar en la ruta oculta `.github/workflows/`, y el Finder de Mac no muestra las carpetas que empiezan con punto. Por eso viene una copia visible en `github-workflow/construir-imagen.yml`.
   - En GitHub, entra a *Add file → Create new file*. En el nombre escribe `.github/workflows/construir-imagen.yml`; las barras crean las carpetas solas. Pega el contenido de esa copia y pulsa *Commit changes*.
2. Ve a *Settings → Secrets and variables → Actions → New repository secret* y crea:
   - `ROOT_PASS` (obligatorio): la contraseña de root, solo para el personal de WAWA.
   - `ESTUDIANTE_PASS` (opcional): la contraseña del usuario `estudiante`. Si no lo creas, queda `wawa`.
3. Ve a *Actions → Construir imagen WAWA OS Pro → Run workflow*. También se construye sola si creas una etiqueta `v0.0.1`.
4. La construcción tarda alrededor de 1 a 2 horas. Al terminar, descarga el artefacto `wawa-os-pro`. Trae `wawa-os-pro.img.xz`, el `.info` con los paquetes y el `.log`.

## Grabar la microSD de 64 GB

1. Abre **Raspberry Pi Imager**.
2. Elige *Raspberry Pi 4*, luego *Sistema operativo → Usar personalizado* y selecciona el `.img.xz`. No hace falta descomprimirlo.
3. Elige la microSD de 64 GB y pulsa **Siguiente**.
4. Cuando pregunte por los ajustes de personalización, responde **No**: la imagen ya trae usuario, idioma, teclado y zona horaria de Perú.
5. Graba y verifica. Pon la microSD en la Pi y enciende. En el primer arranque la partición crece sola hasta ocupar los 64 GB.

También sirven **balenaEtcher** o `xz -dc wawa-os-pro.img.xz | sudo dd of=/dev/sdX bs=4M status=progress`.

## Usuarios

| Cuenta | Para qué |
|---|---|
| `estudiante` | Es la única de uso diario y entra sola al escritorio. Puede usar `sudo`, pero se le pide la **contraseña de root** |
| `root` | Solo para el personal de WAWA: instalar programas, cambiar el sistema y usar GParted o Timeshift |

## Personalizar antes de construir (`config`)

| Variable | Valor por defecto | Para qué |
|---|---|---|
| `WAWA_TEMA_DEFECTO` | `oscuro` | Tema con el que arranca: `oscuro` o `claro` |
| `WAWA_FONDO_DEFECTO` | `01-cordillera-noche.jpg` | Fondo inicial, uno de `stage-pro/05-marca/files/fondos` |
| `WAWA_PAQUETES_PESADOS` | `0` | `1` instala QGIS, KiCad, FreeCAD, Kdenlive, LMMS y Octave |
| `TARGET_HOSTNAME` | `wawa-pro` | Nombre del equipo en la red |
| `WAWA_IA_*` | como WAWA OS 0.7 | EDUCAT IA |

Para agregar o quitar programas, edita `stage-pro/04-aplicaciones/files/paquetes-pro.txt`. Hay una línea por paquete. `a|b` instala `a` y, si no existe, instala `b`. `!paquete` lo instala sin sus paquetes recomendados.

## Estructura

```
config                      opciones de la imagen
construir.sh                descarga pi-gen (commit fijo) y construye
.github/workflows/          construcción en GitHub Actions (runner arm64)
github-workflow/            copia visible del workflow (para crearlo desde la web)
stage-pro/
  00-sistema                identidad "WAWA OS Pro 0.0.1" y comandos wawa-estado, wawa-medir, wawa-proteger
  01-usuarios               estudiante + root, polkit, inicio automático
  02-educat-ia              llama.cpp, modelo local, voz y servidor de EDUCAT IA
  03-biblioteca             Kiwix y Wikipedia sin conexión
  04-aplicaciones           programas Pro (paquetes-pro.txt, paquetes-pesados.txt), scrcpy y VS Code
  05-marca                  12 fondos, fuentes y pantalla de arranque Pro
  06-escritorio             lanzador de EDUCAT IA, Biblioteca, WAWA Apariencia e inicio de sesión
  07-tema                   Tela magenta, temas oscuro y claro, barra abajo con la W y sudo con root
  08-apps-pro               Menú WAWA, Centro de control, Software WAWA, Ajustes, Bienvenida, apagado y Barra WAWA
                            (files/barra: Waybar, respaldo y avisos; files/instalar.sh lo usan la imagen y el parche)
parches/v0.0.2c.sh          actualiza un equipo con la 0.0.1, 0.0.2 o 0.0.2b sin regrabar (los anteriores quedan de referencia)
```

## Lo que viene

- **0.0.3**: **WAWA Mesh**, que permite chatear y buscar desde el celular por Wi-Fi. El módulo RAK6421 será opcional: el servicio solo arranca si detecta la radio.
- **Después**: asistente de voz, integración con Nova Mesh y Skillbank.

## Licencias

- Íconos Tela: GPL-3.0, de vinceliuice. Se descargan durante la construcción y su licencia queda en `/usr/share/doc/wawa-os-pro/`.
- Botspot Screen Recorder: GPL-3.0. llama.cpp: MIT. Qwen 3.5: Apache 2.0. Piper: MIT.
- Waybar y mako (Barra WAWA y notificaciones): MIT, desde los repositorios de Debian.
- Raspberry Pi OS y Debian: cada paquete conserva su propia licencia.
