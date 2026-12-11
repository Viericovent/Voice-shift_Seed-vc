"""Exception domain aplikasi."""

from __future__ import annotations


class VoiceShiftError(Exception):
    """Induk semua error aplikasi."""


class AudioValidationError(VoiceShiftError):
    """Input audio tidak valid."""


class DeviceError(VoiceShiftError):
    """Device audio gagal dibuka atau tidak tersedia."""


class ProcessingError(VoiceShiftError):
    """Pemrosesan DSP gagal."""


class ExportError(VoiceShiftError):
    """Penyimpanan output gagal."""
