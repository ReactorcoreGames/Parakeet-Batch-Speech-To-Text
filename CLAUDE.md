# Parakeet Batch Transcriber — Developer Reference

**Parakeet Batch Transcriber** is a Windows desktop app for batch offline speech-to-text. It uses NVIDIA's Parakeet-TDT-0.6B-V3 model (via `onnx-asr`, INT8, ~650 MB) with optional speaker diarization (simple-diarizer). GUI is ttkbootstrap. Converted from ElevenLabs Audio Transcriber v3.0.

**Version:** 1.0 | **Python** | **Last Updated:** 2026-03-26

---

## Project Structure

```
├── main.py                  # Entry point — sets HF_HOME before any imports
├── build_exe.bat            # PyInstaller build script
├── requirements.txt
├── config.ini               # Auto-generated user config
├── gui/
│   ├── main_window.py       # AudioTranscriberGUI — app logic, processing, persistence
│   ├── main_window_ui.py    # MainWindowUI mixin — all widget construction + model status
│   ├── settings_window.py   # SettingsWindow (3-tab modal)
│   ├── model_download_dialog.py  # First-run download dialog
│   ├── parakeet_theme.py    # Teal/blue ttkbootstrap theme
│   └── elevenlabs_theme.py  # Dead code — original theme, kept for reference
├── core/
│   ├── transcriber.py       # AudioTranscriber — inference, orchestration, export dispatch
│   ├── token_processor.py   # merge_subword_tokens, _normalize_tokens, _is_punctuation
│   ├── chunk_merger.py      # merge_chunk_results and overlap-detection helpers
│   ├── diarizer.py          # assign_speaker_ids, sensitivity_to_threshold
│   └── config_manager.py    # ConfigManager — 3 INI sections, typed getters
├── processors/
│   ├── audio_processor.py   # FFmpeg chunking → 16kHz mono WAV
│   └── speaker_mapper.py    # Cross-chunk speaker ID consistency
├── exporters/
│   ├── export_utils.py      # Shared: build_text_from_words, is_sentence_end
│   ├── text_exporter.py     # TXT timestamped + plain
│   ├── subtitle_exporter.py # SRT + VTT
│   └── json_exporter.py     # JSON with word-level data
├── utils/
│   ├── logger.py            # Global singleton logger
│   └── chunk_processor.py       # Sequential chunk processor (one chunk at a time for ONNX RAM)
├── models/                  # Created on first run (not bundled)
│   ├── parakeet/            # ~650 MB INT8 ONNX model
│   └── diarization/         # ~65 MB SpeechBrain models
├── dev/                     # Developer docs (see below)
├── docs/                    # Screenshots and marketing images
└── readme.md                # End-user documentation
```

**Import rule:** all cross-package imports use package names directly (e.g. `from processors import AudioProcessor`). Within a package, relative imports. `models/` is never bundled — downloaded on first run next to the exe.

---

## Development Docs (`dev/`)

| File | Contents |
|---|---|
| [architecture.md](dev/architecture.md) | Design philosophy, key components, all algorithms, thread safety, model paths, data format, error handling |
| [config.md](dev/config.md) | Full `config.ini` schema and `ConfigManager` API reference |
| [build.md](dev/build.md) | Python dependencies, build instructions, install footprint |
| [testing.md](dev/testing.md) | Manual testing checklist |
| [history.md](dev/history.md) | Conversion sessions 1–3, module line count stats |

---

## Quick Reference

### Data format (shared across all exporters)
```python
words[n] = {'text': str, 'start': float, 'end': float,
            'type': 'word'|'spacing', 'speaker_id': str|None}
```

### Queue messages (worker → GUI thread)
```
('log', str)  ('progress', (current, total))  ('error', str)
('done', None)  ('model_status', (state, detail))
```

### Config sections
`[PARAKEET]`  `[CHUNKING]`  `[GUI]`

### Code style
PEP 8, type hints on public methods, max line 120, docstrings on public methods. Don't add these to unchanged v3.0 files unless modifying them.

### Adding a feature
1. Place in appropriate package (`gui`, `core`, `processors`, `exporters`, `utils`)
2. Update `__init__.py`
3. Add config keys to `config_manager.py` if needed
4. Update `CLAUDE.md` and relevant `dev/` doc

---

## Contact

**Developer:** Reactorcore — reactorcoregames@gmail.com — https://reactorcore.itch.io/
