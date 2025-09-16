# -*- coding: utf-8 -*-
import os
import json
import shutil
from elevenlabs.client import ElevenLabs

ELEVENLABS_API_KEY = ""
client = ElevenLabs(api_key=ELEVENLABS_API_KEY)

VOICE_ID = "KAGDtM2gzDrjWlUp2KNe"


def create_tts_files():
    """
    sorular.json dosyasını okur ve farklı tonlarda ses dosyaları oluşturur.
    """
    output_dir = "tts_output"
    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)
    os.makedirs(output_dir)

    try:
        with open("sorular.json", "r", encoding="utf-8") as f:
            questions_data = json.load(f)

        tone_map = {
            "authoritarian": {
                "text": questions_data.get("authoritarian", ""),
                "voice_settings": {
                    "stability": 0.0,
                    "similarity_boost": 0.75,
                    "style": 0.4,
                    "use_speaker_boost": True
                },
                "filename": "soru_authoritarian.mp3"
            },
            "neutral": {
                "text": questions_data.get("neutral", ""),
                "voice_settings": {
                    "stability": 0.0,
                    "similarity_boost": 0.75,
                    "style": 0.1,
                    "use_speaker_boost": True
                },
                "filename": "soru_neutral.mp3"
            },
            "soft": {
                "text": questions_data.get("soft", ""),
                "voice_settings": {
                    "stability": 0.0,
                    "similarity_boost": 0.6,
                    "style": 0.8,
                    "use_speaker_boost": True
                },
                "filename": "soru_soft.mp3"
            }
        }

        for tone, data in tone_map.items():
            question_text = data["text"]
            voice_settings = data["voice_settings"]
            filename = data["filename"]

            if not question_text:
                print(f"Uyarı: '{tone}' tonu için soru metni bulunamadı. Üretim atlanıyor.")
                continue

            output_path = os.path.join(output_dir, filename)
            print(f"🔊 '{tone}' tonunda ses üretiliyor...")
            try:
                audio = client.text_to_speech.convert(
                    text=question_text,
                    voice_id=VOICE_ID,
                    model_id="eleven_v3",
                    voice_settings=voice_settings
                )

                with open(output_path, "wb") as audio_file:
                    for chunk in audio: audio_file.write(chunk)
                print(f"TTS kaydedildi: {output_path}")

            except Exception as e:
                print(f"TTS hatası: {e}")

    except FileNotFoundError:
        print("Hata: sorular.json dosyası bulunamadı. Lütfen önce speech_to_text.py dosyasını çalıştırın.")
    except json.JSONDecodeError:
        print("Hata: sorular.json dosyası okunamıyor. JSON formatı bozuk olabilir.")
    except Exception as e:
        print(f"Bir hata oluştu: {e}")


if __name__ == "__main__":
    create_tts_files()
