"""
Settings window for the Parakeet Batch Transcriber.

Provides a tabbed modal dialog for all configuration settings,
organized into General, Audio & Chunking, and Advanced tabs.
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from pathlib import Path

import ttkbootstrap as ttk


# Language display names to ISO code mapping
LANGUAGE_OPTIONS = [
    ("Auto-detect", "auto"),
    ("English", "en"),
    ("German", "de"),
    ("French", "fr"),
    ("Spanish", "es"),
    ("Italian", "it"),
    ("Portuguese", "pt"),
    ("Dutch", "nl"),
    ("Polish", "pl"),
    ("Czech", "cs"),
    ("Slovak", "sk"),
    ("Hungarian", "hu"),
    ("Romanian", "ro"),
    ("Bulgarian", "bg"),
    ("Croatian", "hr"),
    ("Danish", "da"),
    ("Finnish", "fi"),
    ("Greek", "el"),
    ("Norwegian", "no"),
    ("Swedish", "sv"),
    ("Ukrainian", "uk"),
    ("Russian", "ru"),
    ("Catalan", "ca"),
    ("Serbian", "sr"),
    ("Slovenian", "sl"),
    ("Turkish", "tr"),
]

LANGUAGE_DISPLAY_NAMES = [name for name, _ in LANGUAGE_OPTIONS]
LANGUAGE_ISO_BY_NAME = {name: iso for name, iso in LANGUAGE_OPTIONS}
LANGUAGE_NAME_BY_ISO = {iso: name for name, iso in LANGUAGE_OPTIONS}

GPU_OPTIONS = [
    ("Automatic (recommended)", "auto"),
    ("NVIDIA CUDA", "cuda"),
    ("DirectML (AMD/Intel)", "directml"),
    ("CPU only", "cpu"),
]
GPU_DISPLAY = [label for label, _ in GPU_OPTIONS]
GPU_BY_LABEL = {label: value for label, value in GPU_OPTIONS}
GPU_LABEL_BY_VALUE = {value: label for label, value in GPU_OPTIONS}

SPEAKER_COUNT_OPTIONS = [
    ("1 speaker (default)", "1"),
    ("Auto-detect", "auto"),
    ("2 speakers", "2"),
    ("3 speakers", "3"),
    ("4 speakers", "4"),
    ("5 or more", "5"),
]
SPEAKER_COUNT_DISPLAY = [label for label, _ in SPEAKER_COUNT_OPTIONS]
SPEAKER_COUNT_BY_LABEL = {label: value for label, value in SPEAKER_COUNT_OPTIONS}
SPEAKER_COUNT_LABEL_BY_VALUE = {value: label for label, value in SPEAKER_COUNT_OPTIONS}


VOCAL_ENHANCEMENT_OPTIONS = [
    ("Gentle — less distortion", 5.0),
    ("Balanced (recommended)", 3.0),
    ("Aggressive — more music removed", 1.5),
]
VOCAL_ENHANCEMENT_DISPLAY = [label for label, _ in VOCAL_ENHANCEMENT_OPTIONS]
VOCAL_ENHANCEMENT_BY_LABEL = {label: margin for label, margin in VOCAL_ENHANCEMENT_OPTIONS}
VOCAL_ENHANCEMENT_LABEL_BY_MARGIN = {margin: label for label, margin in VOCAL_ENHANCEMENT_OPTIONS}


def _add_tooltip(widget, text):
    """Attach a hover tooltip to a widget."""
    def on_enter(e):
        tooltip = tk.Toplevel()
        tooltip.wm_overrideredirect(True)
        tooltip.wm_geometry(f"+{e.x_root+10}+{e.y_root+10}")
        label = tk.Label(tooltip, text=text, background="#E0F7FA", fg="#000000",
                         relief="solid", borderwidth=1, font=("", 9),
                         justify="left", anchor="w")
        label.pack()
        widget.tooltip = tooltip

    def on_leave(e):
        if hasattr(widget, 'tooltip'):
            widget.tooltip.destroy()
            del widget.tooltip

    widget.bind("<Enter>", on_enter)
    widget.bind("<Leave>", on_leave)


class SettingsWindow:
    """Modal settings window with tabbed layout for all configuration options."""

    def __init__(self, parent, config_manager, icon_path=None, on_close=None):
        """Create and show the settings window.

        Args:
            parent: Parent tkinter window
            config_manager: ConfigManager instance to read/write settings
            icon_path: Path to the .ico file, or None
            on_close: Optional callback invoked when the dialog is closed (save or cancel)
        """
        self.parent = parent
        self.config_manager = config_manager
        self._on_close_callback = on_close

        # Create the dialog — withdraw immediately to prevent flash at position 0,0
        self.dialog = tk.Toplevel(parent)
        self.dialog.withdraw()
        self.dialog.title("Settings")
        self.dialog.resizable(False, False)
        self.dialog.transient(parent)
        self.dialog.protocol("WM_DELETE_WINDOW", self._save_and_close)
        # NOTE: grab_set() intentionally omitted — it causes a softlock on Windows 11
        # when the user clicks "Show Desktop" and then tries to restore the app.

        # Apply application icon
        if icon_path is not None:
            try:
                self.dialog.iconbitmap(str(icon_path))
            except Exception:
                pass

        # Build the UI before centering so the window has its final size
        self._build_ui()
        self._load_values()

        # Center over the parent
        self.dialog.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() // 2) - (self.dialog.winfo_reqwidth() // 2)
        py = parent.winfo_rooty() + (parent.winfo_height() // 2) - (self.dialog.winfo_reqheight() // 2)
        self.dialog.geometry(f"+{px}+{py}")
        self.dialog.deiconify()
        self.dialog.focus_force()

    def _build_ui(self):
        """Build the full settings window UI."""
        main_frame = ttk.Frame(self.dialog, padding="12")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Notebook (tabs)
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        self._build_tab_general()
        self._build_tab_advanced()

        # Footer
        self._build_footer(main_frame)

    def _build_tab_general(self):
        """Build the General settings tab."""
        tab = ttk.Frame(self.notebook, padding="15")
        self.notebook.add(tab, text="General")

        row = 0

        # Language
        lang_label = ttk.Label(tab, text="Transcription language:")
        lang_label.grid(row=row, column=0, sticky=tk.W, pady=(0, 4))
        _add_tooltip(lang_label,
            "Recommend: leave on Auto-detect for most files.\n"
            "Set a specific language only if auto-detect gives wrong results\n"
            "(e.g. short clips, heavy accents, or mixed-language content).")
        row += 1
        self.var_language = tk.StringVar()
        lang_combo = ttk.Combobox(tab, textvariable=self.var_language,
                                  values=[name for name, _ in LANGUAGE_OPTIONS],
                                  state='readonly', width=34)
        lang_combo.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 14))
        row += 1

        # GPU provider
        gpu_label = ttk.Label(tab, text="Use GPU via:")
        gpu_label.grid(row=row, column=0, sticky=tk.W, pady=(0, 4))
        _add_tooltip(gpu_label,
            "Controls which hardware accelerates transcription.\n"
            "'Automatic' picks the best available option.\n"
            "CUDA = NVIDIA GPU  |  DirectML = AMD or Intel GPU  |  CPU = slowest but always works.")
        row += 1
        self.var_gpu = tk.StringVar()
        gpu_combo = ttk.Combobox(tab, textvariable=self.var_gpu, values=GPU_DISPLAY,
                                 state='readonly', width=34)
        gpu_combo.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 14))
        row += 1

        # Speaker detection sensitivity
        sensitivity_label = ttk.Label(tab, text="Speaker detection sensitivity:")
        sensitivity_label.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))
        _add_tooltip(sensitivity_label,
            "Controls how readily the algorithm creates a new speaker label.\n"
            "For AHC (the default): Low is recommended — it requires strong evidence\n"
            "before splitting, preventing one person becoming many labelled speakers.\n"
            "Increase to Medium or High only if too few distinct speakers are found.\n"
            "For SC: same direction (Low = fewer splits) but different numeric range.")
        row += 1

        self.var_speaker_sensitivity = tk.StringVar(value='medium')
        sensitivity_frame = ttk.Frame(tab)
        sensitivity_frame.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 4))

        # threshold values: low=0.85, medium=0.70, high=0.50 (calibrated for AHC; higher = fewer splits)
        for label, value in [("Low — conservative, fewer splits (recommended for AHC)", "low"),
                              ("Medium — balanced", "medium"),
                              ("High — more splits; use if speakers are being missed", "high")]:
            rb = ttk.Radiobutton(sensitivity_frame, text=label,
                                 variable=self.var_speaker_sensitivity, value=value)
            rb.pack(anchor=tk.W, pady=(0, 2))
        row += 1

        ttk.Label(tab, text="AHC (default): Low is the best starting point — raises the bar before a new speaker is created",
                  font=('Segoe UI', 8, 'italic'), foreground='#666666').grid(
            row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 0))
        row += 1

        # Separator
        ttk.Separator(tab, orient=tk.HORIZONTAL).grid(
            row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(12, 12))
        row += 1

        # Vocal enhancement
        ve_label = ttk.Label(tab, text="Vocal enhancement for music/lyrics:")
        ve_label.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))
        _add_tooltip(ve_label,
            "Uses HPSS (Harmonic/Percussive Source Separation) to extract vocal-frequency\n"
            "content from music before transcribing. Helps when transcribing song lyrics\n"
            "buried in background music. Adds processing time proportional to file length.\n"
            "Has no effect on speech-only recordings — safe to leave off for those.")
        row += 1

        self.var_vocal_enhancement = tk.BooleanVar(value=False)
        ve_check = ttk.Checkbutton(
            tab, text="Enable (uses HPSS — adds processing time)",
            variable=self.var_vocal_enhancement,
            command=self._on_vocal_enhancement_toggle)
        ve_check.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 8))
        _add_tooltip(ve_check,
            "Separates sustained tonal content (vocals, melody) from percussive content\n"
            "(drums, rhythmic bass) and feeds only the tonal stem to the transcription model.\n"
            "Note: melodic instruments remain alongside vocals — this is not full stem separation.")
        row += 1

        self.lbl_ve_strength = ttk.Label(tab, text="Separation strength:")
        self.lbl_ve_strength.grid(row=row, column=0, sticky=tk.W, pady=(0, 4))
        _add_tooltip(self.lbl_ve_strength,
            "Controls how aggressively music is separated from vocals.\n"
            "Aggressive removes more music but may introduce slight vocal artefacts.\n"
            "Gentle is cleaner but leaves more music in the signal.")
        row += 1

        self.var_vocal_enhancement_margin = tk.StringVar(value="Balanced (recommended)")
        self.vocal_enhancement_margin_combo = ttk.Combobox(
            tab, textvariable=self.var_vocal_enhancement_margin,
            values=VOCAL_ENHANCEMENT_DISPLAY, state='disabled', width=34)
        self.vocal_enhancement_margin_combo.grid(
            row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 4))
        row += 1

        ttk.Label(tab, text="Aggressive removes more music but may alter vocal quality",
                  font=('Segoe UI', 8, 'italic'), foreground='#666666').grid(
            row=row, column=0, columnspan=2, sticky=tk.W)

    def _on_vocal_enhancement_toggle(self):
        """Enable/disable the separation strength combobox based on the enhancement toggle."""
        enabled = self.var_vocal_enhancement.get()
        self.vocal_enhancement_margin_combo.configure(state='readonly' if enabled else 'disabled')
        self.lbl_ve_strength.configure(foreground='#000000' if enabled else '#999999')

    def _build_tab_advanced(self):
        """Build the Advanced settings tab."""
        tab = ttk.Frame(self.notebook, padding="15")
        self.notebook.add(tab, text="Advanced")
        tab.columnconfigure(0, weight=1)

        # Warning notice
        notice_frame = ttk.Frame(tab)
        notice_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 12))
        notice_frame.columnconfigure(0, weight=1)

        notice_label = ttk.Label(
            notice_frame,
            text="These settings are for advanced users. Incorrect values may cause errors.",
            foreground='#B8860B',
            font=('Segoe UI', 9, 'italic'),
            wraplength=480)
        notice_label.grid(row=0, column=0, sticky=(tk.W, tk.E))

        ttk.Separator(tab, orient=tk.HORIZONTAL).grid(
            row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 12))

        # Model management section
        model_heading = ttk.Label(tab, text="Model files:", font=('Segoe UI', 10, 'bold'))
        model_heading.grid(row=2, column=0, sticky=tk.W, pady=(0, 6))
        _add_tooltip(model_heading,
            "Both AI models are downloaded together during the one-time setup:\n"
            "  \u2022 Parakeet transcription model (~650 MB)\n"
            "  \u2022 SpeechBrain speaker ID model (~65 MB)\n"
            "If a model is already on disk, it is loaded from cache \u2014 not re-downloaded.\n"
            "The app works fully offline after setup.")

        model_frame = ttk.Frame(tab)
        model_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 12))
        model_frame.columnconfigure(0, weight=1)

        # Resolve models path
        if hasattr(sys, '_MEIPASS'):
            base_path = Path(sys.executable).parent
        else:
            base_path = Path(__file__).resolve().parent.parent

        self.models_root_dir = base_path / 'models'
        self.parakeet_dir = self.models_root_dir / 'parakeet'
        self.diarization_dir = self.models_root_dir / 'diarization'

        # Show models root path
        full_path_str = str(self.models_root_dir)
        path_text = full_path_str
        if len(path_text) > 52:
            path_text = '...' + path_text[-49:]

        path_label = ttk.Label(model_frame, text=path_text,
                               font=('Consolas', 9), foreground='#555555')
        path_label.grid(row=0, column=0, sticky=tk.W, pady=(0, 4))
        _add_tooltip(path_label,
            "Root folder where both AI models are stored.\n"
            "  \u2022 parakeet\\   — Parakeet V3 INT8 transcription model (~650 MB)\n"
            "  \u2022 diarization\\ — SpeechBrain speaker ID model (~65 MB)")
        if path_text != full_path_str:
            self._attach_path_tooltip(path_label, full_path_str)

        # Per-model status lines
        self.model_info_label = ttk.Label(model_frame, text="",
                                          font=('Segoe UI', 9), foreground='#555555')
        self.model_info_label.grid(row=1, column=0, sticky=tk.W, pady=(0, 6))
        self._refresh_model_info()

        # Open folder + Delete buttons
        btn_frame = ttk.Frame(model_frame)
        btn_frame.grid(row=2, column=0, sticky=tk.W)

        open_folder_btn = ttk.Button(btn_frame, text="Open Models Folder",
                                     command=self._open_models_folder, width=22)
        open_folder_btn.pack(side=tk.LEFT, padx=(0, 8))
        _add_tooltip(open_folder_btn,
            "Opens the models root folder in Windows Explorer.\n"
            "Contains the 'parakeet' and 'diarization' subfolders.\n"
            "Useful for checking installed files or moving models to another drive.")

        delete_parakeet_btn = ttk.Button(btn_frame, text="Delete Transcription Model",
                                         command=self._delete_parakeet_model,
                                         style='danger.TButton', width=26)
        delete_parakeet_btn.pack(side=tk.LEFT, padx=(0, 8))
        _add_tooltip(delete_parakeet_btn,
            "Permanently deletes the Parakeet transcription model files (~650 MB freed).\n"
            "The app will prompt you to re-download on next launch.\n"
            "Does not affect the speaker ID model.")

        delete_diarize_btn = ttk.Button(btn_frame, text="Delete Speaker ID Model",
                                        command=self._delete_diarization_model,
                                        style='danger.TButton', width=24)
        delete_diarize_btn.pack(side=tk.LEFT)
        _add_tooltip(delete_diarize_btn,
            "Permanently deletes the SpeechBrain speaker ID model files (~65 MB freed).\n"
            "It will be re-downloaded next time you run a transcription with\n"
            "'Identify speakers' enabled, or via the Download Models button.\n"
            "Does not affect the Parakeet transcription model.")

        ttk.Separator(tab, orient=tk.HORIZONTAL).grid(
            row=4, column=0, sticky=(tk.W, tk.E), pady=12)

        # Plain text formatting section
        ttk.Label(tab, text="Plain text formatting:", font=('Segoe UI', 10, 'bold')).grid(
            row=5, column=0, sticky=tk.W, pady=(0, 10))

        # Sentences per paragraph
        sent_frame = ttk.Frame(tab)
        sent_frame.grid(row=6, column=0, sticky=tk.W, pady=(0, 10))

        sent_label = ttk.Label(sent_frame, text="Lines per paragraph:")
        sent_label.pack(side=tk.LEFT)
        _add_tooltip(sent_label,
            "In plain text (notime) output, how many lines before a new paragraph.\n"
            "Each line is one sentence, or a time-based break if Parakeet omits punctuation.\n"
            "Does not affect timestamped .txt, SRT, VTT, or JSON output.\n"
            "Default: 4.")
        self.var_paragraph_sentences = tk.IntVar(value=4)
        spinbox_sentences = ttk.Spinbox(sent_frame, from_=1, to=10, increment=1,
                                        textvariable=self.var_paragraph_sentences, width=6)
        spinbox_sentences.pack(side=tk.LEFT, padx=(10, 0))

        # Speaker label style
        speaker_style_label = ttk.Label(tab, text="Speaker label style:")
        speaker_style_label.grid(row=7, column=0, sticky=tk.W, pady=(0, 6))
        _add_tooltip(speaker_style_label,
            "How speaker names appear in plain text (.txt) output only.\n"
            "Does not affect SRT, VTT, or JSON — those always include speaker info.")

        self.var_speaker_label_style = tk.StringVar(value='markdown')
        style_frame = ttk.Frame(tab)
        style_frame.grid(row=8, column=0, sticky=tk.W)

        rb_prefix = ttk.Radiobutton(style_frame, text='Prefix',
                        variable=self.var_speaker_label_style,
                        value='prefix')
        rb_prefix.pack(anchor=tk.W)
        ttk.Label(style_frame,
                  text='Speaker name inline before their words:  SPEAKER_00: Hello everyone...',
                  font=('Segoe UI', 8, 'italic'), foreground='#555555').pack(
            anchor=tk.W, padx=(22, 0), pady=(0, 8))

        rb_markdown = ttk.Radiobutton(style_frame, text='Markdown',
                        variable=self.var_speaker_label_style,
                        value='markdown')
        rb_markdown.pack(anchor=tk.W)
        ttk.Label(style_frame,
                  text='Speaker name as a heading on its own line:  ## SPEAKER_00\nHello everyone...',
                  font=('Segoe UI', 8, 'italic'), foreground='#555555').pack(
            anchor=tk.W, padx=(22, 0), pady=(0, 8))

        rb_none = ttk.Radiobutton(style_frame, text='None',
                        variable=self.var_speaker_label_style,
                        value='none')
        rb_none.pack(anchor=tk.W)
        ttk.Label(style_frame,
                  text='No speaker labels — transcript text only',
                  font=('Segoe UI', 8, 'italic'), foreground='#555555').pack(
            anchor=tk.W, padx=(22, 0), pady=(0, 0))

    def _refresh_model_info(self):
        """Update the model info label with per-model status lines."""
        lines = []

        # Parakeet transcription model
        try:
            if self.parakeet_dir.exists():
                files = [f for f in self.parakeet_dir.iterdir() if f.is_file()]
                if files:
                    size_mb = sum(f.stat().st_size for f in files) / (1024 * 1024)
                    lines.append(f"Transcription model: {len(files)} file(s) — {size_mb:.0f} MB")
                else:
                    lines.append("Transcription model: not installed")
            else:
                lines.append("Transcription model: not installed")
        except Exception:
            lines.append("Transcription model: could not read folder")

        # SpeechBrain speaker ID model
        try:
            if self.diarization_dir.exists():
                files = [f for f in self.diarization_dir.rglob('*') if f.is_file()]
                if files:
                    size_mb = sum(f.stat().st_size for f in files) / (1024 * 1024)
                    lines.append(f"Speaker ID model:     {len(files)} file(s) — {size_mb:.0f} MB")
                else:
                    lines.append("Speaker ID model:     not installed")
            else:
                lines.append("Speaker ID model:     not installed")
        except Exception:
            lines.append("Speaker ID model:     could not read folder")

        self.model_info_label.configure(text="\n".join(lines))

    def _open_models_folder(self):
        """Open the models root folder in File Explorer."""
        self.models_root_dir.mkdir(parents=True, exist_ok=True)
        if sys.platform == 'win32':
            os.startfile(str(self.models_root_dir))
        else:
            import subprocess
            subprocess.call(['xdg-open', str(self.models_root_dir)])

    def _delete_parakeet_model(self):
        """Delete Parakeet transcription model files with confirmation."""
        if not self.parakeet_dir.exists() or not any(
                f for f in self.parakeet_dir.iterdir() if f.is_file()):
            messagebox.showinfo("Delete Transcription Model",
                                "No transcription model files found.", parent=self.dialog)
            return

        confirmed = messagebox.askyesno(
            "Delete Transcription Model",
            "This will delete the Parakeet transcription model files (~650 MB).\n\n"
            "The speaker ID model is not affected.\n\n"
            "You will need to re-download the transcription model before transcribing.\n\n"
            "Continue?",
            parent=self.dialog)

        if not confirmed:
            return

        try:
            import shutil
            shutil.rmtree(str(self.parakeet_dir))
            self.parakeet_dir.mkdir(parents=True, exist_ok=True)
            self._refresh_model_info()
            messagebox.showinfo("Delete Transcription Model",
                                "Transcription model files deleted.", parent=self.dialog)
        except Exception as e:
            messagebox.showerror("Error", f"Could not delete transcription model files:\n{e}",
                                 parent=self.dialog)

    def _delete_diarization_model(self):
        """Delete SpeechBrain speaker ID model files with confirmation."""
        if not self.diarization_dir.exists() or not any(
                self.diarization_dir.rglob('*')):
            messagebox.showinfo("Delete Speaker ID Model",
                                "No speaker ID model files found.", parent=self.dialog)
            return

        confirmed = messagebox.askyesno(
            "Delete Speaker ID Model",
            "This will delete the SpeechBrain speaker ID model files (~65 MB).\n\n"
            "The Parakeet transcription model is not affected.\n\n"
            "The speaker ID model will be re-downloaded next time you transcribe\n"
            "with 'Identify speakers' enabled, or via the Download Models button.\n\n"
            "Continue?",
            parent=self.dialog)

        if not confirmed:
            return

        try:
            import shutil
            shutil.rmtree(str(self.diarization_dir))
            self._refresh_model_info()
            messagebox.showinfo("Delete Speaker ID Model",
                                "Speaker ID model files deleted.", parent=self.dialog)
        except Exception as e:
            messagebox.showerror("Error", f"Could not delete speaker ID model files:\n{e}",
                                 parent=self.dialog)

    def _attach_path_tooltip(self, widget, full_path: str):
        """Attach a hover tooltip showing the full untruncated path to a label widget."""
        def on_enter(e):
            tooltip = tk.Toplevel()
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{e.x_root + 10}+{e.y_root + 10}")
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

    def _build_footer(self, parent):
        """Build the footer with Open Config, Reset to Defaults, and Ok buttons."""
        footer_frame = ttk.Frame(parent)
        footer_frame.pack(fill=tk.X, pady=(4, 0))

        # Open config file link (left side)
        config_link = ttk.Button(footer_frame, text="Open config file...",
                                 command=self._open_config_file,
                                 style='link.TButton')
        config_link.pack(side=tk.LEFT)
        ttk.Frame(footer_frame, width=40).pack(side=tk.LEFT)

        # Right-side action buttons — all use named ttkbootstrap styles for consistent height
        ok_btn = ttk.Button(footer_frame, text="Ok",
                            command=self._save_and_close,
                            style='primary.TButton', width=10)
        ok_btn.pack(side=tk.RIGHT)

        reset_btn = ttk.Button(footer_frame, text="Reset to Defaults",
                               command=self._reset_to_defaults,
                               style='warning.TButton', width=16)
        reset_btn.pack(side=tk.RIGHT, padx=(0, 6))

    def _open_config_file(self):
        """Open config.ini in the default text editor."""
        config_path = self.config_manager.config_path
        if sys.platform == 'win32':
            os.startfile(str(config_path))
        else:
            import subprocess
            subprocess.call(['xdg-open', str(config_path)])

    def _load_values(self):
        """Load current config values into all widgets."""
        # General tab
        iso = self.config_manager.get('PARAKEET', 'language_code', 'auto')
        lang_display = next((name for name, code in LANGUAGE_OPTIONS if code == iso), 'Auto-detect')
        self.var_language.set(lang_display)

        provider = self.config_manager.get('PARAKEET', 'execution_provider', 'auto')
        self.var_gpu.set(GPU_LABEL_BY_VALUE.get(provider, GPU_DISPLAY[0]))

        speaker_sensitivity = self.config_manager.get('PARAKEET', 'speaker_sensitivity', 'medium')
        self.var_speaker_sensitivity.set(speaker_sensitivity)

        # Vocal enhancement
        ve_enabled = self.config_manager.getboolean('PREPROCESSING', 'vocal_enhancement', False)
        self.var_vocal_enhancement.set(ve_enabled)
        ve_margin = self.config_manager.getfloat('PREPROCESSING', 'vocal_enhancement_margin', 3.0)
        self.var_vocal_enhancement_margin.set(
            VOCAL_ENHANCEMENT_LABEL_BY_MARGIN.get(ve_margin, "Balanced (recommended)"))
        self._on_vocal_enhancement_toggle()

        # Advanced tab
        paragraph_sentences = self.config_manager.getint(
            'PARAKEET', 'notime_paragraph_break_sentences', 4)
        self.var_paragraph_sentences.set(paragraph_sentences)

        add_prefix = self.config_manager.getboolean('PARAKEET', 'notime_add_speaker_prefix', True)
        use_markdown = self.config_manager.getboolean('PARAKEET', 'notime_use_markdown', False)

        if use_markdown:
            self.var_speaker_label_style.set('markdown')
        elif add_prefix:
            self.var_speaker_label_style.set('prefix')
        else:
            self.var_speaker_label_style.set('none')

    def _load_values_from_dict(self, defaults: dict):
        """Populate all widgets from a nested defaults dict (section → key → value)."""
        def get(section, key, fallback=''):
            return defaults.get(section, {}).get(key, fallback)

        def getbool(section, key, fallback=True):
            val = str(defaults.get(section, {}).get(key, fallback)).lower()
            return val in ('true', '1', 'yes')

        def getint(section, key, fallback=0):
            try:
                return int(defaults.get(section, {}).get(key, fallback))
            except (ValueError, TypeError):
                return fallback

        def getfloat(section, key, fallback=0.0):
            try:
                return float(defaults.get(section, {}).get(key, fallback))
            except (ValueError, TypeError):
                return fallback

        # General tab
        iso = get('PARAKEET', 'language_code', 'auto')
        lang_display = next((name for name, code in LANGUAGE_OPTIONS if code == iso), 'Auto-detect')
        self.var_language.set(lang_display)

        provider = get('PARAKEET', 'execution_provider', 'auto')
        self.var_gpu.set(GPU_LABEL_BY_VALUE.get(provider, GPU_DISPLAY[0]))

        self.var_speaker_sensitivity.set(get('PARAKEET', 'speaker_sensitivity', 'medium'))

        # Vocal enhancement
        self.var_vocal_enhancement.set(getbool('PREPROCESSING', 'vocal_enhancement', False))
        ve_margin = getfloat('PREPROCESSING', 'vocal_enhancement_margin', 3.0)
        self.var_vocal_enhancement_margin.set(
            VOCAL_ENHANCEMENT_LABEL_BY_MARGIN.get(ve_margin, "Balanced (recommended)"))
        self._on_vocal_enhancement_toggle()

        # Advanced tab
        self.var_paragraph_sentences.set(
            getint('PARAKEET', 'notime_paragraph_break_sentences', 4))

        add_prefix = getbool('PARAKEET', 'notime_add_speaker_prefix', True)
        use_markdown = getbool('PARAKEET', 'notime_use_markdown', False)
        if use_markdown:
            self.var_speaker_label_style.set('markdown')
        elif add_prefix:
            self.var_speaker_label_style.set('prefix')
        else:
            self.var_speaker_label_style.set('none')

    def _reset_to_defaults(self):
        """Reset all widgets to default values and save immediately."""
        confirmed = messagebox.askyesno(
            "Reset to Defaults",
            "Reset all settings to their default values?\n\n"
            "This will save immediately.",
            parent=self.dialog)
        if confirmed:
            self._load_values_from_dict(self.config_manager.DEFAULTS)
            self._save_and_close()

    def _save_and_close(self):
        """Save all settings to config and close the dialog."""
        # General tab
        lang_display = self.var_language.get()
        iso = next((code for name, code in LANGUAGE_OPTIONS if name == lang_display), 'auto')
        self.config_manager.set('PARAKEET', 'language_code', iso)

        gpu_label = self.var_gpu.get()
        self.config_manager.set('PARAKEET', 'execution_provider',
                                GPU_BY_LABEL.get(gpu_label, 'auto'))

        self.config_manager.set('PARAKEET', 'speaker_sensitivity',
                                self.var_speaker_sensitivity.get())

        # Preprocessing tab
        self.config_manager.set('PREPROCESSING', 'vocal_enhancement',
                                str(self.var_vocal_enhancement.get()).lower())
        margin_label = self.var_vocal_enhancement_margin.get()
        margin_val = VOCAL_ENHANCEMENT_BY_LABEL.get(margin_label, 3.0)
        self.config_manager.set('PREPROCESSING', 'vocal_enhancement_margin', str(margin_val))

        # Advanced tab
        self.config_manager.set('PARAKEET', 'notime_paragraph_break_sentences',
                                str(self.var_paragraph_sentences.get()))

        style = self.var_speaker_label_style.get()
        self.config_manager.set('PARAKEET', 'notime_add_speaker_prefix',
                                'true' if style == 'prefix' else 'false')
        self.config_manager.set('PARAKEET', 'notime_use_markdown',
                                'true' if style == 'markdown' else 'false')

        # Save to disk
        self.config_manager.save_config()

        self.dialog.destroy()
        if self._on_close_callback:
            self._on_close_callback()

