"""Speaker diarization utilities for Parakeet Batch Transcriber.

Wraps simple-diarizer to assign speaker IDs to each word in a transcription,
with Windows-compatible torchaudio patching and forward/backward fill for
words that fall outside any diarizer segment.
"""

from pathlib import Path
from typing import Dict, Optional


def assign_speaker_ids(transcription: Dict, audio_path: Path, models_dir: Path,
                       num_speakers_raw, cluster_method: str,
                       sensitivity_threshold: float, log_fn=None) -> Dict:
    """Run simple-diarizer on the audio file and assign speaker IDs to each word.

    Downloads SpeechBrain models (~150 MB) on first use; models are stored
    in models/diarization/ next to the exe.

    Args:
        transcription: Transcription dict with 'words' list
        audio_path: Path to the 16kHz mono WAV file
        models_dir: Root models directory (diarization subdir created here)
        num_speakers_raw: Raw config value — int, 'auto', or None
        cluster_method: 'sc' or 'ahc'
        sensitivity_threshold: Float threshold for clustering (from sensitivity_to_threshold())
        log_fn: Optional callable(str) for logging; called with status messages

    Returns:
        Transcription dict with speaker_id fields populated
    """
    def _log(msg: str):
        if log_fn:
            log_fn(msg)

    try:
        from simple_diarizer.diarizer import Diarizer

        diarization_dir = models_dir / 'diarization'
        diarization_dir.mkdir(parents=True, exist_ok=True)

        # Resolve num_speakers hint
        num_speakers: Optional[int] = None
        if num_speakers_raw and num_speakers_raw != 'auto':
            try:
                num_speakers = int(num_speakers_raw)
            except ValueError:
                num_speakers = None

        if cluster_method not in ('sc', 'ahc'):
            cluster_method = 'sc'

        # Point HF cache and SpeechBrain pretrained_models into our local
        # diarization dir so models load from models/diarization/ rather than
        # ~/.cache — matching the env setup done during the download dialog.
        import os as _os
        import sys as _sys
        import io as _io
        _old_hf_home = _os.environ.get('HF_HOME')
        _old_cwd = _os.getcwd()
        _os.environ['HF_HOME'] = str(diarization_dir)
        _os.chdir(str(diarization_dir))
        # speechbrain's TqdmCompatibleStreamHandler calls tqdm.tqdm.write(file=sys.stdout).
        # In a windowed PyInstaller exe sys.stdout/stderr are None, which causes
        # "'NoneType' object has no attribute 'write'". Redirect to a null sink for the
        # duration of Diarizer construction and diarize() so speechbrain logging doesn't crash.
        _old_stdout = _sys.stdout
        _old_stderr = _sys.stderr
        if _sys.stdout is None:
            _sys.stdout = _io.StringIO()
        if _sys.stderr is None:
            _sys.stderr = _io.StringIO()
        try:
            diarizer = Diarizer(
                embed_model='xvec',
                cluster_method=cluster_method,
                window=1.5,
                period=0.75
            )
        finally:
            _sys.stdout = _old_stdout
            _sys.stderr = _old_stderr
            _os.chdir(_old_cwd)
            if _old_hf_home is None:
                _os.environ.pop('HF_HOME', None)
            else:
                _os.environ['HF_HOME'] = _old_hf_home

        # torchaudio >= 0.21 dropped its built-in audio backend and requires
        # torchcodec, which is not available on Windows. Patch torchaudio.load
        # in simple_diarizer's module namespace to use soundfile instead,
        # scoped only around the diarize() call so nothing else is affected.
        import simple_diarizer.diarizer as _sd_mod
        import soundfile as _sf
        import torch as _torch
        import types as _types

        def _sf_load(path, *args, **kwargs):
            data, sr = _sf.read(str(path), dtype='float32', always_2d=True)
            return _torch.from_numpy(data.T), sr

        _torchaudio_stub = _types.SimpleNamespace(load=_sf_load)
        _orig_torchaudio = _sd_mod.torchaudio
        _sd_mod.torchaudio = _torchaudio_stub

        # simple_diarizer/utils.py builds its FFmpeg command as an unquoted shell
        # string (shell=True + .format()), so any space in the path splits the token.
        # Copy to a UUID-named temp file with no spaces for the duration of the call.
        import tempfile as _tempfile
        import uuid as _uuid
        import shutil as _shutil
        _tmp_dir = _tempfile.mkdtemp()
        _tmp_audio_path = Path(_tmp_dir) / f"dia_{_uuid.uuid4().hex}.wav"
        _shutil.copy2(str(audio_path), str(_tmp_audio_path))
        _old_stdout2 = _sys.stdout
        _old_stderr2 = _sys.stderr
        if _sys.stdout is None:
            _sys.stdout = _io.StringIO()
        if _sys.stderr is None:
            _sys.stderr = _io.StringIO()
        try:
            segments = diarizer.diarize(
                str(_tmp_audio_path),
                num_speakers=num_speakers,
                threshold=sensitivity_threshold,
                outfile=None
            )
        finally:
            _sys.stdout = _old_stdout2
            _sys.stderr = _old_stderr2
            _sd_mod.torchaudio = _orig_torchaudio
            try:
                if _tmp_audio_path.exists():
                    _tmp_audio_path.unlink()
                _os.rmdir(_tmp_dir)
            except Exception:
                pass

        # Assign speaker_id to each word by midpoint.
        # Cluster labels are numpy ints; convert to plain strings for JSON safety.
        words = transcription.get('words', [])
        for word in words:
            if word.get('type') != 'word':
                continue
            midpoint = (word['start'] + word['end']) / 2
            for seg in segments:
                if float(seg['start']) <= midpoint <= float(seg['end']):
                    word['speaker_id'] = f"SPEAKER_{int(seg['label']):02d}"
                    break

        # Pass 2: fill any remaining null speaker_ids by propagating from the
        # nearest assigned neighbor, preferring the *following* word (forward-fill)
        # so that boundary words belong to the phrase they start, not end.
        null_indices = []
        for idx, word in enumerate(words):
            if word.get('type') != 'word':
                continue
            sid = word.get('speaker_id')
            if sid is not None:
                # Forward-fill: assign all preceding nulls to this speaker
                for ni in null_indices:
                    if words[ni].get('speaker_id') is None:
                        words[ni]['speaker_id'] = sid
                null_indices = []
            else:
                null_indices.append(idx)
        # Any trailing nulls (no following assigned word): backward-fill from last assigned
        last_assigned = None
        for idx, word in enumerate(words):
            if word.get('type') != 'word':
                continue
            sid = word.get('speaker_id')
            if sid is not None:
                last_assigned = sid
            elif last_assigned is not None:
                word['speaker_id'] = last_assigned

    except ImportError:
        _log("simple-diarizer not installed — skipping speaker identification")
    except Exception as e:
        _log(f"Diarization failed (continuing without speaker labels): {str(e)}")

    return transcription


def sensitivity_to_threshold(speaker_sensitivity: str) -> float:
    """Convert speaker_sensitivity config value to a clustering threshold float.

    Calibrated for AHC (the default method): higher threshold = fewer, more
    confident splits. For SC the direction is the same but the effective numeric
    range differs — these values may be too conservative for SC.
    """
    mapping = {'low': 0.85, 'medium': 0.70, 'high': 0.50}
    return mapping.get(speaker_sensitivity.lower(), 0.85)
