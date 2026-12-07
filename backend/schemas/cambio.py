"""Schemas da rota de câmbio (GET /api/cotacao)."""
from pydantic import BaseModel, Field


class CotacaoQuery(BaseModel):
    """Parâmetros da URL: /api/cotacao?de=MXN&para=BRL

    Os dois são obrigatórios (o "..." no Field significa "obrigatório").
    A validação do formato (3 letras) fica no services/cambio.py,
    num lugar só, para valer também quando o serviço for usado por outra rota.
    """

    # Em parâmetros de URL, o OpenAPI usa "example" (singular), não "examples":
    # por isso o exemplo vai em json_schema_extra.
    de: str = Field(..., description="Moeda de origem (código ISO de 3 letras)",
                    json_schema_extra={"example": "MXN"})
    para: str = Field(..., description="Moeda de destino (código ISO de 3 letras)",
                      json_schema_extra={"example": "BRL"})


class CotacaoResposta(BaseModel):
    """Taxa de câmbio: 1 unidade de `de` vale `taxa` unidades de `para`."""

    de: str = Field(..., examples=["MXN"])
    para: str = Field(..., examples=["BRL"])
    taxa: float = Field(..., description="Quanto vale 1 unidade da moeda de origem",
                        examples=[0.288])
    data: str = Field(..., description="Data da cotação (AAAA-MM-DD), informada pelo BCE",
                      examples=["2026-12-04"])
    desatualizada: bool = Field(..., description=(
        "True quando a API externa falhou e foi usada a última cotação salva"),
        examples=[False])
