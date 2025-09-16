using UnityEngine;
using NativeWebSocket;
using System;
using System.Text;
using System.IO;
using System.Collections;

public class MouseReceiver : MonoBehaviour
{
    private WebSocket websocket;
    
    private AudioSource audioPlayer; 

    private int selectedStressLevel = 1; 

    async void Start()
    {

        audioPlayer = gameObject.AddComponent<AudioSource>();

        websocket = new WebSocket("ws://127.0.0.1:5005");

        websocket.OnOpen += () => Debug.Log("WebSocket bağlantısı açık...");
        websocket.OnError += (e) => Debug.LogError("WebSocket hata: " + e);
        websocket.OnClose += (e) => Debug.Log("WebSocket kapandı.");

        websocket.OnMessage += (bytes) =>
        {
            string message = Encoding.UTF8.GetString(bytes);
            
            if (message.StartsWith("AUDIO|"))
            {
                Debug.Log("Ses verisi alındı.");
                var parts = message.Split('|');
                if (parts.Length >= 3)
                {
                    string fname = parts[1]; 
                    string b64 = parts[2];
                    
                    try
                    {
                        byte[] audioBytes = Convert.FromBase64String(b64);
                        string path = Path.Combine(Application.persistentDataPath, fname);
                        File.WriteAllBytes(path, audioBytes);
                        Debug.Log("Kaydedildi: " + path);

                        // Gelen tek sesi oynat
                        StartCoroutine(PlayAudio(path));
                    }
                    catch (Exception e)
                    {
                        Debug.LogError("Base64 çözümleme veya ses oynatma hatası: " + e);
                    }
                }
            }
        };

        await websocket.Connect();
    }
    
    public async void StartRecording()
    {
        if (websocket.State == WebSocketState.Open) await websocket.SendText("start");
    }

    public async void StopRecording()
    {
        if (websocket.State == WebSocketState.Open)
        {
            await websocket.SendText("stop_only");
            Debug.Log("Kayıt durduruldu, şimdi ton seçip TTS üretebilirsiniz.");
        }
    }

    void Update()
    {
#if !UNITY_WEBGL || UNITY_EDITOR
        if (websocket != null) websocket.DispatchMessageQueue();
#endif

        if (Input.GetKeyDown(KeyCode.Alpha0) || Input.GetKeyDown(KeyCode.Keypad0))
        {
            selectedStressLevel = 0;
            Debug.Log("Ton seçildi: Otoriter (0)");
        }
        if (Input.GetKeyDown(KeyCode.Alpha1) || Input.GetKeyDown(KeyCode.Keypad1))
        {
            selectedStressLevel = 1;
            Debug.Log("Ton seçildi: Normal (1)");
        }
        if (Input.GetKeyDown(KeyCode.Alpha2) || Input.GetKeyDown(KeyCode.Keypad2))
        {
            selectedStressLevel = 2;
            Debug.Log("Ton seçildi: Yumuşak (2)");
        }
        
        if (Input.GetKeyDown(KeyCode.A))
        {
            SendTtsRequest();
        }
    }

    private async void SendTtsRequest()
    {
        if (websocket.State == WebSocketState.Open)
        {
            string msg = $"tts|character|{selectedStressLevel}";
            Debug.Log("Python'a TTS isteği gönderiliyor: " + msg);
            await websocket.SendText(msg);
        }
    }

    IEnumerator PlayAudio(string path)
    {
        using (var www = UnityEngine.Networking.UnityWebRequestMultimedia.GetAudioClip("file://" + path, AudioType.MPEG))
        {
            yield return www.SendWebRequest();
            if (www.result == UnityEngine.Networking.UnityWebRequest.Result.Success)
            {
                AudioClip clip = UnityEngine.Networking.DownloadHandlerAudioClip.GetContent(www);
                audioPlayer.clip = clip;
                audioPlayer.Play();
                Debug.Log($"Oynatılıyor: {path}");
            }
            else
            {
                Debug.LogError("Ses yüklenemedi: " + www.error);
            }
        }
    }

    private async void OnApplicationQuit()
    {
        if (websocket != null && websocket.State == WebSocketState.Open) await websocket.Close();
    }
}
