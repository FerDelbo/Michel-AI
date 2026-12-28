-- Executado automaticamente na primeira subida do container.
-- pgvector: armazenamento e busca de embeddings
CREATE EXTENSION IF NOT EXISTS vector;
-- unaccent: normaliza acentos na busca full-text ("violao" encontra "violão")
CREATE EXTENSION IF NOT EXISTS unaccent;
