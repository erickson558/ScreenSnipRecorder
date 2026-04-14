# ScreenSnipRecorder

**Versión actual:** V1.0.0 &nbsp;|&nbsp; **Licencia:** Apache 2.0 &nbsp;|&nbsp; **Plataforma:** Windows 10/11

Aplicación de escritorio portable para Windows que permite **capturar pantallas** y **grabar video** de la pantalla completa o de una región personalizada. El `.exe` no requiere Python instalado.

---

## Características

| Función | Descripción |
|---------|-------------|
| Captura pantalla completa | Guarda todos los monitores como un PNG |
| Captura por región | Selector visual de arrastra-y-suelta → PNG |
| Grabación pantalla completa | Video MP4/AVI de todos los monitores |
| Grabación por región | Video MP4/AVI de la zona seleccionada |
| Fallback de codec | `mp4v` → `XVID` → `MJPG` automático |
| Temporizador | Contador MM:SS en tiempo real |
| Carpeta configurable | Selector de ruta + botón para abrir en Explorador |

> Grabación de **solo video** (sin audio).  
> Para mejor rendimiento usar entre **10 y 20 FPS**.

---

## Descarga rápida (sin instalar Python)

Descarga el ejecutable desde la sección **[Releases](https://github.com/erickson558/ScreenSnipRecorder/releases)** y ejecútalo directamente.

---

## Uso desde código fuente

### Requisitos
- Python 3.10 o superior
- Windows 10 / 11

### Instalación

```powershell
# 1. Clonar el repositorio
git clone https://github.com/erickson558/ScreenSnipRecorder.git
cd ScreenSnipRecorder

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar
python app.py
```

### Dependencias

| Paquete | Versión | Uso |
|---------|---------|-----|
| `opencv-python` | 4.11.0.86 | Escritura de video y conversión de color |
| `mss` | 10.1.0 | Captura de pantalla de alta velocidad |
| `numpy` | 2.2.3 | Manipulación de arrays de píxeles |
| `pyinstaller` | 6.12.0 | Compilación a ejecutable portable |

---

## Compilar el ejecutable

### Opción A — Script automatizado

```bat
build_exe.bat
```

### Opción B — Comando manual

```powershell
pyinstaller --noconfirm --clean --onefile --windowed `
  --name ScreenSnipRecorder `
  --icon simplescreenrecorder_94921.ico `
  --distpath . `
  app.py
```

**El `.exe` queda en la misma carpeta que `app.py`.**

| Flag | Significado |
|------|-------------|
| `--onefile` | Un único archivo portable (sin carpeta de dependencias) |
| `--windowed` | Sin ventana de consola (app GUI) |
| `--icon` | Ícono del ejecutable (`simplescreenrecorder_94921.ico`) |
| `--distpath .` | El `.exe` se genera en la carpeta actual del proyecto |

---

## Estructura del proyecto

```
ScreenSnipRecorder/
├── app.py                           # Código fuente principal (GUI + lógica)
├── version.py                       # Versión centralizada (Vx.x.x)
├── requirements.txt                 # Dependencias Python
├── build_exe.bat                    # Script de compilación a .exe
├── simplescreenrecorder_94921.ico   # Ícono de la aplicación
├── CHANGELOG.md                     # Historial de cambios por versión
├── LICENSE                          # Apache License 2.0
├── README.md                        # Este archivo
├── .gitignore
└── .github/
    └── workflows/
        └── release.yml              # CI/CD: build y release automático
```

---

## Versionado

Este proyecto usa **Versionado Semántico**: `Vx.x.x`

| Tipo | Cuándo usarlo | Ejemplo |
|------|--------------|---------|
| **MAJOR** | Cambio que rompe compatibilidad o rediseño completo | `V2.0.0` |
| **MINOR** | Nueva funcionalidad sin romper lo existente | `V1.1.0` |
| **PATCH** | Corrección de errores o ajustes menores | `V1.0.1` |

La versión se define en [`version.py`](version.py) y se sincroniza automáticamente en:
- Título de la ventana de la app
- Git tag
- GitHub Release
- Este README

### Flujo para publicar una nueva versión

```bash
# 1. Editar version.py → APP_VERSION = "x.x.x"
# 2. Actualizar CHANGELOG.md con los cambios

git add version.py CHANGELOG.md
git commit -m "chore: bump version to Vx.x.x"
git push origin main
# → El workflow de GitHub Actions compila y publica el release automáticamente
```

---

## Releases automáticos (GitHub Actions)

El archivo [`.github/workflows/release.yml`](.github/workflows/release.yml) se ejecuta en cada push a `main`:

1. Lee la versión desde `version.py`
2. Verifica si el tag `Vx.x.x` ya existe en git
3. Si es una versión **nueva**: compila el `.exe` y crea el release en GitHub con el ejecutable adjunto
4. Si la versión **ya existe**: omite el build (evita releases duplicados)

---

## Convención de commits

```
tipo: descripción corta (Vx.x.x)

feat:     nueva funcionalidad
fix:      corrección de error
chore:    tareas de mantenimiento (versión, deps, build)
docs:     cambios en documentación
refactor: refactorización sin cambio de comportamiento
```

**Ejemplos:**
```
feat: add audio recording support (V1.1.0)
fix: resolve timer not stopping on recording error (V1.0.1)
chore: bump version to V1.0.2
```

---

## Licencia

[Apache License 2.0](LICENSE) — Copyright 2026 ScreenSnipRecorder Contributors
