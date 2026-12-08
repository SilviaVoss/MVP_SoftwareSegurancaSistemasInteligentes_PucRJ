"""Schemas da rota de leitura do preço por foto."""
from typing import List

from flask_openapi3 import FileStorage
from pydantic import BaseModel, Field


class LeituraForm(BaseModel):
    """Entrada de POST /api/leitura: formulário multipart com o arquivo.

    FileStorage é o tipo de "arquivo enviado" (vem do Werkzeug, a base do Flask).
    Com ele, o Swagger mostra um botão "Escolher arquivo" para testar a rota.
    """

    imagem: FileStorage = Field(..., description="Foto da etiqueta (JPG ou PNG, até 5 MB)")


class LeituraResposta(BaseModel):
    """Saída: o preço lido (formato do contrato da API)."""

    valor: float = Field(..., description="Preço como número (ponto decimal)",
                         examples=[12.99])
    texto: str = Field(..., description="Preço como texto (vírgula decimal)",
                       examples=["12,99"])
    digitos: List[str] = Field(..., description="Dígitos lidos pelo modelo, em ordem",
                               examples=[["1", "2", "9", "9"]])
