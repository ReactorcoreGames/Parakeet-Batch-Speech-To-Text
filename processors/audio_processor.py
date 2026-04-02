"""Handles audio file processing including chunking and format optimization."""

import sys
import json
import tempfile
import shutil
import time
import subprocess
from pathlib import Path
from typing import Optional, List, Tuple

# Windows-specific subprocess flags to hide console windows
if sys.platform.startswith('win'):
    # Define flags to hide console windows when running as exe
    CREATE_NO_WINDOW = 0x08000000
    subprocess_flags = {"creationflags": CREATE_NO_WINDOW}
else:
    subprocess_flags = {}


def _safe_stem(stem: str, max_len: int = 150) -> str:
    """Truncate a filename stem to max_len to avoid Windows MAX_PATH (260) errors."""
    return stem[:max_len] if len(stem) > max_len else stem


class AudioProcessor:
    """Handles audio file processing including chunking and format optimization."""

    def __init__(self, temp_dir: Optional[Path] = None):
        self.temp_dir = temp_dir or Path(tempfile.mkdtemp())
        self.temp_dir.mkdir(exist_ok=True)

    def cleanup(self):
        """Clean up temporary files with enhanced error handling."""
        if self.temp_dir.exists():
            try:
                # Wait a moment to ensure file handles are released
                time.sleep(0.1)
                # Try multiple times if needed
                for attempt in range(3):
                    try:
                        shutil.rmtree(self.temp_dir)
                        break
                    except (OSError, PermissionError) as e:
                        if attempt < 2:
                            time.sleep(0.5)  # Wait longer between attempts
                        else:
                            # Final attempt with ignore_errors
                            shutil.rmtree(self.temp_dir, ignore_errors=True)
            except Exception:
                # Silent fallback - don't break processing for cleanup issues
                pass

    def get_audio_duration(self, file_path: Path) -> float:
        """Get audio duration in seconds using FFprobe."""
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_format', str(file_path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30, **subprocess_flags)
            if result.returncode == 0:
                data = json.loads(result.stdout)
                return float(data['format']['duration'])
            return 0
        except (subprocess.TimeoutExpired, json.JSONDecodeError, KeyError, ValueError):
            return 0

    def validate_file(self, file_path: Path) -> Tuple[bool, str]:
        """Validate file size and duration limits."""
        try:
            # Check file size (3GB limit)
            file_size = file_path.stat().st_size
            max_size = 3 * 1024 * 1024 * 1024  # 3GB
            if file_size > max_size:
                return False, f"File size ({file_size / (1024**3):.1f}GB) exceeds 3GB limit"

            # Check duration (10 hour limit)
            duration = self.get_audio_duration(file_path)
            max_duration = 10 * 3600  # 10 hours
            if duration > max_duration:
                return False, f"Duration ({duration / 3600:.1f}h) exceeds 10-hour limit"

            return True, ""
        except Exception as e:
            return False, f"Validation error: {str(e)}"

    def optimize_audio_format(self, input_path: Path, max_retries: int = 3) -> Path:
        """Convert audio to optimized format (16kHz, mono, PCM/WAV).

        Retries up to max_retries times with a short delay on failure, to handle
        transient FFmpeg hiccups (resource contention when batch-processing many files).
        Returns the original path only if all attempts fail.
        """
        output_path = self.temp_dir / f"optimized_{_safe_stem(input_path.stem)}.wav"

        cmd = [
            'ffmpeg', '-i', str(input_path),
            '-ar', '16000',      # 16kHz sample rate
            '-ac', '1',          # mono channel
            '-c:a', 'pcm_s16le', # PCM 16-bit
            '-y',                # overwrite output
            str(output_path)
        ]

        for attempt in range(max_retries):
            try:
                # Remove any partial output from a previous failed attempt
                if output_path.exists():
                    output_path.unlink()

                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **subprocess_flags)
                try:
                    proc.communicate(timeout=300)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.communicate()
                    if attempt < max_retries - 1:
                        time.sleep(2.0)
                    continue

                if proc.returncode == 0 and output_path.exists():
                    return output_path

                # Non-zero exit — wait before retrying
                if attempt < max_retries - 1:
                    time.sleep(1.0 * (attempt + 1))

            except Exception:
                if attempt < max_retries - 1:
                    time.sleep(1.0 * (attempt + 1))

        return input_path

    def create_chunks(self, file_path: Path, chunk_duration: int = 300, overlap: int = 30) -> List[Path]:
        """Split audio file into chunks with overlap."""
        duration = self.get_audio_duration(file_path)

        # If file is shorter than chunk duration, return original
        if duration <= chunk_duration:
            return [file_path]

        chunks = []
        chunk_start = 0
        chunk_index = 0

        while chunk_start < duration:
            chunk_end = min(chunk_start + chunk_duration, duration)

            # Create chunk filename
            chunk_path = self.temp_dir / f"chunk_{chunk_index:03d}_{_safe_stem(file_path.stem)}.wav"

            proc = None
            try:
                cmd = [
                    'ffmpeg', '-i', str(file_path),
                    '-ss', str(chunk_start),
                    '-t', str(chunk_end - chunk_start),
                    '-ar', '16000',
                    '-ac', '1',
                    '-c:a', 'pcm_s16le',
                    '-y',
                    str(chunk_path)
                ]

                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **subprocess_flags)
                try:
                    proc.communicate(timeout=120)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.communicate()
                    proc = None
                else:
                    if proc.returncode == 0 and chunk_path.exists():
                        chunks.append(chunk_path)
                    proc = None

            except Exception:
                if proc is not None:
                    try:
                        proc.kill()
                        proc.communicate()
                    except Exception:
                        pass

            # Move to next chunk, considering overlap
            chunk_start = chunk_end - overlap
            chunk_index += 1

            # Prevent infinite loop
            if chunk_start >= duration - overlap:
                break

        return chunks

    def apply_vocal_enhancement(self, input_path: Path, margin: float = 3.0) -> Path:
        """Extract harmonic stem via HPSS to improve vocal recognition in music.

        Uses librosa's Harmonic/Percussive Source Separation to separate sustained
        tonal content (including vocals) from percussive/rhythmic content (drums, bass).
        The harmonic stem is written to a new WAV in temp_dir and returned.

        Falls back to input_path on any error (enhancement is best-effort).

        Args:
            input_path: Path to a 16kHz mono PCM WAV file (output of optimize_audio_format).
            margin: HPSS separation margin. Lower = more aggressive (more music removed,
                    possible vocal artefacts). Higher = gentler (less music removed, cleaner
                    vocals). Recommended range: 1.5–5.0. Default: 3.0.

        Returns:
            Path to enhanced WAV, or input_path if enhancement failed.
        """
        try:
            import librosa
            import numpy as np
            import soundfile as sf

            output_path = self.temp_dir / f"enhanced_{_safe_stem(input_path.stem)}.wav"
            y, sr = librosa.load(str(input_path), sr=None, mono=True)
            y_harmonic, _ = librosa.effects.hpss(y, margin=margin)
            # Normalize to avoid clipping from HPSS decomposition
            peak = np.max(np.abs(y_harmonic))
            if peak > 0:
                y_harmonic = y_harmonic / peak * 0.95
            sf.write(str(output_path), y_harmonic, sr, subtype='PCM_16')
            return output_path
        except Exception:
            return input_path
