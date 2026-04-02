"""
Simple logger utility for the Parakeet Batch Transcriber.

This module provides a global logger that writes to log.txt in the same
directory as the executable, starting from when the application launches.
"""

import sys
from pathlib import Path
from datetime import datetime


class GlobalLogger:
    """Global logger that writes to log.txt next to the executable."""

    def __init__(self):
        """Initialize the logger and determine log file path."""
        # Determine log file location
        if getattr(sys, 'frozen', False):
            # Running as compiled executable
            exe_dir = Path(sys.executable).parent
            self.log_file = exe_dir / "log.txt"
        else:
            # Running as script - use project root
            # logger.py is in utils/ (one level below project root)
            self.log_file = Path(__file__).resolve().parent.parent / "log.txt"

        self.enabled = True
        self.debug_enabled = False  # Set to True to write [DEBUG] entries to log
        self._initialize_log_file()

    def _initialize_log_file(self):
        """Initialize the log file with session header."""
        try:
            # Ensure parent directory exists
            self.log_file.parent.mkdir(parents=True, exist_ok=True)

            # Write session header
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(f"\n{'='*70}\n")
                f.write(f"Application started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Log file: {self.log_file.resolve()}\n")
                f.write(f"{'='*70}\n")

            return True

        except PermissionError:
            # Can't write to log file - disable logging
            self.enabled = False
            return False

        except Exception:
            # Any other error - disable logging
            self.enabled = False
            return False

    def log(self, message: str):
        """Write a message to the log file.

        Args:
            message: The message to log
        """
        if not self.enabled:
            return

        try:
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(f"[{timestamp}] {message}\n")
        except Exception:
            # Silently fail - don't disrupt the application
            pass

    def debug(self, message: str):
        """Write a debug message to the log file (only when debug_enabled is True).

        Args:
            message: The message to log
        """
        if not self.enabled or not self.debug_enabled:
            return
        try:
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(f"[{timestamp}] [DEBUG] {message}\n")
        except Exception:
            pass

    def log_session_start(self, input_dir: str = None, output_dir: str = None):
        """Log the start of a transcription session.

        Args:
            input_dir: Input directory path
            output_dir: Output directory path
        """
        if not self.enabled:
            return

        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(f"\n{'='*50}\n")
                f.write(f"Transcription session started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                if input_dir:
                    f.write(f"Input directory: {input_dir}\n")
                if output_dir:
                    f.write(f"Output directory: {output_dir}\n")
                f.write(f"{'='*50}\n")
        except Exception:
            pass

    def get_log_path(self) -> str:
        """Get the log file path as a string.

        Returns:
            Absolute path to the log file
        """
        return str(self.log_file.resolve())


# Global logger instance
_global_logger = None


def get_logger() -> GlobalLogger:
    """Get the global logger instance (singleton pattern).

    Returns:
        GlobalLogger instance
    """
    global _global_logger
    if _global_logger is None:
        _global_logger = GlobalLogger()
    return _global_logger


def log(message: str):
    """Convenience function to log a message.

    Args:
        message: The message to log
    """
    get_logger().log(message)
