"""Token processing utilities for Parakeet subword tokens.

Handles merging of BPE subword fragments into whole words, punctuation
splitting, and spacing token insertion.
"""

from typing import Dict, List


def merge_subword_tokens(transcription: Dict) -> Dict:
    """Merge Parakeet BPE subword fragments into whole words.

    Parakeet TDT outputs SentencePiece tokens.  Tokens that begin a new word
    carry a leading space (after ▁→' ' normalisation); continuation fragments
    do not.  This function groups fragments into whole words, picks the best
    speaker_id for each group, strips the temporary '_is_word_start' flag, and
    then runs _normalize_tokens to split trailing punctuation.

    Speaker assignment per merged word:
      - majority vote among fragments that have a non-None speaker_id
      - if all are None, speaker_id stays None

    Args:
        transcription: Transcription dict whose 'words' list contains raw
                       subword fragments (possibly with '_is_word_start' flags).

    Returns:
        Transcription dict with whole-word entries and updated 'text'.
    """
    words = transcription.get('words', [])
    if not words:
        return transcription

    merged: List[Dict] = []
    group: List[Dict] = []  # current group of fragments forming one word

    def _flush_group(group: List[Dict]) -> None:
        if not group:
            return
        # Concatenate text, stripping the leading space from the first fragment
        # (boundary marker — no longer needed once the word is whole).
        combined_text = ''.join(w['text'].lstrip(' ') if idx == 0 else w['text']
                                for idx, w in enumerate(group))
        # Span: earliest start, latest end
        start = group[0]['start']
        end = group[-1]['end']
        # Speaker majority vote
        speaker_counts: Dict[str, int] = {}
        for w in group:
            sid = w.get('speaker_id')
            if sid is not None:
                speaker_counts[sid] = speaker_counts.get(sid, 0) + 1
        speaker_id = max(speaker_counts, key=speaker_counts.__getitem__) if speaker_counts else None
        merged.append({
            'text': combined_text,
            'start': start,
            'end': end,
            'type': group[0].get('type', 'word'),
            'speaker_id': speaker_id,
        })

    for entry in words:
        if entry.get('type') != 'word':
            # Non-word entries (spacing) — flush current group first
            _flush_group(group)
            group = []
            # Strip the transient boundary flag set by transcribe_chunk(); not part of the words[] contract
            clean = {k: v for k, v in entry.items() if k != '_is_word_start'}
            merged.append(clean)
            continue

        is_start = entry.get('_is_word_start', True)
        if is_start and group:
            _flush_group(group)
            group = []
        group.append(entry)

    _flush_group(group)  # flush the final group

    # Now run _normalize_tokens to split trailing punctuation from whole words
    merged = _normalize_tokens(merged)

    # Insert spacing tokens between adjacent words (not before punctuation).
    # Spacing inherits speaker_id from the preceding word, matching the standard transcription format.
    spaced: List[Dict] = []
    for i, entry in enumerate(merged):
        spaced.append(entry)
        if i + 1 < len(merged):
            nxt = merged[i + 1]
            if (entry.get('type') == 'word'
                    and nxt.get('type') == 'word'
                    and not _is_punctuation(nxt['text'])):
                spaced.append({
                    'text': ' ',
                    'start': entry['end'],
                    'end': nxt['start'],
                    'type': 'spacing',
                    'speaker_id': entry.get('speaker_id'),
                })
    merged = spaced

    # Rebuild the top-level text from the merged word list
    text = ''.join(w.get('text', '') for w in merged if w.get('type') in ('word', 'spacing'))

    result = transcription.copy()
    result['words'] = merged
    result['text'] = text
    return result


def _normalize_tokens(words_list: List[Dict]) -> List[Dict]:
    """Split punctuation-attached tokens so sentence boundary detection works correctly.

    e.g. 'Hello,' → ['Hello', ',']
    Timestamp of the trailing punctuation token matches the parent word's end time.

    Args:
        words_list: Raw word list from onnx-asr

    Returns:
        Normalized word list with punctuation split off as separate entries
    """
    # PUNCT_CHARS: chars that can be fused to a word token by the model and need splitting.
    # Intentionally narrower than _is_punctuation's set — quotes, parens, and dashes are
    # never fused by the tokenizer, so they don't need splitting here.
    PUNCT_CHARS = set('.,!?;:')
    result = []
    for entry in words_list:
        if entry.get('type') != 'word':
            result.append(entry)
            continue
        text = entry.get('text', '')
        if len(text) > 1 and text[-1] in PUNCT_CHARS and text[-2].isalpha():
            # Split: word + punctuation
            word_entry = entry.copy()
            word_entry['text'] = text[:-1]
            punct_entry = {
                'text': text[-1],
                'start': entry['end'],
                'end': entry['end'],
                'type': 'word',
                'speaker_id': entry.get('speaker_id')
            }
            result.append(word_entry)
            result.append(punct_entry)
        else:
            result.append(entry)
    return result


def _is_punctuation(text: str) -> bool:
    """Return True if text is a punctuation token that attaches to the preceding word (no space before it).

    Broader than PUNCT_CHARS in _normalize_tokens: includes quotes, close-paren, and dash
    because these can appear as standalone tokens that need no leading space, even though
    the tokenizer never fuses them to a preceding word.
    """
    return bool(text) and all(c in '.,!?;:\'")-' for c in text)
