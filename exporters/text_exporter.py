"""
Text exporter module for audio transcriptions.

This module provides the TextExporter class for exporting transcriptions
to formatted and plain text files.
"""

from pathlib import Path
from typing import Dict, List

from .export_utils import is_sentence_end


class TextExporter:
    """Handles exporting transcriptions to text formats."""

    def __init__(self):
        """Initialize the TextExporter."""
        pass

    def save_as_formatted_text(self, transcription: Dict, output_path: Path, diarize_enabled: bool = True,
                               formatting_settings: Dict = None) -> None:
        """Save transcription as formatted text with timestamps and speaker labels.

        Args:
            transcription: The transcription data dictionary
            output_path: Path where the formatted text file will be saved
            diarize_enabled: Whether to include speaker labels in output
            formatting_settings: Dictionary with formatting options (max_chars_per_line, max_time_gap_seconds)
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            # Write header
            f.write(f"# {transcription.get('source_filename', 'Unknown')}\n")

            if not transcription.get('words'):
                # Fallback if no word-level data
                if diarize_enabled:
                    f.write(f"\n## Speaker_1\n")
                f.write(f"[00:00:00] {transcription['text']}\n")
                f.write("\n/EoF\n")
                return

            if formatting_settings is None:
                formatting_settings = {}
            max_chars = formatting_settings.get('max_chars_per_line', 80)
            max_gap = formatting_settings.get('max_time_gap_seconds', 8.0)

            sentences = self._build_sentences(transcription.get('words', []), diarize_enabled,
                                              max_chars_per_line=max_chars, max_time_gap=max_gap)

            # Group sentences by speaker and write
            current_speaker = None
            for sent in sentences:
                speaker_id = sent['speaker_id']
                if diarize_enabled and speaker_id != current_speaker:
                    current_speaker = speaker_id
                    speaker_num = speaker_id.split('_')[-1] if speaker_id else '0'
                    try:
                        speaker_label = int(speaker_num) + 1
                    except ValueError:
                        speaker_label = speaker_num
                    f.write(f"\n## Speaker_{speaker_label}\n")
                timestamp = self._seconds_to_timestamp(sent['start'])
                f.write(f"[{timestamp}] {sent['text']}\n")

            f.write("\n/EoF\n")

    def save_as_plain_text(self, transcription: Dict, output_path: Path, diarize_enabled: bool = True,
                           formatting_settings: Dict = None) -> None:
        """Save transcription as plain text without timestamps with enhanced formatting.

        Args:
            transcription: The transcription data dictionary
            output_path: Path where the plain text file will be saved
            diarize_enabled: Whether to include speaker labels in output
            formatting_settings: Dictionary with formatting options:
                - paragraph_break_sentences: Number of sentences per paragraph
                - add_speaker_prefix: Whether to add speaker prefix to paragraphs
                - use_markdown: Whether to use markdown formatting
        """
        if formatting_settings is None:
            formatting_settings = {}

        paragraph_break = formatting_settings.get('paragraph_break_sentences', 4)
        add_speaker_prefix = formatting_settings.get('add_speaker_prefix', True)
        use_markdown = formatting_settings.get('use_markdown', False)
        max_chars = formatting_settings.get('max_chars_per_line', 80)
        max_gap = formatting_settings.get('max_time_gap_seconds', 8.0)

        with open(output_path, 'w', encoding='utf-8') as f:
            # Write header
            f.write(f"# {transcription.get('source_filename', 'Unknown')}\n\n")

            if not transcription.get('words'):
                # Fallback if no word-level data
                if diarize_enabled:
                    if use_markdown:
                        f.write(f"## Speaker 1\n\n{transcription['text']}\n\n")
                    elif add_speaker_prefix:
                        f.write(f"Speaker 1: {transcription['text']}\n\n")
                    else:
                        f.write(f"{transcription['text']}\n\n")
                else:
                    f.write(f"{transcription['text']}\n\n")
                return

            sentences = self._build_sentences(transcription.get('words', []), diarize_enabled,
                                              max_chars_per_line=max_chars, max_time_gap=max_gap)

            # Group sentences by speaker into paragraphs
            current_speaker = None
            previous_speaker = None
            current_paragraph = []
            sentence_count = 0

            for sent in sentences:
                speaker_id = sent['speaker_id']

                if diarize_enabled and speaker_id != current_speaker:
                    if current_paragraph:
                        self._write_paragraph(f, current_paragraph, current_speaker, previous_speaker,
                                              diarize_enabled, add_speaker_prefix, use_markdown)
                        current_paragraph = []
                        sentence_count = 0
                    previous_speaker = current_speaker
                    current_speaker = speaker_id

                current_paragraph.append(sent['text'])
                sentence_count += 1

                if sentence_count >= paragraph_break:
                    self._write_paragraph(f, current_paragraph, current_speaker, previous_speaker,
                                          diarize_enabled, add_speaker_prefix, use_markdown)
                    current_paragraph = []
                    sentence_count = 0
                    previous_speaker = current_speaker

            if current_paragraph:
                self._write_paragraph(f, current_paragraph, current_speaker, previous_speaker,
                                      diarize_enabled, add_speaker_prefix, use_markdown)

    def _build_sentences(self, words: List[Dict], diarize_enabled: bool,
                         max_chars_per_line: int = 80,
                         max_time_gap: float = 8.0) -> List[Dict]:
        """Build a list of complete sentences from a word list.

        Each sentence is attributed to the speaker of its first word token,
        so mid-sentence speaker changes (diarizer noise) don't split or misattribute text.

        A line is flushed at sentence-ending punctuation (.!?) or once the accumulated
        text exceeds max_chars_per_line — whichever comes first. The word that pushes
        over the limit is always included in full before flushing, so no word is cut mid-token.

        Returns:
            List of dicts with keys: text (str), start (float), speaker_id (str|None)
        """
        sentences = []
        current_text = []
        current_start = None
        current_speaker = None

        def _flush():
            nonlocal current_text, current_start, current_speaker
            sentence_text = ''.join(current_text).strip()
            if sentence_text:
                sentences.append({
                    'text': sentence_text,
                    'start': current_start,
                    'speaker_id': current_speaker,
                })
            current_text = []
            current_start = None
            current_speaker = None

        for word_data in words:
            word_type = word_data.get('type', 'word')
            word_text = word_data.get('text', '')
            start_time = word_data.get('start', 0)
            speaker_id = word_data.get('speaker_id') if diarize_enabled else None

            if word_type in ('word', 'spacing'):
                if current_start is None:
                    current_start = start_time
                if current_speaker is None and word_type == 'word':
                    current_speaker = speaker_id

                # Time-based flush: if this word starts more than max_time_gap seconds
                # after the current sentence started, close the sentence first.
                # Ensures dense timestamps even when punctuation is absent (e.g. lyrics).
                if word_type == 'word' and current_start is not None and current_text:
                    if start_time - current_start >= max_time_gap:
                        _flush()
                        current_start = start_time
                        current_speaker = speaker_id

                if word_type == 'word':
                    is_standalone_punct = len(word_text.strip()) >= 1 and all(c in '.,!?;:' for c in word_text.strip())
                    if is_standalone_punct:
                        # No current content: attach to previous sentence instead of starting a new one.
                        if not current_text and sentences:
                            sentences[-1]['text'] += word_text
                            continue
                        # Current content ends with a spacing token: remove the spurious space
                        # before appending (e.g. "Instinctive . " → "Instinctive. ").
                        if current_text and current_text[-1].strip() == '':
                            current_text.pop()

                current_text.append(word_text)

                if word_type == 'word':
                    current_len = sum(len(t) for t in current_text)
                    accumulated = ''.join(current_text).strip()
                    if (is_sentence_end(word_text) or current_len >= max_chars_per_line) and accumulated.strip('.,!?;: '):
                        _flush()

        # Flush any remaining text as a final sentence
        if current_text:
            sentence_text = ''.join(current_text).strip()
            if sentence_text:
                sentences.append({
                    'text': sentence_text,
                    'start': current_start or 0,
                    'speaker_id': current_speaker,
                })

        return sentences

    def _write_paragraph(self, f, sentences: List[str], speaker_id: str, previous_speaker_id: str,
                        diarize_enabled: bool, add_speaker_prefix: bool, use_markdown: bool) -> None:
        """Write a paragraph with appropriate formatting.

        Args:
            f: File handle to write to
            sentences: List of sentences in the paragraph
            speaker_id: ID of the current speaker
            previous_speaker_id: ID of the previous speaker (to detect speaker changes)
            diarize_enabled: Whether diarization is enabled
            add_speaker_prefix: Whether to add speaker prefix
            use_markdown: Whether to use markdown formatting
        """
        if not sentences:
            return

        # Get speaker number
        speaker_num = speaker_id.split('_')[-1] if speaker_id else '0'
        try:
            speaker_name = f"Speaker {int(speaker_num) + 1}"
        except ValueError:
            speaker_name = f"Speaker {speaker_num}"

        # Join sentences with spaces
        paragraph_text = ' '.join(sentences)

        # Format based on settings
        if diarize_enabled and use_markdown:
            # Markdown format with speaker header - only write header when speaker changes
            speaker_changed = (speaker_id != previous_speaker_id)
            if speaker_changed:
                f.write(f"## {speaker_name}\n\n{paragraph_text}\n\n")
            else:
                # Same speaker, just write the paragraph without header
                f.write(f"{paragraph_text}\n\n")
        elif diarize_enabled and add_speaker_prefix:
            # Speaker prefix format
            f.write(f"{speaker_name}: {paragraph_text}\n\n")
        else:
            # Plain paragraph
            f.write(f"{paragraph_text}\n\n")

    def _seconds_to_timestamp(self, seconds: float) -> str:
        """Convert seconds to HH:MM:SS format.

        Args:
            seconds: Time in seconds

        Returns:
            Formatted timestamp string
        """
        if seconds is None:
            seconds = 0
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
