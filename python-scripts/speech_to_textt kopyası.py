# -*- coding: utf-8 -*-
import sys
import os
import base64
import sounddevice as sd
import numpy as np
import whisper
import tempfile
import warnings
import queue
import threading
import time
import soundfile as sf
import torch
import asyncio
import websockets
import openai
import json
from elevenlabs.client import ElevenLabs

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
os.environ["PYTHONIOENCODING"] = "utf-8"

openai.api_key = ""
ELEVENLABS_API_KEY = ""

client = ElevenLabs(api_key=ELEVENLABS_API_KEY)
VOICE_ID = "KAGDtM2gzDrjWlUp2KNe"

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Çalıştırılan cihaz: {device}")
model = whisper.load_model("large").to(device)

audio_q = queue.Queue()
samplerate = 16000
channels = 1
blocksize = 1024
SILENCE_THRESHOLD = 0.003
recording = False

warnings.filterwarnings("ignore", message="FP16 is not supported on CPU")


def callback(indata, frames, time_info, status):
    if recording:
        audio_q.put(indata.copy())


def record_audio():
    with sd.InputStream(samplerate=samplerate, channels=channels, blocksize=blocksize, callback=callback):
        print("Ses kaydı thread'i hazır.")
        while True:
            sd.sleep(1000)


def transcribe_loop(chunk_seconds=1.5):
    buffer = np.zeros((0, 1), dtype=np.float32)
    while True:
        if recording:
            while not audio_q.empty():
                buffer = np.concatenate((buffer, audio_q.get()), axis=0)
            if len(buffer) >= int(samplerate * chunk_seconds):
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
                    sf.write(tmp.name, np.int16(buffer * 32767), samplerate)
                result = model.transcribe(tmp.name, language="tr")
                os.remove(tmp.name)
                text = result["text"].strip()
                if text:
                    print(text)
                    with open("transkripsiyon.txt", "a", encoding="utf-8") as f: f.write(text + "\n")
                buffer = np.zeros((0, 1), dtype=np.float32)
        time.sleep(0.1)


def generate_questions_from_summary():
    try:
        with open("transkripsiyon.txt", "r", encoding="utf-8") as f:
            transcript_text = f.read()
        if not transcript_text.strip(): return

        print("Özetleme için OpenAI API çağrılıyor...")
        summary_response = openai.chat.completions.create(
            model="gpt-4-turbo",
            messages=[{"role": "user", "content": f"Bu metni kısa ve öz bir şekilde özetle: {transcript_text}"}]
        )
        summary_text = summary_response.choices[0].message.content.strip()
        print("\n--- Özet ---\n", summary_text)

        print("Tona özel, gelişmiş prompt ile istek gönderiliyor...")
        prompt_for_questions = f"""
        Bir sunumun özeti aşağıdadır: "{summary_text}"

        Sen bir konuşma senaryosu üreten asistansın.  
        Her çıktında **3 farklı soru** üret.  
        Bu 3 soru aynı olmak zorunda değil; her biri farklı içeriğe sahip olsun.  
        Ancak her biri belirli bir ses tonunda olmalı:  

        1. **Baskıcı ses** → alaycı gülüş efekti, "heh" gibi ifadeler, gerici ton.  
        2. **Nötr ses** → düz, sade, olduğu gibi.  
        3. **Yumuşak ses** → memnuniyet, nazik, eğlenceli.  

        Çıkış formatı JSON olmalıdır ve şu yapıya uymalıdır:  

        {{
        "authoritarian": "[sarcastic tone][sigh] Heh... <baskıcı soru> (!)[mocking tone]",
        "neutral": "[matter-of-fact] <nötr soru>",
        "soft": "[cheerfully][childlike tone][happy] <yumuşak soru> [playfully]"
        }}

        Şimdi bana 3 farklı soru üret.
        """

        questions_response = openai.chat.completions.create(
            model="gpt-4-turbo",
            messages=[{"role": "user", "content": prompt_for_questions}],
            response_format={"type": "json_object"}
        )
        questions_json_str = questions_response.choices[0].message.content.strip()
        print("\n--- Üretilen Sorular (JSON) ---\n", questions_json_str)
        with open("sorular.json", "w", encoding="utf-8") as f:
            f.write(questions_json_str)

    except Exception as e:
        # Hata mesajını ekrana yazdırmadan önce güvenli bir şekilde encode/decode etme
        error_message = f"Özetleme veya soru üretme sırasında hata: {e}"
        print(error_message.encode('utf-8', 'replace').decode('utf-8'))


async def handler(websocket, path=None):
    global recording
    print("Unity bağlandı.")
    try:
        async for message in websocket:
            print(f"Unity'den mesaj alındı: {message}")
            if message.lower() == "start":
                recording = True
                print("Kayıt başladı.")
                if os.path.exists("transkripsiyon.txt"): os.remove("transkripsiyon.txt")
            elif message.lower() in ["stop_only", "stop"]:
                if recording:
                    recording = False
                    print("Kayıt durduruldu.")
                    await asyncio.sleep(2)
                    generate_questions_from_summary()
            elif message.lower().startswith("tts|"):
                parts = message.lower().split('|')
                if len(parts) == 3:
                    tone_index = int(parts[2])
                    tone_map = {0: "authoritarian", 1: "neutral", 2: "soft"}
                    selected_tone = tone_map.get(tone_index)
                    if not selected_tone: continue

                    print(f"'{selected_tone}' tonunda ve özel ses ayarlarıyla TTS üretimi başlatılıyor...")
                    voice_settings = None
                    if selected_tone == "authoritarian":
                        voice_settings = {
                            "stability": 0.0,  # Robust
                            "similarity_boost": 0.75,
                            "style": 0.4,
                            "use_speaker_boost": True
                        }
                    elif selected_tone == "neutral":
                        voice_settings = {
                            "stability": 0.0,  # Natural
                            "similarity_boost": 0.75,
                            "style": 0.1,
                            "use_speaker_boost": True
                        }
                    elif selected_tone == "soft":
                        voice_settings = {
                            "stability": 0.0,  # Creative
                            "similarity_boost": 0.6,
                            "style": 0.8,
                            "use_speaker_boost": True
                        }
                    try:
                        with open("sorular.json", "r", encoding="utf-8") as f:
                            questions_data = json.load(f)
                        question_text = questions_data.get(selected_tone)
                        if not question_text: continue

                        output_dir = "tts_output"
                        if not os.path.exists(output_dir): os.makedirs(output_dir)
                        filename = f"soru_{selected_tone}.mp3"
                        output_path = os.path.join(output_dir, filename)
                        print(f"🔊 Üretiliyor: ({selected_tone}) -> {question_text}")

                        audio = client.text_to_speech.convert(
                            text=question_text,
                            voice_id=VOICE_ID,
                            model_id="eleven_v3",
                            voice_settings=voice_settings
                        )

                        with open(output_path, "wb") as audio_file:
                            for chunk in audio: audio_file.write(chunk)
                        print(f"Kaydedildi: {output_path}")

                        with open(output_path, "rb") as f:
                            b64_data = base64.b64encode(f.read()).decode('utf-8')
                        payload = f"AUDIO|{filename}|{b64_data}"
                        await websocket.send(payload)
                        print(f"Gönderildi: {filename}")
                    except Exception as e:
                        error_message = f"TTS üretimi veya gönderimi sırasında hata: {e}"
                        print(error_message.encode('utf-8', 'replace').decode('utf-8'))
    except websockets.ConnectionClosed:
        print("Unity bağlantısı kapandı.")


async def main():
    threading.Thread(target=record_audio, daemon=True).start()
    threading.Thread(target=transcribe_loop, daemon=True).start()
    async with websockets.serve(handler, "127.0.0.1", 5005):
        print("WebSocket server çalışıyor: ws://127.0.0.1:5005")
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Program durduruldu.")
