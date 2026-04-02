"""
Subtitle exporter module for audio transcriptions.

This module provides the SubtitleExporter class for exporting transcriptions
to SRT and WebVTT subtitle formats.
"""

from pathlib import Path
from typing import Dict, List

from .export_utils import is_sentence_end


class SubtitleExporter:
    """Handles exporting transcriptions to subtitle formats (SRT and WebVTT)."""

    def __init__(self):
        """Initialize the SubtitleExporter."""
        pass

    def save_as_srt(self, transcription: Dict, output_path: Path) -> None:
        """Save transcription as SRT subtitle file.

        Args:
            transcription: The transcription data dictionary
            output_path: Path where the SRT file will be saved
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            srt_index = 1

            if 'words' in transcription and transcription['words']:
                # Group words into subtitle segments
                segments = self._create_subtitle_segments(transcription['words'])

                for segment in segments:
                    start_time = self._seconds_to_srt_time(segment['start'])
                    end_time = self._seconds_to_srt_time(segment['end'])

                    f.write(f"{srt_index}\n")
                    f.write(f"{start_time} --> {end_time}\n")
                    f.write(f"{segment['text']}\n\n")

                    srt_index += 1
            else:
                # Fallback: single subtitle for entire text
                f.write("1\n")
                f.write("00:00:00,000 --> 00:00:10,000\n")
                f.write(f"{transcription['text']}\n\n")

    def save_as_vtt(self, transcription: Dict, output_path: Path) -> None:
        """Save transcription as WebVTT subtitle file with speaker IDs and audio event styling.

        Args:
            transcription: The transcription data dictionary
            output_path: Path where the WebVTT file will be saved
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            # Write WebVTT header
            f.write("WEBVTT\n\n")

            if 'words' in transcription and transcription['words']:
                segments = self._create_subtitle_segments(transcription['words'])

                for segment in segments:
                    start_time = self._seconds_to_vtt_time(segment['start'])
                    end_time = self._seconds_to_vtt_time(segment['end'])

                    # Write timing line
                    f.write(f"{start_time} --> {end_time}\n")

                    # Format text with speaker IDs and audio event styling
                    formatted_text = self._format_vtt_text(segment['words'] if 'words' in segment else [])
                    if not formatted_text:
                        formatted_text = segment['text']

                    f.write(f"{formatted_text}\n\n")
            else:
                # Fallback: single subtitle for entire text
                f.write("00:00:00.000 --> 00:00:10.000\n")
                f.write(f"{transcription['text']}\n\n")

    def _format_vtt_text(self, words: List[Dict]) -> str:
        """Format text with WebVTT speaker tags and audio event styling.

        Args:
            words: List of word dictionaries

        Returns:
            Formatted text string with WebVTT tags
        """
        if not words:
            return ""

        # Use the first word token's speaker for the entire cue — mid-cue diarizer
        # boundaries are noise and should not split a subtitle segment.
        cue_speaker = next(
            (w.get('speaker_id', '') for w in words if w.get('type') == 'word'),
            ''
        )

        parts = []
        for word in words:
            word_text = word.get('text', '')
            word_type = word.get('type', 'word')
            if word_type in ('word', 'spacing'):
                parts.append(word_text)

        cue_text = ''.join(parts).strip()
        if not cue_text:
            return ""

        if cue_speaker:
            return f"<v {self._speaker_label(cue_speaker)}>{cue_text}"
        return cue_text

    def _speaker_label(self, speaker_id: str) -> str:
        """Convert a raw speaker ID (e.g. SPEAKER_00) to a friendly label (e.g. Speaker 1)."""
        try:
            num = int(speaker_id.split('_')[-1])
            return f"Speaker {num + 1}"
        except (ValueError, IndexError):
            return speaker_id

    def _calculate_reading_time(self, text: str) -> float:
        """Calculate reading time for text based on ~200 words per minute.

        Args:
            text: The text to calculate reading time for

        Returns:
            Reading time in seconds
        """
        words = text.split()
        words_per_minute = 200
        reading_time = (len(words) / words_per_minute) * 60
        # Minimum of 2 seconds, maximum of 8 seconds
        return max(2.0, min(8.0, reading_time))

    def _group_sentences_for_subtitles(self, sentences: List[Dict], max_chars_per_line: int = 50,
                                       max_lines: int = 2) -> List[List[Dict]]:
        """Group complete sentences into subtitle-friendly chunks.

        Args:
            sentences: List of sentence dictionaries
            max_chars_per_line: Maximum characters per line
            max_lines: Maximum number of lines per subtitle

        Returns:
            List of sentence groups
        """
        groups = []
        current_group = []
        current_length = 0
        max_chars = max_chars_per_line * max_lines

        for sentence in sentences:
            sentence_text = sentence['text'].strip()
            sentence_length = len(sentence_text)

            # Check if we should start a new group
            should_start_new = False

            # Speaker change always starts a new group
            if current_group and sentence.get('speaker_id') != current_group[-1].get('speaker_id'):
                should_start_new = True

            # If adding this sentence would exceed character limit
            elif current_length + sentence_length > max_chars and current_group:
                should_start_new = True

            # If current group already has a long sentence and this is substantial
            elif current_group and current_length > max_chars * 0.7 and sentence_length > 20:
                should_start_new = True

            # If this sentence is very long, give it its own group
            elif sentence_length > max_chars and current_group:
                should_start_new = True

            if should_start_new:
                if current_group:
                    groups.append(current_group)
                current_group = [sentence]
                current_length = sentence_length
            else:
                current_group.append(sentence)
                current_length += sentence_length + 1  # +1 for space

        # Add final group
        if current_group:
            groups.append(current_group)

        return groups

    def _detect_related_content(self, sentences: List[Dict]) -> List[Dict]:
        """Detect quotes, short statements, and related thoughts that should stay together.

        Args:
            sentences: List of sentence dictionaries

        Returns:
            List of processed sentences with related content merged
        """
        processed_sentences = []
        i = 0

        while i < len(sentences):
            sentence = sentences[i]
            sentence_text = sentence['text'].strip()

            # Check for quotes
            if '"' in sentence_text:
                quote_group = [sentence]
                quote_start = sentence_text.count('"') % 2 == 1  # Odd count means quote starts

                if quote_start:
                    # Look for closing quote in subsequent sentences
                    j = i + 1
                    while j < len(sentences) and len(quote_group) < 4:  # Limit quote group size
                        next_sentence = sentences[j]
                        quote_group.append(next_sentence)
                        if '"' in next_sentence['text']:
                            break
                        j += 1

                    # Merge quote group into single sentence
                    if len(quote_group) > 1:
                        combined_text = ' '.join(s['text'].strip() for s in quote_group)
                        combined_sentence = {
                            'text': combined_text,
                            'start': quote_group[0]['start'],
                            'end': quote_group[-1]['end'],
                            'words': []
                        }
                        # Combine word data
                        for s in quote_group:
                            combined_sentence['words'].extend(s.get('words', []))

                        processed_sentences.append(combined_sentence)
                        i = j + 1
                        continue

            processed_sentences.append(sentence)
            i += 1

        return processed_sentences

    def _optimize_subtitle_timing(self, groups: List[List[Dict]]) -> List[Dict]:
        """Optimize timing for subtitle groups to improve readability.

        Intentionally extends display times beyond actual speech duration using
        reading-time calculations. This improves readability but means subtitle
        timestamps will not exactly match when words were spoken — expected behaviour.

        Args:
            groups: List of sentence groups

        Returns:
            List of optimized subtitle segments
        """
        optimized_segments = []

        for i, group in enumerate(groups):
            if not group:
                continue

            # Calculate content metrics
            combined_text = ' '.join(s['text'].strip() for s in group)
            actual_start = min(s['start'] for s in group)
            actual_end = max(s['end'] for s in group)

            # Calculate ideal reading time
            reading_time = self._calculate_reading_time(combined_text)
            speech_duration = actual_end - actual_start

            # Determine optimal timing
            if reading_time > speech_duration:
                # Need more time to read than speech duration
                optimal_start = actual_start
                optimal_end = actual_start + reading_time
            else:
                # Speech is longer than reading time
                optimal_start = actual_start
                optimal_end = actual_end

                # Add small buffer for comfortable reading
                buffer_time = min(1.0, reading_time * 0.2)
                optimal_end += buffer_time

            # Early start for complete thoughts (but not too early)
            if i == 0 or (actual_start - optimized_segments[-1]['end']) > 3.0:
                # Allow subtitle to start up to 1 second early for complete thoughts
                early_start_buffer = min(1.0, (actual_start - (optimized_segments[-1]['end'] if optimized_segments else 0)))
                if early_start_buffer > 0.5:
                    optimal_start = max(actual_start - early_start_buffer,
                                      optimized_segments[-1]['end'] + 0.5 if optimized_segments else 0)

            # Prevent overlapping with previous subtitle
            if optimized_segments:
                prev_end = optimized_segments[-1]['end']
                if optimal_start < prev_end + 0.2:
                    optimal_start = prev_end + 0.2

            # Ensure minimum gap between subtitles
            if optimized_segments:
                min_gap = 0.2
                if optimal_start - optimized_segments[-1]['end'] < min_gap:
                    optimal_start = optimized_segments[-1]['end'] + min_gap

            # Create optimized segment
            segment = {
                'text': combined_text,
                'start': optimal_start,
                'end': optimal_end,
                'word_count': len(combined_text.split()),
                'words': [w for s in group for w in s.get('words', [])]
            }

            optimized_segments.append(segment)

        return optimized_segments

    def _create_subtitle_segments(self, words: List[Dict], max_duration: float = 6.0,
                                  max_chars_per_line: int = 50, max_lines: int = 2) -> List[Dict]:
        """Create subtitle segments using sentence-first approach for better readability.

        Args:
            words: List of word dictionaries
            max_duration: Maximum duration for a subtitle segment
            max_chars_per_line: Maximum characters per line
            max_lines: Maximum number of lines per subtitle

        Returns:
            List of subtitle segment dictionaries
        """
        if not words:
            return []

        # Step 1: Build complete sentences from words
        sentences = []
        current_sentence = {'text': '', 'start': None, 'end': None, 'words': [], 'speaker_id': None}

        max_chars_per_cue = 100

        for word_data in words:
            word_type = word_data.get('type', 'word')
            word = word_data.get('text', '')
            start = word_data.get('start', 0)
            end = word_data.get('end', 0)

            if current_sentence['start'] is None:
                current_sentence['start'] = start

            # Add word to current sentence
            if word_type == 'word':
                is_standalone_punct = len(word.strip()) >= 1 and all(c in '.,!?;:' for c in word.strip())
                # If this is a standalone punctuation token and the current sentence has no real word
                # content yet (e.g. after a char-cap flush), attach it to the previous sentence instead.
                if is_standalone_punct and not current_sentence['text'].strip() and sentences:
                    sentences[-1]['text'] += word
                    sentences[-1]['end'] = end
                    sentences[-1]['words'].append(word_data)
                else:
                    # Remove trailing space before standalone punctuation (e.g. "Instinctive . " → "Instinctive. ").
                    if is_standalone_punct and current_sentence['text'].endswith(' '):
                        current_sentence['text'] = current_sentence['text'].rstrip(' ')
                        # Also remove the trailing spacing word entry if present
                        if current_sentence['words'] and current_sentence['words'][-1].get('type') == 'spacing':
                            current_sentence['words'].pop()
                    current_sentence['text'] += word
                    current_sentence['end'] = end
                    current_sentence['words'].append(word_data)
                    if current_sentence['speaker_id'] is None and word_data.get('speaker_id'):
                        current_sentence['speaker_id'] = word_data['speaker_id']

                    # Flush at sentence boundary or character cap (last word always completes).
                    # Guard: don't flush if the only accumulated text is punctuation (standalone period token etc.)
                    accumulated = current_sentence['text'].strip()
                    if (is_sentence_end(word) or len(accumulated) >= max_chars_per_cue) and accumulated.strip('.,!?;: '):
                        if current_sentence['text'].strip():
                            sentences.append(current_sentence)
                        current_sentence = {'text': '', 'start': None, 'end': None, 'words': [], 'speaker_id': None}

            elif word_type == 'spacing':
                current_sentence['text'] += word
                current_sentence['end'] = end
                current_sentence['words'].append(word_data)

        # Add final sentence if exists
        if current_sentence['text'].strip():
            sentences.append(current_sentence)

        # Step 2: Handle quotes and related content
        sentences = self._detect_related_content(sentences)

        # Step 3: Group sentences into subtitle-friendly chunks
        groups = self._group_sentences_for_subtitles(sentences, max_chars_per_line, max_lines)

        # Step 4: Optimize timing for better readability
        segments = self._optimize_subtitle_timing(groups)

        return segments

    def _seconds_to_srt_time(self, seconds: float) -> str:
        """Convert seconds to SRT time format.

        Args:
            seconds: Time in seconds

        Returns:
            Formatted SRT timestamp (HH:MM:SS,mmm)
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)

        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    def _seconds_to_vtt_time(self, seconds: float) -> str:
        """Convert seconds to WebVTT time format.

        Args:
            seconds: Time in seconds

        Returns:
            Formatted WebVTT timestamp (HH:MM:SS.mmm)
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)

        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
