"""Shared utilities for all exporter modules.

Provides common text-building helpers and sentence boundary detection
used by TextExporter, SubtitleExporter, and any future exporters.
"""

from typing import Dict, List


def build_text_from_words(words: List[Dict]) -> str:
    """Reconstruct plain text from a word list, respecting spacing tokens.

    Args:
        words: List of word dicts with 'text' and 'type' fields

    Returns:
        Concatenated text string
    """
    return ''.join(w.get('text', '') for w in words
                   if w.get('type') in ('word', 'spacing'))


def is_sentence_end(text: str) -> bool:
    """Check if text ends with a sentence boundary, handling abbreviations.

    Args:
        text: The text to check (typically a single word token)

    Returns:
        True if the text ends with a sentence boundary, False otherwise
    """
    if not text.strip():
        return False

    # Common abbreviations that shouldn't end sentences
    abbreviations = {
        'Mr.', 'Mrs.', 'Ms.', 'Dr.', 'Prof.', 'Sr.', 'Jr.', 'Lt.', 'Sgt.', 'Capt.',
        'Col.', 'Gen.', 'Adm.', 'Rev.', 'Hon.', 'Pres.', 'Gov.', 'Sen.', 'Rep.',
        'St.', 'Ave.', 'Blvd.', 'Rd.', 'Ct.', 'Pl.', 'Sq.', 'Ter.', 'Ln.',
        'Inc.', 'Corp.', 'Ltd.', 'LLC', 'Co.', 'Bros.', 'Dept.', 'Univ.',
        'Vol.', 'No.', 'vs.', 'etc.', 'i.e.', 'e.g.', 'cf.', 'al.', 'et.',
        'A.M.', 'P.M.', 'a.m.', 'p.m.', 'AM', 'PM', 'U.S.', 'U.K.', 'U.N.',
        'Jan.', 'Feb.', 'Mar.', 'Apr.', 'Jun.', 'Jul.', 'Aug.', 'Sep.', 'Sept.',
        'Oct.', 'Nov.', 'Dec.', 'Mon.', 'Tue.', 'Wed.', 'Thu.', 'Fri.', 'Sat.', 'Sun.'
    }

    text = text.strip()

    # Check if it ends with sentence punctuation
    if not text or text[-1] not in '.!?':
        return False

    # For exclamation and question marks, always treat as sentence end
    if text[-1] in '!?':
        return True

    # For periods, check if it's part of an abbreviation
    if text[-1] == '.':
        words = text.split()
        if words:
            last_word = words[-1]

            # Check if last word is a known abbreviation
            if last_word in abbreviations:
                return False

            # Check for single letter with period (e.g., "A.")
            if len(last_word) == 2 and last_word[0].isupper() and last_word[1] == '.':
                return False

            # Check for initials pattern (e.g., "J.R.R.")
            if len(last_word) >= 2 and all(c.isupper() or c == '.' for c in last_word):
                return False

            # Check for number with period (e.g., "1.")
            if len(last_word) >= 2 and last_word[:-1].isdigit() and last_word[-1] == '.':
                return False

    return True
