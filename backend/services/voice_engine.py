"""Neural Voice Synthesis Engine for LOGOS.AI.

Converts AI opponent rebuttals into spoken audio (MP3) via edge-tts using
configured persona voices from settings, with a smooth sine-wave WAV fallback
when neural TTS is offline.
"""

from __future__ import annotations

import io
import logging
import math
import struct
import wave
from pathlib import Path
from typing import Optional

try:
    from config import settings
except ImportError:  # pragma: no cover
    settings = None

LOGGER = logging.getLogger(__name__)


def _voice_for_persona(persona: str) -> str:
    voice_map = {
        "The Contrarian": getattr(settings, "TTS_VOICE_CONTRARIAN", "en-US-GuyNeural") if settings else "en-US-GuyNeural",
        "The Academic": getattr(settings, "TTS_VOICE_ACADEMIC", "en-GB-RyanNeural") if settings else "en-GB-RyanNeural",
        "The Strategist": getattr(settings, "TTS_VOICE_STRATEGIST", "en-US-ChristopherNeural") if settings else "en-US-ChristopherNeural",
        "The Socratic Inquirer": "en-US-BrianNeural",
        "The Populist Orator": "en-US-EricNeural",
    }
    return voice_map.get(persona, voice_map["The Contrarian"])


class VoiceEngine:
    async def synthesize_speech(self, text: str, persona: str = "The Contrarian", output_path: Optional[Path] = None) -> bytes:
        voice = _voice_for_persona(persona)
        clean_text = " ".join(text.split())[:1000]

        try:
            import edge_tts

            communicate = edge_tts.Communicate(clean_text, voice)
            audio_buffer = bytearray()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_buffer.extend(chunk["data"])

            audio_bytes = bytes(audio_buffer)
            if audio_bytes:
                if output_path:
                    output_path.write_bytes(audio_bytes)
                return audio_bytes
            raise RuntimeError("edge-tts returned empty audio buffer.")
        except Exception as exc:
            LOGGER.warning("Neural TTS unavailable (%s). Generating smooth sine-wave fallback WAV.", exc)
            return self._generate_fallback_audio(clean_text, output_path)

    def _generate_fallback_audio(self, text: str, output_path: Optional[Path] = None) -> bytes:
        """Generates a gentle 440 Hz sine wave WAV with fade-in/out when offline."""
        sample_rate = 16000
        duration_s = min(1.5, max(0.4, len(text) * 0.02))
        num_samples = int(sample_rate * duration_s)
        fade = max(1, int(sample_rate * 0.05))
        frames = bytearray()
        for i in range(num_samples):
            env = min(1.0, i / fade, (num_samples - i) / fade)
            sample = math.sin(2.0 * math.pi * 440.0 * (i / sample_rate))
            frames.extend(struct.pack("<h", int(3000 * env * sample)))

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(bytes(frames))

        data = buf.getvalue()
        if output_path:
            output_path.write_bytes(data)
        return data


voice_engine_service = VoiceEngine()
