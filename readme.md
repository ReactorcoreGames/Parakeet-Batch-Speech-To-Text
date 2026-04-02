
![para promo1](https://github.com/user-attachments/assets/0de96b5c-01d6-431f-bc2d-56a2a2bfc9d3)

# Parakeet Batch Transcriber

Free, offline batch speech-to-text for Windows. Drop a folder of audio or video files, click Start, and get back text files, subtitles, and more — no internet required after the first setup.

Powered by NVIDIA's Parakeet V3 AI model running entirely on your PC.

**Get it here:** https://reactorcore.itch.io/parakeet-batch-transcriber

---

<img width="1002" height="972" alt="para screenshot (1)" src="https://github.com/user-attachments/assets/5d883453-370b-40ed-bb5d-949b3bf69903" />

## What It Does

- Transcribes audio and video files in bulk
- Produces up to 5 output formats per file: plain text, timestamped text, SRT subtitles, VTT subtitles, and JSON
- Identifies different speakers in a recording (optional)
- Detects and labels non-speech sounds like tones, music, and noise in a generic but descriptive way (optional)
- Runs fully offline after the one-time model download — your audio never leaves your computer
- Supports 25 languages plus auto-detection

---

## When This App Shines

Parakeet V3 achieves around 6–7% Word Error Rate on clean English speech — competitive with the best cloud transcription services — and it does it entirely on your own hardware, for free, with no data leaving your machine.

It works best on:

- **Interviews, meetings, and conversations** — clear speech with minimal background noise
- **Podcasts and narration** — single or multiple speakers with good recording quality
- **Lectures and presentations** — direct-to-mic or well-recorded room audio
- **Voiceovers and scripted content** — enunciated speech, minimal ambience
- **Large batches of similar recordings** — set it running overnight, come back to hundreds of transcribed files

**Privacy-sensitive or restricted content** — therapy sessions, legal recordings, confidential meetings, corporate calls — are where the offline-only nature matters most. Your audio never touches a server.

---

## Accuracy and Limitations

Parakeet V3 is a strong model for its size, but like all local speech-to-text it has real limits. Being upfront about them will save you time:

**Audio that works well:**
Clear, direct speech recorded at reasonable quality. Podcasts, interviews, meetings, voiceovers, lectures. Moderate accents on supported languages. The 25 supported languages include most major European languages — see the full list under [Transcription Options](#transcription-options).

**Audio that may produce degraded results:**
- **Strong accents or fast informal speech** — the model was benchmarked on standard speech; heavy accents and rapid mumbled delivery push the error rate noticeably higher
- **Low quality, distorted, or highly compressed audio** — clipping, heavy room reverb, phone recordings, and strong compression artifacts all reduce accuracy
- **Layered or overlapping voices** — when multiple speakers talk simultaneously, the model picks one or garbles them together
- **Music with lyrics** — the model was trained on spoken audio, not music. A vocal enhancement option exists in Settings (see [Chunking](#settings)) that can help recover lyrics from some tracks, but results vary significantly by recording

**Audio that is unlikely to produce useful results:**
- **Music-only tracks** — output will typically be empty or contain phantom words
- **Hypnotic / meditation sessions** — slow, soft-spoken, whispered, or deliberate speech over ambient sound or binaural audio sits at the edge of what the model handles; results are inconsistent
- **Sound-effect-only files** — non-speech audio occasionally triggers phantom words or phrases; this is a known behavior of the underlying model architecture

**A note on sound effect files:** If you run sound-effect libraries or music through the app, isolated pops, tones, and textures can sometimes produce short phantom transcriptions. This is not a bug — it is the model pattern-matching audio to phonemes. The output simply won't be meaningful for non-speech content.

**If your audio regularly falls into the "unlikely" category,** consider [ElevenLabs Audio Transcriber](https://reactorcore.itch.io/elevenlabs-audio-transcriber) — a companion app that uses cloud-based transcription for significantly higher accuracy on challenging audio, at the cost of requiring an internet connection and API credits.

---

## System Requirements

| | Minimum | Recommended |
|---|---|---|
| **OS** | Windows 10 (64-bit) | Windows 10/11 (64-bit) |
| **RAM** | 8 GB | 16 GB |
| **GPU** | None (CPU only) | 4 GB VRAM (e.g. GTX 1650, RTX 3050) |
| **Disk** | 2 GB free (models + app) | 5 GB free |
| **Internet** | Required once (model download) | — |

**GPU note:** An NVIDIA, AMD, or Intel GPU with at least 4 GB VRAM will give you 10–20× faster transcription than CPU. CPU transcription works but is slow — expect roughly real-time speed on CPU vs 10–20× real-time on a mid-range GPU.

---

## First-Time Setup

### Step 1 — Install FFmpeg (required)

FFmpeg handles audio extraction and format conversion. The app cannot run without it.

1. Open the **FFMPEG installer USE THIS FIRST** folder included with the app
2. Follow the instructions inside to install FFmpeg and add it to your system PATH
3. To verify: open a Command Prompt and type `ffmpeg -version` — you should see version information

### Step 2 — Run the App

Double-click **Parakeet_Batch_Transcriber.exe**.

On first launch, a setup dialog will appear asking you to download the AI models (~715 MB total). Click **Download Now** and wait for it to complete. This is a one-time download — after it finishes, the app works offline permanently.

If you click "Not now", a button in the status bar lets you restart the download whenever you're ready.

**The models folder is portable.** You can copy the entire program folder (including `models\`) to a USB drive or another PC and use it offline immediately — no re-download needed.

---

## Using the App

1. **Set Input Folder** — click Browse and select the folder containing your audio/video files
2. **Set Output Folder** — choose where the output files will be saved
3. **Choose options** — language, speaker identification, sound tagging, and output formats
4. **Click Start** — the progress bar and log update in real time
5. **Click Stop** to cancel mid-batch — already-completed files are kept

**Files already transcribed are skipped automatically.** If an output file with the same name already exists in the output folder, that input file is skipped. Delete the output files to re-transcribe.

### Model Status Bar

The colored dot at the top shows the model state:
- **Green** — both models installed and ready
- **Amber** — transcription model ready, but speaker ID model not yet downloaded; a "Download speaker ID model →" button appears; transcription still works without it
- **Red** — transcription model not installed; a "Download models now →" button appears; transcription is disabled until downloaded

---

## Transcription Options

All options in the main window save immediately — they apply to the next job without restarting.

### Language

Select the spoken language from the dropdown, or leave it on **Auto-detect** to let the model figure it out. Auto-detect works well for clear, single-language recordings.

Supported languages: Auto-detect, English, German, French, Spanish, Italian, Portuguese, Dutch, Polish, Czech, Slovak, Hungarian, Romanian, Bulgarian, Croatian, Danish, Finnish, Greek, Norwegian, Swedish, Ukrainian, Russian, Catalan, Serbian, Slovenian, Turkish.

### Identify Different Speakers

When checked, the app runs speaker diarization — it figures out who is speaking at each point in the recording and labels the output accordingly (SPEAKER_00, SPEAKER_01, etc.).

**First use:** the app downloads the speaker detection model (~65 MB) before the first job if it isn't already installed.

**Speaker count:** Set this to the actual number of speakers for best results. Auto-detect is unreliable and tends to produce far too many speaker labels — avoid it unless you truly don't know.

**Audio type (clustering method):** The dropdown selects which clustering algorithm groups voice segments into speakers:

- **AHC — Agglomerative Hierarchical Clustering** (default): merges similar voice segments bottom-up until a similarity threshold is reached. Works well for any recording regardless of speaker count. Use "General purpose — AHC" or "Interviews & podcasts — AHC".

- **SC — Spectral Clustering**: uses eigenvector decomposition to find speaker groups. Gives better separation when you *know* the exact speaker count and provide it in the Speakers dropdown. With Auto-detect or a wrong count it typically creates far too many labels. Use "Known speaker count — SC" only when pairing it with a specific speaker number.

**Rule of thumb: leave it on AHC. Switch to SC only if you know the exact speaker count and AHC results still look wrong.**

### Output Format Checkboxes

Uncheck any formats you don't need. See [Output Formats](#output-formats) below.

---

## Settings

Click **⚙ Settings** in the top-right corner. Changes apply when you click **Save Settings**.

### General

- **Use GPU via** — "Automatic" tries CUDA (NVIDIA) first, then DirectML (AMD/Intel), then CPU. Change this if auto-detection picks the wrong device.
- **Expected speakers** — set this to the actual speaker count for best results. Auto-detect is unreliable and tends to over-split — avoid it unless you truly don't know the count.
- **Speaker detection sensitivity** — Low / Medium / High. For AHC (the default), Low is the recommended starting point — it prevents one speaker from being split into many labels. Increase to Medium or High only if the output shows too few distinct speakers being detected.

### Chunking

- **Split long files into chunks** — recommended for files over 5 minutes; prevents memory issues
- **Chunk size** — how long each chunk is (default: 5 minutes)
- **Overlap between chunks** — prevents words being lost at chunk boundaries (default: 30 seconds)
- **Vocal enhancement** — applies HPSS (Harmonic/Percussive Source Separation) before transcription to extract vocal-frequency content from music. Can help recover lyrics from some music tracks. Disabled by default; enable it in Settings when working with music files. Has no effect on speech-only recordings. Adds processing time proportional to file length.

### Advanced

- **Model files** — shows installed model sizes; use **Open Models Folder** to browse; use **Delete Transcription Model** or **Delete Speaker ID Model** to free disk space
- **Lines per paragraph** — for plain text (notime) output only. Each line is one sentence, or a forced break if Parakeet omits punctuation at that point.
- **Speaker label style** — Prefix (`SPEAKER_00: text...`), Markdown (`## SPEAKER_00`), or None

**Open config file...** (footer) — opens `config.ini` in Notepad for manual editing. Delete this file to reset all settings to defaults — it will be recreated automatically on next launch.

Two additional options are available in `config.ini` only (under `[PARAKEET]`):

- **`txt_max_chars_per_line`** (default: `80`) — maximum characters before a line is force-broken, when Parakeet doesn't add punctuation. Applies to both timestamped and plain text output.
- **`txt_max_time_gap_seconds`** (default: `8`) — maximum seconds of audio in a single line before a force-break. Useful for content with long unpunctuated runs (e.g. song lyrics). Applies to both output types.

---

## Output Formats

For each input file `Recording.mp3`, the following output files are created:

### TXT timestamps (`Recording.txt`)

```
[00:00:05] Hello, welcome to the meeting.
[00:00:12] Today we'll be discussing the quarterly results.
[00:01:03] [MUSIC: continuous, soft]
[00:01:06] Let me pull up the slides.
```

With speaker identification:
```
[00:00:05] [SPEAKER_00] Hello, welcome to the meeting.
[00:01:06] [SPEAKER_01] Let me pull up the slides.
```

### TXT plain (`Recording_(notime).txt`)

Clean, readable text without timestamps. Organized into paragraphs, with optional speaker labels.

### SRT subtitles (`Recording.srt`)

Standard subtitle format compatible with VLC, video editors, and most media players.

### VTT subtitles (`Recording.vtt`)

WebVTT format, used by web browsers and HTML5 `<video>` players.

### JSON (`Recording.json`)

Complete structured data with per-word timestamps and speaker IDs. For developers or for feeding into other tools.

---

## Supported Input Formats

Audio: `.mp3` `.wav` `.flac` `.aac` `.m4a` `.ogg` `.opus` `.wma` `.aiff`

Video: `.mp4` `.mkv` `.avi` `.mov` `.wmv` `.webm` `.flv` `.mpeg` `.3gp`

---

## Troubleshooting

### "FFmpeg not found" error

FFmpeg is not installed or not on the system PATH. Open the **FFMPEG installer USE THIS FIRST** folder, follow the instructions, then open a new Command Prompt and run `ffmpeg -version` to confirm it worked.

### Model download fails or stalls

- Check your internet connection
- Temporarily disable antivirus (some block large downloads)
- Make sure `models\parakeet\` next to the exe is not read-only
- If interrupted, delete the `models\parakeet\` folder and try again — partial downloads cannot be resumed

### Out of GPU memory

The model needs ~1.5 GB VRAM. Close other GPU-heavy applications, or set "Use GPU via" to **CPU only** in Settings > General. You can also reduce the chunk size in Settings > Chunking.

### No output files created

1. Check the status log in the app for error messages
2. Make sure the output folder exists and is writable
3. Make sure at least one output format checkbox is checked
4. Verify FFmpeg is installed — it's required for all audio pre-processing

### Transcription is in the wrong language

Set the language explicitly in the Language dropdown instead of using Auto-detect. Note that Parakeet V3 supports the 25 languages listed above — audio in other languages will not transcribe correctly.

### Speaker labels are wrong or missing

- "Identify different speakers" must be checked
- Set the expected speaker count in Settings > General for better separation
- Recordings with heavy background noise or very similar-sounding speakers may produce inaccurate labels
- Speaker identification adds significant processing time; disable it if you don't need it

### Output is empty

The audio likely contains no recognizable speech — music-only tracks, ambient recordings, or sound effect files will produce empty transcriptions. If the file contains lyrics or speech buried in music, try enabling **Vocal Enhancement** in Settings > Chunking and re-running.

### log.txt is getting large or cluttered

The app writes a `log.txt` file next to the exe. It is appended to every session and never trimmed automatically. If it grows too large or becomes hard to read, you can safely delete it or open it in a text editor and clear the contents — the app will recreate it on next launch.

### App is very slow

CPU transcription is slow by design. Enable GPU: in Settings > General, try "Automatic" or a specific GPU provider. Make sure your GPU drivers are up to date.

---

## Credits

- **STT Model:** [Parakeet-TDT-0.6B-V3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) by NVIDIA, via [onnx-asr](https://github.com/istupakov/onnx-asr)
- **Speaker Diarization:** [simple-diarizer](https://github.com/cvqluu/simple_diarizer) + [SpeechBrain](https://speechbrain.github.io/)
- **Audio Processing:** [FFmpeg](https://ffmpeg.org/)
- **GUI:** [ttkbootstrap](https://ttkbootstrap.readthedocs.io/)
- **Developer:** Reactorcore — reactorcoregames@gmail.com — https://reactorcore.itch.io/

---

## Contact & Support

- **Email:** reactorcoregames@gmail.com
- **Website:** https://reactorcore.itch.io/

---

## Check out everything else I do: 🚀✨
https://linktr.ee/reactorcore
