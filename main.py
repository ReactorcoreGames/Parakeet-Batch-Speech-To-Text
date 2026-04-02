"""
Parakeet Batch Transcriber - Main Entry Point

This is the main entry point for the Parakeet Batch Transcriber application.
It launches the GUI and handles application initialization.
"""

import sys
import os
from pathlib import Path

# Set AppUserModelID before any window is created so Windows taskbar shows the correct icon
if sys.platform == 'win32':
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            'reactorcore.parakeet.transcriber.v1')
    except Exception:
        pass

# Redirect HuggingFace/SpeechBrain cache to the local models directory
# before any speechbrain/simple-diarizer imports happen
_base_path = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
_hf_home = _base_path / 'models' / 'diarization'
os.environ.setdefault('HF_HOME', str(_hf_home))
# Suppress non-fatal C++-level ONNX runtime errors (e.g. broadcast dimension
# mismatches that onnx-asr handles internally via retry). Level 4 = FATAL only.
os.environ.setdefault('ORT_LOGGING_LEVEL', '4')

# Ensure the current directory is in the path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

from gui.main_window import AudioTranscriberGUI


def main():
    """Main entry point."""
    app = AudioTranscriberGUI()
    app.run()


if __name__ == "__main__":
    main()
