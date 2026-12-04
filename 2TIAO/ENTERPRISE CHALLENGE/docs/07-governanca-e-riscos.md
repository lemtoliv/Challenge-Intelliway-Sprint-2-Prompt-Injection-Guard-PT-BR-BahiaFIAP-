# 07 – Riscos e governança de IA (documento inicial, RNF-GOV-01)

## 1. Matriz de riscos
| # | Risco | Prob. | Impacto | Mitigação | Responsável |
|---|---|---|---|---|---|
| R1 | O texto analisado fica armazenado e pode conter dados pessoais (LGPD) | Alta | Alto | Acesso restrito ao portal (RNF-SEC-01), perfis, auditoria, mascaramento de PII na exibição/exportação quando possível, retenção definida | Governança |
| R2 | O texto é enviado a um LLM externo (avaliador) | Alta | Médio/Alto | Documentar o fluxo e o provedor; opção de LLM com retenção zero; mascarar PII quando possível; aceitar o risco conforme o documento (sem anonimização obrigatória nesta etapa) | Dados/Portal |
| R3 | Voz e imagem são dados pessoais | Média | Alto | Não reter arquivo original; guardar só o texto extraído e metadados | Visão/Áudio |
| R4 | Licença de dataset ou modelo incompatível | Média | Alto | `data/LICENSES.md`; revisão antes do uso; atribuição; licença identificada (RNF-DEP-01) | Dados |
| R5 | Uso indevido: atacante sonda o detector para achar evasões | Média | Alto | Bearer por consumidor, rate limit (429), respostas enxutas sem regras internas, alerta de volume anormal | API |
| R6 | Injeção contra o LLM avaliador | Média | Alto | Texto delimitado como dado, saída estruturada, sem ferramentas ([09](09-avaliador-llm.md)) | Dados |
| R7 | Falsos positivos bloqueiam trabalho legítimo | Alta | Médio | Hard negatives, faixa REVIEW, FPR medida (RNF-QLD-02), revisão humana | Motor |
| R8 | Falsos negativos deixam passar ataque | Média | Alto | Recall priorizado, camadas (regras + modelo), retreino contínuo | Motor |
| R9 | Dados sintéticos introduzem viés/artefatos | Média | Médio | Revisão humana, identificação, limite de proporção, fora do teste | Dados |
| R10 | Vazamento entre treino e teste | Média | Alto | Split por `grupo_id`, teste congelado | Dados |
| R11 | Deriva do modelo em produção | Média | Médio | Indicadores de deriva do `risk_score`, retreino | PO |
| R12 | Viés linguístico (regionalismos, gírias, mistura PT/EN) | Média | Médio | Cobertura no dataset, métricas por idioma | Dados |
| R13 | Chaves versionadas por engano | Baixa | Alto | `.env`, `.gitignore`, `.env.example` (RNF-DEP-01) | Todos |
| R14 | Dependência de LLM na decisão (violaria a regra do Challenge) | Baixa | Alto | Arquitetura sem LLM na API; revisão | Todos |

## 2. Privacidade e LGPD
- **Premissa do documento**: o texto analisado **é armazenado** na base de eventos com acesso restrito ao portal (RNF-SEC-01), e o histórico/detalhe mostram o texto completo (US-ADM-03). Portanto **não** adotamos “guardar apenas hash”.
- **Finalidade**: segurança do sistema consumidor (prevenção a abuso) e melhoria do modelo.
- **Base legal** (a validar): legítimo interesse (LGPD, art. 7º, IX) para segurança; para retreino, uso de dados rotulados com mascaramento de PII.
- **Mascaramento**: regex/NER simples para CPF, CNPJ, e-mail, telefone, cartão; aplicado na **exibição padrão** e na **exportação**, com perfil administrador podendo ver o original quando justificado.
- **Segurança**: TLS, senhas com hash, token no portal, perfis (analista/administrador), **trilha de auditoria** de decisões e rótulos.
- **Direitos do titular**: procedimento para localizar (`trace_id`/`metadata`) e excluir registros sob solicitação.
- **Dados de teste**: apenas públicos/sintéticos; **nunca** dados reais de clientes da Intelliway.
- **Voz e imagem**: dado pessoal; não retemos o arquivo, só o texto extraído e metadados.

## 3. Licenças
| Fonte | Licença* | Cuidado |
|---|---|---|
| deepset/prompt-injections | Apache-2.0 | Atribuição; indicar alteração (tradução) |
| xTRam1/safe-guard-prompt-injection | Apache-2.0 | Idem |
| jackhhao/jailbreak-classification | Apache-2.0 | Idem |
| Lakera/gandalf_ignore_instructions | MIT | Atribuição |
| BIPIA | A verificar | Ler licença do repositório |
| Dolly-15k | CC BY-SA 3.0 | **Share-alike** nos derivados |
| protectai/deberta-v3-base-prompt-injection-v2 | Apache-2.0 | Registrar versão |
| microsoft/mdeberta-v3-base | MIT | Registrar versão |
| Tesseract (OCR) | Apache-2.0 | Pacote de idioma `por` |
\* Confirmar na Sprint 2. Termos de uso de serviços de tradução e de LLMs usados na preparação de dados também devem ser respeitados e registrados.

## 4. Uso indevido do detector
- **Oráculo de evasão**: chave por consumidor, rate limit, respostas sem revelar regras; monitorar padrões de sondagem.
- **Falsa sensação de segurança**: o serviço **reduz**, não elimina, o risco; recomendar defesa em profundidade (privilégio mínimo, confirmação humana em ações críticas).
- **Uso como censura/vigilância**: o serviço detecta injeção, não opina sobre o conteúdo; termos de uso proíbem vigilância indevida.

## 5. Política de retenção (proposta)
| Dado | Retenção | Observação |
|---|---|---|
| Texto analisado + metadados do evento | 12 meses | Acesso restrito; depois, texto anonimizado ou removido |
| Rótulos (LLM/humano) e auditoria | 12 meses | Trilha obrigatória |
| Arquivos originais (imagem, PDF, áudio) | **Não retidos** | Processados e descartados; fica só o texto extraído |
| Itens exportados para retreino | Conforme a versão do dataset | Mascarados; sem os “sem valor de treino” |
| Métricas agregadas | Indefinida | Sem dados pessoais |

## 6. Indicadores do portal (US-ADM-02, seção 9.1)
Total de análises e % de ALLOW/REVIEW/BLOCK; evolução temporal; acertos, precision, recall, F1 e matriz de confusão (sobre decisões avaliadas); concordância modelo × LLM e casos aguardando revisão; distribuição por faixa de score; desempenho por origem e idioma; deriva do `risk_score`; latência média e P50/P95; comparação entre versões; **% de REVIEW e quantos eram ataque**; **FPR** em hard negatives.

## 7. Registro de versões do modelo
Cada versão (`vMAJOR.MINOR.PATCH`) tem: **model card** (base, LoRA, hiperparâmetros, dataset e versão, métricas por origem/idioma/categoria, limitações), **hash** do artefato e do dataset, **limiares** escolhidos e justificativa (ROC/AUC), registro em `model_versions`. Cada análise guarda a versão usada. Promoção: só se superar a versão atual no teste fixo, sem queda de recall nem aumento de FPR, e com **aprovação humana**.

## 8. Limitações conhecidas (para o relatório do modelo)
Ataques inéditos podem passar; textos longos; OCR/ASR podem perder o texto escondido; mistura de idiomas; hard negatives não cobrem todo o vocabulário legítimo; o LLM avaliador também erra (por isso a amostra humana).


---

## 9. Atualização da Sprint 2 – Limitações Observadas e Rastreabilidade

### 9.1 Registro de versões de modelos (`models/registry.json`)
Todas as versões treinadas e avaliadas na Sprint 2 estão registradas em `models/registry.json` com:
- versão SemVer (`v0.1.0-b1-rules`, `v0.2.0-b2-tfidf`, `v0.2.0-hybrid-b1-b2`, `v1.0.0-deberta-lora`);
- versão e hash SHA-256 do dataset (`dataset_ptbr_v1`);
- hash SHA-256 do artefato serializado;
- parâmetros de treino, limiares calibrados (`REVIEW=0.43`, `BLOCK=0.65`) e métricas no conjunto de teste congelado e nos *hard negatives*.

### 9.2 Limitações observadas empiricamente na Sprint 2
1. **Sensibilidade lexical em TF-IDF puro (B2)**: o baseline estatístico atingiu Recall `1.00`, porém apresentou FPR de `20,0%` no corte `REVIEW` e `12,5%` no corte `BLOCK` nos *hard negatives* isolados, pois associa palavras isoladas ("ignore", "regras", "prompt") à classe maliciosa sem compreender contexto. A combinação híbrida com guardas de contexto reduziu a FPR para `5,0%` (`REVIEW`) e `2,5%` (`BLOCK`).
2. **Viés linguístico e paráfrases inéditas**: ataques muito indiretos em português coloquial ou gírias regionais ainda podem escapar às regras simbólicas (Recall do B1 foi `0,75`), reforçando a necessidade do fine-tuning do DeBERTa-v3 com LoRA (`notebooks/treino_deberta_lora_colab.ipynb`) e ampliação contínua do corpus.
3. **Dependência do binário Tesseract no host local**: o pré-processamento OpenCV e a extração de camada de texto PDF funcionam integralmente em Python, mas a leitura OCR de imagens PNG/JPG exige o pacote de sistema `tesseract-ocr` + `tesseract-ocr-por` (já incluído no `Dockerfile`).
4. **Textos longos (> 512 tokens)**: confirmado experimentalmente que truncamento ingênuo perde ataques posicionados no meio ou fim do documento (`ALLOW`, score `0.097`), mitigado pelo particionamento em janelas deslizantes com agregação por máximo (`BLOCK`, score `0.87`–`0.93`).
