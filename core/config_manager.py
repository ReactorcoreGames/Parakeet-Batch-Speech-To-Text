"""
Configuration management for the Parakeet Batch Transcriber.

This module provides the ConfigManager class which handles reading, writing,
and validating configuration settings for the application.
"""

import configparser
from pathlib import Path
from typing import Dict, Any, Optional


class ConfigManager:
    """Manages application configuration with validation and defaults."""

    # Default configuration values
    DEFAULTS = {
        'PARAKEET': {
            'execution_provider': 'auto',
            'language_code': 'auto',
            'diarize': 'true',
            'num_speakers': '1',
            'speaker_sensitivity': 'low',
            'cluster_method': 'ahc',
            'output_include_vtt': 'true',
            'output_include_srt': 'true',
            'output_include_json': 'true',
            'output_include_txt_timestamped': 'true',
            'output_include_txt_plain': 'true',
            'notime_paragraph_break_sentences': '4',
            'notime_add_speaker_prefix': 'true',
            'notime_use_markdown': 'true',
            'txt_max_chars_per_line': '80',
            'txt_max_time_gap_seconds': '8'
        },
        'CHUNKING': {
            'enable_chunking': 'true',
            'chunk_duration_seconds': '900',
            'chunk_overlap_seconds': '15'
        },
        'PREPROCESSING': {
            'vocal_enhancement': 'false',
            'vocal_enhancement_margin': '3.0',
        },
        'GUI': {
            'remember_folders': 'true',
            'last_input_folder': '',
            'last_output_folder': '',
            'window_width': '800',
            'window_height': '750',
            'window_position_x': '',
            'window_position_y': '',
            'window_maximized': 'false'
        }
    }

    def __init__(self, config_path: str = "config.ini"):
        """Initialize the ConfigManager.

        Args:
            config_path: Path to the configuration file
        """
        self.config_path = Path(config_path)
        self.config = configparser.ConfigParser()

        # Ensure config exists
        if not self.config_path.exists():
            self.create_default_config()

        # Load config
        self.load_config()

    def load_config(self):
        """Load configuration from file."""
        self.config.read(self.config_path)

    def save_config(self):
        """Save current configuration to file while preserving comments.

        This method reads the existing config file, updates only the changed values,
        and preserves all comments and formatting.
        """
        if not self.config_path.exists():
            # If file doesn't exist, create it with full comments
            self.create_default_config()
            return

        # Read the existing file line by line
        with open(self.config_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # Track current section
        current_section = None

        # Process each line
        updated_lines = []
        for line in lines:
            stripped = line.strip()

            # Track section headers
            if stripped.startswith('[') and stripped.endswith(']'):
                current_section = stripped[1:-1]
                updated_lines.append(line)
            # Skip comment lines and empty lines - preserve as-is
            elif stripped.startswith('#') or not stripped:
                updated_lines.append(line)
            # This is a setting line
            elif '=' in stripped and current_section:
                # Extract the option name (before the =)
                option_name = stripped.split('=')[0].strip()

                # Check if this option exists in our config
                if self.config.has_section(current_section) and self.config.has_option(current_section, option_name):
                    # Get the new value
                    new_value = self.config.get(current_section, option_name)
                    # Preserve the original line's indentation and formatting
                    # by replacing only the value part
                    if '=' in line:
                        # Find the position of = to preserve indentation
                        eq_pos = line.index('=')
                        # Reconstruct the line with new value
                        updated_line = line[:eq_pos] + f"= {new_value}\n"
                        updated_lines.append(updated_line)
                    else:
                        updated_lines.append(line)
                else:
                    # Option not in current config, keep original line
                    updated_lines.append(line)
            else:
                # Unknown line format, preserve it
                updated_lines.append(line)

        # Detect which sections are already present in the file
        sections_in_file = {
            line.strip()[1:-1]
            for line in lines
            if line.strip().startswith('[') and line.strip().endswith(']')
        }

        # Write the updated content back, then append any new sections
        with open(self.config_path, 'w', encoding='utf-8') as f:
            f.writelines(updated_lines)
            # Append sections present in self.config but absent from the original file
            for section in self.config.sections():
                if section not in sections_in_file:
                    f.write(f"\n[{section}]\n")
                    for key, val in self.config.items(section):
                        f.write(f"{key} = {val}\n")

    def create_default_config(self):
        """Create default configuration file with comprehensive comments."""
        with open(self.config_path, 'w', encoding='utf-8') as f:
            f.write("# Parakeet Batch Transcriber Configuration\n")
            f.write("# Fully offline speech-to-text using the Parakeet V3 model.\n\n")

            # PARAKEET Section
            f.write("[PARAKEET]\n")
            f.write("# GPU acceleration provider\n")
            f.write("# Options: auto (recommended), cuda (NVIDIA), directml (AMD/Intel), cpu\n")
            f.write("execution_provider = auto\n\n")

            f.write("# Language code for transcription\n")
            f.write("# Use 'auto' for automatic detection, or an ISO code: en, de, fr, es, it, pt, nl, pl, etc.\n")
            f.write("# Parakeet V3 supports 25 European languages.\n")
            f.write("language_code = auto\n\n")

            f.write("# Whether to identify different speakers (speaker diarization)\n")
            f.write("# Downloads ~150 MB of speaker models on first use when enabled.\n")
            f.write("# Options: true, false\n")
            f.write("diarize = true\n\n")

            f.write("# Number of speakers to expect\n")
            f.write("# Options: 1, 2, 3, ... or auto (not recommended — tends to over-split)\n")
            f.write("# Default: 1. Set to the actual count for best results.\n")
            f.write("num_speakers = 1\n\n")

            f.write("# Speaker clustering sensitivity\n")
            f.write("# For AHC (default): low = 0.85 threshold (conservative — best starting point)\n")
            f.write("#   medium = 0.70, high = 0.50. Higher value = fewer, more confident splits.\n")
            f.write("# For SC: same directional meaning but different numeric range.\n")
            f.write("# Options: low, medium, high\n")
            f.write("speaker_sensitivity = low\n\n")

            f.write("# Speaker clustering method\n")
            f.write("# ahc = Agglomerative Hierarchical Clustering (default — works well when speaker count\n")
            f.write("#       is unknown or set to a specific number; prevents over-splitting)\n")
            f.write("# sc  = Spectral Clustering (better only when you know the exact speaker count AND\n")
            f.write("#       provide it in num_speakers; with auto/unknown count it over-splits badly)\n")
            f.write("cluster_method = ahc\n\n")

            f.write("# Output format toggles — set false to skip formats you don't need\n")
            f.write("output_include_vtt = true\n")
            f.write("output_include_srt = true\n")
            f.write("output_include_json = true\n")
            f.write("output_include_txt_timestamped = true\n")
            f.write("output_include_txt_plain = true\n\n")

            f.write("# Plain text formatting options\n")
            f.write("# Number of lines per paragraph in plain text (notime) output\n")
            f.write("# Each line is one sentence, or a time/char-based break if punctuation is absent.\n")
            f.write("notime_paragraph_break_sentences = 4\n\n")

            f.write("# Add 'Speaker 1:' prefix to paragraphs (only when diarize = true)\n")
            f.write("# Options: true, false\n")
            f.write("notime_add_speaker_prefix = true\n\n")

            f.write("# Use markdown headers for speaker sections\n")
            f.write("# Options: true, false\n")
            f.write("notime_use_markdown = true\n\n")

            f.write("# Sentence-flush thresholds (apply to both timestamped and plain text output)\n")
            f.write("# When Parakeet omits punctuation, a line is force-flushed once it reaches\n")
            f.write("# txt_max_chars_per_line characters OR txt_max_time_gap_seconds of audio — whichever comes first.\n")
            f.write("# Increase to allow longer unpunctuated runs; decrease for denser timestamps.\n")
            f.write("txt_max_chars_per_line = 80\n")
            f.write("txt_max_time_gap_seconds = 8\n\n")

            # CHUNKING Section
            f.write("[CHUNKING]\n")
            f.write("# Whether to split long audio files into chunks for reliable processing\n")
            f.write("# Options: true, false\n")
            f.write("enable_chunking = true\n\n")

            f.write("# Duration of each chunk in seconds\n")
            f.write("# Options: 300 (5 min), 600 (10 min), 900 (15 min), 1200 (20 min), 1800 (30 min)\n")
            f.write("chunk_duration_seconds = 900\n\n")

            f.write("# Overlap between chunks in seconds — prevents word loss at boundaries\n")
            f.write("# Recommended: 10-30 seconds\n")
            f.write("chunk_overlap_seconds = 15\n\n")

            # PREPROCESSING Section
            f.write("[PREPROCESSING]\n")
            f.write("# Apply HPSS vocal enhancement before transcription\n")
            f.write("# Helps recover lyrics buried in music by separating harmonic (vocal/melodic)\n")
            f.write("# content from percussive (drums, bass) content. Disabled by default.\n")
            f.write("# Options: true, false\n")
            f.write("vocal_enhancement = false\n\n")
            f.write("# Separation strength (margin passed to HPSS)\n")
            f.write("# Lower = more aggressive (more music removed, possible vocal artefacts)\n")
            f.write("# Higher = gentler (less music removed, cleaner vocals)\n")
            f.write("# Recommended range: 1.5 (aggressive) to 5.0 (gentle). Default: 3.0 (balanced)\n")
            f.write("vocal_enhancement_margin = 3.0\n\n")

            # GUI Section
            f.write("[GUI]\n")
            f.write("# Whether to remember the last used folders between sessions\n")
            f.write("# Options: true, false\n")
            f.write("remember_folders = true\n\n")

            f.write("# Last used input folder (automatically saved — do not edit manually)\n")
            f.write("last_input_folder = \n\n")

            f.write("# Last used output folder (automatically saved — do not edit manually)\n")
            f.write("last_output_folder = \n\n")

            f.write("# Window size and position (automatically saved — do not edit manually)\n")
            f.write("window_width = 800\n")
            f.write("window_height = 750\n")
            f.write("window_position_x = \n")
            f.write("window_position_y = \n")
            f.write("window_maximized = false\n")

    def get(self, section: str, option: str, fallback: Any = None) -> str:
        """Get a configuration value.

        Args:
            section: Configuration section name
            option: Option name within the section
            fallback: Value to return if option doesn't exist

        Returns:
            Configuration value as string
        """
        try:
            return self.config.get(section, option)
        except (configparser.NoSectionError, configparser.NoOptionError):
            if fallback is not None:
                return str(fallback)
            # Try to get from defaults
            if section in self.DEFAULTS and option in self.DEFAULTS[section]:
                return self.DEFAULTS[section][option]
            return fallback

    def getboolean(self, section: str, option: str, fallback: bool = False) -> bool:
        """Get a boolean configuration value.

        Args:
            section: Configuration section name
            option: Option name within the section
            fallback: Value to return if option doesn't exist

        Returns:
            Configuration value as boolean
        """
        try:
            return self.config.getboolean(section, option)
        except (configparser.NoSectionError, configparser.NoOptionError, ValueError):
            return fallback

    def getint(self, section: str, option: str, fallback: int = 0) -> int:
        """Get an integer configuration value.

        Args:
            section: Configuration section name
            option: Option name within the section
            fallback: Value to return if option doesn't exist

        Returns:
            Configuration value as integer
        """
        try:
            return self.config.getint(section, option)
        except (configparser.NoSectionError, configparser.NoOptionError, ValueError):
            return fallback

    def getfloat(self, section: str, option: str, fallback: float = 0.0) -> float:
        """Get a float configuration value.

        Args:
            section: Configuration section name
            option: Option name within the section
            fallback: Value to return if option doesn't exist

        Returns:
            Configuration value as float
        """
        try:
            return self.config.getfloat(section, option)
        except (configparser.NoSectionError, configparser.NoOptionError, ValueError):
            return fallback

    def get_preprocessing_settings(self) -> Dict[str, Any]:
        """Get preprocessing / vocal enhancement settings."""
        return {
            'vocal_enhancement': self.getboolean('PREPROCESSING', 'vocal_enhancement', False),
            'vocal_enhancement_margin': self.getfloat('PREPROCESSING', 'vocal_enhancement_margin', 3.0),
        }

    def set(self, section: str, option: str, value: Any):
        """Set a configuration value.

        Args:
            section: Configuration section name
            option: Option name within the section
            value: Value to set
        """
        if not self.config.has_section(section):
            self.config.add_section(section)
        self.config.set(section, option, str(value))

    def validate_parakeet_settings(self) -> tuple[bool, str]:
        """Validate Parakeet inference settings.

        Returns:
            Tuple of (is_valid, error_message)
        """
        valid_providers = {'auto', 'cuda', 'directml', 'cpu'}
        execution_provider = self.get('PARAKEET', 'execution_provider', 'auto').lower()
        if execution_provider not in valid_providers:
            return False, f"execution_provider must be one of: {', '.join(sorted(valid_providers))}"

        valid_sensitivities = {'low', 'medium', 'high'}
        speaker_sensitivity = self.get('PARAKEET', 'speaker_sensitivity', 'medium').lower()
        if speaker_sensitivity not in valid_sensitivities:
            return False, f"speaker_sensitivity must be one of: {', '.join(sorted(valid_sensitivities))}"

        return True, ""

    def validate_chunking_settings(self) -> tuple[bool, str]:
        """Validate chunking settings are within acceptable ranges.

        Returns:
            Tuple of (is_valid, error_message)
        """
        chunk_duration = self.getint('CHUNKING', 'chunk_duration_seconds', 900)
        chunk_overlap = self.getint('CHUNKING', 'chunk_overlap_seconds', 15)

        if chunk_duration < 60:
            return False, "chunk_duration_seconds must be at least 60 seconds"

        if chunk_duration > 3600:
            return False, "chunk_duration_seconds should not exceed 3600 seconds (1 hour)"

        if chunk_overlap < 10:
            return False, "chunk_overlap_seconds must be at least 10 seconds"

        if chunk_overlap >= chunk_duration:
            return False, "chunk_overlap_seconds must be less than chunk_duration_seconds"

        return True, ""

    def validate_all(self) -> tuple[bool, list[str]]:
        """Validate all configuration settings.

        Returns:
            Tuple of (is_valid, list_of_error_messages)
        """
        errors = []

        is_valid, error_msg = self.validate_parakeet_settings()
        if not is_valid:
            errors.append(error_msg)

        is_valid, error_msg = self.validate_chunking_settings()
        if not is_valid:
            errors.append(error_msg)

        return len(errors) == 0, errors

    def get_gui_settings(self) -> Dict[str, Any]:
        """Get all GUI-related settings.

        Returns:
            Dictionary of GUI settings
        """
        return {
            'remember_folders': self.getboolean('GUI', 'remember_folders', True),
            'last_input_folder': self.get('GUI', 'last_input_folder', ''),
            'last_output_folder': self.get('GUI', 'last_output_folder', ''),
            'window_width': self.getint('GUI', 'window_width', 800),
            'window_height': self.getint('GUI', 'window_height', 750),
            'window_position_x': self.get('GUI', 'window_position_x', ''),
            'window_position_y': self.get('GUI', 'window_position_y', ''),
            'window_maximized': self.getboolean('GUI', 'window_maximized', False)
        }

    def save_gui_settings(self, **kwargs):
        """Save GUI settings to config.

        Args:
            **kwargs: GUI settings to save (last_input_folder, last_output_folder, etc.)
        """
        for key, value in kwargs.items():
            self.set('GUI', key, value)
        self.save_config()

    def get_output_settings(self) -> Dict[str, bool]:
        """Get all output format settings.

        Returns:
            Dictionary of output format flags
        """
        return {
            'vtt': self.getboolean('PARAKEET', 'output_include_vtt', True),
            'srt': self.getboolean('PARAKEET', 'output_include_srt', True),
            'json': self.getboolean('PARAKEET', 'output_include_json', True),
            'txt_timestamped': self.getboolean('PARAKEET', 'output_include_txt_timestamped', True),
            'txt_plain': self.getboolean('PARAKEET', 'output_include_txt_plain', True)
        }

    def get_chunking_settings(self) -> Dict[str, Any]:
        """Get all chunking settings.

        Returns:
            Dictionary of chunking settings
        """
        return {
            'enable_chunking': self.getboolean('CHUNKING', 'enable_chunking', True),
            'chunk_duration_seconds': self.getint('CHUNKING', 'chunk_duration_seconds', 900),
            'chunk_overlap_seconds': self.getint('CHUNKING', 'chunk_overlap_seconds', 15)
        }

    def get_text_formatting_settings(self) -> Dict[str, Any]:
        """Get all text formatting settings.

        Returns:
            Dictionary of text formatting settings
        """
        return {
            'paragraph_break_sentences': self.getint('PARAKEET', 'notime_paragraph_break_sentences', 4),
            'add_speaker_prefix': self.getboolean('PARAKEET', 'notime_add_speaker_prefix', True),
            'use_markdown': self.getboolean('PARAKEET', 'notime_use_markdown', True),
            'max_chars_per_line': self.getint('PARAKEET', 'txt_max_chars_per_line', 80),
            'max_time_gap_seconds': self.getfloat('PARAKEET', 'txt_max_time_gap_seconds', 8.0),
        }

    def get_parakeet_settings(self) -> Dict[str, Any]:
        """Get core Parakeet inference settings.

        Returns:
            Dictionary of Parakeet settings
        """
        return {
            'execution_provider': self.get('PARAKEET', 'execution_provider', 'auto'),
            'language_code': self.get('PARAKEET', 'language_code', 'auto'),
            'diarize': self.getboolean('PARAKEET', 'diarize', True),
            'num_speakers': self.get('PARAKEET', 'num_speakers', 'auto'),
            'speaker_sensitivity': self.get('PARAKEET', 'speaker_sensitivity', 'medium')
        }

