import os
import urllib.request
import json
import base64
from typing import Optional

class ElevenLabsClient:
    """
    ElevenLabs API Client wrapper.
    Converts agent responses to base64-encoded MP3 audio streams.
    """
    VOICE_ID = "21m00Tcm4TlvDq8ikWAM"  # Default Voice (Rachel)

    @classmethod
    def text_to_speech(cls, text: str) -> Optional[str]:
        api_key = os.getenv("ELEVENLABS_API_KEY")
        if not api_key:
            return None

        url = f"https://api.elevenlabs.io/v1/text-to-speech/{cls.VOICE_ID}"
        payload = {
            "text": text,
            "model_id": "eleven_monolingual_v1",
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75
            }
        }

        req = urllib.request.Request(url, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("xi-api-key", api_key)

        try:
            with urllib.request.urlopen(req, data=json.dumps(payload).encode('utf-8')) as response:
                audio_data = response.read()
                # Encode binary audio to base64 string
                base64_audio = base64.b64encode(audio_data).decode('utf-8')
                return base64_audio
        except Exception as e:
            print(f"ElevenLabs TTS conversion failed: {e}")
            return None
