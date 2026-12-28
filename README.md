# Empório da Música: Agente de Atendimento

Agente de atendimento por texto para a **Empório da Música**, loja fictícia de instrumentos musicais
em Campo Grande/MS. O agente responde dúvidas sobre produtos, preços, estoque, pedidos e políticas
da loja, consultando um banco PostgreSQL e um RAG sobre o manual de políticas.

> 🚧 Em desenvolvimento.

## Stack

| Camada | Escolha |
|---|---|
| Linguagem / deps | Python 3.12 + [uv](https://docs.astral.sh/uv/) |
| Banco | PostgreSQL 17 + pgvector (Docker) |
| Agente | LangChain + LangGraph (ReAct com tools) |
| LLM | Google Gemini (free tier) |
| Embeddings | A definir por benchmark (BERTimbau × alternativas) |

## Estrutura

```
├── data/                  # dados brutos fornecidos (CSVs + manual de políticas em PDF)
├── db/init/               # SQL executado na 1ª subida do Postgres (extensões)
├── src/emporio_agent/
│   ├── config.py          # configuração via .env
│   ├── db/                # conexão e schema
│   ├── ingestion/         # CSV → Postgres, PDF → chunks + embeddings
│   ├── retrieval/         # busca híbrida (vetor + full-text)
│   ├── tools/             # tools expostas ao agente
│   ├── agent/             # grafo LangGraph, prompts, persona
│   └── interface/         # CLI / API / UI
├── notebooks/             # benchmark de embeddings
├── evals/                 # avaliação do agente
├── tests/
└── docs/conversations/    # exemplos de interação
```

## Como rodar

Pré-requisitos: Docker e uv.

```bash
cp .env.example .env              # preencha GOOGLE_API_KEY
uv sync                           # instala dependências
docker compose up -d --wait       # sobe Postgres + pgvector
uv run python -m emporio_agent.db.check   # valida conexão e extensões
```
