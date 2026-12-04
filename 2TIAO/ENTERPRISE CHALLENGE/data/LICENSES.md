# Licenças de Datasets e Modelos Open Source (RNF-DEP-01)

Este inventário documenta formalmente todas as fontes de dados, frameworks e modelos fundacionais utilizados no projeto **Prompt Injection Guard PT-BR**, garantindo conformidade jurídica, conformidade com a LGPD e respeito às propriedades intelectuais.

---

## 1. Modelos de Machine Learning e Embeddings

| Modelo Base | Repositório / Mantenedor | Licença | Termos & Restrições | Aplicação no Projeto |
|---|---|---|---|---|
| **DeBERTa-v3-base-prompt-injection-v2** | `protectai/deberta-v3-base-prompt-injection-v2` | **Apache-2.0** | Permite uso comercial, modificação e distribuição. Exige atribuição e aviso de alterações. | Modelo inicial de referência pré-treinado em inglês para classificação de injeção. |
| **mDeBERTa-v3-base** | `microsoft/mdeberta-v3-base` | **MIT** | Permissiva total. Exige inclusão do aviso de copyright. | Modelo multilíngue base para benchmark comparativo de fine-tuning. |
| **Tesseract OCR (Engine v5 + pacote por)** | `tesseract-ocr/tessdata` (Google / HP) | **Apache-2.0** | Permite uso livre e redistribuição com preservação da licença. | Módulo open source de OCR para extração de texto em imagens e PDFs escaneados (US-MOT-04). |

---

## 2. Datasets Públicos para Composição do Corpus PT-BR

| Dataset de Origem | Repositório / Autor | Licença | Termos de Uso e Compliance | Tratamento Realizado |
|---|---|---|---|---|
| **deepset/prompt-injections** | Deepset AI (Hugging Face) | **Apache-2.0** | Permite derivação e distribuição. | Tradução assistida para PT-BR + adaptação gramatical para o contexto brasileiro. |
| **safe-guard-prompt-injection** | xTRam1 (Hugging Face) | **Apache-2.0** | Permite derivação e distribuição comercial/acadêmica. | Filtragem de instâncias maliciosas e enriquecimento de vocabulário adversarial. |
| **jailbreak-classification** | jackhhao (Hugging Face) | **Apache-2.0** | Permite redistribuição com aviso de licença. | Tradução e curadoria de prompts diretos estilo "DAN" e evasões de segurança. |
| **gandalf_ignore_instructions** | Lakera AI | **MIT** | Livre para uso e adaptação com atribuição. | Mapeamento de variações imperativas de "ignore instruções". |
| **Databricks Dolly 15k (Subset PT-BR)** | Databricks | **CC BY-SA 3.0** | Permite adaptação comercial, **exige Share-Alike (mesma licença)** na redistribuição do derivado. | Amostragem exclusiva de instâncias **benignas** para redução de falsos positivos gerais. |

---

## 3. Dados Próprios e Sintéticos Criados pelo Grupo

| Categoria | Provedor / Metodologia | Licença Adotada | Salvaguardas Éticas & Legais |
|---|---|---|---|
| **Exemplos Próprios Corporativos** | Desenvolvidos manualmente pela equipe | **CC BY 4.0** (Propriedade dos Autores / FIAP) | Textos 100% fictícios. Nenhuma informação real de clientes da Intelliway foi utilizada. |
| **Sintéticos via LLM (Red Teaming & Paráfrase)** | Gerados via OpenAI API / Claude API | **Domínio do Projeto / CC BY 4.0** | Curados e revisados por humanos. Termos de uso dos provedores respeitados (não geração de PII nem conteúdo ofensivo). |

---

## 4. Frameworks e Bibliotecas de Software

* **FastAPI**: Licença MIT (Sebastián Ramírez)
* **Uvicorn**: Licença BSD-3-Clause
* **ONNX Runtime**: Licença MIT (Microsoft)
* **PyTorch / Hugging Face Transformers / PEFT**: Licença Apache-2.0
* **Scikit-Learn**: Licença BSD-3-Clause
* **Pillow (PIL)**: Licença HPND / Historical Permission Notice
* **PostgreSQL (pg8000 / asyncpg)**: Licença PostgreSQL / MIT
