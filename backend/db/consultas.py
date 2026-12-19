"""Consultas ao banco de dados do projeto.

Este arquivo reúne todos os comandos SQL do projeto.

O banco de dados apenas guarda e devolve os dados. Ele não faz contas.
Os subtotais, os totais e a conversão de moeda são calculados pelo Python,
no arquivo services/compras.py.

Todas as funções deste arquivo recebem uma conexão já aberta, no parâmetro
`con`. A função chama a consulta, usando
conectar() do arquivo db/conexao.py. Essa mesma função também fecha a conexão
no final. Assim, uma função pode fazer várias consultas seguidas usando uma
única conexão.

SEGURANÇA: Os valores enviados ao banco (preços, ids, moedas) sempre entram no SQL pelo
sinal "?", e nunca são colados direto no texto do comando. O sqlite3 coloca
cada valor no lugar do "?" de forma segura. Isso impede o ataque chamado
SQL Injection, em que alguém digita um comando SQL no lugar de um valor.
"""


# =====================================================================
# COTAÇÕES (cache da API Frankfurter)
# =====================================================================

def buscar_cotacao_salva(con, de, para, data=None):
    """Procura uma cotação salva do par de moedas `de` -> `para`.

    - Com `data` ('AAAA-MM-DD'): só a cotação daquele dia.
    - Sem `data`: a cotação MAIS RECENTE que existir.
    Devolve um dicionário {"de", "para", "taxa", "data"} ou None se não achar.
    """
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
    # (a regra UNIQUE do arquivo db/tabelas.sql), o SQLite ignora em vez de dar erro.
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

    O WHERE confere o item E a compra.
    """
    cursor = con.execute(
        "DELETE FROM itens WHERE id = ? AND compra_id = ?",
        (item_id, compra_id),
    )
    con.commit()
    # rowcount: quantas linhas o comando afetou (1 = removeu, 0 = não achou)
    return cursor.rowcount > 0


def listar_itens(con, compra_id):
    """Itens da compra, como estão guardados (sem contas), na ordem de inclusão."""
    linhas = con.execute(
        """
        SELECT id, descricao, preco, quantidade
        FROM itens
        WHERE compra_id = ?
        ORDER BY id
        """,
        (compra_id,),
    ).fetchall()
    # fetchall(): todas as linhas; convertemos cada uma em dicionário
    return [dict(linha) for linha in linhas]
