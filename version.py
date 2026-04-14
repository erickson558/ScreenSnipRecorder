# ============================================================
# version.py — Fuente única de verdad para la versión de la app
#
# CÓMO USAR:
#   Antes de cada commit relevante, actualiza APP_VERSION aquí.
#   El workflow de GitHub Actions lee este valor para crear el tag
#   y el release automáticamente.
#
# FORMATO: MAJOR.MINOR.PATCH (sin la "V" — la "V" se agrega al mostrar)
#   MAJOR → cambio que rompe compatibilidad (ej. rediseño completo)
#   MINOR → nueva funcionalidad sin romper lo existente (ej. nueva feature)
#   PATCH → corrección de errores o pequeños ajustes (ej. bug fix)
# ============================================================

APP_VERSION = "1.0.0"
