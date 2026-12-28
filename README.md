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
uv run python -m emporio_agent.ingestion.load_csv   # cria o schema e carrega os CSVs
uv run pytest                     # testes (os de integração exigem o banco populado)
```

## Dados

A ingestão é um pipeline em quatro etapas (`src/emporio_agent/ingestion/`):

```
CSV (bruto, intocado) → 1. validar → 2. limpar → 3. checar → 4. carregar → Postgres
                         Pydantic     anula/       registra     transação
                         (rejeita)    corrige      (relatório)  única
```

A decisão central foi separar **cenários de negócio** de **defeitos de dados**. Produtos
descontinuados, promoções expiradas e estoque zerado são situações reais que o manual de
políticas manda o agente tratar, então ficam intactos. Descrições que contradizem o produto,
specs inconsistentes e totais divergentes são defeitos e recebem um tratamento declarado:
anulado, corrigido ou registrado.

- [docs/data_quality_report.md](docs/data_quality_report.md): relatório **gerado** a cada ingestão
- [docs/DATA_NOTES.md](docs/DATA_NOTES.md): classificação, decisões e suposições

A view `vw_catalogo` centraliza as regras de disponibilidade e de preço (promoção ativa e
desconto do PIX, que não acumula com promoção, conforme a política 6.2).
