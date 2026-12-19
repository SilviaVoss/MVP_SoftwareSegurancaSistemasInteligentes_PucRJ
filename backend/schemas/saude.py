from pydantic import BaseModel, Field


class SaudeResposta(BaseModel):
    """Resposta do health check."""

    # Field(...) permite colocar uma descrição e um exemplo que aparecem no Swagger
    status: str = Field(..., description="Situação da API", examples=["ok"])
    documentacao: str = Field(..., description="Endereço do Swagger",
                              examples=["/openapi/swagger"])
