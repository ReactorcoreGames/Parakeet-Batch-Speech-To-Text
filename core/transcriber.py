"""
Core transcription module for Parakeet Batch Transcriber.

This module provides the AudioTranscriber class which orchestrates the main
transcription pipeline: model loading, audio chunking, inference, diarization,
token processing, and export.
"""

import sys
import time
from pathlib import Path
from typing import Optional, List, Dict

# Import config manager
from .config_manager import ConfigManager

# Import processor classes
from processors import AudioProcessor
# Import exporter classes
from exporters import TextExporter, SubtitleExporter, JSONExporter

# Import chunk processor and logger
from utils.chunk_processor import ChunkProcessor
from utils import get_logger

# Import extracted sub-modules
from .token_processor import merge_subword_tokens
from .chunk_merger import merge_chunk_results
from .diarizer import assign_speaker_ids, sensitivity_to_threshold


def _get_base_dir() -> Path:
    """Return the program's base directory (next to exe when frozen, project root when script)."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


class AudioTranscriber:
    """Core transcription logic using Parakeet V3 (onnx-asr), with diarization and audio event detection."""

    def __init__(self, config_path, input_dir, output_dir, message_queue):
        """Initialize the AudioTranscriber.

        Args:
            config_path: Path to the configuration file
            input_dir: Directory containing input audio files
            output_dir: Directory for output transcription files
            message_queue: Queue for sending messages to GUI
        """
        self.config_path = config_path
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.queue = message_queue

        # Base directory for model storage
        self.base_dir = _get_base_dir()
        self.models_dir = self.base_dir / 'models'

        # Load config
        self.config_manager = ConfigManager(self.config_path)

        # Create output directory if needed
        self.output_dir.mkdir(exist_ok=True)

        # Use global logger
        self.logger = get_logger()

        # Initialize processing components
        self.audio_processor = AudioProcessor()
        self.chunk_processor = ChunkProcessor()

        # Parakeet model — loaded lazily by _ensure_model_ready(); never reset between files
        self.model = None

        # Read settings from config
        parakeet_settings = self.config_manager.get_parakeet_settings()
        self.diarize_enabled = parakeet_settings['diarize']
        self.language_code = parakeet_settings['language_code']
        self.execution_provider = parakeet_settings['execution_provider']
        self.num_speakers = parakeet_settings['num_speakers']
        self.speaker_sensitivity = parakeet_settings['speaker_sensitivity']

        self.chunking_settings = self.config_manager.get_chunking_settings()
        self.output_settings = self.config_manager.get_output_settings()
        self.text_formatting_settings = self.config_manager.get_text_formatting_settings()
        self.preprocessing_settings = self.config_manager.get_preprocessing_settings()

        # Initialize exporters
        self.text_exporter = TextExporter()
        self.subtitle_exporter = SubtitleExporter()
        self.json_exporter = JSONExporter()

        # Supported input formats
        self.supported_formats = {
            '.aac', '.aiff', '.flac', '.m4a', '.mp3', '.mp4',
            '.ogg', '.opus', '.wav', '.webm', '.wma', '.wmv',
            '.avi', '.mkv', '.mov', '.flv', '.mpeg', '.3gp'
        }

    def _log_to_file(self, message):
        """Write a message to the log file using global logger."""
        self.logger.log(message)

    # ------------------------------------------------------------------
    # Model lifecycle
    # ------------------------------------------------------------------

    def _ensure_model_ready(self):
        """Load the Parakeet V3 INT8 model if not already loaded.

        Sends queue messages:
            ('model_status', ('downloading', ''))   — model files not present, downloading
            ('model_status', ('ready', gpu_name))   — model loaded successfully
            ('model_status', ('error', msg))        — load failed

        Returns:
            str: Human-readable provider string, e.g. 'CUDA (RTX 3050)', or None on error.
        """
        if self.model is not None:
            return  # Already loaded — skip expensive re-init

        import onnx_asr

        parakeet_model_dir = self.models_dir / 'parakeet'
        # NOTE: do NOT mkdir here — if the directory exists but is empty,
        # onnx_asr treats it as offline-only and refuses to download.

        # Determine ONNX execution providers based on config
        provider_map = {
            'cuda': ['CUDAExecutionProvider', 'CPUExecutionProvider'],
            'directml': ['DmlExecutionProvider', 'CPUExecutionProvider'],
            'cpu': ['CPUExecutionProvider'],
            'auto': ['CUDAExecutionProvider', 'DmlExecutionProvider', 'CPUExecutionProvider'],
        }
        providers = provider_map.get(self.execution_provider.lower(),
                                     provider_map['auto'])

        try:
            self.queue.put(('model_status', ('downloading', '')))
            msg = "Loading Parakeet V3 INT8 model..."
            self.queue.put(('log', msg))
            self._log_to_file(msg)

            self.model = onnx_asr.load_model(
                "nemo-parakeet-tdt-0.6b-v3",
                str(parakeet_model_dir),
                quantization="int8",
                providers=providers,
            ).with_timestamps()

            # Detect which provider was actually used
            provider_name = self._detect_active_provider()

            msg = f"Model ready — running on: {provider_name}"
            self.queue.put(('log', msg))
            self._log_to_file(msg)
            self.queue.put(('model_status', ('ready', provider_name)))
            return provider_name

        except Exception as e:
            error_msg = f"Failed to load Parakeet model: {str(e)}"
            self.queue.put(('log', error_msg))
            self._log_to_file(error_msg)
            self.queue.put(('model_status', ('error', error_msg)))
            self.model = None
            return None

    def _detect_active_provider(self) -> str:
        """Return a human-readable GPU/CPU provider string.

        Tries CUDA device name first, then DirectML, then falls back to CPU.
        Never exposes raw device IDs to the user.
        """
        try:
            import onnxruntime as ort
            providers = ort.get_available_providers()
            if 'CUDAExecutionProvider' in providers:
                try:
                    import subprocess
                    result = subprocess.run(
                        ['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                        capture_output=True, text=True, timeout=5
                    )
                    gpu_name = result.stdout.strip().splitlines()[0].strip()
                    if gpu_name:
                        return f"CUDA ({gpu_name})"
                except Exception:
                    pass
                return "CUDA GPU"
            if 'DmlExecutionProvider' in providers:
                return "DirectML GPU"
        except Exception:
            pass
        return "CPU"

    # ------------------------------------------------------------------
    # State management
    # ------------------------------------------------------------------

    def _reset_processing_state(self):
        """Reset all processing components to ensure clean state between files.

        The Parakeet model (self.model) is deliberately NOT reset here —
        model loading is expensive and the model is stateless between files.
        """
        try:
            # Cleanup any existing audio processor temporary files
            if hasattr(self, 'audio_processor'):
                self.audio_processor.cleanup()

            # Reinitialize audio processor with fresh state
            self.audio_processor = AudioProcessor()

            # Reset concurrency manager
            self.chunk_processor = ChunkProcessor()

            # Small delay to allow system cleanup
            time.sleep(0.3)

            # Force garbage collection to clean up any lingering objects
            import gc
            gc.collect()

            message = "Processing state reset completed"
            self.queue.put(('log', message))
            self._log_to_file(message)

        except Exception as e:
            error_msg = f"Warning: Error during state reset: {str(e)}"
            self.queue.put(('log', error_msg))
            self._log_to_file(error_msg)

    # ------------------------------------------------------------------
    # File discovery
    # ------------------------------------------------------------------

    def get_audio_files(self):
        """Get all supported audio files from input directory, excluding already processed ones.

        Returns:
            List of audio file paths to process
        """
        audio_files = []
        existing_outputs = self._get_existing_outputs()

        for file_path in self.input_dir.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in self.supported_formats:
                if not self._is_already_processed(file_path, existing_outputs):
                    audio_files.append(file_path)
                else:
                    message = f"Skipping {file_path.name} (already transcribed)"
                    self.queue.put(('log', message))
                    self._log_to_file(message)

        return sorted(audio_files)

    def _get_existing_outputs(self):
        """Get set of existing output files (without extensions).

        Returns:
            Set of output file stems
        """
        existing = set()
        try:
            for file_path in self.output_dir.iterdir():
                if file_path.is_file() and file_path.suffix.lower() in {'.json', '.txt', '.srt', '.vtt'}:
                    stem = file_path.stem
                    if stem.endswith('_(notime)'):
                        stem = stem[:-9]  # Remove '_(notime)' suffix
                    existing.add(stem)
        except Exception:
            pass
        return existing

    def _is_already_processed(self, audio_file, existing_outputs):
        """Check if an audio file has already been processed."""
        return audio_file.stem in existing_outputs

    # ------------------------------------------------------------------
    # Main transcription workflow
    # ------------------------------------------------------------------

    def transcribe_file(self, file_path):
        """Transcribe a single audio file.

        Args:
            file_path: Path to the audio file to transcribe

        Returns:
            Transcription dictionary or None if failed
        """
        try:
            # Comprehensive state reset for each file to prevent cross-file interference
            self._reset_processing_state()

            message = f"Processing: {file_path.name}"
            self.queue.put(('log', message))
            self._log_to_file(message)

            # Step 1: Validate file
            is_valid, error_msg = self.audio_processor.validate_file(file_path)
            if not is_valid:
                message = f"Validation failed for {file_path.name}: {error_msg}"
                self.queue.put(('log', message))
                self._log_to_file(message)
                return None

            # Step 2: Get duration
            duration = self.audio_processor.get_audio_duration(file_path)
            message = f"Duration: {duration / 60:.1f} minutes"
            self.queue.put(('log', message))
            self._log_to_file(message)

            # Step 3: Optimize format (outputs 16kHz mono WAV — exactly what Parakeet requires)
            self.queue.put(('log', "Optimizing audio format..."))
            optimized_file = self.audio_processor.optimize_audio_format(file_path)

            # Step 3b: Optional vocal enhancement (HPSS harmonic extraction for music/lyrics)
            if self.preprocessing_settings.get('vocal_enhancement', False):
                self.queue.put(('log', "Applying vocal enhancement (HPSS)..."))
                margin = self.preprocessing_settings.get('vocal_enhancement_margin', 3.0)
                transcription_input = self.audio_processor.apply_vocal_enhancement(optimized_file, margin)
                if transcription_input != optimized_file:
                    self.queue.put(('log', "Vocal enhancement applied — using harmonic stem for transcription"))
                else:
                    self.queue.put(('log', "Vocal enhancement unavailable — using original audio"))
            else:
                transcription_input = optimized_file

            # Step 4: Chunk or process as single file
            chunk_duration = self.chunking_settings['chunk_duration_seconds']
            chunk_overlap = self.chunking_settings['chunk_overlap_seconds']
            enable_chunking = self.chunking_settings['enable_chunking']

            # The Parakeet ONNX model has a hard positional-encoding limit baked into the
            # graph — files longer than ~5 minutes fed as a single tensor will crash with
            # an ONNX broadcast error ("axis == 1 || axis == largest was false").
            # Always chunk when this limit is exceeded, regardless of user settings.
            MODEL_MAX_SINGLE_PASS_SECONDS = 300  # ~5 min safe limit

            must_chunk = duration > MODEL_MAX_SINGLE_PASS_SECONDS
            user_wants_chunk = enable_chunking and duration > chunk_duration

            if must_chunk or user_wants_chunk:
                if must_chunk and not user_wants_chunk:
                    # Hard-cap override: user's chunk size may also exceed the model limit,
                    # so cap it to the safe maximum.
                    effective_chunk_duration = min(chunk_duration, MODEL_MAX_SINGLE_PASS_SECONDS)
                    self.queue.put(('log',
                        f"File exceeds model's single-pass limit (~5 min) — forcing chunking "
                        f"(size: {effective_chunk_duration}s, overlap: {chunk_overlap}s)..."))
                else:
                    effective_chunk_duration = min(chunk_duration, MODEL_MAX_SINGLE_PASS_SECONDS)
                    self.queue.put(('log', f"Creating chunks (size: {effective_chunk_duration}s, overlap: {chunk_overlap}s)..."))

                chunks = self.audio_processor.create_chunks(transcription_input, effective_chunk_duration, chunk_overlap)
                self.queue.put(('log', f"Created {len(chunks)} chunks"))

                def chunk_progress(completed, total):
                    self.queue.put(('log', f"Transcribed chunk {completed}/{total}"))

                self.queue.put(('log', "Transcribing chunks..."))
                chunk_results = self.chunk_processor.process_chunks_sequentially(
                    self, chunks, chunk_progress
                )

                successful_results = [r for r in chunk_results if r is not None]

                if not successful_results:
                    self.queue.put(('log', f"All chunks failed for {file_path.name}"))
                    return None

                # Merge chunk results
                self.queue.put(('log', "Merging chunk results..."))
                merged_result = merge_chunk_results(successful_results, file_path.name, self.chunking_settings)

            else:
                self.queue.put(('log', "Transcribing single file..."))
                merged_result = self.transcribe_chunk(transcription_input)
                if merged_result:
                    merged_result['source_filename'] = file_path.name

            if merged_result is None:
                return None

            # Step 5: Speaker diarization (assigns speaker_id to each word)
            # Guard: diarizer requires a WAV file — if optimize_audio_format fell back to
            # the original (e.g. FFmpeg failed), skip diarization rather than passing a
            # non-WAV file that causes a cryptic error inside simple-diarizer.
            if self.diarize_enabled:
                if optimized_file.suffix.lower() != '.wav':
                    msg = "Diarization skipped: audio conversion to WAV failed (non-WAV file)"
                    self.queue.put(('log', msg))
                    self._log_to_file(msg)
                else:
                    # Skip diarization if no speech words were transcribed (music, SFX,
                    # silence). simple_diarizer raises AssertionError when VAD finds no
                    # speech segments, which is expected but wasteful to attempt.
                    _speech_words = [
                        w for w in merged_result.get('words', [])
                        if w.get('type') == 'word'
                    ]
                    if not _speech_words:
                        msg = "Diarization skipped: no speech detected in transcription"
                        self.queue.put(('log', msg))
                        self._log_to_file(msg)
                    else:
                        self.queue.put(('log', "Running speaker diarization..."))
                        merged_result = assign_speaker_ids(
                            merged_result,
                            optimized_file,
                            self.models_dir,
                            self.num_speakers,
                            self.config_manager.get('PARAKEET', 'cluster_method', 'sc'),
                            sensitivity_to_threshold(self.speaker_sensitivity),
                            log_fn=lambda msg: (self.queue.put(('log', msg)), self._log_to_file(msg))
                        )

            # Step 6: Merge BPE subword fragments into whole words.
            # Must happen after diarization so each fragment already has a speaker_id;
            # the merge uses majority-vote to pick the speaker for the merged word.
            self.queue.put(('log', "Reconstructing words from subword tokens..."))
            merged_result = merge_subword_tokens(merged_result)

            message = f"Successfully processed: {file_path.name}"
            self.queue.put(('log', message))
            self._log_to_file(message)

            return merged_result

        except Exception as e:
            message = f"Error processing {file_path.name}: {str(e)}"
            self.queue.put(('log', message))
            self._log_to_file(message)
            return None
        finally:
            self.audio_processor.cleanup()
            time.sleep(0.2)

    # ------------------------------------------------------------------
    # Chunk transcription (onnx-asr inference)
    # ------------------------------------------------------------------

    def transcribe_chunk(self, chunk_path: Path) -> Optional[Dict]:
        """Transcribe a single audio chunk using Parakeet V3 via onnx-asr.

        Args:
            chunk_path: Path to the audio chunk file (16kHz mono WAV)

        Returns:
            Transcription dictionary or None if failed
        """
        def _transcribe():
            import soundfile as sf

            audio, sr = sf.read(str(chunk_path), dtype='float32')
            result = self.model.recognize(audio)

            tokens = result.tokens or []
            timestamps = result.timestamps or []
            audio_duration = len(audio) / sr

            words_list = []
            for i, token in enumerate(tokens):
                start = float(timestamps[i]) if i < len(timestamps) else 0.0
                # End time = next token's start, or audio duration for the last token
                if i + 1 < len(timestamps):
                    end = float(timestamps[i + 1])
                else:
                    end = audio_duration
                # Normalize sentencepiece marker (▁ U+2581) to a plain space.
                # Keep the leading space intact — it is the word-boundary signal used
                # by merge_subword_tokens later.  Only strip ▁ at position 0 where
                # there is no preceding context (the very first token never has a boundary).
                text = token.replace('\u2581', ' ') if i > 0 else token.replace('\u2581', '').lstrip()
                if not text.strip():
                    continue
                words_list.append({
                    'text': text,          # may have a leading space — intentional
                    'start': start,
                    'end': end,
                    'type': 'word',
                    'speaker_id': None,    # filled in by diarization step
                    '_is_word_start': text.startswith(' ') or i == 0,  # transient boundary flag — stripped by merge_subword_tokens(); never reaches exporters
                })

            return {
                'text': result.text,
                'words': words_list
            }

        try:
            return _transcribe()
        except Exception as e:
            error_msg = f"Transcription failed for chunk {chunk_path.name}: {str(e)}"
            self.queue.put(('log', error_msg))
            self._log_to_file(error_msg)
            return None

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def _safe_stem(self, source_file: Path, max_len: int = 150) -> str:
        """Return source_file.stem truncated to max_len characters.

        Windows MAX_PATH is 260. Leaving 150 chars for the stem gives ample room
        for the output directory path and the longest suffix (_(notime).txt = 14 chars).
        Logs a warning if truncation occurs.
        """
        stem = source_file.stem
        if len(stem) > max_len:
            truncated = stem[:max_len]
            message = (f"Warning: filename stem truncated from {len(stem)} to {max_len} "
                       f"characters to avoid MAX_PATH errors: '{truncated}...'")
            self.queue.put(('log', message))
            self._log_to_file(message)
            return truncated
        return stem

    def save_transcription(self, transcription, source_file):
        """Save transcription in all configured formats.

        Args:
            transcription: The transcription data dictionary
            source_file: Path to the source audio file
        """
        output_stem = self._safe_stem(source_file)

        try:
            if self.output_settings['json']:
                json_path = self.output_dir / f"{output_stem}.json"
                self.json_exporter.save_as_json(transcription, json_path)
                message = f"Saved JSON to: {json_path.name}"
                self.queue.put(('log', message))
                self._log_to_file(message)

            if self.output_settings['txt_timestamped']:
                txt_path = self.output_dir / f"{output_stem}.txt"
                self.text_exporter.save_as_formatted_text(transcription, txt_path, self.diarize_enabled,
                                                          self.text_formatting_settings)
                message = f"Saved text (with timestamps) to: {txt_path.name}"
                self.queue.put(('log', message))
                self._log_to_file(message)

            if self.output_settings['txt_plain']:
                txt_notime_path = self.output_dir / f"{output_stem}_(notime).txt"
                self.text_exporter.save_as_plain_text(
                    transcription,
                    txt_notime_path,
                    self.diarize_enabled,
                    self.text_formatting_settings
                )
                message = f"Saved text (without timestamps) to: {txt_notime_path.name}"
                self.queue.put(('log', message))
                self._log_to_file(message)

            if self.output_settings['srt'] and transcription.get('words'):
                srt_path = self.output_dir / f"{output_stem}.srt"
                self.subtitle_exporter.save_as_srt(transcription, srt_path)
                message = f"Saved SRT to: {srt_path.name}"
                self.queue.put(('log', message))
                self._log_to_file(message)

            if self.output_settings['vtt'] and transcription.get('words'):
                vtt_path = self.output_dir / f"{output_stem}.vtt"
                self.subtitle_exporter.save_as_vtt(transcription, vtt_path)
                message = f"Saved WebVTT to: {vtt_path.name}"
                self.queue.put(('log', message))
                self._log_to_file(message)

        except Exception as e:
            message = f"Error saving transcription for {source_file.name}: {str(e)}"
            self.queue.put(('log', message))
            self._log_to_file(message)

    def cleanup(self):
        """Clean up resources."""
        if hasattr(self, 'audio_processor'):
            self.audio_processor.cleanup()
