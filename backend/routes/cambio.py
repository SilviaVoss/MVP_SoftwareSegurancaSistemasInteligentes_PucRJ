"""Rotas de câmbio: GET /api/cotacao."""
from flask import current_app
from flask_openapi3 import APIBlueprint, Tag

from schemas.cambio import CotacaoQuery, CotacaoResposta
from schemas.erro import ErroResposta
from services.cambio import CotacaoIndisponivel, MoedaInvalida, obter_cotacao

TAG_CAMBIO = Tag(name="Câmbio", description="Cotação entre moedas (API Frankfurter, com cache)")

# APIBlueprint: um "pedaço" da aplicação com um grupo de rotas.
# url_prefix="/api": toda rota deste arquivo começa com /api.
# abp_tags: todas as rotas deste blueprint aparecem na seção "Câmbio" do Swagger.
bp = APIBlueprint("cambio", __name__, url_prefix="/api", abp_tags=[TAG_CAMBIO])


@bp.get("/cotacao",
        responses={200: CotacaoResposta, 400: ErroResposta, 503: ErroResposta})
def cotacao(query: CotacaoQuery):
    """Taxa de câmbio entre duas moedas.

    Usa a cotação do dia salva no banco; se não houver, consulta a API
    Frankfurter. Se ela estiver fora do ar, devolve a última cotação salva
    com "desatualizada": true.
    """
    # query: o flask-openapi3 lê ?de=...&para=... da URL, valida com o
    # CotacaoQuery e entrega pronto (query.de, query.para).
    try:
        # current_app: o app que está atendendo esta requisição.
        # De lá pegamos o caminho do banco guardado no create_app().
        resultado = obter_cotacao(current_app.config["CAMINHO_BANCO"],
                                  query.de, query.para)
    except MoedaInvalida as erro:
        # 400 Bad Request: o problema está no que o cliente enviou
        return {"erro": str(erro)}, 400
    except CotacaoIndisponivel as erro:
        # 503 Service Unavailable: o problema é um serviço externo
        return {"erro": str(erro)}, 503

    # Passa pelo schema de resposta: garante que só saem os campos combinados
    return CotacaoResposta(**resultado).model_dump(), 200
