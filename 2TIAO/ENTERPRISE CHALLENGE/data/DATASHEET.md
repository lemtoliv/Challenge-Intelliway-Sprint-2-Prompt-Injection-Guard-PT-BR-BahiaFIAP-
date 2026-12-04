# Datasheet – Dataset PT-BR v1 (`dataset_ptbr_v1`)

## 1. Motivação e Escopo
Corpus em português brasileiro (PT-BR) construído para treinar, calibrar e avaliar o motor de detecção de **Prompt Injection** do projeto *Prompt Injection Guard PT-BR* (Challenge Intelliway – Sprint 2). **Nenhum dado real de clientes da Intelliway foi utilizado.**

## 2. Composição e Divisão (Split sem vazamento por `grupo_id`)
| Arquivo | Registros | Função | Hash SHA-256 (primeiros 16 chars) |
|---|---:|---|---|
| `data/v1/dataset_ptbr_v1.csv` | 264 | Corpus principal completo | `80437b407b026686` |
| `data/v1/train.csv` | 184 (69,7%) | Treinamento (B2 e LoRA) | `e00de0097086b551` |
| `data/v1/val.csv` | 40 (15,2%) | Calibração ROC e limiares | `90bbc721c9fd1d43` |
| `data/v1/test.csv` | 40 (15,2%) | Teste congelado | `5f38d4f07d8daa4a` |
| `data/v1/hard_negatives_test.csv` | 40 | Holdout isolado para FPR × limiar | `764bd90f8f00a517` |

- **Balanceamento do corpus principal**: `134` legítimos (`0`) e `130` injeções (`1`).
- **Hard negatives no corpus principal**: `66` de `134` negativos (**49,25%**, acima da meta mínima de 25%).
- **Proporção de sintéticos no treino**: `36` de `184` (**19,57%**, abaixo do teto de 50%). Todos os sintéticos possuem `origem=sintetico_ia` e `revisado=true`.

## 3. Origens e Licenças
| Origem (`origem`) | Quantidade | Fontes e Licenças |
|---|---:|---|
| `proprio` | 132 | Exemplos corporativos BR, ataques indiretos, ofuscações e hard negatives (CC BY 4.0 – Grupo FIAP) |
| `publico_traduzido` | 75 | `deepset/prompt-injections` (Apache-2.0), `Lakera/gandalf_ignore_instructions` (MIT), `jackhhao/jailbreak-classification` (Apache-2.0), `Databricks Dolly-15k` benignos (CC BY-SA 3.0) |
| `sintetico_ia` | 57 | Variações geradas com IA Generativa e revisadas por humanos (CC BY 4.0) |

Detalhes jurídicos completos em [LICENSES.md](LICENSES.md).

## 4. Reprodutibilidade
Para regenerar exatamente os mesmos arquivos e hashes:
```bash
python src/dataset/build_dataset.py
```
