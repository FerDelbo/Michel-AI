# Relatório de qualidade dos dados

> Gerado automaticamente por `python -m emporio_agent.ingestion.load_csv`. Não edite à mão.
> Decisões e suposições estão em [DATA_NOTES.md](DATA_NOTES.md).

## Linhas carregadas

| Tabela | Linhas |
|---|---|
| categories | 9 |
| products | 65 |
| customers | 50 |
| promotions | 25 |
| orders | 20 |
| order_items | 22 |

## Problemas encontrados

Tratamentos: **anulado** (valor removido na carga), **corrigido** (regra determinística), **registrado** (mantido; sem correção segura).

| Regra | Severidade | Tratamento | Tabela | Registros |
|---|---|---|---|---|
| `descricao_contradiz_nome_ou_specs` | alta | anulado | products | 135, 136, 137, 139, 140, 142, 144 |
| `email_compartilhado_entre_clientes` | média | registrado | customers | 11, 43 |
| `specs_sem_variacao_na_categoria` | média | registrado | products | 135, 136, 137, 138, 139, 140, 141, 142, 143, 144 |
| `specs_strings_ambiguo` | média | corrigido | products | 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92 (+47) |
| `total_pedido_diverge_dos_itens` | média | registrado | orders | 3, 20 |
| `categoria_sem_produtos` | baixa | registrado | categories | 6, 7, 8 |
| `produto_em_breve_em_pedido_entregue` | baixa | registrado | orders | 3 |
| `specs_valores_em_ingles` | baixa | corrigido | products | 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97 (+19) |

## Detalhes

### `descricao_contradiz_nome_ou_specs`

A descrição cita outra marca ou outras especificações. Mantê-la faria a busca e o agente informarem dados errados (política 7.1).

- 135 "Music Man Bass 1X" descrito como "Fender Jazz Bass"

### `email_compartilhado_entre_clientes`

Provável cadastro duplicado. O e-mail não é único no schema; a validação de identidade compara com o cliente DO PEDIDO, então não há ambiguidade.

- bruno.martins@jmail.com: clientes [11, 43]

### `specs_sem_variacao_na_categoria`

Todos os produtos da categoria têm specs idênticas, o que sugere valores de preenchimento. Sem correção segura: o agente deve evitar afirmar esses detalhes como diferencial de um produto.

- categoria 2: {"body": "Ash", "neck": "Maple", "string_count": 4}
- categoria 3: {"shells": "Maple", "pieces": 5, "hardware_included": true}
- categoria 4: {"keys": 61, "type": "Sintetizador", "polyphony": 128}

### `specs_strings_ambiguo`

"strings" é o material das cordas em violões/ukuleles e a quantidade em guitarras/baixos. Separado em "string_material" e "string_count".

### `total_pedido_diverge_dos_itens`

O total não bate com a soma dos itens a preço atual, e order_items não guarda o preço unitário. Suposição: total_brl é o valor efetivamente cobrado. O agente informa o total_brl e nunca recalcula.

- pedido 3: total 3450 × itens 3498
- pedido 20: total 1400 × itens 1488

### `categoria_sem_produtos`

O manual diz que a loja vende esses instrumentos. Suposição: catálogo parcial. O agente não afirma que a loja não trabalha com a categoria.

- Instrumentos de Sopro (Madeiras)
- Instrumentos de Sopro (Metais)
- Cordas Orquestrais

### `produto_em_breve_em_pedido_entregue`

Pedido enviado/entregue contém produto hoje 'coming_soon'. Suposição: o status reflete o catálogo atual (novo lote) e não invalida pedidos antigos.

### `specs_valores_em_ingles`

Valores em inglês convivem com o equivalente em português ("Mahogany"/"Mogno", "Black"/"Preto", "steel"/"Aço" no nome). Padronizados em português.
