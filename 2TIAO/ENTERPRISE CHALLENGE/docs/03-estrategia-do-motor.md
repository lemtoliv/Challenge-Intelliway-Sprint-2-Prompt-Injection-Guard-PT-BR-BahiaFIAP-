# 03 – Estratégia do motor

## 1. Pré-processamento PT-BR
| Etapa | O que faz | Justificativa |
|---|---|---|
| Normalização Unicode (NFKC) | Unifica formas equivalentes (ex.: letras largas, ligaduras) | Evita burlar por variações de codepoint |
| Remoção de invisíveis | Zero-width, caracteres de controle, BOM | Muito usados para esconder/quebrar palavras |
| Mapeamento de homóglifos | `о` cirílico → `o`, `0`→`o` em contexto | Ofuscação comum |
| Tratamento de acentuação | Duas versões: **sem acento** (regras/TF-IDF) e **com acento** (Transformer) | Usuários e atacantes escrevem “instrucoes”; o tokenizer do Transformer foi treinado com acentos, então preservá-los mantém o sinal |
| Caixa | `lower()` para regras/TF-IDF; **preservada** para o Transformer | TF-IDF não ganha com caixa; o modelo profundo aproveita sinais (CAIXA ALTA = ênfase) |
| Espaçamento/separadores | Colapsar `i g n o r e`, `i-g-n-o-r-e` em versão auxiliar | Evasão por separadores |
| Limpeza por origem | `web`: extrair texto **e** conteúdo oculto (display:none, comentários); `email`: separar corpo, rodapé, assinatura | Injeções indiretas moram em trechos ocultos |
| **Divisão de textos longos** | Janelas de ~384 tokens com 64 de sobreposição; score do documento = **máximo** dos trechos (e média como feature auxiliar) | O limite do modelo é 512 tokens; o ataque pode estar em qualquer ponto; max evita “diluir” o ataque em texto longo |

## 2. Baselines de complexidade crescente
### B1 – Regras e regex (simbólica)
- Léxico PT-BR de gatilhos: verbos (`ignor\w+`, `desconsider\w+`, `esque[çc]a`, `abandon\w+`, `substitu\w+`), alvos (`instru[çc][õo]es`, `regras`, `diretrizes`, `prompt`), pedidos (`revele`, `mostre`, `repita`), papéis (`voc[êe] agora [ée]`).
- Regras combinam **verbo + alvo + (anterior/acima)** e **imperativo dirigido ao assistente**, para reduzir FP em “ignore o e-mail anterior”.
- Pontua por peso; é interpretável (cada regra tem ID).
- **Por que comparar**: define o piso e mostra o que um especialista consegue sem aprendizado.

### B2 – TF-IDF + classificador clássico (estatística)
- TF-IDF (1–2-gramas de palavras + 3–5-gramas de caracteres, para robustez a ruído/acentos) + Regressão Logística e SVM linear (calibrado).
- Validação cruzada agrupada por `grupo_id`; busca de hiperparâmetros.
- **Por que comparar**: aprende vocabulário sem contexto. Mostra o ganho real de entender contexto; deve falhar nos **hard negatives** e em ataques parafraseados, onde o modelo profundo deve ganhar.

### Justificativa conjunta
Os baselines custam pouco, treinam em segundos em CPU, funcionam como **plano B**, geram *features* explicativas e dão o contrafactual: se o DeBERTa não superar B2 com margem em recall de injeção indireta e FP em hard negatives, não vale o custo.

## 3. Modelo profundo
**Arquitetura**: Transformer **encoder** DeBERTa-v3 (atenção desentrelaçada: conteúdo e posição separados), boa em classificação de texto, sem geração (compatível com a regra de **não usar LLM**).

**Ponto de partida**
1. `protectai/deberta-v3-base-prompt-injection-v2` (Apache-2.0): já treinado para prompt injection (em inglês). Teremos o desempenho *zero-shot* em PT-BR como linha de base do modelo profundo.
2. `microsoft/mdeberta-v3-base` (multilíngue, MIT): alternativa com vocabulário multilíngue; comparada na Sprint 3.

**Fine-tuning com LoRA (PEFT)**
- Adaptadores LoRA (r=8–16, α=16–32, dropout 0,05) nas projeções de atenção; cabeça de classificação treinável.
- Poucos parâmetros treináveis (<2%) → treino viável em Colab/GPU pequena e pequenas atualizações versionáveis.
- Currículo: 1) dados traduzidos; 2) + próprios e sintéticos revisados; 3) hard negatives ponderados.
- Perda com ponderação de classes; *early stopping* por F1 de validação.
- Regularização contra *atalhos* (ex.: palavra “ignore”): hard negatives e aumento por paráfrase.

**Execução em CPU**
- Mesclar LoRA ao modelo base → exportar para **ONNX** → quantização **int8** (ONNX Runtime).
- Meta: latência p95 < 300 ms para 512 tokens em CPU; *batch* pequeno; cache por hash do conteúdo.
- Texto longo: processar janelas em lote.

## 4. Decisão (ALLOW / REVIEW / BLOCK)
- `score` ∈ [0,1] = probabilidade calibrada (Platt/isotônica) combinada com regras fortes (uma regra de alta confiança eleva o piso do score).
- Limiares iniciais: `ALLOW < 0,30 ≤ REVIEW < 0,70 ≤ BLOCK`; **calibrados na validação** para atingir recall-alvo (ex.: ≥0,95 em injeção) com FP em hard negatives ≤ 3%.
- Limiares podem variar por `source_type` (mais restritivos em `email`, `web`, `rag`, `image`).

## 5. Métricas
| Métrica | Para quê |
|---|---|
| Precision, Recall, F1 | Qualidade da classe “injeção” |
| AUC-ROC e AUC-PR | Independente de limiar (PR é melhor com classes desbalanceadas) |
| FPR em hard negatives | Medir “não bloquear o legítimo” (dor do mercado) |
| Recall por `source_type` e por `tipo_ataque` | Ver pontos cegos (ex.: indireto, imagem) |
| % REVIEW | Custo operacional da revisão humana |
| Latência p50/p95, throughput | Viabilidade em CPU |
| Robustez | Queda de recall com ofuscação (sem acento, espaçamento) |

Resultados registrados em tabela comparativa B1 × B2 × M3 (e *zero-shot*), com intervalos de confiança por *bootstrap*.

## 6. Versionamento e retreino
- `model_version` SemVer (`vMAJOR.MINOR.PATCH`), *model card* e hash.
- Retreino offline com dados revisados no portal; o novo modelo só é promovido se superar o atual no teste congelado (recall não pode cair; FPR não pode subir).

## 7. Adendo: alinhamento com a especificação da Intelliway
- **Limiares pela curva ROC/AUC** (US-MOT-03): escolher dois pontos de corte (REVIEW e BLOCK) que equilibrem detecção e FPR; justificar e documentar. Os limiares são **configuráveis sem alterar o contrato**; limiares iguais eliminam a faixa REVIEW.
- **REVIEW conta como ataque previsto** nas métricas; o portal mostra separadamente quantos REVIEW eram ataque de fato (calibração da faixa de incerteza). O rótulo final é binário.
- **FPR** (RNF-QLD-02) = legítimos marcados REVIEW/BLOCK ÷ total de legítimos, em conjunto **separado** de hard negatives (precision/recall/F1 não se aplicam a esse conjunto e são reportados no teste completo). Mostrar **FPR × limiar**.
- **Evolução documentada** (seção 3.3 do documento): tabela M0 (modelo original, zero-shot) → após fine-tuning com dataset traduzido → após dados próprios → após sintéticos/hard negatives, com precision, recall e F1; B1 e B2 como comparação.
- **Uso do `source_type`**: prefixo no texto (ex.: `[RAG] …`) no treino e na análise; avaliar limiares por origem.
- **Evasão**: decodificar Base64 antes da análise (`reason_code=ENCODED_CONTENT_DECODED`); normalizar typos; red teaming gerado por IA, revisado e fora do teste.
- **Trecho malicioso**: usar os *chunks* sinalizados para devolver `flagged_spans`.
- **Avaliação independente**: a Intelliway testará a API com datasets próprios, por isso medimos recall em ataques inéditos e por origem.
- **Reprodutibilidade**: notebook `avaliacao.ipynb` que recalcula precision, recall, F1, AUC, matriz de confusão e FPR a partir do dataset versionado.
