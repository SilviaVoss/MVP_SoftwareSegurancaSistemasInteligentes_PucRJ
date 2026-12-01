"""Schemas (formatos de dados) da rota de saúde da API.

Um schema é uma classe Pydantic que descreve o formato de um JSON:
quais campos existem, de que tipo são e um exemplo.
O flask-openapi3 lê essas classes e monta a documentação do Swagger sozinho.
"""
from pydantic import BaseModel, Field


class SaudeResposta(BaseModel):
    """Resposta do health check."""

    # Field(...) permite colocar uma descrição e um exemplo que aparecem no Swagger
    status: str = Field(..., description="Situação da API", examples=["ok"])
    documentacao: str = Field(..., description="Endereço do Swagger",
                              examples=["/openapi/swagger"])
