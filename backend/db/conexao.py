"""Conexão com o banco SQLite.

Duas funções:
- conectar(caminho_banco): abre uma conexão pronta para uso.
- criar_tabelas(caminho_banco): executa o database/schema.sql.

O caminho do banco é sempre recebido como parâmetro (em vez de fixo aqui
dentro): assim o app usa o banco "de verdade" e os testes usam um banco
temporário, sem um interferir no outro.
"""
import os
import sqlite3

# Caminho absoluto do schema.sql: a partir deste arquivo (backend/db/conexao.py),
# sobe um nível (..) para backend/ e entra em database/.
CAMINHO_SCHEMA = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "database", "schema.sql")
)


def conectar(caminho_banco):
    """Abre uma conexão com o banco e devolve o objeto de conexão.

    Quem chama é responsável por fechar a conexão (con.close()).
    """
    # connect() abre o arquivo do banco; se ele não existir, o SQLite cria.
    con = sqlite3.connect(caminho_banco)

    # row_factory = sqlite3.Row: cada linha do resultado passa a funcionar
    # como um dicionário. Em vez de linha[0], escrevemos linha["preco"]
    # (mais legível e não quebra se a ordem das colunas mudar).
    con.row_factory = sqlite3.Row

    # ATENÇÃO: o SQLite vem com as chaves estrangeiras DESLIGADAS por padrão,
    # e a configuração vale só para esta conexão. Sem esta linha, o
    # REFERENCES e o ON DELETE CASCADE do schema.sql seriam ignorados.
    con.execute("PRAGMA foreign_keys = ON")

    return con


def criar_tabelas(caminho_banco):
    """Cria as tabelas do schema.sql (se ainda não existirem)."""
    # Garante que a pasta do banco existe (ex.: database/), senão o connect falha.
    pasta = os.path.dirname(os.path.abspath(caminho_banco))
    os.makedirs(pasta, exist_ok=True)

    # Lê o arquivo .sql inteiro como texto.
    # encoding="utf-8": o schema tem acentos nos comentários.
    with open(CAMINHO_SCHEMA, encoding="utf-8") as arquivo:
        sql = arquivo.read()

    con = conectar(caminho_banco)
    try:
        # executescript() roda vários comandos SQL de uma vez
        # (o execute() comum aceita só um comando).
        con.executescript(sql)
    finally:
        # finally: fecha a conexão mesmo se o executescript der erro.
        con.close()
