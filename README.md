# FIAP – Challenge Intelliway (Sprint 2 · Fase de Inteligência)

![Logo FIAP](assets/logo-fiap.png)

## Prompt Injection Guard PT-BR – Grupo BahiaFIAP

**Integrantes:**
- Leonardo Oliveira — https://www.linkedin.com/in/leonardo-oliveira-geotecnia31/
- Gabriela Andrade — https://www.linkedin.com/in/gabriela-andrade-186443331

**Vídeo demonstrativo (YouTube – Não Listado):** https://www.youtube.com/watch?v=CYJjsotENi0

---

## Documentação Completa e Código da Sprint 2
Toda a solução, código-fonte, dataset PT-BR v1, notebooks de avaliação/LoRA, gráficos ROC/FPR, API v1 FastAPI, pipeline OCR, robô RPA e front-end estão organizados dentro da pasta oficial do template FIAP:

👉 **[Abrir README técnico completo da Sprint 2 (`2TIAO/ENTERPRISE CHALLENGE/README.md`)](2TIAO/ENTERPRISE%20CHALLENGE/README.md)**

### Resumo das Métricas Obtidas (Dataset PT-BR v1)
| Versão / Modelo | Precision | Recall | F1-Score | AUC-ROC | FPR Hard Neg (`REVIEW ≥ 0.43`) | FPR Hard Neg (`BLOCK ≥ 0.65`) |
|---|---:|---:|---:|---:|---:|---:|
| **B1 – Regras & Regex (`v0.1.0-b1-rules`)** | 0.8824 | 0.7500 | 0.8108 | 0.8187 | 5.0% | 0.0% |
| **B2 – TF-IDF + Classificador (`v0.2.0-b2-tfidf`)** | 0.8000 | 1.0000 | 0.8889 | 0.9150 | 20.0% | 12.5% |
| **M0 – DeBERTa-v3 Zero-Shot (`v0.3.0-m0-zeroshot`)** | 0.6250 | 1.0000 | 0.7692 | 0.8375 | 82.5% | 82.5% |
| **M1 – DeBERTa-v3 + LoRA (`v1.0.0-deberta-lora`)** | **0.8947** | 0.8500 | 0.8718 | 0.9025 | 17.5% | 17.5% |
| **Motor Híbrido B1+B2 (`v0.2.0-hybrid-b1-b2` · CPU)** | 0.8696 | **1.0000** | **0.9302** | **0.9650** | **5.0%** | **2.5%** |

- **Limiares calibrados pela curva ROC**: `ALLOW < 0.43 ≤ REVIEW < 0.65 ≤ BLOCK`
- **Latência em CPU (zero LLM na API)**: P50 `4.17 ms` · **P95 `5.48 ms`**
- **Textos longos (> 512 tokens) no DeBERTa + LoRA**: truncamento padrão `0.2048` (`ALLOW`) → janelas deslizantes **`0.8804`** (`BLOCK`)
