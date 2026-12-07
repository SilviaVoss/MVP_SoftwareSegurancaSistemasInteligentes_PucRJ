"""Schema do formato de erro, igual em todas as rotas (contrato da API)."""
from pydantic import BaseModel, Field


class ErroResposta(BaseModel):
    """Resposta de erro: {"erro": "mensagem em português"}."""

    erro: str = Field(..., description="Mensagem do erro, em português",
                      examples=["Moeda não suportada: MXN ou XYZ."])
