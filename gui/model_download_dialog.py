"""
First-run model download dialog for the Parakeet Batch Transcriber.

Guides the user through downloading the Parakeet V3 INT8 transcription model
(~650 MB) and SpeechBrain speaker ID model (~65 MB) on first launch.
Shows a 3-step UI: prompt → progress → complete.
"""

import threading
import queue
import tkinter as tk
from tkinter import messagebox
from pathlib import Path

import ttkbootstrap as ttk

try:
    import onnx_asr
    _ONNX_ASR_AVAILABLE = True
except ImportError:
    _ONNX_ASR_AVAILABLE = False


def _diarize_model_valid(diarization_dir: Path) -> bool:
    """Return True if the SpeechBrain xvec model is present and has non-zero weight files.

    Looks for a .ckpt or embedding_model.ckpt file of at least 1 MB anywhere
    under diarization_dir. A 0-byte or absent file means the download was incomplete.
    """
    if not diarization_dir.exists():
        return False
    for f in diarization_dir.rglob('*.ckpt'):
        if f.is_file() and f.stat().st_size > 1_000_000:
            return True
    return False


class ModelDownloadDialog:
    """Dialog that guides the user through downloading both AI models.

    Downloads the Parakeet V3 INT8 transcription model (~650 MB) and the
    SpeechBrain speaker ID model (~65 MB) in sequence.

    Steps:
        1. Prompt — explains what will be downloaded and where
        2. Downloading — progress bar + phase info
        3. Complete — confirms success and detected GPU
    """

    MODEL_NAME = "nemo-parakeet-tdt-0.6b-v3"
    MODEL_SIZE_MB = 650
    DIARIZER_SIZE_MB = 65

    def __init__(self, parent, models_dir: Path, main_queue: queue.Queue, icon_path=None,
                 on_close=None):
        """Create the download dialog.

        Args:
            parent: Parent tkinter window
            models_dir: Path to the models/parakeet directory
            main_queue: The main window's queue to send model_status messages to
            icon_path: Path to the .ico file, or None
            on_close: Optional callback invoked when the dialog is dismissed without
                      downloading (X button or "Not now"). Use this to re-check actual
                      disk state instead of relying on queue messages.
        """
        self.parent = parent
        self.models_dir = models_dir
        self.main_queue = main_queue
        self._on_close = on_close
        self._download_queue = queue.Queue()
        self._cancel_requested = False

        self.dialog = tk.Toplevel(parent)
        self.dialog.title("One-time setup required")
        self.dialog.geometry("640x360")
        self.dialog.resizable(False, False)
        self.dialog.transient(parent)
        # NOTE: grab_set() intentionally omitted — it causes a softlock on Windows 11
        # when the user clicks "Show Desktop" and then tries to restore the app.
        self.dialog.focus_force()

        # Apply application icon
        if icon_path is not None:
            try:
                self.dialog.iconbitmap(str(icon_path))
            except Exception:
                pass

        # Intercept close button
        self.dialog.protocol("WM_DELETE_WINDOW", self._on_not_now)

        self.download_heading_label = None  # set in _show_step_downloading

        self._show_step_prompt()

    # ------------------------------------------------------------------ #
    # Step 1 — Prompt
    # ------------------------------------------------------------------ #

    def _center_dialog(self, w, h):
        """Re-center the dialog over the parent for a given width/height."""
        self.parent.update_idletasks()
        px = self.parent.winfo_rootx() + (self.parent.winfo_width() // 2) - (w // 2)
        py = self.parent.winfo_rooty() + (self.parent.winfo_height() // 2) - (h // 2)
        self.dialog.geometry(f"{w}x{h}+{px}+{py}")

    def _show_step_prompt(self):
        """Show the initial download prompt."""
        self._clear_dialog()
        self._center_dialog(640, 400)

        frame = ttk.Frame(self.dialog, padding="24")
        frame.pack(fill=tk.BOTH, expand=True)

        # Buttons pinned to bottom first so they are never pushed out
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))
        ttk.Button(btn_frame, text="Not now",
                   command=self._on_not_now, width=10).pack(side=tk.LEFT)
        ttk.Button(btn_frame, text="Download Now \u2192",
                   command=self._start_download,
                   style='primary.TButton', width=16).pack(side=tk.RIGHT)

        ttk.Label(frame, text="One-time setup required",
                  font=('Segoe UI', 13, 'bold')).pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(frame,
                  text="This app uses AI models stored on your PC.\n"
                       "They need to be downloaded before you can transcribe.",
                  font=('Segoe UI', 10), justify=tk.LEFT).pack(anchor=tk.W, pady=(0, 10))

        info_frame = ttk.Frame(frame)
        info_frame.pack(anchor=tk.W, pady=(0, 0))

        # Resolve display path — truncate if too long for the dialog width
        full_path_str = str(self.models_dir)
        path_str = full_path_str
        if len(path_str) > 60:
            path_str = '...' + path_str[-57:]

        for label, value in [
            ("Transcription model:", "~650 MB  (Parakeet V3 INT8 — converts audio/video to text)"),
            ("Speaker ID model:", "~65 MB  (SpeechBrain — identifies who is speaking)"),
            ("Total download:", "~715 MB"),
            ("Saved to:", path_str),
            ("Internet:", "Required this once, then fully offline"),
        ]:
            row_frame = ttk.Frame(info_frame)
            row_frame.pack(anchor=tk.W, pady=2)
            ttk.Label(row_frame, text=label, width=16,
                      font=('Segoe UI', 10, 'bold')).pack(side=tk.LEFT)
            val_lbl = ttk.Label(row_frame, text=value, font=('Segoe UI', 9))
            val_lbl.pack(side=tk.LEFT)
            # Attach tooltip to the path row showing the full untruncated path
            if label == "Saved to:" and path_str != full_path_str:
                self._attach_path_tooltip(val_lbl, full_path_str)

    # ------------------------------------------------------------------ #
    # Step 2 — Downloading
    # ------------------------------------------------------------------ #

    def _start_download(self):
        """Switch to the progress view and start the background download."""
        self._show_step_downloading()
        self.main_queue.put(('model_status', ('downloading', '')))

        thread = threading.Thread(target=self._download_worker, daemon=True)
        thread.start()

        self.dialog.after(150, self._poll_download_queue)

    def _show_step_downloading(self):
        """Show the in-progress download UI."""
        self._clear_dialog()
        self._center_dialog(520, 260)

        frame = ttk.Frame(self.dialog, padding="24")
        frame.pack(fill=tk.BOTH, expand=True)

        self.download_heading_label = ttk.Label(frame, text="Preparing models...",
                                                font=('Segoe UI', 12, 'bold'))
        self.download_heading_label.pack(anchor=tk.W, pady=(0, 14))

        self.progress_bar = ttk.Progressbar(frame, mode='indeterminate', length=460)
        self.progress_bar.pack(anchor=tk.W, pady=(0, 6))
        self.progress_bar.start(12)

        self.progress_label = ttk.Label(frame, text="Starting download...",
                                        font=('Segoe UI', 9), foreground='#555555')
        self.progress_label.pack(anchor=tk.W, pady=(0, 6))

        self.progress_note = ttk.Label(
            frame,
            text="Large files — this may take a few minutes on first run.",
            font=('Segoe UI', 8), foreground='#888888'
        )
        self.progress_note.pack(anchor=tk.W, pady=(0, 10))

        ttk.Button(frame, text="Cancel Download",
                   command=self._cancel_download,
                   style='danger.TButton', width=16).pack(anchor=tk.W)

    def _download_worker(self):
        """Background thread: download (or verify) the model via onnx_asr."""
        try:
            if not _ONNX_ASR_AVAILABLE:
                self._download_queue.put(('error',
                    "onnx-asr is not installed. Please install it with:\n"
                    "pip install onnx-asr"))
                return

            # Pre-flight: check what's already on disk so headings are accurate
            # NOTE: do NOT mkdir here — if the directory exists but is empty,
            # onnx_asr treats it as offline-only and refuses to download.
            parakeet_cached = (
                self.models_dir.exists() and
                any(f.suffix in ('.onnx', '.bin', '.model')
                    for f in self.models_dir.iterdir() if f.is_file())
            )
            diarization_dir = self.models_dir.parent / 'diarization'
            diarize_cached = _diarize_model_valid(diarization_dir)

            # Phase 1: Parakeet transcription model
            phase1_verb = "Loading" if parakeet_cached else "Downloading"
            phase1_label = "Loading from disk..." if parakeet_cached else "Downloading ~650 MB from Hugging Face..."
            self._download_queue.put(('heading', f"{phase1_verb} transcription model..."))
            self._download_queue.put(('progress', (0, phase1_label)))

            # onnx_asr.load_model downloads if not present, loads from cache if it is.
            # We pass the local directory so it stores files there.
            model = onnx_asr.load_model(
                self.MODEL_NAME,
                str(self.models_dir),
                quantization="int8",
                providers=["CUDAExecutionProvider", "DmlExecutionProvider", "CPUExecutionProvider"],
            ).with_timestamps()

            if self._cancel_requested:
                self._download_queue.put(('cancelled', None))
                return

            # Phase 2: Speaker ID model (SpeechBrain via simple-diarizer)
            phase2_verb = "Loading" if diarize_cached else "Downloading"
            phase2_label = ("Loading from disk..."
                            if diarize_cached
                            else "Downloading Speaker ID model (SpeechBrain — ~65 MB)...")
            self._download_queue.put(('heading', f"{phase2_verb} Speaker ID model..."))
            self._download_queue.put(('progress', (50, phase2_label)))

            diarization_dir = self.models_dir.parent / 'diarization'
            diarization_dir.mkdir(parents=True, exist_ok=True)

            try:
                import os
                from simple_diarizer.diarizer import Diarizer
                # Point HF cache and speechbrain pretrained_models into our diarization dir
                # so the model files land in models/diarization, not a random working dir.
                old_hf_home = os.environ.get('HF_HOME')
                old_cwd = os.getcwd()
                os.environ['HF_HOME'] = str(diarization_dir)
                os.chdir(str(diarization_dir))
                try:
                    diarizer = Diarizer(embed_model='xvec', cluster_method='sc')
                    del diarizer
                finally:
                    os.chdir(old_cwd)
                    if old_hf_home is None:
                        os.environ.pop('HF_HOME', None)
                    else:
                        os.environ['HF_HOME'] = old_hf_home
            except ImportError:
                pass  # simple-diarizer not installed — will download lazily on first use

            if self._cancel_requested:
                self._download_queue.put(('cancelled', None))
                return

            # Detect which provider was actually used
            provider_str = self._detect_provider(model)
            self._download_queue.put(('done', provider_str))

        except Exception as e:
            if not self._cancel_requested:
                self._download_queue.put(('error', str(e)))

    def _detect_provider(self, model) -> str:
        """Return a human-readable GPU/provider string."""
        try:
            providers = model.session.get_providers() if hasattr(model, 'session') else []
            if 'CUDAExecutionProvider' in providers:
                try:
                    import onnxruntime as ort
                    devices = ort.get_device()
                    return f"CUDA ({devices})" if devices else "NVIDIA CUDA"
                except Exception:
                    return "NVIDIA CUDA"
            elif 'DmlExecutionProvider' in providers:
                return "DirectML GPU"
            else:
                return "CPU"
        except Exception:
            return "CPU"

    def _poll_download_queue(self):
        """Poll the download thread queue and update UI."""
        if self._cancel_requested:
            return

        try:
            while True:
                msg_type, msg_data = self._download_queue.get_nowait()

                if msg_type == 'progress':
                    pct, status_text = msg_data
                    self.progress_bar['value'] = pct
                    self.progress_label.configure(text=status_text)

                elif msg_type == 'heading':
                    if self.download_heading_label:
                        self.download_heading_label.configure(text=msg_data)

                elif msg_type == 'done':
                    self._show_step_complete(msg_data)
                    return

                elif msg_type == 'error':
                    self._on_download_error(msg_data)
                    return

                elif msg_type == 'cancelled':
                    self._on_not_now()
                    return

        except Exception:
            pass

        self.dialog.after(150, self._poll_download_queue)

    def _cancel_download(self):
        """Request cancellation of the download."""
        self._cancel_requested = True
        self._on_not_now()

    # ------------------------------------------------------------------ #
    # Step 3 — Complete
    # ------------------------------------------------------------------ #

    def _show_step_complete(self, provider_str: str):
        """Show the completion screen."""
        self._clear_dialog()
        self._center_dialog(520, 240)

        frame = ttk.Frame(self.dialog, padding="24")
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Model ready!",
                  font=('Segoe UI', 13, 'bold'),
                  foreground='#06D6A0').pack(anchor=tk.W, pady=(0, 8))

        ttk.Label(frame, text="Both AI models downloaded successfully.",
                  font=('Segoe UI', 10)).pack(anchor=tk.W, pady=(0, 4))

        ttk.Label(frame, text=f"Running on: {provider_str}",
                  font=('Segoe UI', 10), foreground='#0077B6').pack(anchor=tk.W, pady=(0, 18))

        ttk.Button(frame, text="Start Transcribing \u2192",
                   command=lambda: self._finish(provider_str),
                   style='success.TButton', width=20).pack(anchor=tk.W)

    def _finish(self, provider_str: str):
        """Notify the main window and close."""
        self.main_queue.put(('model_status', ('ready', provider_str)))
        self.dialog.destroy()

    # ------------------------------------------------------------------ #
    # Error & Cancel
    # ------------------------------------------------------------------ #

    def _on_download_error(self, error_msg: str):
        """Handle a download error."""
        self.main_queue.put(('model_status', ('error', error_msg)))
        messagebox.showerror("Download Failed",
                             f"Could not download the model:\n\n{error_msg}",
                             parent=self.dialog)
        self.dialog.destroy()

    def _on_not_now(self):
        """User clicked 'Not now' or closed the dialog."""
        self._cancel_requested = True
        if self._on_close:
            self._on_close()
        self.dialog.destroy()

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def _attach_path_tooltip(self, widget, full_path: str):
        """Attach a hover tooltip showing the full path to a label widget."""
        def on_enter(e):
            tooltip = tk.Toplevel()
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{e.x_root+10}+{e.y_root+10}")
            tk.Label(tooltip, text=full_path, background="#E0F7FA", fg="#000000",
                     relief="solid", borderwidth=1, font=('Consolas', 9),
                     justify="left").pack()
            widget._tooltip = tooltip

        def on_leave(_e):
            if hasattr(widget, '_tooltip'):
                widget._tooltip.destroy()
                del widget._tooltip

        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

    def _clear_dialog(self):
        """Remove all child widgets from the dialog."""
        for widget in self.dialog.winfo_children():
            widget.destroy()
