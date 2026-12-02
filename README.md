# Legend of Heroes: Trails in the Sky SC - Spanish Translation

## Proyecto
Traducción completa al castellano (ES) de *The Legend of Heroes: Trails in the Sky Second Chapter* (PSP, USA/PSN, 2 discos) como parche aplicable y ISO listo para jugar en PPSSPP.

## Estado actual
- **Traducción:** ~95% completa (28,075 entradas en caché; ~45% eventos disc1, ~91% batallas, ~48% tablas de texto). Job Gemini en background, quedaría ~5% strings por procesar.
- **Motor de reinsertión:** `tools/build_translation.py` - verificación `--verify-noop` pasa en ambos discos (byte a byte idéntico).
- **Renderizado de acentos:** Verificado. Se añadieron 9 glifos a `pspfont.dat` (áéíóúñ¿¡ü) documentado en `docs/tech/font.md`.
- **Longitudes:** `tools/check_lengths.py` identificó 913 líneas de diálogo que exceden los 110 chars de la caja (pending rewrite).
- **Estado build:** ISO parcial + ISO con parche de acentos generadas y probadas en PPSSPP.

## Estructura del repositorio
- `tools/` - Scripts principales (build_translation, auto_translate, check_lengths, apply_cache)
- `specs/` - Especificaciones (001-006), plan y tasks
- `docs/` - Documentación técnica (formats, event-script, font, style-guide, glossary)
- `qa/` - Evidencias de prueba (capturas PPSSPP, logs)
- `work/` - Archivos generados (ISO reconstruidas, parches) - **gitignorado**
- `translation/` - Datos de traducción - **gitignorado**

## Cómo construir la traducción

```powershell
# 1. Aplicar caché sobre corpus (cuando el job de Gemini termine)
python tools/apply_cache.py --disc all

# 2. Acortar/rewriter líneas overflow (pending)
python tools/check_lengths.py --disc all

# 3. Build de ISO (reconstruye archivos y parchea la ISO)
python tools/build_translation.py --disc all --no-iso  # solo rebuild
python tools/build_translation.py --disc all           # rebuild + patch ISO

# 4. Verificar round-trip
python tools/build_translation.py --verify-noop
```

## Evidencias QA
- Boot en PPSSPP: título y menús operativos
- Diálogos: español con accents `¿¡ñü` visibles, sin overflow de caja
- Sin `#` ni `\xNN` fugados en pantalla
- Capturas en `qa/`

## Distribución
- **No subir ISOs parcheadas a releases** (weight + copyright)
- Subir únicamente:
  - `patch_delta.xdelta3` (parche diferencial)
  - `replacement_files.zip` (archivos reemplazados + `apply.ps1`)
  - `qa-evidence.zip` (capturas y logs de prueba)
- La ISO fuente debe ser la original (SOE, purchase/ownership requerida)

## Maintainer
Proyecto de traducción fans. ISOs fuente son readonly; todo el trabajo se hace en `work/` (gitignorado).