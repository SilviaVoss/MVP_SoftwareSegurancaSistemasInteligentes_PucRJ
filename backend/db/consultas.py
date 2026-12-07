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
