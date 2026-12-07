"""Serviço de compras: regras de negócio do carrinho.

Junta as consultas SQL (db/consultas.py) com o câmbio (services/cambio.py)
e devolve a compra SEMPRE no formato do contrato da API:

    {"id": 1, "moeda_origem": "MXN", "moeda_destino": "BRL",
     "itens": [{"id": 7, "descricao": "Arroz", "preco": 12.99, "quantidade": 2,
                "subtotal_origem": 25.98, "subtotal_destino": 7.48}],
     "total_origem": 25.98, "total_destino": 7.48}

As rotas só chamam estas funções e traduzem os erros em códigos HTTP.
"""
from db import consultas
from db.conexao import conectar
from services.cambio import CotacaoIndisponivel, obter_cotacao


# Erros próprios (a rota transforma os dois em 404 Not Found)
class CompraNaoEncontrada(Exception):
    """Não existe compra com esse id."""


class ItemNaoEncontrado(Exception):
    """O item não existe nessa compra."""


# ---------------------------------------------------------------------
# Funções auxiliares (o "_" no início do nome indica: uso interno deste arquivo)
# ---------------------------------------------------------------------

def _atualizar_cotacao(caminho_banco, compra):
    """Garante a cotação do dia no cache antes de calcular os totais.

    Se a API estiver fora do ar, segue em frente: os totais usam a última
    cotação salva (ou ficam None, se nunca houve nenhuma).
    """
    try:
        obter_cotacao(caminho_banco, compra["moeda_origem"], compra["moeda_destino"])
    except CotacaoIndisponivel:
        pass  # sem cotação nova; o SQL usa a última salva


def _montar_compra(con, compra):
    """Junta dados da compra + itens + totais no formato do contrato."""
    totais = consultas.calcular_totais(con, compra["id"])
    return {
        "id": compra["id"],
        "moeda_origem": compra["moeda_origem"],
        "moeda_destino": compra["moeda_destino"],
        "itens": consultas.listar_itens(con, compra["id"]),
        "total_origem": totais["total_origem"],
        "total_destino": totais["total_destino"],
    }


def _buscar_ou_falhar(con, compra_id):
    """Busca a compra; se não existir, lança CompraNaoEncontrada."""
    compra = consultas.buscar_compra(con, compra_id)
    if compra is None:
        raise CompraNaoEncontrada("Compra não encontrada.")
    return compra


# ---------------------------------------------------------------------
# Funções usadas pelas rotas (uma por rota do contrato)
# ---------------------------------------------------------------------

def criar(caminho_banco, moeda_origem, moeda_destino):
    """POST /api/compras: cria uma compra vazia.

    Busca a cotação ANTES de criar, por dois motivos:
    - valida as moedas (XYZ -> MoedaInvalida, e a compra não é criada);
    - deixa a cotação salva no banco, para os totais saírem preenchidos.
    Se a API estiver fora e não houver cotação salva -> CotacaoIndisponivel.
    """
    cotacao = obter_cotacao(caminho_banco, moeda_origem, moeda_destino)

    con = conectar(caminho_banco)
    try:
        # Usa os códigos já normalizados pela cotação (" mxn " -> "MXN")
        compra_id = consultas.criar_compra(con, cotacao["de"], cotacao["para"])
        return _montar_compra(con, _buscar_ou_falhar(con, compra_id))
    finally:
        con.close()


def obter(caminho_banco, compra_id):
    """GET /api/compras/<id>: compra completa, com itens e totais."""
    con = conectar(caminho_banco)
    try:
        compra = _buscar_ou_falhar(con, compra_id)
    finally:
        con.close()

    # Atualiza a cotação com a conexão FECHADA: obter_cotacao abre a sua própria
    # e pode gravar no banco. Evita duas conexões escrevendo ao mesmo tempo.
    _atualizar_cotacao(caminho_banco, compra)

    con = conectar(caminho_banco)
    try:
        return _montar_compra(con, compra)
    finally:
        con.close()


def adicionar_item(caminho_banco, compra_id, descricao, preco, quantidade):
    """POST /api/compras/<id>/itens: inclui um item e devolve a compra atualizada."""
    # Descrição opcional: "  " (só espaços) ou None viram None no banco
    descricao = (descricao or "").strip() or None

    con = conectar(caminho_banco)
    try:
        compra = _buscar_ou_falhar(con, compra_id)
        consultas.adicionar_item(con, compra_id, descricao, preco, quantidade)
    finally:
        con.close()

    _atualizar_cotacao(caminho_banco, compra)

    con = conectar(caminho_banco)
    try:
        return _montar_compra(con, compra)
    finally:
        con.close()


def remover_item(caminho_banco, compra_id, item_id):
    """DELETE /api/compras/<id>/itens/<item_id>: remove e devolve a compra atualizada."""
    con = conectar(caminho_banco)
    try:
        compra = _buscar_ou_falhar(con, compra_id)
        if not consultas.remover_item(con, compra_id, item_id):
            raise ItemNaoEncontrado("Item não encontrado nesta compra.")
        return _montar_compra(con, compra)
    finally:
        con.close()
