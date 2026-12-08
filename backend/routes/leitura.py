"""Rota de leitura do preço por foto (o ML do projeto).

    POST /api/leitura  (multipart/form-data, campo "imagem")

SEGURANÇA (Software Seguro):
- A foto é lida SÓ EM MEMÓRIA e descartada ao fim da requisição:
  nada é salvo em disco nem no banco (a foto pode ter rostos, lugares etc.).
- Tamanho máximo de 5 MB (app.config["MAX_CONTENT_LENGTH"], no app.py):
  evita que alguém derrube a API mandando arquivos enormes.
- O tipo é conferido pela ASSINATURA do arquivo (os primeiros bytes),
  e não pelo nome ou pelo tipo que o navegador informa (fáceis de falsificar).
"""
from flask import current_app
from flask_openapi3 import APIBlueprint, Tag

from schemas.erro import ErroResposta
from schemas.leitura import LeituraForm, LeituraResposta
from services.classificador import ler_preco
from services.segmentacao import ImagemIlegivel

TAG_LEITURA = Tag(name="Leitura", description="Lê o preço de uma foto de etiqueta (ML)")

bp = APIBlueprint("leitura", __name__, url_prefix="/api", abp_tags=[TAG_LEITURA])

# 5 MB em bytes (1 MB = 1024 x 1024 bytes). Usado no app.py.
TAMANHO_MAXIMO = 5 * 1024 * 1024

# Assinaturas ("números mágicos"): todo PNG começa com estes 8 bytes,
# e todo JPG com estes 3 bytes. O b"..." indica bytes, não texto.
ASSINATURA_PNG = b"\x89PNG\r\n\x1a\n"
ASSINATURA_JPG = b"\xff\xd8\xff"

MENSAGEM_ILEGIVEL = "Não foi possível ler o preço. Tente outra foto."


def _eh_jpg_ou_png(dados):
    """True se os bytes começam com a assinatura de um PNG ou de um JPG."""
    return dados.startswith(ASSINATURA_PNG) or dados.startswith(ASSINATURA_JPG)


@bp.post("/leitura",
         responses={200: LeituraResposta, 400: ErroResposta,
                    413: ErroResposta, 422: ErroResposta})
def ler(form: LeituraForm):
    """Lê o preço de uma foto de etiqueta.

    Envie a foto no campo "imagem" (JPG ou PNG, até 5 MB).
    A etiqueta deve ter só o preço em números (ex.: 12,99), sem "$".
    """
    # .read(): os bytes do arquivo, direto da memória (nada vai para o disco)
    dados = form.imagem.read()

    if not _eh_jpg_ou_png(dados):
        return {"erro": "Envie uma imagem JPG ou PNG."}, 400

    try:
        resultado = ler_preco(current_app.config["MODELO"], dados)
    except ImagemIlegivel:
        # 422 Unprocessable: o arquivo é válido, mas não deu para achar um preço
        return {"erro": MENSAGEM_ILEGIVEL}, 422

    return LeituraResposta(**resultado).model_dump()
