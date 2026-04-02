"""Manages sequential chunk processing for ONNX inference."""

from pathlib import Path
from typing import List, Dict, Optional


class ChunkProcessor:
    """Manages sequential chunk processing to keep ONNX RAM usage bounded."""

    def process_chunks_sequentially(self, transcriber, chunks: List[Path],
                                    progress_callback=None) -> List[Optional[Dict]]:
        """Process chunks one at a time to avoid concurrent ONNX inference.

        Running multiple ONNX sessions in parallel multiplies RAM usage by the
        number of concurrent chunks and can cause system-wide memory pressure.
        Sequential processing keeps peak memory to a single chunk at a time.
        """
        results = []
        for i, chunk_path in enumerate(chunks):
            result = transcriber.transcribe_chunk(chunk_path)
            results.append(result)
            if progress_callback:
                progress_callback(i + 1, len(chunks))
        return results
