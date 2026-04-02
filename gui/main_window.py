"""
Main GUI window for the Parakeet Batch Transcriber.

This module contains the AudioTranscriberGUI class which provides the graphical
user interface for batch transcribing audio files using the local Parakeet V3 model.

UI construction and model-status helpers live in main_window_ui.py (MainWindowUI mixin).
"""

import os
import sys
import subprocess
import json
import threading
import queue
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from datetime import datetime

import ttkbootstrap as ttk
from ttkbootstrap.constants import *

from core import AudioTranscriber, ConfigManager
from utils import get_logger
from .parakeet_theme import create_parakeet_theme, apply_custom_styles
from .settings_window import (
    LANGUAGE_DISPLAY_NAMES, LANGUAGE_ISO_BY_NAME, LANGUAGE_NAME_BY_ISO,
    SPEAKER_COUNT_DISPLAY, SPEAKER_COUNT_BY_LABEL, SPEAKER_COUNT_LABEL_BY_VALUE)
from .main_window_ui import MainWindowUI


# Speaker clustering presets — label → cluster_method value saved to config
CLUSTER_PRESET_OPTIONS = [
    ("General purpose — AHC (recommended)",  "ahc"),
    ("Known speaker count — SC",             "sc"),
    ("Interviews & podcasts — AHC",          "ahc"),
    ("Single speaker — AHC",                 "ahc"),
]
CLUSTER_PRESET_DISPLAY = [label for label, _ in CLUSTER_PRESET_OPTIONS]
CLUSTER_METHOD_BY_PRESET = {label: method for label, method in CLUSTER_PRESET_OPTIONS}
# First-match reverse lookup: 'ahc' → 'General purpose — AHC (recommended)', 'sc' → 'Known speaker count — SC'
_seen_methods: set = set()
CLUSTER_PRESET_BY_METHOD: dict = {}
for _label, _method in CLUSTER_PRESET_OPTIONS:
    if _method not in _seen_methods:
        CLUSTER_PRESET_BY_METHOD[_method] = _label
        _seen_methods.add(_method)

# Windows-specific subprocess flags to hide console windows
if sys.platform.startswith('win'):
    CREATE_NO_WINDOW = 0x08000000
    subprocess_flags = {"creationflags": CREATE_NO_WINDOW}
else:
    subprocess_flags = {}


class AudioTranscriberGUI(MainWindowUI):
    """GUI for batch transcribing audio files using the local Parakeet V3 model."""

    # Expose constants so MainWindowUI can reference them via self.*
    CLUSTER_PRESET_DISPLAY = CLUSTER_PRESET_DISPLAY
    SPEAKER_COUNT_DISPLAY = SPEAKER_COUNT_DISPLAY

    def __init__(self):
        # Initialize global logger immediately
        self.logger = get_logger()
        self.logger.log("Application GUI initializing...")

        # Create custom Parakeet theme (result not used directly — ttkbootstrap handles it)
        create_parakeet_theme()

        # Initialize window
        self.root = ttk.Window(themename="cosmo")
        self.root.title("Parakeet Batch Transcriber")
        self.root.geometry("820x820")
        self.root.minsize(820, 820)

        # Apply custom Parakeet styling
        apply_custom_styles(self.root.style)

        # Set icon
        self.icon_path = None
        icon_found = False
        possible_icon_paths = [
            Path(sys._MEIPASS) / "parakeet.ico" if hasattr(sys, '_MEIPASS') else None,
            Path("parakeet.ico"),
            Path(__file__).parent.parent / "parakeet.ico",
            Path(sys.executable).parent / "parakeet.ico",
            Path.cwd() / "parakeet.ico",
        ]

        for icon_path in possible_icon_paths:
            if icon_path is not None and icon_path.exists():
                try:
                    self.root.iconbitmap(str(icon_path))
                    icon_found = True
                    self.icon_path = icon_path
                    break
                except Exception:
                    continue

        # Core variables
        self.input_folder = tk.StringVar()
        self.output_folder = tk.StringVar()
        self.is_processing = False
        self.stop_requested = False
        self.current_file = tk.StringVar(value="Ready to start")
        self.progress_text = tk.StringVar(value="0 / 0 files")

        # Queue for thread communication
        self.queue = queue.Queue()

        # File count feedback
        self.input_file_count = tk.StringVar(value="")
        self.output_file_count = tk.StringVar(value="")

        # Model status vars
        self.model_status_text = tk.StringVar(value="Models: Checking...")
        self._status_dot_label = None  # set in setup_ui

        # Transcription option vars (loaded from config after ConfigManager init)
        self.var_diarize = tk.BooleanVar(value=True)
        self.var_num_speakers = tk.StringVar(value=SPEAKER_COUNT_DISPLAY[0])
        self.var_cluster_preset = tk.StringVar(value=CLUSTER_PRESET_DISPLAY[0])
        self.var_vtt = tk.BooleanVar(value=True)
        self.var_srt = tk.BooleanVar(value=True)
        self.var_json = tk.BooleanVar(value=True)
        self.var_txt_ts = tk.BooleanVar(value=True)
        self.var_txt_plain = tk.BooleanVar(value=True)

        # Setup UI (provided by MainWindowUI mixin)
        self.setup_ui()

        # Load config on startup using ConfigManager
        _base = (Path(sys.executable).parent if getattr(sys, 'frozen', False)
                 else Path(__file__).resolve().parent.parent)
        self.config_path = str(_base / "config.ini")
        self.config_manager = ConfigManager(self.config_path)

        # Load GUI settings and restore folder paths
        self.load_gui_settings()

        # Load transcription options from config
        self._load_transcription_options()

        # Wire option vars to auto-save callbacks
        self._wire_option_callbacks()

        # Bind window close event to save settings
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Trigger model readiness check after the event loop starts
        self.root.after(0, self._check_model_ready)

        # Start queue processor
        self.root.after(100, self.process_queue)

        self.logger.log("Application GUI ready")
        self.logger.log(f"Log file location: {self.logger.get_log_path()}")

    # ------------------------------------------------------------------ #
    # Transcription Options
    # ------------------------------------------------------------------ #

    def _load_transcription_options(self):
        """Load transcription option values from config into tk.Vars."""
        # Feature toggles
        self.var_diarize.set(self.config_manager.getboolean('PARAKEET', 'diarize', True))

        # Speaker settings
        num_speakers = self.config_manager.get('PARAKEET', 'num_speakers', 'auto')
        self.var_num_speakers.set(
            SPEAKER_COUNT_LABEL_BY_VALUE.get(num_speakers, SPEAKER_COUNT_DISPLAY[0]))

        cluster_method = self.config_manager.get('PARAKEET', 'cluster_method', 'sc')
        # Map stored method back to first matching preset label
        preset_label = CLUSTER_PRESET_BY_METHOD.get(cluster_method, CLUSTER_PRESET_DISPLAY[0])
        self.var_cluster_preset.set(preset_label)

        # Output formats
        self.var_vtt.set(self.config_manager.getboolean('PARAKEET', 'output_include_vtt', True))
        self.var_srt.set(self.config_manager.getboolean('PARAKEET', 'output_include_srt', True))
        self.var_json.set(self.config_manager.getboolean('PARAKEET', 'output_include_json', True))
        self.var_txt_ts.set(
            self.config_manager.getboolean('PARAKEET', 'output_include_txt_timestamped', True))
        self.var_txt_plain.set(
            self.config_manager.getboolean('PARAKEET', 'output_include_txt_plain', True))

    def _wire_option_callbacks(self):
        """Attach trace callbacks so changes are saved to config immediately."""
        def save_bool(section, key, var):
            def _cb(*_):
                self.config_manager.set(section, key, str(var.get()).lower())
                self.config_manager.save_config()
            return _cb

        self.var_diarize.trace_add('write', save_bool('PARAKEET', 'diarize', self.var_diarize))
        self.var_vtt.trace_add('write',
            save_bool('PARAKEET', 'output_include_vtt', self.var_vtt))
        self.var_srt.trace_add('write',
            save_bool('PARAKEET', 'output_include_srt', self.var_srt))
        self.var_json.trace_add('write',
            save_bool('PARAKEET', 'output_include_json', self.var_json))
        self.var_txt_ts.trace_add('write',
            save_bool('PARAKEET', 'output_include_txt_timestamped', self.var_txt_ts))
        self.var_txt_plain.trace_add('write',
            save_bool('PARAKEET', 'output_include_txt_plain', self.var_txt_plain))

    def _on_cluster_preset_changed(self, event=None):
        """Save the selected speaker clustering method to config."""
        preset_label = self.var_cluster_preset.get()
        cluster_method = CLUSTER_METHOD_BY_PRESET.get(preset_label, 'ahc')
        self.config_manager.set('PARAKEET', 'cluster_method', cluster_method)
        self.config_manager.save_config()

    def _on_num_speakers_changed(self, event=None):
        """Save the selected speaker count to config."""
        label = self.var_num_speakers.get()
        value = SPEAKER_COUNT_BY_LABEL.get(label, 'auto')
        self.config_manager.set('PARAKEET', 'num_speakers', value)
        self.config_manager.save_config()

    # ------------------------------------------------------------------ #
    # Help
    # ------------------------------------------------------------------ #

    def open_help(self):
        """Open readme.md in the default text viewer."""
        if hasattr(sys, '_MEIPASS'):
            base_path = Path(sys.executable).parent
        else:
            base_path = Path(__file__).resolve().parent.parent
        readme = base_path / 'readme.md'
        if readme.exists():
            if sys.platform == 'win32':
                os.startfile(str(readme))
            else:
                import subprocess as _sp
                _sp.call(['xdg-open', str(readme)])
        else:
            messagebox.showinfo("Help", "readme.md not found.\nVisit https://reactorcore.itch.io/ for help.")

    # ------------------------------------------------------------------ #
    # Logging
    # ------------------------------------------------------------------ #

    def log(self, message):
        """Add a worker message to the status log widget (display only — worker already wrote to file)."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()

    def log_gui(self, message):
        """Log a GUI-originated message to both the status log widget and the log file."""
        self.logger.log(message)
        self.log(message)

    # ------------------------------------------------------------------ #
    # Folder Selection
    # ------------------------------------------------------------------ #

    def reset_progress_display(self):
        """Reset progress display when new folder is selected."""
        self.current_file.set("Ready to start")
        self.progress_text.set("0 / 0 files")
        self.progress_bar['value'] = 0

    def choose_input_folder(self):
        """Let user choose input folder."""
        folder = filedialog.askdirectory(title="Select Input Folder")
        if folder:
            self.input_folder.set(folder)
            self.open_input_btn.config(state='normal')
            self.log_gui(f"Input folder selected: {folder}")
            self.reset_progress_display()
            self.count_input_files(folder)

    def choose_output_folder(self):
        """Let user choose output folder."""
        folder = filedialog.askdirectory(title="Select Output Folder")
        if folder:
            self.output_folder.set(folder)
            self.open_output_btn.config(state='normal')
            self.log_gui(f"Output folder selected: {folder}")

    def format_file_size(self, size_bytes):
        """Format file size in human readable format."""
        if size_bytes == 0:
            return "0 B"
        size_names = ["B", "KB", "MB", "GB"]
        i = 0
        while size_bytes >= 1024 and i < len(size_names) - 1:
            size_bytes /= 1024.0
            i += 1
        return f"{size_bytes:.1f} {size_names[i]}"

    def format_duration(self, total_seconds):
        """Format duration in hours:minutes:seconds format."""
        if total_seconds <= 0:
            return "0:00:00"
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        seconds = int(total_seconds % 60)
        return f"{hours}:{minutes:02d}:{seconds:02d}"

    def get_audio_duration_ffprobe(self, file_path):
        """Get audio duration using FFprobe."""
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_format', str(file_path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True,
                                    timeout=30, **subprocess_flags)
            if result.returncode == 0:
                data = json.loads(result.stdout)
                return float(data['format']['duration'])
            return 0
        except (subprocess.TimeoutExpired, json.JSONDecodeError, KeyError, ValueError):
            return 0

    def count_input_files(self, folder):
        """Count supported audio/video files with type breakdown, size, and duration."""
        try:
            audio_formats = {'.aac', '.aiff', '.flac', '.m4a', '.mp3', '.ogg', '.opus', '.wav', '.wma'}
            video_formats = {'.mp4', '.webm', '.wmv', '.avi', '.mkv', '.mov', '.flv', '.mpeg', '.3gp'}
            supported_formats = audio_formats | video_formats

            folder_path = Path(folder)
            audio_count = 0
            video_count = 0
            total_size = 0
            total_duration = 0

            self.input_file_count.set("Scanning files and calculating durations...")
            self.root.update_idletasks()

            for file_path in folder_path.iterdir():
                if file_path.is_file() and file_path.suffix.lower() in supported_formats:
                    if file_path.suffix.lower() in audio_formats:
                        audio_count += 1
                    elif file_path.suffix.lower() in video_formats:
                        video_count += 1
                    total_size += file_path.stat().st_size
                    total_duration += self.get_audio_duration_ffprobe(file_path)

            total_count = audio_count + video_count

            if total_count == 0:
                self.input_file_count.set("No supported audio/video files found")
                self.progress_text.set("0 / 0 files")
            else:
                type_breakdown = []
                if audio_count > 0:
                    type_breakdown.append(f"{audio_count} audio")
                if video_count > 0:
                    type_breakdown.append(f"{video_count} video")
                size_str = self.format_file_size(total_size)
                duration_str = self.format_duration(total_duration)
                type_str = ", ".join(type_breakdown)
                self.input_file_count.set(
                    f"{total_count} files found ({type_str}) - {size_str} - Duration: {duration_str}")
                self.progress_text.set(f"Ready to process {total_count} files")

        except Exception:
            self.input_file_count.set("Error counting files")

    def open_input_folder(self):
        """Open input folder in file explorer."""
        folder = self.input_folder.get()
        if folder and os.path.exists(folder):
            if sys.platform == "win32":
                os.startfile(folder)
            else:
                subprocess.call(["xdg-open", folder])

    def open_output_folder(self):
        """Open output folder in file explorer."""
        folder = self.output_folder.get()
        if folder and os.path.exists(folder):
            if sys.platform == "win32":
                os.startfile(folder)
            else:
                subprocess.call(["xdg-open", folder])

    # ------------------------------------------------------------------ #
    # Validation & Processing
    # ------------------------------------------------------------------ #

    def validate_inputs(self):
        """Validate user inputs before processing."""
        self.config_manager.load_config()

        is_valid, errors = self.config_manager.validate_all()
        if not is_valid:
            error_text = "Configuration errors:\n\n" + "\n".join(f"- {err}" for err in errors)
            messagebox.showerror("Configuration Error", error_text)
            return False

        if not self.input_folder.get():
            messagebox.showerror("Error", "Please select an input folder")
            return False

        if not self.output_folder.get():
            messagebox.showerror("Error", "Please select an output folder")
            return False

        if not os.path.exists(self.input_folder.get()):
            messagebox.showerror("Error", "Input folder does not exist")
            return False

        return True

    def start_processing(self):
        """Start the transcription process."""
        if not self.validate_inputs():
            return

        self.is_processing = True
        self.stop_requested = False
        self.start_btn.config(state='disabled')
        self.stop_btn.config(state='normal')

        thread = threading.Thread(target=self.process_files)
        thread.daemon = True
        thread.start()

    def stop_processing(self):
        """Stop the transcription process."""
        self.stop_requested = True
        self.log_gui("Stopping... Please wait for current file to finish.")

    def process_files(self):
        """Process files in a separate thread."""
        try:
            self.logger.log_session_start(
                input_dir=self.input_folder.get(),
                output_dir=self.output_folder.get()
            )

            transcriber = AudioTranscriber(
                self.config_path,
                self.input_folder.get(),
                self.output_folder.get(),
                self.queue
            )

            # Load the model before processing any files
            provider = transcriber._ensure_model_ready()
            if transcriber.model is None:
                self.queue.put(('log', "Model failed to load — cannot transcribe."))
                self.queue.put(('done', None))
                return

            audio_files = transcriber.get_audio_files()

            if not audio_files:
                self.queue.put(('log', "No audio/video files found in input folder!"))
                self.queue.put(('log', f"Supported formats: {', '.join(sorted(transcriber.supported_formats))}"))
                self.queue.put(('done', None))
                return

            self.queue.put(('total_files', len(audio_files)))
            self.queue.put(('log', f"Found {len(audio_files)} file(s) to transcribe"))

            successful = 0
            failed = 0

            for i, file_path in enumerate(audio_files):
                if self.stop_requested:
                    self.queue.put(('log', "Process stopped by user"))
                    break

                self.queue.put(('current_file', file_path.name))
                self.queue.put(('progress', (i, len(audio_files))))

                result = transcriber.transcribe_file(file_path)

                if result:
                    transcriber.save_transcription(result, file_path)
                    successful += 1
                else:
                    failed += 1

            self.queue.put(('log', "=" * 50))
            self.queue.put(('log', "TRANSCRIPTION COMPLETE"))
            self.queue.put(('log', f"Successful: {successful}"))
            self.queue.put(('log', f"Failed: {failed}"))
            self.queue.put(('log', f"Total: {len(audio_files)}"))
            self.queue.put(('log', "=" * 50))

        except Exception as e:
            self.queue.put(('error', str(e)))
        finally:
            if 'transcriber' in locals():
                transcriber.cleanup()
            self.queue.put(('done', None))

    # ------------------------------------------------------------------ #
    # Queue Processing
    # ------------------------------------------------------------------ #

    def process_queue(self):
        """Process messages from the worker thread."""
        try:
            while True:
                msg_type, msg_data = self.queue.get_nowait()

                if msg_type == 'log':
                    self.log(msg_data)
                elif msg_type == 'error':
                    self.log(f"ERROR: {msg_data}")
                    messagebox.showerror("Error", msg_data)
                elif msg_type == 'current_file':
                    self.current_file.set(msg_data)
                elif msg_type == 'progress':
                    current, total = msg_data
                    self.progress_text.set(f"{current + 1} / {total} files")
                    if total > 0:
                        self.progress_bar['value'] = ((current + 1) / total) * 100
                elif msg_type == 'total_files':
                    self.progress_bar['maximum'] = 100
                elif msg_type == 'done':
                    self.is_processing = False
                    self.stop_requested = False
                    self.start_btn.config(state='normal')
                    self.stop_btn.config(state='disabled')
                    self.current_file.set("Ready to start")
                    if msg_data != 'stopped':
                        messagebox.showinfo("Complete", "Transcription process completed!")
                elif msg_type == 'model_status':
                    state, detail = msg_data
                    if state == 'ready':
                        self.model_status_text.set(
                            "Ready — transcription model + speaker ID model installed")
                        self._set_status_dot('green')
                        self._download_model_btn.configure(text="Re-download models →")
                        self._show_download_button(True)
                        self.start_btn.config(state='normal')
                    elif state == 'downloading':
                        self.model_status_text.set("Models: Downloading…")
                        self._set_status_dot('amber')
                        self._show_download_button(False)
                        self.start_btn.config(state='disabled')
                    elif state == 'error':
                        self.model_status_text.set("Models not installed — transcription model + speaker ID model")
                        self._set_status_dot('red')
                        self._download_model_btn.configure(text="Download models now →")
                        self._show_download_button(True)
                        self.start_btn.config(state='disabled')

        except queue.Empty:
            pass

        self.root.after(100, self.process_queue)

    # ------------------------------------------------------------------ #
    # Persistence
    # ------------------------------------------------------------------ #

    def load_gui_settings(self):
        """Load GUI settings from config and restore window state."""
        gui_settings = self.config_manager.get_gui_settings()

        window_width = gui_settings.get('window_width', 820)
        window_height = gui_settings.get('window_height', 820)
        window_x = gui_settings.get('window_position_x', '')
        window_y = gui_settings.get('window_position_y', '')
        window_maximized = gui_settings.get('window_maximized', False)

        # Always set the restore geometry first so un-maximizing lands in the right spot
        if window_x and window_y:
            try:
                self.root.geometry(f"{window_width}x{window_height}+{window_x}+{window_y}")
            except Exception:
                self.root.geometry(f"{window_width}x{window_height}")
        else:
            self.root.geometry(f"{window_width}x{window_height}")

        if window_maximized:
            self.root.state('zoomed')

        if gui_settings.get('remember_folders', True):
            last_input = gui_settings.get('last_input_folder', '')
            last_output = gui_settings.get('last_output_folder', '')

            if last_input and os.path.exists(last_input):
                self.input_folder.set(last_input)
                self.open_input_btn.config(state='normal')
                self.count_input_files(last_input)
                self.log_gui(f"Restored input folder: {last_input}")

            if last_output and os.path.exists(last_output):
                self.output_folder.set(last_output)
                self.open_output_btn.config(state='normal')
                self.log_gui(f"Restored output folder: {last_output}")

    def save_gui_settings(self):
        """Save current GUI settings to config."""
        import re
        is_maximized = self.root.state() == 'zoomed'

        if is_maximized:
            # Don't overwrite geometry when maximized — the reported geometry is
            # the maximized size, not the restore size, so we'd lose the real coords.
            self.config_manager.save_gui_settings(
                window_maximized=True,
                last_input_folder=self.input_folder.get(),
                last_output_folder=self.output_folder.get()
            )
        else:
            geometry = self.root.geometry()
            match = re.match(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)', geometry)
            if match:
                width, height, x, y = match.groups()
                if int(x) >= 0 and int(y) >= 0:
                    self.config_manager.save_gui_settings(
                        window_width=width,
                        window_height=height,
                        window_position_x=x,
                        window_position_y=y,
                        window_maximized=False,
                        last_input_folder=self.input_folder.get(),
                        last_output_folder=self.output_folder.get()
                    )
                else:
                    self.config_manager.save_gui_settings(
                        window_width=width,
                        window_height=height,
                        window_maximized=False,
                        last_input_folder=self.input_folder.get(),
                        last_output_folder=self.output_folder.get()
                    )

    def on_closing(self):
        """Handle window close event."""
        self.save_gui_settings()
        self.root.destroy()

    def run(self):
        """Run the application."""
        self.root.mainloop()
