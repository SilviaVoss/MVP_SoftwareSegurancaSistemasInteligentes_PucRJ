"""Consultas SQL do projeto (SQL puro, sem ORM).

Cada função recebe uma conexão aberta (`con`, criada com db.conexao.conectar)
e quem chama decide quando abrir e fechar. Assim várias consultas podem
usar a mesma conexão.

Os valores entram SEMPRE com "?" (parâmetros), nunca colados no texto do SQL.
O sqlite3 trata os valores com segurança: isso impede SQL Injection.
"""


# =====================================================================
# COTAÇÕES (cache da API Frankfurter)
# =====================================================================

def buscar_cotacao_salva(con, de, para, data=None):
    """Procura uma cotação salva do par de moedas `de` -> `para`.

    - Com `data` ('AAAA-MM-DD'): só a cotação daquele dia.
    - Sem `data`: a cotação MAIS RECENTE que existir (usada quando a API cai).
    Devolve um dicionário {"de", "para", "taxa", "data"} ou None se não achar.
    """
    # "AS de": renomeia a coluna no resultado (origem -> de),
    # para devolver no mesmo formato do contrato da API.
    sql = """
        SELECT origem AS de, destino AS para, taxa, data
        FROM cotacoes
        WHERE origem = ? AND destino = ?
    """
    parametros = [de, para]

    if data is not None:
        sql += " AND data = ?"
        parametros.append(data)

    # ORDER BY data DESC: da mais nova para a mais antiga.
    # LIMIT 1: fica só com a primeira linha (a mais recente).
    # (Funciona porque as datas estão no formato AAAA-MM-DD, que ordena certo como texto.)
    sql += " ORDER BY data DESC LIMIT 1"

    # fetchone(): pega uma linha só (ou None se não houver nenhuma)
    linha = con.execute(sql, parametros).fetchone()

    # dict(linha): converte o sqlite3.Row em dicionário comum
    return dict(linha) if linha else None


def salvar_cotacao(con, cotacao):
    """Grava uma cotação no cache.

    `cotacao` é o dicionário devolvido por services.cambio.buscar_cotacao:
    {"de": "MXN", "para": "BRL", "taxa": 0.288, "data": "2026-12-04"}.
    """
    # INSERT OR IGNORE: se já existir uma cotação do mesmo par na mesma data
    # (a regra UNIQUE do schema.sql), o SQLite ignora em vez de dar erro.
    # Acontece, por exemplo, no fim de semana: a API devolve de novo a de sexta.
    con.execute(
        """
        INSERT OR IGNORE INTO cotacoes (origem, destino, taxa, data)
        VALUES (?, ?, ?, ?)
        """,
        (cotacao["de"], cotacao["para"], cotacao["taxa"], cotacao["data"]),
    )
    # commit(): confirma a gravação. Sem ele, o INSERT se perde ao fechar a conexão.
    con.commit()


# =====================================================================
# COMPRAS E ITENS
# =====================================================================

# Trecho de SQL reaproveitado nas consultas de itens e de totais:
# "qual taxa usar para converter esta compra?"
#
# - LEFT JOIN cotacoes ... ct.id = (subconsulta): liga a compra à cotação MAIS
#   RECENTE do seu par de moedas. A subconsulta (o SELECT entre parênteses)
#   escolhe o id dessa cotação. LEFT JOIN (e não JOIN): se não houver cotação
#   salva, a compra aparece mesmo assim, com a taxa vazia (NULL).
# - CASE: se as duas moedas forem iguais (BRL -> BRL), a taxa é 1
#   (esse par nunca é salvo em cotacoes, então o LEFT JOIN viria vazio).
JUNCAO_COTACAO = """
    LEFT JOIN cotacoes ct ON ct.id = (
        SELECT id FROM cotacoes
        WHERE origem = c.moeda_origem AND destino = c.moeda_destino
        ORDER BY data DESC
        LIMIT 1
    )
"""
TAXA = "CASE WHEN c.moeda_origem = c.moeda_destino THEN 1.0 ELSE ct.taxa END"


def criar_compra(con, moeda_origem, moeda_destino):
    """Cria uma compra vazia e devolve o id gerado pelo banco."""
    cursor = con.execute(
        "INSERT INTO compras (moeda_origem, moeda_destino) VALUES (?, ?)",
        (moeda_origem, moeda_destino),
    )
    con.commit()
    # lastrowid: o id que o AUTOINCREMENT acabou de gerar
    return cursor.lastrowid


def buscar_compra(con, compra_id):
    """Dados básicos da compra (id e moedas), ou None se não existir."""
    linha = con.execute(
        "SELECT id, moeda_origem, moeda_destino FROM compras WHERE id = ?",
        (compra_id,),  # a vírgula faz disso uma tupla de 1 elemento
    ).fetchone()
    return dict(linha) if linha else None


def adicionar_item(con, compra_id, descricao, preco, quantidade):
    """Inclui um item na compra e devolve o id do item."""
    cursor = con.execute(
        """
        INSERT INTO itens (compra_id, descricao, preco, quantidade)
        VALUES (?, ?, ?, ?)
        """,
        (compra_id, descricao, preco, quantidade),
    )
    con.commit()
    return cursor.lastrowid


def remover_item(con, compra_id, item_id):
    """Remove um item. Devolve True se removeu, False se não achou.

    O WHERE confere o item E a compra: assim não dá para apagar, pela
    compra 1, um item que pertence à compra 2.
    """
    cursor = con.execute(
        "DELETE FROM itens WHERE id = ? AND compra_id = ?",
        (item_id, compra_id),
    )
    con.commit()
    # rowcount: quantas linhas o comando afetou (1 = removeu, 0 = não achou)
    return cursor.rowcount > 0


def listar_itens(con, compra_id):
    """Itens da compra com os subtotais na moeda de origem e de destino.

    JOIN compras <-> itens <-> cotacoes (a mais recente).
    Se não houver cotação, subtotal_destino vem None.
    """
    linhas = con.execute(
        f"""
        SELECT i.id,
               i.descricao,
               i.preco,
               i.quantidade,
               ROUND(i.preco * i.quantidade, 2)               AS subtotal_origem,
               ROUND(i.preco * i.quantidade * {TAXA}, 2)      AS subtotal_destino
        FROM compras c
        JOIN itens i ON i.compra_id = c.id
        {JUNCAO_COTACAO}
        WHERE c.id = ?
        ORDER BY i.id
        """,
        (compra_id,),
    ).fetchall()
    # fetchall(): todas as linhas; convertemos cada uma em dicionário
    return [dict(linha) for linha in linhas]


def calcular_totais(con, compra_id):
    """Totais da compra: SUM(preco * quantidade), na origem e convertido.

    LEFT JOIN itens: uma compra SEM itens também aparece (totais 0).
    COALESCE(x, 0): troca NULL por 0 (o SUM de "nada" é NULL, não 0).
    GROUP BY c.id: agrupa todos os itens da compra numa linha só.
    """
    linha = con.execute(
        f"""
        SELECT ROUND(COALESCE(SUM(i.preco * i.quantidade), 0), 2)          AS total_origem,
               ROUND(COALESCE(SUM(i.preco * i.quantidade), 0) * {TAXA}, 2) AS total_destino
        FROM compras c
        LEFT JOIN itens i ON i.compra_id = c.id
        {JUNCAO_COTACAO}
        WHERE c.id = ?
        GROUP BY c.id
        """,
        (compra_id,),
    ).fetchone()
    return dict(linha) if linha else None
