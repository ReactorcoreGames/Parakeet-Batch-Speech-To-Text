"""
UI construction mixin for the Parakeet Batch Transcriber main window.

This module contains only widget-building code. It is designed to be used
as a mixin: AudioTranscriberGUI inherits from both MainWindowUI and object
so that setup_ui() and the model-status helpers can live here without
duplicating the __init__ signature.

All methods here run on the main (Tk) thread and may freely access self.*
attributes that are set up in AudioTranscriberGUI.__init__ before setup_ui()
is called.
"""

import sys
from pathlib import Path

import tkinter as tk
import ttkbootstrap as ttk
from tkinter import ttk as _tk_ttk

from .model_download_dialog import ModelDownloadDialog, _diarize_model_valid
from .settings_window import SettingsWindow


class MainWindowUI:
    """Mixin that provides setup_ui() and all related widget-building helpers."""

    # ------------------------------------------------------------------ #
    # UI Construction
    # ------------------------------------------------------------------ #

    def setup_ui(self):
        """Setup the user interface."""
        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)

        # ── Row 0: Title frame + Settings button ──────────────────────
        title_frame = ttk.Frame(main_frame)
        title_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        title_frame.columnconfigure(1, weight=1)

        title_label = ttk.Label(title_frame, text="Parakeet Batch Transcriber",
                                font=("", 14, "bold"))
        title_label.grid(row=0, column=0, sticky=tk.W)

        subtitle_label = ttk.Label(
            title_frame,
            text="Batch transcribe audio and video files to text — offline, free, and private",
            font=("", 10), foreground="#666666")
        subtitle_label.grid(row=1, column=0, sticky=tk.W, pady=(2, 0))

        btn_frame = ttk.Frame(title_frame)
        btn_frame.grid(row=0, column=1, rowspan=2, sticky=tk.E)

        help_btn = ttk.Button(btn_frame, text="? Help",
                              command=self.open_help, width=9)
        help_btn.pack(side=tk.LEFT, padx=(0, 6))
        self.add_tooltip(help_btn, "Open the readme / user guide")

        settings_btn = ttk.Button(btn_frame, text="⚙ Settings",
                                  command=self.open_settings, width=12)
        settings_btn.pack(side=tk.LEFT)
        self.add_tooltip(settings_btn, "Open settings to configure GPU, chunking, and more")

        # After layout, match the download button's pixel width to btn_frame
        self.root.after(50, lambda: self._match_download_btn_width(btn_frame))

        # ── Row 1: Model Status Bar ────────────────────────────────────
        status_bar = ttk.Frame(main_frame, relief='flat')
        status_bar.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        status_bar.columnconfigure(1, weight=1)

        # Colored dot
        self._status_dot_label = ttk.Label(status_bar, text="●", foreground='#FFB627',
                                           font=('Segoe UI', 11))
        self._status_dot_label.grid(row=0, column=0, sticky=tk.W, padx=(0, 6))

        # Status text label (shown when model is ready)
        self._status_text_label = ttk.Label(status_bar, textvariable=self.model_status_text,
                                            font=('Segoe UI', 9))
        self._status_text_label.grid(row=0, column=1, sticky=tk.W)

        # Download button container — width is set dynamically to match btn_frame pixel width
        self._download_model_btn_frame = ttk.Frame(status_bar)
        self._download_model_btn = ttk.Button(
            self._download_model_btn_frame, text="Download models now →",
            command=self._on_status_bar_click,
            style='warning.TButton')
        self._download_model_btn.pack(fill=tk.X, expand=True)
        # Hidden by default; shown when model is not installed
        self._download_model_btn_visible = False

        # ── Row 2: Input Folder ────────────────────────────────────────
        input_frame = _tk_ttk.LabelFrame(main_frame, text="Input Folder", padding="8")
        input_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        input_frame.columnconfigure(0, weight=1)

        input_entry = ttk.Entry(input_frame, textvariable=self.input_folder, state='readonly')
        input_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 8))

        input_btn_frame = ttk.Frame(input_frame)
        input_btn_frame.grid(row=0, column=1, sticky=tk.E)

        choose_input_btn = ttk.Button(input_btn_frame, text="Browse",
                                      command=self.choose_input_folder, width=10)
        choose_input_btn.grid(row=0, column=0, padx=(0, 3))
        self.add_tooltip(choose_input_btn, "Select the folder containing your audio/video files")

        self.open_input_btn = ttk.Button(input_btn_frame, text="📁",
                                         command=self.open_input_folder, width=3, state='disabled')
        self.open_input_btn.grid(row=0, column=1)
        self.add_tooltip(self.open_input_btn, "Open input folder in File Explorer")

        self.input_count_label = ttk.Label(input_frame, textvariable=self.input_file_count,
                                           font=("", 9), foreground="#666666")
        self.input_count_label.grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(3, 0))

        # ── Row 3: Output Folder ───────────────────────────────────────
        output_frame = _tk_ttk.LabelFrame(main_frame, text="Output Folder", padding="8")
        output_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        output_frame.columnconfigure(0, weight=1)

        output_entry = ttk.Entry(output_frame, textvariable=self.output_folder, state='readonly')
        output_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 8))

        output_btn_frame = ttk.Frame(output_frame)
        output_btn_frame.grid(row=0, column=1, sticky=tk.E)

        choose_output_btn = ttk.Button(output_btn_frame, text="Browse",
                                       command=self.choose_output_folder, width=10)
        choose_output_btn.grid(row=0, column=0, padx=(0, 3))
        self.add_tooltip(choose_output_btn, "Select where transcriptions will be saved")

        self.open_output_btn = ttk.Button(output_btn_frame, text="📁",
                                          command=self.open_output_folder, width=3, state='disabled')
        self.open_output_btn.grid(row=0, column=1)
        self.add_tooltip(self.open_output_btn, "Open output folder in File Explorer")

        # ── Row 4: Transcription Options ──────────────────────────────
        options_frame = _tk_ttk.LabelFrame(main_frame, text="Transcription Options", padding="10")
        options_frame.grid(row=4, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        options_frame.columnconfigure(0, weight=1)

        # Speaker preset + num speakers row
        speaker_row = ttk.Frame(options_frame)
        speaker_row.grid(row=0, column=0, sticky=tk.W, pady=(0, 8))

        preset_label = ttk.Label(speaker_row, text="Audio type:")
        preset_label.pack(side=tk.LEFT, padx=(0, 6))
        self.add_tooltip(preset_label,
            "Sets the speaker clustering algorithm used during diarization.\n\n"
            "• General purpose — AHC (recommended)\n"
            "  Best default. Works well whether speaker count is known or not.\n\n"
            "• Known speaker count — SC\n"
            "  Use only when you also set a specific number in the Speakers\n"
            "  dropdown. SC over-splits badly with Auto-detect.\n\n"
            "• Interviews & podcasts — AHC\n"
            "  Same as General purpose; good framing for 1-2 speaker content.\n\n"
            "• Single speaker — AHC\n"
            "  For narration, voice-overs, monologues.\n\n"
            "AHC = Agglomerative Hierarchical Clustering\n"
            "SC  = Spectral Clustering")
        self._cluster_combo = ttk.Combobox(speaker_row, textvariable=self.var_cluster_preset,
                                           values=self.CLUSTER_PRESET_DISPLAY, state='readonly', width=36)
        self._cluster_combo.pack(side=tk.LEFT, padx=(0, 20))
        self._cluster_combo.bind('<<ComboboxSelected>>', self._on_cluster_preset_changed)

        speakers_label = ttk.Label(speaker_row, text="Speakers:")
        speakers_label.pack(side=tk.LEFT, padx=(0, 6))
        self.add_tooltip(speakers_label,
            "Expected number of speakers.\n"
            "Set this to the actual speaker count for best results.\n"
            "Auto-detect is unreliable and tends to create far too many\n"
            "speaker labels — avoid it unless you truly don't know the count.")
        self._speakers_combo = ttk.Combobox(speaker_row, textvariable=self.var_num_speakers,
                                            values=self.SPEAKER_COUNT_DISPLAY, state='readonly', width=22)
        self._speakers_combo.pack(side=tk.LEFT)
        self._speakers_combo.bind('<<ComboboxSelected>>', self._on_num_speakers_changed)

        # Diarize + Audio events row
        feat_row = ttk.Frame(options_frame)
        feat_row.grid(row=1, column=0, sticky=tk.W, pady=(0, 8))

        diarize_cb = ttk.Checkbutton(feat_row, text="Identify different speakers",
                                     variable=self.var_diarize)
        diarize_cb.pack(side=tk.LEFT, padx=(0, 24))
        self.add_tooltip(diarize_cb,
            "Detect and label who is speaking (e.g. Speaker 1, Speaker 2).\n"
            "Requires the Speaker ID model (~65 MB) — downloaded during setup.")

        # Output formats separator + checkboxes
        ttk.Separator(options_frame, orient=tk.HORIZONTAL).grid(
            row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 8))

        formats_row = ttk.Frame(options_frame)
        formats_row.grid(row=3, column=0, sticky=tk.W, pady=(0, 4))

        txt_ts_cb = ttk.Checkbutton(formats_row, text="TXT timestamps",
                                    variable=self.var_txt_ts)
        txt_ts_cb.pack(side=tk.LEFT, padx=(0, 16))
        self.add_tooltip(txt_ts_cb, "Plain text file with timestamps on each line (e.g. [00:01:23] Hello...)")

        txt_plain_cb = ttk.Checkbutton(formats_row, text="TXT plain",
                                       variable=self.var_txt_plain)
        txt_plain_cb.pack(side=tk.LEFT, padx=(0, 16))
        self.add_tooltip(txt_plain_cb, "Clean readable text with no timestamps — good for reading or copy-pasting")

        srt_cb = ttk.Checkbutton(formats_row, text="SRT subtitles",
                                 variable=self.var_srt)
        srt_cb.pack(side=tk.LEFT, padx=(0, 16))
        self.add_tooltip(srt_cb, "Subtitle file compatible with most video players (VLC, DaVinci Resolve, etc.)")

        vtt_cb = ttk.Checkbutton(formats_row, text="VTT subtitles",
                                 variable=self.var_vtt)
        vtt_cb.pack(side=tk.LEFT, padx=(0, 16))
        self.add_tooltip(vtt_cb, "WebVTT subtitle format — used by web browsers and some online video tools")

        json_cb = ttk.Checkbutton(formats_row, text="JSON data",
                                  variable=self.var_json)
        json_cb.pack(side=tk.LEFT)
        self.add_tooltip(json_cb, "Full structured data with word-level timestamps and speaker info — for developers")

        # ── Row 5: Control & Progress ──────────────────────────────────
        control_progress_frame = _tk_ttk.LabelFrame(main_frame, text="Control & Progress", padding="10")
        control_progress_frame.grid(row=5, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        control_progress_frame.columnconfigure(1, weight=1)

        control_frame = ttk.Frame(control_progress_frame)
        control_frame.grid(row=0, column=0, sticky=(tk.W, tk.N), padx=(0, 15))

        self.start_btn = ttk.Button(control_frame, text="Start",
                                    command=self.start_processing,
                                    style="success.TButton", width=12, state='disabled')
        self.start_btn.grid(row=0, column=0, pady=(0, 5))
        self.add_tooltip(self.start_btn, "Start transcribing all files in the input folder")

        self.stop_btn = ttk.Button(control_frame, text="Stop",
                                   command=self.stop_processing,
                                   style="danger.TButton", width=12, state='disabled')
        self.stop_btn.grid(row=1, column=0)
        self.add_tooltip(self.stop_btn, "Stop the transcription process")

        progress_frame = ttk.Frame(control_progress_frame)
        progress_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        progress_frame.columnconfigure(1, weight=1)

        ttk.Label(progress_frame, text="Current file:").grid(row=0, column=0, sticky=tk.W)
        ttk.Label(progress_frame, textvariable=self.current_file).grid(
            row=0, column=1, sticky=tk.W, padx=(10, 0))

        ttk.Label(progress_frame, text="Progress:").grid(row=1, column=0, sticky=tk.W, pady=(5, 0))
        ttk.Label(progress_frame, textvariable=self.progress_text).grid(
            row=1, column=1, sticky=tk.W, padx=(10, 0))

        self.progress_bar = ttk.Progressbar(progress_frame, mode='determinate',
                                            style="info.Striped.Horizontal.TProgressbar")
        self.progress_bar.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))

        # ── Row 6: Status Log ──────────────────────────────────────────
        from tkinter import scrolledtext
        log_frame = _tk_ttk.LabelFrame(main_frame, text="Status Log", padding="8")
        log_frame.grid(row=6, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(6, weight=1)

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=8, wrap=tk.WORD,
            font=("Consolas", 9), bg="#FAFAFA", fg="#000000",
            insertbackground="#000000")
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Right-click context menu for the status log
        log_menu = tk.Menu(self.log_text, tearoff=0)
        log_menu.add_command(label="Select All", command=lambda: (
            self.log_text.tag_add(tk.SEL, "1.0", tk.END),
            self.log_text.mark_set(tk.INSERT, "1.0"),
            self.log_text.see(tk.INSERT)
        ))
        log_menu.add_command(label="Copy", command=lambda: self.root.clipboard_clear() or (
            self.root.clipboard_append(
                self.log_text.get(tk.SEL_FIRST, tk.SEL_LAST)
                if self.log_text.tag_ranges(tk.SEL)
                else self.log_text.get("1.0", tk.END)
            )
        ))
        self.log_text.bind("<Button-3>", lambda e: log_menu.tk_popup(e.x_root, e.y_root))

        # ── Row 7: Footer ──────────────────────────────────────────────
        import webbrowser
        footer_frame = ttk.Frame(main_frame)
        footer_frame.grid(row=7, column=0, sticky=(tk.W, tk.E))

        footer_label = ttk.Label(footer_frame,
                                 text="Made by Reactorcore @ https://reactorcore.itch.io/",
                                 font=("", 9), foreground="#999999")
        footer_label.grid(row=0, column=0)
        footer_label.bind("<Button-1>", lambda e: webbrowser.open("https://reactorcore.itch.io/"))
        footer_label.bind("<Enter>",
                          lambda e: footer_label.configure(foreground="#00B4D8", cursor="hand2"))
        footer_label.bind("<Leave>",
                          lambda e: footer_label.configure(foreground="#999999", cursor=""))

    # ------------------------------------------------------------------ #
    # Model Status
    # ------------------------------------------------------------------ #

    def _check_model_ready(self, auto_open_dialog=True):
        """Check if the Parakeet model is present; open download dialog if not.

        Args:
            auto_open_dialog: If True (startup), auto-opens the download dialog when
                              models are missing. Pass False when called after settings close.
        """
        if hasattr(sys, '_MEIPASS'):
            base_path = Path(sys.executable).parent
        else:
            base_path = Path(__file__).resolve().parent.parent

        models_dir = base_path / 'models' / 'parakeet'

        model_present = (
            models_dir.exists() and
            any(f.suffix in ('.onnx', '.bin', '.model')
                for f in models_dir.iterdir() if f.is_file())
        )

        diarization_dir = base_path / 'models' / 'diarization'
        diarize_present = _diarize_model_valid(diarization_dir)

        if not model_present:
            self._set_status_dot('red')
            self.model_status_text.set("Models not installed — transcription model + speaker ID model")
            self._download_model_btn.configure(text="Download models now →")
            self._show_download_button(True)
            self.start_btn.config(state='disabled')
            if auto_open_dialog:
                ModelDownloadDialog(self.root, models_dir, self.queue, self.icon_path,
                                    on_close=lambda: self._check_model_ready(auto_open_dialog=False))
        elif not diarize_present:
            self.model_status_text.set(
                "Ready — transcription model installed  |  speaker ID model: not yet downloaded")
            self._set_status_dot('amber')
            self._download_model_btn.configure(text="Download speaker ID model →")
            self._show_download_button(True)
            self.start_btn.config(state='normal')
        else:
            self.model_status_text.set("Ready — transcription model + speaker ID model installed")
            self._set_status_dot('green')
            self._download_model_btn.configure(text="Re-download models →")
            self._show_download_button(True)
            self.start_btn.config(state='normal')

    def _set_status_dot(self, color: str):
        """Set the status bar dot color.

        Args:
            color: 'green', 'amber', or 'red'
        """
        color_map = {
            'green': '#06D6A0',
            'amber': '#FFB627',
            'red': '#EF476F',
        }
        if self._status_dot_label:
            self._status_dot_label.configure(foreground=color_map.get(color, '#FFB627'))

    def _match_download_btn_width(self, btn_frame):
        """Size the download button container to match btn_frame's pixel width and height."""
        self.root.update_idletasks()
        px_width = btn_frame.winfo_width()
        px_height = btn_frame.winfo_height()
        if px_width > 1 and px_height > 1:
            self._download_model_btn_frame.configure(width=px_width, height=px_height)
            self._download_model_btn_frame.pack_propagate(False)

    def _show_download_button(self, visible: bool):
        """Show or hide the 'Download model now' button in the status bar."""
        if visible and not self._download_model_btn_visible:
            self._download_model_btn_frame.grid(row=0, column=2, sticky=tk.W, padx=(10, 0))
            self._download_model_btn_visible = True
        elif not visible and self._download_model_btn_visible:
            self._download_model_btn_frame.grid_remove()
            self._download_model_btn_visible = False

    def _on_status_bar_click(self):
        """Re-open the download dialog (triggered by the download button)."""
        if hasattr(sys, '_MEIPASS'):
            base_path = Path(sys.executable).parent
        else:
            base_path = Path(__file__).resolve().parent.parent
        models_dir = base_path / 'models' / 'parakeet'
        ModelDownloadDialog(self.root, models_dir, self.queue, self.icon_path,
                            on_close=lambda: self._check_model_ready(auto_open_dialog=False))

    def add_tooltip(self, widget, text):
        """Add a tooltip to a widget."""
        import tkinter as _tk

        def on_enter(e):
            tooltip = _tk.Toplevel()
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{e.x_root+10}+{e.y_root+10}")
            label = _tk.Label(tooltip, text=text, background="#E0F7FA", fg="#000000",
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

    def open_settings(self):
        """Open the tabbed Settings window (single instance)."""
        if hasattr(self, '_settings_win') and self._settings_win.dialog.winfo_exists():
            self._settings_win.dialog.lift()
            self._settings_win.dialog.focus_force()
            return
        self._settings_win = SettingsWindow(self.root, self.config_manager, self.icon_path,
                                            on_close=lambda: self._check_model_ready(auto_open_dialog=False))
