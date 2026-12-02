# The Legend of Heroes: Trails in the Sky SC — Traducción al Español (PSP)

Proyecto de traducción al castellano de *The Legend of Heroes: Trails in the Sky Second Chapter* para PSP (versión USA/PSN, 2 discos). Este repositorio contiene las herramientas de extracción, reinserción y verificación necesarias para generar el parche aplicable sobre una copia original del juego.

## Estado del proyecto
* **Traducción:** En progreso (~95 % de cadenas procesadas en caché; pendiente de revisión y ajuste de longitud).
* **Motor de reinserción (`tools/build_translation.py`):** Funcional. La verificación `--verify-noop` pasa en ambos discos (reconstrucción idéntica byte a byte).
* **Fuente y caracteres especiales:** Verificado en PPSSPP. Se han añadido los 9 glifos necesarios a `pspfont.dat` (`á é í ó ú ñ ¿ ¡ ü`), documentado en `docs/tech/font.md`.
* **Ajuste de líneas:** Detectadas 913 líneas de diálogo que superan el límite de 110 caracteres por caja mediante `tools/check_lengths.py` (pendiente de reescritura).

## Estructura del repositorio
* `tools/` — Scripts principales (`build_translation.py`, `auto_translate.py`, `check_lengths.py`, `apply_cache.py`).
* `specs/` — Especificaciones técnicas del proyecto (`001`–`006`), plan y tareas.
* `docs/` — Documentación de formatos, scripts de eventos, fuentes tipográficas, guía de estilo y glosario.
* `qa/` — Capturas de prueba en PPSSPP y registros de verificación.
* `work/` — Directorio local de trabajo para las ISOs originales y reconstruidas (ignorado por Git).
* `translation/` — Archivos intermedios de traducción (ignorado por Git).

## Cómo aplicar el parche (Usuarios)
> **Nota legal:** Este proyecto no distribuye ni aloja imágenes ISO del juego. Necesitas aportar tu propia copia original de la versión **USA/PSN (2 discos)** para aplicar el parche.

1. Descarga el archivo del parche (`patch_delta.xdelta3` o `replacement_files.zip`) desde la sección **Releases** de este repositorio.
2. Aplica el parche `.xdelta3` sobre tus ISOs originales del Disco 1 y Disco 2 utilizando una herramienta compatible como **Delta Patcher** o **xdelta UI** (o ejecuta `apply.ps1` si usas el paquete de reemplazo).
3. Carga las ISOs parcheadas en **PPSSPP** o en tu consola PSP.

## Cómo compilar desde el código fuente (Desarrollo)
Ejecuta los siguientes comandos desde PowerShell en la raíz del proyecto:

    # 1. Aplicar la caché de traducción sobre el corpus
    python tools/apply_cache.py --disc all

    # 2. Comprobar líneas que exceden el ancho de caja
    python tools/check_lengths.py --disc all

    # 3. Reconstruir archivos y generar el parche/ISO en work/
    python tools/build_translation.py --disc all --no-iso  # Solo reconstrucción de archivos
    python tools/build_translation.py --disc all           # Reconstrucción y parcheo local

    # 4. Verificar integridad (round-trip)
    python tools/build_translation.py --verify-noop

## Criterios de QA verificados
* Arranque correcto en PPSSPP (pantalla de título y menús operativos).
* Renderizado limpio de tildes y signos (`áéíóúñ¿¡ü`) sin desbordamiento de cajas de texto.
* Sin códigos de control fugados (`#` o `\xNN`) en los diálogos.
