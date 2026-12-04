-- =====================================================================
-- Banco do Conversor de Preços (SQLite)
-- Este arquivo CRIA as tabelas. Ele é executado pelo back-end ao iniciar.
-- "IF NOT EXISTS": se a tabela já existe, não faz nada (não apaga dados).
-- =====================================================================


-- ---------------------------------------------------------------------
-- COMPRAS: uma "sessão de compras" do viajante.
-- Guarda o par de moedas: em que moeda estão os preços (origem)
-- e para qual moeda queremos converter (destino).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS compras (
    -- INTEGER PRIMARY KEY AUTOINCREMENT: o SQLite gera o id sozinho (1, 2, 3...)
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Códigos ISO de 3 letras (ex.: 'MXN', 'BRL').
    -- CHECK: o banco recusa qualquer valor que não tenha 3 letras.
    moeda_origem  TEXT    NOT NULL CHECK (length(moeda_origem) = 3),
    moeda_destino TEXT    NOT NULL CHECK (length(moeda_destino) = 3),
    -- DEFAULT: se ninguém informar a data, o banco preenche com "agora" (UTC)
    data          TEXT    NOT NULL DEFAULT (datetime('now'))
);


-- ---------------------------------------------------------------------
-- ITENS: os produtos de cada compra.
-- O preço fica SEMPRE na moeda de origem da compra; o valor convertido
-- não é guardado: é calculado na consulta, com a cotação mais recente.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS itens (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Chave estrangeira (FOREIGN KEY): liga o item à sua compra.
    -- ON DELETE CASCADE: se a compra for apagada, os itens dela também são.
    compra_id   INTEGER NOT NULL REFERENCES compras (id) ON DELETE CASCADE,
    -- Descrição é opcional (pode ficar NULL)
    descricao   TEXT,
    -- REAL = número com casas decimais. O preço precisa ser positivo.
    preco       REAL    NOT NULL CHECK (preco > 0),
    -- Mesmos limites do campo "Qtd." do front-end (1 a 99)
    quantidade  INTEGER NOT NULL DEFAULT 1 CHECK (quantidade BETWEEN 1 AND 99)
);


-- ---------------------------------------------------------------------
-- COTACOES: cache das taxas de câmbio vindas da API Frankfurter.
-- A Frankfurter só muda a taxa 1x por dia útil, então guardamos a do dia
-- e evitamos chamar a API a cada item. Se a API cair, usamos a última salva.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cotacoes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    origem   TEXT    NOT NULL CHECK (length(origem) = 3),
    destino  TEXT    NOT NULL CHECK (length(destino) = 3),
    -- Quanto vale 1 unidade da origem na moeda de destino (ex.: 1 MXN = 0.28221 BRL)
    taxa     REAL    NOT NULL CHECK (taxa > 0),
    -- Data da cotação informada pela API, no formato 'AAAA-MM-DD'
    data     TEXT    NOT NULL,
    -- UNIQUE: não pode haver duas cotações do mesmo par de moedas no mesmo dia
    UNIQUE (origem, destino, data)
);
