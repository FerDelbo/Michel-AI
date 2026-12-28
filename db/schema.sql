DROP VIEW IF EXISTS vw_catalogo;
DROP TABLE IF EXISTS order_items, orders, promotions, customers, products, categories CASCADE;

CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(500)
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    category_id INTEGER NOT NULL,
    name VARCHAR(150) NOT NULL UNIQUE,
    description VARCHAR(1000), -- NULL quando a descrição original contradiz nome/specs (DATA_NOTES.md)
    price_brl NUMERIC(10, 2) NOT NULL CHECK (price_brl > 0),
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
    status VARCHAR(20) NOT NULL CHECK (status IN ('active', 'discontinued', 'coming_soon')),
    specs JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at DATE NOT NULL,
    FOREIGN KEY (category_id) REFERENCES categories (category_id) ON DELETE CASCADE
);

CREATE TABLE customers (
    customer_id  INTEGER PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    phone VARCHAR(11) NOT NULL, -- só dígitos (DDD + número), normalizado por validators.normalize_phone
    email VARCHAR(254) NOT NULL CHECK (email = lower(email)), -- email NÃO é único: clientes 11 e 43 compartilham o mesmo endereço
    city VARCHAR(100) NOT NULL
);

CREATE TABLE promotions (
    promotion_id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    discount_percent NUMERIC(5, 2) NOT NULL CHECK (discount_percent > 0 AND discount_percent < 100),
    description VARCHAR(100) NOT NULL,
    is_active BOOLEAN NOT NULL
);
-- Regra de negócio, não desempenho. Política 6.2: promoções não são cumulativas,
-- então cada produto tem no máximo uma promoção ativa. O banco recusa a segunda.
CREATE UNIQUE INDEX uq_promotions_one_active ON promotions (product_id) WHERE is_active;

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (customer_id),
    order_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('pending', 'confirmed', 'shipped', 'delivered', 'cancelled')),
    total_brl NUMERIC(10, 2) NOT NULL CHECK (total_brl >= 0),
    payment_method VARCHAR(20) NOT NULL, -- validado por validators.validate_payment_method
    tracking_code VARCHAR(13), -- validado por validators.validate_tracking_code
    estimated_delivery DATE CHECK (estimated_delivery >= order_date),
    notes VARCHAR(500),
    CHECK (status NOT IN ('shipped', 'delivered') OR tracking_code IS NOT NULL)
);

CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders (order_id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);

-- Catálogo pronto para consumo pelas tools: categoria, disponibilidade e preços calculados.
-- Regras (manual de políticas):
--   3.   PIX tem 5% de desconto sobre o preço de tabela
--   6.2. Promoções não são cumulativas: PIX não se aplica sobre preço promocional
CREATE VIEW vw_catalogo AS
SELECT
    p.product_id,
    p.name,
    c.category_id,
    c.name AS category,
    p.description,
    p.specs,
    p.status,
    p.stock_quantity,
    CASE
        WHEN p.status = 'discontinued' THEN 'descontinuado'
        WHEN p.status = 'coming_soon'  THEN 'em_breve'
        WHEN p.stock_quantity = 0      THEN 'esgotado'
        ELSE 'disponivel'
    END AS availability,
    p.price_brl AS list_price,
    pr.discount_percent,
    pr.description AS promotion_name,
    CASE
        WHEN pr.promotion_id IS NOT NULL
        THEN round(p.price_brl * (1 - pr.discount_percent / 100), 2)
    END AS promo_price,
    CASE
        WHEN pr.promotion_id IS NULL THEN round(p.price_brl * 0.95, 2)
    END AS pix_price
FROM products p
JOIN categories c ON c.category_id = p.category_id
LEFT JOIN promotions pr ON pr.product_id = p.product_id AND pr.is_active;
