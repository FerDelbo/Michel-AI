# Notas sobre os dados: decisões e suposições

Três documentos, com papéis diferentes:

| Documento | Papel |
|---|---|
| [`notes.txt`](notes.txt) | Auditoria manual inicial, feita lendo os CSVs |
| [`data_quality_report.md`](data_quality_report.md) | **Gerado pelo pipeline** a cada ingestão: o que foi encontrado e como foi tratado |
| Este arquivo | O **raciocínio**: como os problemas foram classificados e por quê |

## Princípio: cenário de negócio ≠ defeito de dado

A auditoria encontrou dois tipos de "problema", e tratá-los da mesma forma seria um erro.

### Cenários de negócio: mantidos intactos e tratados pelo agente
São situações legítimas de uma loja real, e o manual de políticas diz como reagir a elas.
Limpar esses dados impediria o agente de ser testado nos cenários que a própria política prevê.

| Dado | Política | Comportamento esperado do agente |
|---|---|---|
| Produto `discontinued` (113, 136) | 7.3 | Informar e oferecer equivalentes |
| Estoque zerado (96) | 7.3 | Informar e sugerir alternativas disponíveis |
| `coming_soon` (130) | não prevista: suposição | Não oferecer como disponível; informar que chega em breve |
| 21 promoções inativas | 7.3 | Dizer com transparência que a promoção terminou e mostrar o preço atual |
| Pedidos cancelados com motivo (17 a 20) | 7.2 | Explicar o motivo registrado |
| Pedidos sem rastreio (`pending`/`confirmed`) | 5.3 | Explicar que o código é enviado no despacho |

A view `vw_catalogo` traduz esses estados (`availability`, `promo_price`, `pix_price`) para
que todas as tools os apliquem do mesmo jeito.

### Defeitos de dados: tratados no pipeline de ingestão
Inconsistências que nenhuma política explica. O pipeline (`src/emporio_agent/ingestion/`)
aplica um tratamento declarado a cada uma:

| Tratamento | Quando | Exemplo |
|---|---|---|
| **anulado** | O valor está errado e mantê-lo causaria uma resposta errada | Descrição que cita outra marca |
| **corrigido** | Existe uma regra determinística e segura | `"steel"` → `"aço"`, `"strings"` separado em dois campos |
| **registrado** | Não há correção segura; inventar seria pior | Total do pedido ≠ soma dos itens |

A lista completa, com os registros afetados, está no [relatório gerado](data_quality_report.md).

**Defesa em profundidade:** mesmo com o pipeline, o agente não deve confiar cegamente nos
dados. Ele sempre consulta antes de afirmar preço ou estoque, nunca recalcula o total de um
pedido e diz que vai confirmar com a equipe quando falta informação.

## Decisões

### Descrições contraditórias → anuladas
7 produtos do lote 135 a 144 têm descrição que contradiz nome e specs (ex.: "Music Man Bass 1X"
descrito como "Fender Jazz Bass"). A descrição é anulada na carga e o CSV continua intacto.
Assim a busca não indexa o texto errado e o agente não o repete (política 7.1: informação
incorreta pode configurar propaganda enganosa). Nome, preço, estoque e specs continuam disponíveis.

Alternativas descartadas: uma flag (cada consumidor teria que lembrar de aplicá-la), reescrever
o texto (seria inventar conteúdo) e remover os produtos (perderia itens reais à venda).

**Limitação:** a lista é curada à mão (`UNRELIABLE_DESCRIPTION_IDS` em `cleaning.py`), porque a
detecção automática por marca deu falsos positivos. Em produção, uma checagem automática
**sinalizaria para revisão humana** em vez de anular.

### Specs → padronizadas
- `strings` tinha dois significados: material em violões e ukuleles (`nylon`, `steel`) e quantidade
  em guitarras e baixos (`6`, `4`). Virou `string_material` ou `string_count`.
- Valores em inglês que conviviam com o equivalente em português (`Mahogany`/`Mogno`,
  `Black`/`Preto`, `steel` com "Aço" no nome) foram **padronizados em português**, a língua do
  cliente, para que "violão de aço" funcione como filtro. Nomes de madeira de uso corrente no
  Brasil (Spruce, Maple, Alder) e nomes de acabamento (Heritage Cherry Sunburst) foram mantidos.
- Tipos corretos: `electronics` e `hardware_included` viraram booleanos, e `keys`, `pieces`,
  `polyphony` e `string_count` viraram inteiros. Isso permite filtros como
  `(specs->>'electronics')::boolean`.

### Specs sem variação no lote 135 a 144 → registrado
Todos os baixos têm `Ash/Maple/4 cordas`, todas as baterias `Maple/5 peças` e todos os teclados
`61 teclas/128 vozes`, inclusive o Nord, que a descrição chamava de piano de palco. Isso sugere
valores de preenchimento. Não há correção segura, então o agente não deve usar esses detalhes
como diferencial do produto.

### Validação de formato → no Python, antes do banco
Telefone, e-mail, rastreio e forma de pagamento são validados e normalizados em
`src/emporio_agent/validators.py`. O telefone é gravado só com dígitos (`67984321098`) e o e-mail
em minúsculas. O mesmo validador será aplicado ao que o cliente digitar no chat. O schema guarda
as regras **estruturais**: tipos, NOT NULL, FKs, faixas de valores e "enviado exige rastreio".

## Suposições

| Situação | Suposição adotada |
|---|---|
| Total dos pedidos 3 e 20 ≠ soma dos itens | `total_brl` é o valor efetivamente cobrado (preço histórico ou desconto). O agente informa o total e nunca recalcula. |
| Pedido 3 entregue com produto hoje `coming_soon` | O status reflete o catálogo **atual** (novo lote) e não invalida pedidos antigos. |
| Clientes 11 e 43 com o mesmo e-mail | Cadastro duplicado. O e-mail não é único; a validação de identidade compara com o cliente **do pedido**. |
| Categorias 6, 7 e 8 sem produtos | Catálogo parcial. O agente não afirma que a loja não trabalha com a categoria. |
| Pedidos entre 2025-10 e 2026-03 | Prazos (ex.: 7 dias de arrependimento) usam uma data de referência configurável (`REFERENCE_DATE`), para exemplos reproduzíveis. |

## Manual de políticas (tratado na fase 2)
- O WhatsApp aparece como **(67) 3341-4444** (seção 1.2) e como **(67) 3321-4500** (seção 7).
- O e-mail aparece como `contato@emporiodamusica.com.br` (capa) e como
  `contato@empóriodamusica.com.br` (seção 1.2; um domínio com acento é improvável).
