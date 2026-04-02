"""
JSON exporter module for audio transcriptions.

This module provides the JSONExporter class for exporting transcriptions
to JSON format.
"""

import json
import numpy as np
from pathlib import Path
from typing import Dict


class _NumpySafeEncoder(json.JSONEncoder):
    """Converts numpy scalar types to native Python types for JSON serialization."""
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


class JSONExporter:
    """Handles exporting transcriptions to JSON format."""

    def __init__(self):
        """Initialize the JSONExporter."""
        pass

    def save_as_json(self, transcription: Dict, output_path: Path) -> None:
        """Save transcription as JSON file.

        Args:
            transcription: The transcription data dictionary
            output_path: Path where the JSON file will be saved
        """
        cleaned = self._round_timestamps(transcription)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(cleaned, f, indent=2, ensure_ascii=False, cls=_NumpySafeEncoder)

    def _round_timestamps(self, transcription: Dict) -> Dict:
        """Return a copy of transcription with all word timestamps rounded to 3 decimal places."""
        import copy
        result = copy.copy(transcription)
        if result.get('words'):
            rounded_words = []
            for word in result['words']:
                w = word.copy()
                if 'start' in w:
                    w['start'] = round(float(w['start']), 3)
                if 'end' in w:
                    w['end'] = round(float(w['end']), 3)
                rounded_words.append(w)
            result['words'] = rounded_words
        return result
