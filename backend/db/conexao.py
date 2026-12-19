"""Conexão com o banco SQLite.

Duas funções:
- conectar(caminho_banco): abre uma conexão pronta para uso.
- criar_tabelas(caminho_banco): executa o arquivo db/tabelas.sql.

Onde fica cada coisa (como no tutorial oficial do Flask):
- backend/db/: o CÓDIGO do banco (este arquivo e consultas.py) e o
  tabelas.sql, que descreve as tabelas. Tudo isso vai para o GitHub.
- backend/instance/: o ARQUIVO COM OS DADOS (conversor.db), criado quando o
  app roda pela primeira vez. Cada computador tem o seu; não vai para o GitHub.

O caminho do banco é sempre recebido como parâmetro (em vez de fixo aqui
dentro): assim o app usa o banco "de verdade" e os testes usam um banco
temporário, sem um interferir no outro.
"""
import os
import sqlite3

# Caminho completo do arquivo tabelas.sql. Ele fica na mesma pasta deste
# arquivo (backend/db/); os.path.dirname(__file__) devolve essa pasta.
CAMINHO_TABELAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tabelas.sql")


def conectar(caminho_banco):
    """Abre uma conexão com o banco e devolve essa conexão.

    Esta função só ABRE. As funções que usarem esta, precisam FECHá-la quando terminarem,
    com con.close(); senão o banco fica "preso" e pode dar o erro
    "database is locked". Padrão usado no projeto:

        con = conectar(caminho_banco)
        try:
            ...  # consultas
        finally:
            con.close()  # fecha mesmo se der erro no meio
    """
    # connect() abre o arquivo do banco; se ele não existir, o SQLite cria.
    con = sqlite3.connect(caminho_banco)

    # row_factory = sqlite3.Row: cada linha do resultado passa a funcionar
    # como um dicionário. Em vez de linha[0], escrevemos linha["preco"]
    # (mais legível e não quebra se a ordem das colunas mudar).
    con.row_factory = sqlite3.Row

    # O SQLite vem com as chaves estrangeiras DESLIGADAS por padrão,
    # e a configuração vale só para esta conexão. Sem esta linha, o
    # REFERENCES e o ON DELETE CASCADE do arquivo tabelas.sql seriam ignorados.
    con.execute("PRAGMA foreign_keys = ON")

    return con


def criar_tabelas(caminho_banco):
    """Cria as tabelas descritas no arquivo db/tabelas.sql (se ainda não existirem)."""
    # Garante que a pasta do arquivo de dados existe (ex.: instance/).
    # Na primeira vez que o app roda, a pasta ainda não existe.
    pasta = os.path.dirname(os.path.abspath(caminho_banco))
    os.makedirs(pasta, exist_ok=True)

    # Lê o arquivo .sql inteiro como texto.
    with open(CAMINHO_TABELAS, encoding="utf-8") as arquivo:
        sql = arquivo.read()

    con = conectar(caminho_banco)
    try:
        # executescript() roda vários comandos SQL de uma vez
        # (o execute() comum aceita só um comando).
        con.executescript(sql)
    finally:
        # finally: fecha a conexão mesmo se o executescript der erro.
        con.close()
