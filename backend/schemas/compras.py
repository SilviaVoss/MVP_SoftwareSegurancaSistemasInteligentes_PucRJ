"""Schemas das rotas de compras (formato e validação dos dados).

Entrada: o Pydantic confere os dados ANTES de chegarem ao nosso código.
Se algo estiver errado (preço negativo, quantidade 500...), a rota nem roda:
o app.py responde 400 {"erro": "..."} sozinho.
"""
from typing import List, Optional

from pydantic import BaseModel, Field


# =====================================================================
# ENTRADA (o que o front envia)
# =====================================================================

class CompraCriar(BaseModel):
    """Corpo de POST /api/compras."""

    moeda_origem: str = Field(..., description="Moeda dos preços (ISO, 3 letras)",
                              examples=["MXN"])
    moeda_destino: str = Field(..., description="Moeda para converter (ISO, 3 letras)",
                               examples=["BRL"])


class ItemCriar(BaseModel):
    """Corpo de POST /api/compras/<id>/itens.

    Regras (as mesmas do front-end):
    - descricao: opcional, até 60 caracteres (maxlength do campo "Produto")
    - preco: maior que zero (gt = "greater than")
    - quantidade: de 1 a 99 (ge = "maior ou igual", le = "menor ou igual"); padrão 1
    """

    # Optional[str] = None: o campo pode faltar ou vir null
    descricao: Optional[str] = Field(None, max_length=60, examples=["Arroz"])
    # allow_inf_nan=False: recusa "Infinity" e "NaN", que o JSON do Python aceita
    # e que passariam pela regra "maior que zero" (Infinity > 0 é verdadeiro!).
    preco: float = Field(..., gt=0, allow_inf_nan=False,
                         description="Preço unitário na moeda de origem",
                         examples=[12.99])
    quantidade: int = Field(1, ge=1, le=99, examples=[2])


# Parâmetros que vêm no CAMINHO da URL (ex.: /api/compras/1/itens/7).
# Em parâmetros de URL, exemplo vai em json_schema_extra (ver schemas/cambio.py).
class CompraPath(BaseModel):
    compra_id: int = Field(..., description="Id da compra",
                           json_schema_extra={"example": 1})


class ItemPath(BaseModel):
    compra_id: int = Field(..., description="Id da compra",
                           json_schema_extra={"example": 1})
    item_id: int = Field(..., description="Id do item",
                         json_schema_extra={"example": 7})


# =====================================================================
# SAÍDA (o que a API devolve) — formato do contrato
# =====================================================================

class ItemResposta(BaseModel):
    id: int = Field(..., examples=[7])
    descricao: Optional[str] = Field(None, examples=["Arroz"])
    preco: float = Field(..., examples=[12.99])
    quantidade: int = Field(..., examples=[2])
    subtotal_origem: float = Field(..., description="preco x quantidade",
                                   examples=[25.98])
    # Optional: fica null se nunca houve cotação salva para o par de moedas
    subtotal_destino: Optional[float] = Field(
        None, description="Subtotal convertido com a cotação mais recente",
        examples=[7.48])


class CompraResposta(BaseModel):
    id: int = Field(..., examples=[1])
    moeda_origem: str = Field(..., examples=["MXN"])
    moeda_destino: str = Field(..., examples=["BRL"])
    itens: List[ItemResposta]
    total_origem: float = Field(..., examples=[25.98])
    total_destino: Optional[float] = Field(None, examples=[7.48])
