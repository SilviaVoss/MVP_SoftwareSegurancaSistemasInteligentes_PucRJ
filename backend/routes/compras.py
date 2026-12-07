"""Rotas de compras (o carrinho).

As rotas só cuidam do HTTP: recebem os dados já validados pelos schemas,
chamam o services/compras.py e traduzem os erros em códigos HTTP:
    MoedaInvalida        -> 400 Bad Request
    CompraNaoEncontrada  -> 404 Not Found
    ItemNaoEncontrado    -> 404 Not Found
    CotacaoIndisponivel  -> 503 Service Unavailable
"""
from flask import current_app
from flask_openapi3 import APIBlueprint, Tag

from schemas.compras import (CompraCriar, CompraPath, CompraResposta,
                             ItemCriar, ItemPath)
from schemas.erro import ErroResposta
from services import compras as servico
from services.cambio import CotacaoIndisponivel, MoedaInvalida

TAG_COMPRAS = Tag(name="Compras", description="Carrinho: itens e totais convertidos")

bp = APIBlueprint("compras", __name__, url_prefix="/api", abp_tags=[TAG_COMPRAS])


def _banco():
    """Caminho do banco configurado no create_app()."""
    return current_app.config["CAMINHO_BANCO"]


def _resposta(compra, status=200):
    """Passa a compra pelo schema (garante o formato do contrato) e devolve."""
    return CompraResposta(**compra).model_dump(), status


# <int:compra_id>: o Flask só aceita números inteiros nesse pedaço da URL
# (/api/compras/abc dá 404 direto, sem chegar ao nosso código).

@bp.post("/compras",
         responses={201: CompraResposta, 400: ErroResposta, 503: ErroResposta})
def criar_compra(body: CompraCriar):
    """Cria uma compra vazia para um par de moedas."""
    # body: o JSON enviado, já validado pelo schema CompraCriar
    try:
        compra = servico.criar(_banco(), body.moeda_origem, body.moeda_destino)
    except MoedaInvalida as erro:
        return {"erro": str(erro)}, 400
    except CotacaoIndisponivel as erro:
        return {"erro": str(erro)}, 503
    # 201 Created: o código HTTP para "recurso criado com sucesso"
    return _resposta(compra, 201)


@bp.get("/compras/<int:compra_id>",
        responses={200: CompraResposta, 404: ErroResposta})
def obter_compra(path: CompraPath):
    """Compra completa, com itens, subtotais e totais convertidos."""
    try:
        compra = servico.obter(_banco(), path.compra_id)
    except servico.CompraNaoEncontrada as erro:
        return {"erro": str(erro)}, 404
    return _resposta(compra)


@bp.post("/compras/<int:compra_id>/itens",
         responses={201: CompraResposta, 400: ErroResposta, 404: ErroResposta})
def adicionar_item(path: CompraPath, body: ItemCriar):
    """Adiciona um item e devolve a compra atualizada."""
    try:
        compra = servico.adicionar_item(_banco(), path.compra_id,
                                        body.descricao, body.preco, body.quantidade)
    except servico.CompraNaoEncontrada as erro:
        return {"erro": str(erro)}, 404
    return _resposta(compra, 201)


@bp.delete("/compras/<int:compra_id>/itens/<int:item_id>",
           responses={200: CompraResposta, 404: ErroResposta})
def remover_item(path: ItemPath):
    """Remove um item e devolve a compra atualizada."""
    try:
        compra = servico.remover_item(_banco(), path.compra_id, path.item_id)
    except (servico.CompraNaoEncontrada, servico.ItemNaoEncontrado) as erro:
        return {"erro": str(erro)}, 404
    return _resposta(compra)
