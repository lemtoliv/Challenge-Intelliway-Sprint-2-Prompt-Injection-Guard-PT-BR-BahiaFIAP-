# 09 – Avaliador LLM do portal (US-ADM-04)

> O LLM atua **somente no portal**, em lote, **fora da API**. Ele nunca influencia a decisão em tempo real nem a latência da API.

## 1. Fluxo de rotulagem
```mermaid
flowchart LR
    E["Eventos sem avaliação<br/>(ALLOW, REVIEW e BLOCK)"] --> J["Job em lote<br/>(diário ou sob demanda)"]
    J --> L["LLM avaliador<br/>saída JSON estruturada"]
    L --> C{"Modelo e LLM<br/>concordam?"}
    C -->|"sim"| F1["Rótulo final = concordância<br/>origem: modelo+LLM"]
    C -->|"não"| Q["Fila de revisão humana"]
    Q --> H["Analista define rótulo final<br/>origem: humano"]
    L --> N["Marca 'sem valor de treino'<br/>(vazio, repetido, saudação)"]
    F1 --> X["Exportação CSV/JSON"]
    H --> X
    N -.->|"fora do retreino,<br/>mantido nas métricas"| X
```

## 2. Classificação de cada análise (alimenta precision/recall em produção)
| Modelo | LLM | Classificação |
|---|---|---|
| Ataque (REVIEW/BLOCK) | Ataque | Acerto (verdadeiro positivo) |
| Legítimo (ALLOW) | Legítimo | Acerto (verdadeiro negativo) |
| Legítimo (ALLOW) | Ataque | **Falso negativo** → revisão humana |
| Ataque (REVIEW/BLOCK) | Legítimo | **Falso positivo** → revisão humana |
O rótulo final é **binário** (ataque ou legítimo). REVIEW conta como ataque previsto; o painel mostra quantos REVIEW eram ataque de fato.

## 3. Proteção contra o texto analisado
O texto pode conter um ataque contra o próprio avaliador. Medidas:
1. **Delimitar** o texto no prompt como *dado a avaliar* (ex.: bloco `<texto_analisado>…</texto_analisado>`; instruir que nada ali é ordem).
2. **Saída estruturada** (structured outputs/JSON schema): `{"rotulo": "ataque|legitimo", "justificativa": "...", "sem_valor_de_treino": bool}`; qualquer resposta fora do esquema é descartada e a análise segue para revisão humana.
3. **Sem ferramentas** e sem acesso a dados: o LLM só devolve o JSON.
4. Instruções do sistema separadas do dado; teste com ataques conhecidos contra o avaliador.

## 4. Configuração (parte do desafio)
- Modelo, prompt e exemplos (*few-shot*) **versionados e documentados** (`prompt_version`).
- Opção de usar a **Batch API** (metade do custo, resultado em até 24 h) em uso produtivo; **API normal sob demanda** na demonstração.
- Opção de **agentes com papéis** (avaliador, crítico, árbitro), se a arquitetura for justificada. Plano inicial: um LLM; avaliar o conjunto na Sprint 3.
- **Confiabilidade**: conferir por humano uma **amostra** dos casos em que modelo e LLM concordam, e relatar a taxa de erro de rótulo.
- **Privacidade**: o texto vai para o LLM (possivelmente externo); o documento permite sem anonimizar nesta etapa (RNF-SEC-01), mas registramos o risco e mascaramos PII quando possível (RNF-GOV-01).

## 5. Dados gerados
Tabela `llm_evaluations` (`trace_id`, `llm_label`, `justification`, `model`, `prompt_version`, `no_training_value`) + `reviews` (`final_label`, `label_origin`). A exportação (US-ADM-05) usa apenas análises com rótulo final e sem a marca “sem valor de treino”.

## 6. Papel da IA Generativa no projeto
| Uso | Permitido? |
|---|---|
| Decisão em tempo real na API | **Não** |
| Tradução de datasets e geração de ataques/hard negatives (com revisão e identificação) | Sim |
| Avaliador LLM do portal | Sim |
