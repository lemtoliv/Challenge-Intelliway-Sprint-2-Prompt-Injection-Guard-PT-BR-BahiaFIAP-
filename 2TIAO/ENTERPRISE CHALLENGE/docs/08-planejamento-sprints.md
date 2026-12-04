# 08 – Planejamento das próximas Sprints

> Segue a sugestão da Intelliway/FIAP (seção 15 do documento): quatro Sprints evolutivas, em que o entregável de uma é a base da seguinte. Ajustar nomes e datas reais. Quadro Kanban no **Trello**: `[PREENCHER link]`.

## 1. Divisão de responsabilidades (sugestão)
| Frente | Integrante | Responsabilidades |
|---|---|---|
| Dados e IA Generativa | `[Integrante 1]` | Coleta, tradução, sintéticos com revisão, split, RAG simulado, avaliador LLM |
| Motor / ML | `[Integrante 2]` | Pré-processamento, B1/B2, DeBERTa+LoRA, ROC/limiares, ONNX, notebook de avaliação |
| API e registro | `[Integrante 3]` | FastAPI, contrato, auth, rate limit, banco, testes, Docker Compose |
| Portal | `[Integrante 4]` | Wireframes → React, login/token, painel, histórico, revisão, exportação |
| Visão, RPA e governança | `[Integrante 5]` | OCR (e ASR), robô consumidor, LGPD, model cards |
Todos: revisão de sintéticos (rodízio), testes e vídeos.

## 2. Roadmap
| Sprint | Objetivo | Atividades | Entregáveis | Critério de pronto |
|---|---|---|---|---|
| **1 · Fundações** (atual) | Entender e planejar | Problema, ameaças, User Stories, plano de dados, arquitetura e contrato, wireframes, riscos, ingestão (texto, e-mail, web) em JSON | Repositório + vídeo | README completo |
| **2 · Inteligência** | Motor e API v1 | Dataset v1 (traduzido + próprio + sintético revisado); split; B1 e B2; M0 zero-shot e DeBERTa+LoRA; ROC/AUC e limiares; RAG simulado funcionando; API `/v1/analyze` v1; OCR integrado ao motor; avaliador LLM v1 | `dataset_v1`, modelo versionado, notebook de avaliação, API v1 | Métricas por origem; FPR em hard negatives; evolução M0→M1 documentada |
| **3 · Serviço** | Portal e API completos | Portal MVP (login, painel, histórico, detalhe, revisão, exportação); API completa (Bearer, erros, rate limit, `/health`); robô RPA ponta a ponta; textos longos; áudio/ASR (P1); localização do trecho; perfis | Portal + API completos, demonstração do consumidor | Divergência modelo×LLM → revisão → exportação funcionando |
| **4 · Produção e governança** | Entrega final | Deploy acessível à banca; deriva; retreino (fora ou dentro do portal); LGPD e retenção; relatório do modelo; testes automatizados; Docker Compose; refino de OCR; análise de erros; ONNX/eficiência | Entrega final, relatório, demo | Avaliador sobe a solução e reproduz a avaliação |

Evolução por disciplina (referência do documento): **PCV** (baselines → LoRA/ROC → textos longos/ASR/prompt do LLM → validação final) · **GAN** (documento de arquitetura de IA, sintéticos revisados, RAG simulado → avaliador LLM v1 → conjunto de agentes e red teaming) · **AIRPA** (ingestão e RPA → web scraping/base de eventos → consumidor ponta a ponta → monitoramento e retreino) · **FEMD** (wireframes → front MVP → perfis e deploy) · **VC** (teste de OCR → OCR + motor com imagens atacantes → refinamento → análise de erros) · **GBA** (riscos → versionamento e limites do avaliador → KPIs → governança/LGPD/deriva) · **PERC** (IoT com áudio, opcional).

## 3. Rastreabilidade: User Story → componente → Sprint
| Item | Componente | Sprint |
|---|---|---|
| US-MOT-01 | Dataset PT-BR e split | 1 (plano) · 2 |
| US-MOT-02 | Treino, baselines, versionamento | 2 |
| US-MOT-03 | Avaliação, ROC/AUC, limiares, erros | 2 · 4 |
| US-MOT-04 / RNF-FMT-01 | OCR + motor, testes de imagem | 2 · 3 · 4 |
| US-API-01/02/03 | API, validação, auth, rate limit, Swagger | 2 · 3 |
| US-ADM-01 | Login/token | 3 |
| US-ADM-02 | Painel de desempenho | 3 · 4 |
| US-ADM-03 | Histórico e detalhe | 3 |
| US-ADM-04 | Avaliador LLM + revisão humana | 2 (v1) · 3 |
| US-ADM-05 | Exportação CSV/JSON | 3 |
| US-ENT-01 | Docker Compose | 2 · 4 |
| US-ENT-02 | README, relatório, notebook | 4 |
| US-MOT-05 / RNF-FMT-02 (P1) | ASR | 3 |
| RNF-GOV-01 (P1) | Governança, LGPD, retenção | 1 (inicial) · 4 |
| Diferenciais | Textos longos, trecho malicioso, evasão, perfis, ONNX | 3 · 4 |
| Consumidor automatizado (11.1) | Robô RPA | 3 |
| RNF-QLD-01/02, PERF-01, SEC-01, CMP-01, TST-01, PRT-01, DEP-01 | Transversais | 2 a 4 |

## 4. Kanban sugerido
Colunas: **Backlog · Sprint atual · Em andamento · Em revisão · Concluído**.
Cartões iniciais da Sprint 2:
- [ ] Inventariar datasets e licenças (`data/LICENSES.md`)
- [ ] Definir taxonomia final (`PI_*`) e prefixo `source_type`
- [ ] Escrever 100 ataques e 100 hard negatives próprios
- [ ] Pipeline de tradução + revisão
- [ ] Prompts de geração sintética + revisão em dupla
- [ ] Script de split por `grupo_id` e conjunto separado de hard negatives
- [ ] Baselines B1 e B2
- [ ] M0 zero-shot e fine-tuning LoRA
- [ ] Curva ROC, limiares e FPR × limiar
- [ ] API v1 (`/v1/analyze`, `/health`)
- [ ] RAG simulado
- [ ] OCR + conjunto de imagens atacantes/hard negatives
- [ ] Avaliador LLM v1 (prompt + JSON)
- [ ] Docker Compose inicial

## 5. Riscos de cronograma
| Risco | Plano |
|---|---|
| Poucos dados em PT-BR | Priorizar exemplos próprios e sintéticos revisados; paráfrase |
| Sem GPU | LoRA em Colab/Kaggle; ONNX int8 para inferência em CPU |
| Escopo P0 grande (13 histórias) | Priorizar o motor (principal) e a API; portal simples e funcional |
| Custo do LLM avaliador | Batch API; amostrar em desenvolvimento |
| OCR perde texto escondido | Múltiplas variantes de pré-processamento; medir erros de OCR à parte |

## 6. Definição de pronto (geral)
Código revisado, testes mínimos, README atualizado, métricas registradas, sem chaves versionadas e sem dados reais de clientes.


---

## 7. Atualização do Kanban – Fechamento da Sprint 2 e Transição para Sprint 3

### Concluído na Sprint 2
- [x] Dataset PT-BR v1 (`264` exemplos + `40` hard negatives isolados, split estratificado por `grupo_id`, hashes SHA-256 e `DATASHEET.md`)
- [x] Pré-processamento PT-BR (NFKC, invisíveis, homóglifos, leetspeak, Base64, HTML oculto e janelas deslizantes)
- [x] Baselines **B1 (Regras)**, **B2 (TF-IDF + Regressão Logística/SVM)** e **Motor Híbrido (B1+B2)**
- [x] Notebook de fine-tuning **DeBERTa-v3 + LoRA** pronto para GPU/Colab (`notebooks/treino_deberta_lora_colab.ipynb`)
- [x] Relatório reprodutível de avaliação (`src/engine/evaluate.py` + `notebooks/avaliacao.ipynb`), curva ROC, matriz de confusão e FPR × limiar
- [x] Pipeline de OCR (OpenCV multi-variante + Tesseract + PDF com fonte branca) e avaliação em imagens/PDFs
- [x] API v1 FastAPI (`POST /v1/analyze`, `GET /health`, `GET /v1/events`) com Bearer Auth, rate limit, códigos HTTP e persistência SQLite/PostgreSQL
- [x] Robô de ingestão RPA (`src/rpa/ingestion_robot.py`) com ambiente simulado de e-mails/documentos e política *Fail-Closed*
- [x] Interface simples funcional em **React + Vite** (`frontend/`) com envio de texto/imagem e tratamento de erros HTTP
- [x] Governança atualizada (`models/registry.json`, `data/LICENSES.md`, `docs/07-governanca-e-riscos.md`)

### Pendências para finalização / entrega Sprint 2
- [x] Executar `notebooks/treino_deberta_lora_colab.ipynb` em GPU (Google Colab T4) e registrar métricas finais de M0/M1 em `models/registry.json` (F1 `0.7692 → 0.8718`, FPR Hard Neg `82,5% → 17,5%`)
- [ ] Gravar e publicar o vídeo demonstrativo (até 5 min, não listado no YouTube) e atualizar o link no `README.md` e em `entrega_portal_do_aluno.txt`

### Responsabilidades planejadas para a Sprint 3
- **Dados / IA Generativa**: job assíncrono do Avaliador LLM em lote + fila de divergências modelo × LLM
- **Motor / ML**: exportação ONNX int8 do DeBERTa+LoRA + análise de áudio/ASR (P1)
- **API**: expansão dos endpoints administrativos do Portal e autenticação de usuários/perfis
- **Front-end (Portal)**: evolução do console React da Sprint 2 para o Portal completo (login, painel de KPIs, histórico, revisão humana e exportação CSV/JSON)
- **RPA / Governança**: conector de web scraping + mascaramento automático de PII na exibição/exportação
