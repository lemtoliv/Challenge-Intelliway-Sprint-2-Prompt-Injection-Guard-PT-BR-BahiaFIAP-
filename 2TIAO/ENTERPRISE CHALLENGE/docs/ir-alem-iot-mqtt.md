# Ir Além (opcional) – Dispositivo IoT com áudio, MQTT e gateway de transcrição

> Fora da avaliação mínima. Rascunho de cenário.

## Cenário
Um dispositivo (ESP32 com microfone I2S, real ou simulado no Wokwi) capta uma fala curta, envia o áudio por **MQTT** a um **gateway** que transcreve a fala (STT local, ex.: Whisper pequeno/Vosk, em CPU) e consulta a API com `source_type=AUDIO_TRANSCRIPT` (ou `IOT_MESSAGE` para payloads do dispositivo); alternativamente, envia o áudio direto em FormData (`file_type=audio`) e a própria API transcreve (US-MOT-05). A resposta decide se o comando segue para o agente de voz.

```mermaid
flowchart LR
    D["ESP32 + microfone"] -->|"MQTT: audio/chunk"| B["Broker MQTT (Mosquitto, TLS)"]
    B --> G["Gateway"]
    G --> S["STT local (PT-BR)"]
    S --> API["API /v1/analyze"]
    API -->|"ALLOW/REVIEW/BLOCK"| G
    G -->|"MQTT: comando/decisao"| D
    API --> R[("Registro → Portal")]
```

## Tópicos MQTT
| Tópico | Direção | Conteúdo |
|---|---|---|
| `pib/device/{id}/audio` | dispositivo → gateway | Trechos de áudio PCM 16 kHz (base64), ≤ 10 s |
| `pib/device/{id}/decision` | gateway → dispositivo | `{decision, risk_score}` |

## Pontos de atenção
- Transcrição pode errar palavras-chave do ataque (“ignore” → “ignora”): usar TF-IDF de caracteres e confiança do STT.
- Privacidade: não guardar o áudio; só o texto mascarado.
- Segurança: TLS e credenciais por dispositivo no broker.
- Ataque por áudio ultrassônico/inaudível é risco conhecido (fora de escopo).
- Atacar também por **áudio ambiente** (fala de um vídeo ou gravação perto do microfone): incluir no conjunto de teste, com ruído.
- Medir a **latência ponta a ponta** e a **taxa de detecção por canal**.
