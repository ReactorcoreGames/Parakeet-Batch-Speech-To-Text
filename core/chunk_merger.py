"""Chunk merging logic for Parakeet Batch Transcriber.

Handles intelligent overlap detection and removal when stitching together
multiple transcription chunks from a long audio file.
"""

from typing import Dict, List, Optional


def merge_chunk_results(chunk_results: List[Dict], source_filename: str, chunking_settings: Dict) -> Optional[Dict]:
    """Merge multiple chunk results with intelligent overlap detection and removal.

    Args:
        chunk_results: List of per-chunk transcription dicts
        source_filename: Original audio filename for the merged result
        chunking_settings: Dict with 'chunk_duration_seconds' and 'chunk_overlap_seconds'

    Returns:
        Merged transcription dict, or None if chunk_results is empty
    """
    if not chunk_results:
        return None

    if len(chunk_results) == 1:
        result = chunk_results[0].copy()
        result['source_filename'] = source_filename
        return result

    merged_words = []
    chunk_duration = chunking_settings['chunk_duration_seconds']
    overlap_duration = chunking_settings['chunk_overlap_seconds']

    for i, chunk in enumerate(chunk_results):
        chunk_words = chunk.get('words', [])
        if not chunk_words:
            continue

        if i == 0:
            merged_words.extend(_adjust_chunk_timestamps(chunk_words, i, chunk_duration, overlap_duration))
        else:
            cleaned_words = _remove_overlap_from_chunk(
                chunk_words, merged_words, i, chunk_duration, overlap_duration
            )
            merged_words.extend(cleaned_words)

    merged_text = _generate_text_from_words(merged_words)
    first_chunk = chunk_results[0]

    return {
        'text': merged_text,
        'words': merged_words,
        'source_filename': source_filename
    }


def _adjust_chunk_timestamps(words: List[Dict], chunk_index: int, chunk_duration: int, overlap_duration: int) -> List[Dict]:
    """Adjust timestamps for a chunk based on its position in the sequence."""
    if chunk_index == 0:
        return [word.copy() for word in words]

    chunk_start_offset = chunk_index * (chunk_duration - overlap_duration)
    adjusted_words = []
    for word in words:
        adjusted_word = word.copy()
        if 'start' in word:
            adjusted_word['start'] = word['start'] + chunk_start_offset
        if 'end' in word:
            adjusted_word['end'] = word['end'] + chunk_start_offset
        adjusted_words.append(adjusted_word)

    return adjusted_words


def _remove_overlap_from_chunk(current_chunk_words: List[Dict], merged_words: List[Dict],
                                chunk_index: int, chunk_duration: int, overlap_duration: int) -> List[Dict]:
    """Remove overlapping content from the current chunk."""
    if not merged_words or not current_chunk_words:
        return _adjust_chunk_timestamps(current_chunk_words, chunk_index, chunk_duration, overlap_duration)

    chunk_start_offset = chunk_index * (chunk_duration - overlap_duration)
    overlap_start_time = chunk_start_offset
    overlap_end_time = chunk_start_offset + overlap_duration

    overlap_words_from_merged = [
        w for w in merged_words
        if w.get('start', 0) >= overlap_start_time - 5 and w.get('start', 0) <= overlap_end_time + 5
    ]

    adjusted_current_words = _adjust_chunk_timestamps(current_chunk_words, chunk_index, chunk_duration, overlap_duration)
    overlap_cutoff_index = _find_overlap_cutoff(overlap_words_from_merged, adjusted_current_words, overlap_end_time)

    return adjusted_current_words[overlap_cutoff_index:]


def _find_overlap_cutoff(previous_words: List[Dict], current_words: List[Dict], overlap_end_time: float) -> int:
    """Find where to cut off overlapping content using text matching and word completeness."""
    if not previous_words or not current_words:
        return 0

    max_match_length = 0
    best_cutoff = 0

    for start_idx in range(min(50, len(current_words))):
        current_word = current_words[start_idx]
        if current_word.get('type') != 'word':
            continue
        current_text = current_word.get('text', '').strip().lower()

        for prev_idx in range(len(previous_words) - 1, -1, -1):
            prev_word = previous_words[prev_idx]
            if prev_word.get('type') != 'word':
                continue
            prev_text = prev_word.get('text', '').strip().lower()

            if current_text == prev_text:
                match_length = _count_matching_sequence(
                    previous_words[prev_idx:], current_words[start_idx:]
                )
                if match_length > max_match_length and match_length >= 3:
                    candidate_cutoff = _advance_past_n_words(current_words, start_idx, match_length)
                    # Only accept this cut point if it falls within or after the overlap zone.
                    # Rejecting early matches prevents a repeated short phrase before the overlap
                    # from being mistaken for the real overlap boundary, which would leave a full
                    # duplicate run of words in the output.
                    if candidate_cutoff < len(current_words):
                        cutoff_word_time = current_words[candidate_cutoff].get('start', 0)
                    else:
                        cutoff_word_time = overlap_end_time  # past end of list — valid
                    if cutoff_word_time >= overlap_end_time - 5:
                        max_match_length = match_length
                        best_cutoff = candidate_cutoff

    if max_match_length >= 3:
        return _refine_cutoff_for_word_completeness(previous_words, current_words, best_cutoff)
    else:
        for i, word in enumerate(current_words):
            if word.get('start', 0) > overlap_end_time:
                return i
        # Fallback: no text match and no word starts after the expected overlap window.
        # Skip ~10% of the chunk as a conservative guess — small enough to avoid
        # significant data loss, large enough to advance past any repeated header tokens.
        return max(1, len(current_words) // 10)


def _refine_cutoff_for_word_completeness(previous_words: List[Dict], current_words: List[Dict], initial_cutoff: int) -> int:
    """Refine the cutoff point to ensure we don't cut words mid-way."""
    if initial_cutoff <= 0:
        return initial_cutoff

    search_range = 5

    for offset in range(-search_range, search_range + 1):
        check_idx = initial_cutoff + offset
        if check_idx < 0 or check_idx >= len(current_words):
            continue
        current_word = current_words[check_idx]
        if current_word.get('type') != 'word':
            continue
        current_text = current_word.get('text', '').strip()

        if _is_word_truncated(current_text):
            complete_word = _find_complete_word_in_previous(current_text, previous_words)
            if complete_word:
                return check_idx + 1
            complete_word_idx = _find_complete_word_in_current(current_text, current_words, check_idx)
            if complete_word_idx is not None:
                return complete_word_idx

    if len(previous_words) > 0:
        last_prev_word = previous_words[-1]
        if (last_prev_word.get('type') == 'word' and
                _is_word_truncated(last_prev_word.get('text', '').strip())):
            complete_word_idx = _find_complete_word_in_current(
                last_prev_word.get('text', '').strip(), current_words, 0
            )
            if complete_word_idx is not None:
                return complete_word_idx

    return initial_cutoff


def _is_word_truncated(word_text: str) -> bool:
    """Check if a word appears to be truncated."""
    if not word_text:
        return False
    truncation_indicators = ['-', '–', '—', '_']
    if word_text.endswith(tuple(truncation_indicators)):
        return True
    common_short_words = {'a', 'an', 'i', 'is', 'it', 'to', 'in', 'on', 'at', 'of', 'or', 'up',
                           'we', 'me', 'my', 'so', 'no', 'go', 'do', 'be', 'he', 'hi', 'if', 'as'}
    if len(word_text) <= 2 and word_text.lower() not in common_short_words:
        return True
    if len(word_text) <= 3:
        vowels = 'aeiou'
        if not any(v in word_text.lower() for v in vowels) and word_text.lower() not in common_short_words:
            return True
    return False


def _find_complete_word_in_previous(truncated_text: str, previous_words: List[Dict]) -> Optional[str]:
    """Find complete version of truncated word in previous chunk."""
    if not truncated_text:
        return None
    clean_truncated = truncated_text.rstrip('-–—_').lower()
    for word in reversed(previous_words):
        if word.get('type') != 'word':
            continue
        word_text = word.get('text', '').strip().lower()
        if (word_text.startswith(clean_truncated) and
                len(word_text) > len(clean_truncated) and
                not _is_word_truncated(word_text)):
            return word.get('text', '').strip()
    return None


def _find_complete_word_in_current(truncated_text: str, current_words: List[Dict], start_idx: int) -> Optional[int]:
    """Find complete version of truncated word in current chunk."""
    if not truncated_text:
        return None
    clean_truncated = truncated_text.rstrip('-–—_').lower()
    for i in range(start_idx, min(start_idx + 10, len(current_words))):
        word = current_words[i]
        if word.get('type') != 'word':
            continue
        word_text = word.get('text', '').strip().lower()
        if (word_text.startswith(clean_truncated) and
                len(word_text) > len(clean_truncated) and
                not _is_word_truncated(word_text)):
            return i
    return None


def _advance_past_n_words(words: List[Dict], start_idx: int, n: int) -> int:
    """Return the raw index after skipping n word-type tokens starting from start_idx."""
    count = 0
    i = start_idx
    while i < len(words) and count < n:
        if words[i].get('type') == 'word':
            count += 1
        i += 1
    return i


def _count_matching_sequence(words1: List[Dict], words2: List[Dict]) -> int:
    """Count how many consecutive words match between two sequences, skipping non-word tokens."""
    count = 0
    max_words = 20
    idx1, idx2 = 0, 0

    while idx1 < len(words1) and idx2 < len(words2) and count < max_words:
        # Advance past non-word tokens in both lists
        while idx1 < len(words1) and words1[idx1].get('type') != 'word':
            idx1 += 1
        while idx2 < len(words2) and words2[idx2].get('type') != 'word':
            idx2 += 1

        if idx1 >= len(words1) or idx2 >= len(words2):
            break

        text1 = words1[idx1].get('text', '').strip().lower()
        text2 = words2[idx2].get('text', '').strip().lower()
        if text1 == text2:
            count += 1
            idx1 += 1
            idx2 += 1
        else:
            break

    return count


def _generate_text_from_words(words: List[Dict]) -> str:
    """Generate clean text from word list."""
    text_parts = []
    for word in words:
        if word.get('type') in ('word', 'spacing'):
            text_parts.append(word.get('text', ''))
    return ''.join(text_parts)
