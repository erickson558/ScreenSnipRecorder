# ============================================================
# ScreenSnipRecorder — app.py
# Aplicación GUI de escritorio para capturas de pantalla y
# grabación de video por región o pantalla completa.
#
# Dependencias: opencv-python, mss, numpy, tkinter (stdlib)
# Licencia: Apache License 2.0
# ============================================================

import datetime as dt       # Para generar timestamps en los nombres de archivo
import os                   # Para abrir carpetas en el explorador (os.startfile)
import threading            # Para ejecutar la grabación en hilo de fondo
import time                 # Para temporizador, pausas y control de FPS
from pathlib import Path    # Manejo moderno de rutas de archivo
from typing import Callable, Optional

import cv2          # OpenCV: procesamiento de imágenes y escritura de video
import mss          # Captura de pantalla de alta velocidad (multi-monitor)
import numpy as np  # Manipulación de arrays de píxeles
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# Versión de la aplicación leída desde version.py (fuente única de verdad)
from version import APP_VERSION


# ------------------------------------------------------------------ #
# Helpers globales
# ------------------------------------------------------------------ #

def now_stamp() -> str:
    """Retorna timestamp YYYYMMDD_HHMMSS para generar nombres de archivo únicos."""
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S")


# ------------------------------------------------------------------ #
# Selector visual de región (overlay semitransparente)
# ------------------------------------------------------------------ #

class RegionSelector(tk.Toplevel):
    """
    Ventana overlay de pantalla completa, semitransparente y sin bordes,
    que permite al usuario arrastrar el mouse para seleccionar una región
    rectangular de la pantalla.

    Al cerrar retorna el resultado en self.result como:
      {'left': int, 'top': int, 'width': int, 'height': int}
    o None si el usuario canceló o la selección fue demasiado pequeña.
    """

    def __init__(self, parent: tk.Tk) -> None:
        super().__init__(parent)

        # Obtener dimensiones del monitor virtual (todos los monitores combinados)
        with mss.mss() as sct:
            virtual = sct.monitors[0]

        self.screen_left   = int(virtual["left"])
        self.screen_top    = int(virtual["top"])
        self.screen_width  = int(virtual["width"])
        self.screen_height = int(virtual["height"])

        # Configurar ventana como overlay fullscreen semitransparente
        self.geometry(
            f"{self.screen_width}x{self.screen_height}+{self.screen_left}+{self.screen_top}"
        )
        self.overrideredirect(True)       # Eliminar barra de título y bordes
        self.attributes("-topmost", True) # Mantener siempre al frente
        self.attributes("-alpha", 0.25)   # 25% de opacidad (overlay oscuro)
        self.configure(bg="black")

        # Canvas sobre el que se dibuja el rectángulo de selección
        self.canvas = tk.Canvas(self, bg="black", highlightthickness=0, cursor="cross")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Estado interno del drag
        self.start_x_screen: Optional[int] = None  # X absoluta donde inició el drag
        self.start_y_screen: Optional[int] = None  # Y absoluta donde inició el drag
        self.rect_id: Optional[int] = None         # ID del rectángulo en el canvas
        self.result: Optional[dict] = None         # Región final seleccionada

        # Texto de instrucción centrado en la parte superior de la pantalla
        self.canvas.create_text(
            self.screen_width // 2,
            30,
            text="Arrastra para seleccionar una region. Presiona ESC para cancelar.",
            fill="white",
            font=("Segoe UI", 14, "bold"),
        )

        # Vincular eventos de mouse y teclado
        self.canvas.bind("<ButtonPress-1>",   self.on_press)
        self.canvas.bind("<B1-Motion>",        self.on_drag)
        self.canvas.bind("<ButtonRelease-1>",  self.on_release)
        self.bind("<Escape>",                  self.on_escape)
        self.focus_force()  # Asegurar el foco para capturar el ESC
        self.grab_set()     # Bloquear eventos en otras ventanas mientras está abierto

    def on_press(self, event: tk.Event) -> None:
        """Registra el punto de inicio del drag y borra cualquier rectángulo previo."""
        self.start_x_screen = event.x_root  # Coordenada X absoluta de pantalla
        self.start_y_screen = event.y_root  # Coordenada Y absoluta de pantalla
        if self.rect_id is not None:
            self.canvas.delete(self.rect_id)
            self.rect_id = None

    def on_drag(self, event: tk.Event) -> None:
        """Dibuja o actualiza el rectángulo de selección mientras el usuario arrastra."""
        if self.start_x_screen is None or self.start_y_screen is None:
            return

        # Convertir coordenadas absolutas de pantalla a relativas del canvas
        x1 = self.start_x_screen - self.screen_left
        y1 = self.start_y_screen - self.screen_top
        x2 = event.x_root - self.screen_left
        y2 = event.y_root - self.screen_top

        if self.rect_id is None:
            # Primera vez: crear el rectángulo en el canvas
            self.rect_id = self.canvas.create_rectangle(
                x1, y1, x2, y2, outline="#00FFAA", width=2
            )
        else:
            # Iteraciones siguientes: solo actualizar coordenadas (más eficiente)
            self.canvas.coords(self.rect_id, x1, y1, x2, y2)

    def on_release(self, event: tk.Event) -> None:
        """
        Al soltar el botón, normaliza las coordenadas (para soportar arrastre en
        cualquier dirección) y guarda la región si tiene tamaño suficiente.
        """
        if self.start_x_screen is None or self.start_y_screen is None:
            return

        # Normalizar con min/max para que el drag funcione en cualquier dirección
        x1 = min(self.start_x_screen, event.x_root)
        y1 = min(self.start_y_screen, event.y_root)
        x2 = max(self.start_x_screen, event.x_root)
        y2 = max(self.start_y_screen, event.y_root)

        width  = int(x2 - x1)
        height = int(y2 - y1)

        # Ignorar selecciones demasiado pequeñas (clic accidental)
        if width < 8 or height < 8:
            self.result = None
        else:
            self.result = {
                "left":   int(x1),
                "top":    int(y1),
                "width":  width,
                "height": height,
            }

        self.destroy()  # Cerrar el overlay y continuar en el hilo principal

    def on_escape(self, _: tk.Event) -> None:
        """Cancela la selección al presionar ESC."""
        self.result = None
        self.destroy()


def select_region(parent: tk.Tk) -> Optional[dict]:
    """
    Crea el RegionSelector, bloquea hasta que el usuario termine y retorna
    la región seleccionada o None si canceló.
    """
    selector = RegionSelector(parent)
    parent.wait_window(selector)  # Bloquear el event loop principal hasta que cierre
    return selector.result


# ------------------------------------------------------------------ #
# Motor de grabación (se ejecuta en hilo de fondo)
# ------------------------------------------------------------------ #

class ScreenRecorder:
    """
    Gestiona la grabación de pantalla en un hilo de fondo (daemon thread).

    Diseñado para ser thread-safe:
      - start() lanza el hilo
      - stop()  señaliza al hilo y espera que termine (max 6 s)
      - is_recording  propiedad atómica protegida por Lock
    """

    def __init__(self, status_callback: Optional[Callable[[str], None]] = None) -> None:
        # Callback para enviar mensajes de estado a la GUI (puede ser None)
        self.status_callback = status_callback

        # Primitivas de sincronización del hilo
        self._stop_event = threading.Event()          # Señal "por favor detente"
        self._thread: Optional[threading.Thread] = None
        self._writer: Optional[cv2.VideoWriter] = None
        self._lock   = threading.Lock()               # Protege el flag _recording

        # Estado interno
        self._recording  = False
        self.output_path: Optional[str] = None    # Ruta del video guardado
        self.error_message: Optional[str] = None  # Mensaje de error si hubo fallo

    @property
    def is_recording(self) -> bool:
        """Consulta thread-safe del estado de grabación."""
        with self._lock:
            return self._recording

    def start(self, region: dict, output_stem: str, fps: float) -> None:
        """
        Inicia la grabación en un hilo demonio.
        Lanza RuntimeError si ya hay una grabación en curso.
        """
        with self._lock:
            if self._recording:
                raise RuntimeError("Ya hay una grabacion en curso.")
            self._recording = True  # Marcar antes de iniciar el hilo

        # Resetear estado de la sesión anterior
        self._stop_event.clear()
        self.error_message = None
        self.output_path   = None

        # Crear e iniciar hilo de grabación como daemon (termina con la app)
        self._thread = threading.Thread(
            target=self._record_loop,
            args=(region, output_stem, fps),
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> tuple[Optional[str], Optional[str]]:
        """
        Señaliza al hilo que se detenga y espera hasta 6 segundos para que
        libere el VideoWriter limpiamente.
        Retorna (output_path, error_message).
        """
        self._stop_event.set()  # Avisar al bucle _record_loop que debe salir
        if self._thread is not None:
            self._thread.join(timeout=6)  # Esperar terminación limpia
        return self.output_path, self.error_message

    def _record_loop(self, region: dict, output_stem: str, fps: float) -> None:
        """
        Bucle principal de grabación (ejecutado en hilo de fondo).
        Captura frames con mss, los convierte con numpy/OpenCV y los escribe al disco.
        El bloque finally garantiza que el VideoWriter siempre se libere.
        """
        writer = None
        try:
            width  = int(region["width"])
            height = int(region["height"])

            # Validar que la región tenga dimensiones válidas antes de crear el writer
            if width <= 0 or height <= 0:
                raise ValueError("Dimensiones de region invalidas.")

            # Crear el archivo de video con el mejor codec disponible
            writer, path = self._create_writer(output_stem, width, height, fps)
            self._writer     = writer
            self.output_path = path
            self._push_status(f"Grabando en: {path}")

            # Calcular el intervalo entre frames para mantener el FPS objetivo
            frame_interval = 1.0 / max(1.0, fps)
            next_frame     = time.perf_counter()

            with mss.mss() as sct:
                while not self._stop_event.is_set():
                    # Capturar screenshot de la región especificada
                    raw   = np.array(sct.grab(region))
                    # mss entrega BGRA — convertir a BGR para OpenCV VideoWriter
                    frame = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
                    writer.write(frame)

                    # Dormir el tiempo restante para respetar el FPS objetivo
                    next_frame += frame_interval
                    pause = next_frame - time.perf_counter()
                    if pause > 0:
                        time.sleep(pause)

        except Exception as exc:
            # Guardar el error para que stop() lo pueda retornar a la GUI
            self.error_message = str(exc)
            self._push_status(f"Error de grabacion: {exc}")

        finally:
            # Siempre liberar el VideoWriter al terminar (éxito o error)
            if writer is not None:
                writer.release()
            self._writer = None
            # Actualizar el flag de estado de forma thread-safe
            with self._lock:
                self._recording = False

    def _create_writer(
        self, output_stem: str, width: int, height: int, fps: float
    ) -> tuple[cv2.VideoWriter, str]:
        """
        Intenta crear un VideoWriter probando codecs en orden de preferencia:
          1. MP4 con codec mp4v (mejor compatibilidad moderna)
          2. AVI con codec XVID (fallback ampliamente soportado)
          3. AVI con codec MJPG (último recurso)
        Retorna (writer, ruta_del_archivo) con el primer codec que funcione.
        Lanza RuntimeError si ningún codec está disponible en el sistema.
        """
        candidates = [
            (".mp4", "mp4v"),  # Primera opción: MP4
            (".avi", "XVID"),  # Segunda opción: AVI XVID
            (".avi", "MJPG"),  # Última opción: AVI Motion JPEG
        ]
        for ext, codec in candidates:
            out_path = f"{output_stem}{ext}"
            writer = cv2.VideoWriter(
                out_path,
                cv2.VideoWriter_fourcc(*codec),  # FourCC del codec
                float(max(1.0, fps)),            # FPS mínimo 1 para evitar división por 0
                (width, height),
            )
            if writer.isOpened():
                return writer, out_path   # Éxito: retornar writer y ruta
            writer.release()              # No funcionó: liberar y probar el siguiente

        raise RuntimeError("No se encontro un codec disponible para grabar video.")

    def _push_status(self, text: str) -> None:
        """Envía un mensaje de estado al callback de la GUI (si fue configurado)."""
        if self.status_callback:
            self.status_callback(text)


# ------------------------------------------------------------------ #
# Interfaz gráfica principal
# ------------------------------------------------------------------ #

class App:
    """
    Ventana principal de ScreenSnipRecorder.
    Orquesta la captura de pantalla, la selección de región y la grabación de video.
    Toda interacción con tkinter ocurre en el hilo principal.
    """

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        # El título incluye la versión para que el usuario siempre sepa qué versión corre
        self.root.title(f"ScreenSnipRecorder V{APP_VERSION}")
        self.root.geometry("740x380")
        self.root.minsize(680, 360)

        # ---- Variables de estado vinculadas a widgets de tkinter ----
        self.output_dir_var      = tk.StringVar(value=str(Path.cwd() / "capturas"))
        self.record_mode_var     = tk.StringVar(value="full")   # "full" | "region"
        self.fps_var             = tk.StringVar(value="15")
        self.region_text_var     = tk.StringVar(value="Sin region seleccionada")
        self.status_var          = tk.StringVar(value="Listo")
        self.recording_counter_var = tk.StringVar(value="00:00")

        # ---- Estado de grabación ----
        self.record_region: Optional[dict] = None       # Región guardada para grabar
        self.recorder = ScreenRecorder(status_callback=self.set_status_threadsafe)
        self.recording_started_at: Optional[float] = None  # Timestamp de inicio
        self.timer_job: Optional[str] = None               # ID del after() pendiente

        # Construir la interfaz de usuario
        self._build_ui()

    # ------------------------------------------------------------------ #
    # Construcción de la interfaz
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        """Construye todos los widgets y los organiza en la ventana."""

        # Frame raíz con padding
        wrapper = ttk.Frame(self.root, padding=12)
        wrapper.pack(fill=tk.BOTH, expand=True)

        # ---- Panel: Carpeta de salida ----
        output_frame = ttk.LabelFrame(wrapper, text="Salida")
        output_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Entry(output_frame, textvariable=self.output_dir_var).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=8, pady=8
        )
        ttk.Button(output_frame, text="Examinar", command=self.browse_output).pack(
            side=tk.LEFT, padx=4, pady=8
        )
        ttk.Button(output_frame, text="Abrir", command=self.open_output_folder).pack(
            side=tk.LEFT, padx=(0, 8), pady=8
        )

        # ---- Panel: Capturas de pantalla (PNG) ----
        capture_frame = ttk.LabelFrame(wrapper, text="Capturas")
        capture_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(
            capture_frame,
            text="Capturar pantalla completa",
            command=self.capture_full_screen,
        ).pack(side=tk.LEFT, padx=8, pady=10)
        ttk.Button(
            capture_frame,
            text="Capturar region seleccionada",
            command=self.capture_selected_region,
        ).pack(side=tk.LEFT, padx=8, pady=10)

        # ---- Panel: Grabación de video ----
        record_frame = ttk.LabelFrame(wrapper, text="Grabacion de pantalla")
        record_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        # Selección del modo de grabación
        ttk.Radiobutton(
            record_frame,
            text="Pantalla completa",
            variable=self.record_mode_var,
            value="full",
        ).grid(row=0, column=0, sticky="w", padx=8, pady=(8, 4))
        ttk.Radiobutton(
            record_frame,
            text="Region seleccionada",
            variable=self.record_mode_var,
            value="region",
        ).grid(row=0, column=1, sticky="w", padx=8, pady=(8, 4))
        ttk.Button(
            record_frame,
            text="Seleccionar region",
            command=self.choose_record_region,
        ).grid(row=0, column=2, sticky="w", padx=8, pady=(8, 4))

        # Etiqueta que muestra la región actualmente guardada
        ttk.Label(record_frame, textvariable=self.region_text_var).grid(
            row=1, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 8)
        )

        # Control de FPS
        ttk.Label(record_frame, text="FPS:").grid(
            row=2, column=0, sticky="e", padx=(8, 2), pady=(0, 10)
        )
        ttk.Spinbox(
            record_frame,
            from_=1,
            to=60,
            increment=1,
            textvariable=self.fps_var,
            width=8,
        ).grid(row=2, column=1, sticky="w", padx=(0, 8), pady=(0, 10))

        # Botones de inicio y detención de grabación
        self.start_btn = ttk.Button(
            record_frame, text="Iniciar grabacion", command=self.start_recording
        )
        self.start_btn.grid(row=2, column=2, sticky="e", padx=8, pady=(0, 10))

        self.stop_btn = ttk.Button(
            record_frame,
            text="Detener grabacion",
            command=self.stop_recording,
            state=tk.DISABLED,  # Deshabilitado hasta que inicie la grabación
        )
        self.stop_btn.grid(row=2, column=3, sticky="e", padx=8, pady=(0, 10))

        # Temporizador de tiempo transcurrido
        ttk.Label(record_frame, text="Tiempo:").grid(
            row=3, column=0, sticky="e", padx=(8, 2), pady=(0, 8)
        )
        ttk.Label(record_frame, textvariable=self.recording_counter_var).grid(
            row=3, column=1, sticky="w", padx=(0, 8), pady=(0, 8)
        )

        # ---- Panel: Barra de estado ----
        status_frame = ttk.LabelFrame(wrapper, text="Estado")
        status_frame.pack(fill=tk.X)
        ttk.Label(status_frame, textvariable=self.status_var).pack(
            fill=tk.X, padx=8, pady=8
        )

        # Distribuir las columnas del panel de grabación equitativamente
        for col in range(4):
            record_frame.grid_columnconfigure(col, weight=1)

    # ------------------------------------------------------------------ #
    # Estado (barra de mensajes)
    # ------------------------------------------------------------------ #

    def set_status_threadsafe(self, text: str) -> None:
        """
        Actualiza la barra de estado de forma segura desde cualquier hilo.
        Usa root.after(0) para delegar la actualización al hilo principal de tkinter.
        NUNCA llamar a self.status_var.set() directamente desde un hilo de fondo.
        """
        self.root.after(0, lambda: self.status_var.set(text))

    def set_status(self, text: str) -> None:
        """Actualiza la barra de estado directamente (solo desde el hilo principal)."""
        self.status_var.set(text)

    # ------------------------------------------------------------------ #
    # Gestión de carpeta de salida
    # ------------------------------------------------------------------ #

    def browse_output(self) -> None:
        """Abre un diálogo para seleccionar la carpeta de destino."""
        chosen = filedialog.askdirectory(initialdir=self.output_dir_var.get())
        if chosen:
            self.output_dir_var.set(chosen)

    def ensure_output_dir(self) -> Path:
        """
        Crea la carpeta de salida si no existe y retorna su Path resuelto.
        Propaga cualquier excepción del filesystem al llamador.
        """
        folder = Path(self.output_dir_var.get()).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def open_output_folder(self) -> None:
        """Abre la carpeta de salida en el Explorador de Windows."""
        folder = self.ensure_output_dir()
        try:
            os.startfile(str(folder))  # API nativa de Windows para abrir carpetas
        except Exception as exc:
            messagebox.showerror(
                "Abrir carpeta", f"No se pudo abrir la carpeta de salida.\n{exc}"
            )

    # ------------------------------------------------------------------ #
    # Selección de región para grabación
    # ------------------------------------------------------------------ #

    def choose_record_region(self) -> None:
        """
        Oculta la ventana principal, abre el overlay de selección de región y
        la restaura al terminar. Guarda la región para usarla al iniciar grabación.
        """
        self.root.withdraw()  # Ocultar para que no aparezca en el overlay
        self.root.update()
        time.sleep(0.15)      # Breve pausa para que el sistema procese la ocultación

        region = select_region(self.root)

        self.root.deiconify()  # Restaurar la ventana principal
        self.root.lift()
        self.root.focus_force()

        if not region:
            self.set_status("Seleccion de region cancelada")
            return

        # Guardar región y actualizar la etiqueta informativa
        self.record_region = region
        self.region_text_var.set(
            f"izq={region['left']}  arriba={region['top']}  "
            f"ancho={region['width']}  alto={region['height']}"
        )
        self.set_status("Region seleccionada para grabar")

    # ------------------------------------------------------------------ #
    # Capturas de pantalla (PNG)
    # ------------------------------------------------------------------ #

    def capture_full_screen(self) -> None:
        """Captura todos los monitores combinados y guarda como PNG."""
        self._capture(region=None)

    def capture_selected_region(self) -> None:
        """Abre el selector de región y captura solo esa zona como PNG."""
        self.root.withdraw()
        self.root.update()
        time.sleep(0.15)

        region = select_region(self.root)

        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

        if not region:
            self.set_status("Seleccion de region cancelada")
            return
        self._capture(region=region)

    def _capture(self, region: Optional[dict]) -> None:
        """
        Realiza la captura de pantalla (completa o de región) y guarda como PNG.
        La ventana principal se oculta durante la captura para no aparecer en la imagen.
        """
        out_dir   = self.ensure_output_dir()
        file_path = out_dir / f"captura_{now_stamp()}.png"

        try:
            # Ocultar la ventana antes de capturar para que no salga en la imagen
            self.root.withdraw()
            self.root.update()
            time.sleep(0.15)

            with mss.mss() as sct:
                # None = pantalla completa (todos los monitores)
                monitor = region if region is not None else sct.monitors[0]
                raw = np.array(sct.grab(monitor))

            # mss entrega BGRA; convertir a BGR para que imwrite guarde colores correctos
            frame = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
            ok = cv2.imwrite(str(file_path), frame)
            if not ok:
                raise RuntimeError("OpenCV no pudo guardar la imagen.")

        except Exception as exc:
            messagebox.showerror("Captura", f"No se pudo guardar la captura.\n{exc}")
            self.set_status(f"Error de captura: {exc}")
        else:
            self.set_status(f"Captura guardada: {file_path}")
        finally:
            # Restaurar siempre la ventana, incluso si hubo error
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()

    # ------------------------------------------------------------------ #
    # Grabación de video
    # ------------------------------------------------------------------ #

    def start_recording(self) -> None:
        """
        Valida los parámetros (FPS, carpeta, región), construye la ruta de salida
        y lanza el hilo de grabación. Actualiza el estado de los botones.
        """
        if self.recorder.is_recording:
            return  # Evitar doble inicio

        # Validar FPS (debe ser un número entre 1 y 60)
        try:
            fps = float(self.fps_var.get())
            if fps < 1 or fps > 60:
                raise ValueError
        except ValueError:
            messagebox.showerror("FPS", "FPS debe ser un numero entre 1 y 60.")
            return

        # Crear la carpeta de salida si aún no existe
        try:
            out_dir = self.ensure_output_dir()
        except Exception as exc:
            messagebox.showerror("Carpeta de salida", f"Carpeta de salida invalida.\n{exc}")
            return

        # Determinar qué región grabar según el modo seleccionado
        mode = self.record_mode_var.get()
        if mode == "region":
            if self.record_region is None:
                messagebox.showinfo(
                    "Region de grabacion",
                    "Selecciona una region primero con el boton 'Seleccionar region'.",
                )
                return
            region = self.record_region
        else:
            # Modo pantalla completa: leer las dimensiones actuales del monitor virtual
            with mss.mss() as sct:
                region = dict(sct.monitors[0])

        # Generar nombre de archivo con timestamp para evitar colisiones
        output_stem = str(out_dir / f"grabacion_{now_stamp()}")

        try:
            self.recorder.start(region=region, output_stem=output_stem, fps=fps)
        except Exception as exc:
            messagebox.showerror("Grabacion", f"No se pudo iniciar la grabacion.\n{exc}")
            return

        # Actualizar estado de botones y arrancar el temporizador
        self.recording_started_at = time.time()
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.set_status("Grabacion en curso...")
        self._schedule_timer()

    def stop_recording(self) -> None:
        """
        Señaliza al hilo que se detenga, espera su finalización y actualiza la UI
        con el resultado (éxito o error).
        """
        path, error = self.recorder.stop()  # Bloquea hasta 6 segundos

        # Restaurar botones al estado inicial independientemente del resultado
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self._cancel_timer()
        self.recording_counter_var.set("00:00")
        self.recording_started_at = None

        if error:
            messagebox.showerror("Grabacion", f"La grabacion fallo.\n{error}")
            self.set_status(f"Error de grabacion: {error}")
            return

        if path:
            self.set_status(f"Grabacion guardada: {path}")
        else:
            self.set_status("Grabacion detenida.")

    # ------------------------------------------------------------------ #
    # Temporizador de grabación
    # ------------------------------------------------------------------ #

    def _schedule_timer(self) -> None:
        """
        Actualiza el contador MM:SS cada 300 ms mientras la grabación está activa.

        FIX DE BUG: Detecta cuando la grabación terminó inesperadamente por un error
        en el hilo de fondo (is_recording pasa a False sin que el usuario haya pulsado
        'Detener'). En ese caso llama a stop_recording() para limpiar la UI y mostrar
        el error, evitando que los botones queden en estado inconsistente.
        """
        # Detectar terminación inesperada del hilo de grabación
        if not self.recorder.is_recording:
            # La grabación se detuvo sola (error en hilo) — limpiar la UI
            self.stop_recording()
            return

        if self.recording_started_at is None:
            return

        # Calcular y mostrar el tiempo transcurrido en formato MM:SS
        elapsed = int(time.time() - self.recording_started_at)
        minutes = elapsed // 60
        seconds = elapsed % 60
        self.recording_counter_var.set(f"{minutes:02d}:{seconds:02d}")

        # Programar la siguiente actualización en 300 ms
        self.timer_job = self.root.after(300, self._schedule_timer)

    def _cancel_timer(self) -> None:
        """Cancela el callback pendiente del temporizador si existe."""
        if self.timer_job:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None


# ------------------------------------------------------------------ #
# Punto de entrada
# ------------------------------------------------------------------ #

def main() -> None:
    """Inicializa la ventana raíz, aplica el tema del SO y arranca el event loop."""
    root = tk.Tk()

    # Usar el tema 'vista' si está disponible (mejor aspecto nativo en Windows)
    style = ttk.Style(root)
    if "vista" in style.theme_names():
        style.theme_use("vista")

    app = App(root)  # noqa: F841 — mantener referencia para evitar GC prematuro
    root.mainloop()


if __name__ == "__main__":
    main()
