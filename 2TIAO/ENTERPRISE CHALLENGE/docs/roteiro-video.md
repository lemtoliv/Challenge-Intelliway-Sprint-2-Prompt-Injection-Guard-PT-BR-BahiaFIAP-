# Roteiro do vídeo (até 5 minutos)

Publicar no **YouTube como “não listado”**, com narração humana (ou legendas). Colocar o link no README e no `.txt` da entrega.
Sugestão: gravar a tela navegando pelo README + diagramas, com os integrantes se revezando na fala.

| Tempo | Seção | O que falar / mostrar |
|---|---|---|
| 0:00–0:20 | Abertura | Grupo, integrantes, desafio Intelliway, objetivo: serviço de detecção de prompt injection em PT-BR via API + portal |
| 0:20–1:00 | Problema | O que é injeção direta e indireta; exemplo do e-mail com fonte branca; por que PT-BR é difícil e por que os detectores erram nos dois sentidos |
| 1:00–1:40 | User Stories | Mostrar as P0 por épico (MOT, API, ADM, ENT), as P1 escolhidas (US-MOT-05 áudio e RNF-GOV-01) e os diferenciais; perfis: consumidor, time de dev, analista, PO |
| 1:40–2:25 | Dados | Fontes e licenças; split 70/15/15 por grupo; mostrar 1 ataque direto, 1 indireto e 1 hard negative; IA Generativa só para dados, com revisão humana |
| 2:25–3:10 | Motor | Pré-processamento; baselines (regras e TF-IDF); DeBERTa + LoRA em CPU; métricas (precision, recall, F1, AUC) |
| 3:10–4:00 | Arquitetura | Diagrama: consumidor RPA → API → OCR/motor → registro → portal; fluxo de imagem; contrato JSON (`text`, `source_type` → `decision`, `risk_score`, `trace_id`); regra “sem LLM na API” (LLM só no avaliador do portal) |
| 4:00–4:30 | Portal e governança | Wireframes (login, painel, histórico, revisão de divergências modelo × LLM, exportação); riscos LGPD, licenças, retenção |
| 4:30–5:00 | Próximos passos | Roadmap das Sprints 2–5, Kanban no Trello, divisão de tarefas; encerramento |

## Checklist antes de publicar
- [ ] Duração ≤ 5:00
- [ ] Voz clara ou legendas
- [ ] Visibilidade **Não listado**
- [ ] Link no README (seção “Vídeo de apresentação”) e no arquivo `.txt`
