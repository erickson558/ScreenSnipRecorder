# Changelog

Todos los cambios notables de este proyecto se documentan aquí.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es/1.0.0/).
El versionado sigue [Versionado Semántico](https://semver.org/lang/es/): `Vx.x.x`

---

## [V1.0.0] — 2026-04-14

### Añadido
- Captura de pantalla completa (PNG)
- Captura de región personalizada con selector visual de overlay (PNG)
- Grabación de pantalla completa en video (MP4 / AVI con fallback de codec)
- Grabación de región seleccionada en video
- Temporizador de grabación en tiempo real (MM:SS)
- Carpeta de salida configurable con botón de acceso directo al Explorador
- Fallback automático de codec: `mp4v` → `XVID` → `MJPG`
- Interfaz gráfica en español con tema nativo de Windows (`vista`)
- `version.py` como fuente única de verdad para el número de versión
- Versión visible en el título de la ventana (`ScreenSnipRecorder V1.0.0`)
- `build_exe.bat` actualizado: usa el ícono local y genera el `.exe` en la carpeta del proyecto
- Workflow de GitHub Actions para build y release automático en cada nueva versión

### Corregido
- **Timer bug**: el temporizador de grabación ahora detecta cuando el hilo de fondo
  falla inesperadamente y limpia la UI automáticamente (botones y contador),
  evitando que la interfaz quede en estado inconsistente.

---

<!-- Plantilla para próximas versiones:

## [Vx.x.x] — YYYY-MM-DD

### Añadido
- ...

### Cambiado
- ...

### Corregido
- ...

### Eliminado
- ...

-->
