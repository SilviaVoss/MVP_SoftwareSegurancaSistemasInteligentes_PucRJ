"""Ponto de entrada do back-end (API REST em Flask + documentação Swagger).

O back-end é SÓ a API: o front-end (pasta frontend/) roda separado e chama
esta API pelo endereço http://127.0.0.1:5000/api/...

Como rodar (a partir da pasta backend/, com o venv ativado):
    python app.py
Depois abra no navegador:
    http://127.0.0.1:5000                  -> redireciona para o Swagger
    http://127.0.0.1:5000/openapi/swagger  -> documentação da API
"""
import os

from dotenv import load_dotenv
from flask import jsonify, make_response, redirect
from flask_cors import CORS
from flask_openapi3 import Info, OpenAPI, Tag

from db.conexao import criar_tabelas
from routes.cambio import bp as bp_cambio
from routes.compras import bp as bp_compras
from routes.leitura import TAMANHO_MAXIMO
from routes.leitura import bp as bp_leitura
from schemas.erro import ErroResposta
from schemas.saude import SaudeResposta
from services.classificador import carregar_modelo

# Pasta backend/ (onde está este arquivo). Base para os caminhos relativos.
PASTA_BACKEND = os.path.dirname(os.path.abspath(__file__))

# Carrega as variáveis do arquivo backend/.env para o os.environ.
# Se o .env não existir, não dá erro: valem os valores padrão do código.
# (O .env fica fora do GitHub: é onde moram configurações e segredos.)
load_dotenv(os.path.join(PASTA_BACKEND, ".env"))

# Informações que aparecem no topo da página do Swagger
INFO = Info(
    title="Conversor de Preços API",
    version="1.0.0",
    description="Lê o preço de uma etiqueta por foto (ML) e converte para outra moeda.",
)

# Tags agrupam as rotas no Swagger (cada grupo vira uma "seção" na tela)
TAG_SAUDE = Tag(name="Saúde", description="Verifica se a API está no ar")

# Origens (endereços) do front-end que podem chamar esta API.
# - "null": o index.html aberto direto no navegador (duplo clique, file://).
#   O navegador manda a origem "null" nesse caso.
#   ATENÇÃO (segurança): "null" também é usada por outras páginas especiais
#   (ex.: iframes "sandbox"), então liberá-la abre um pouco a API. Escolha
#   consciente para o MVP: a API roda só neste computador (127.0.0.1), não tem
#   login, dados pessoais nem fotos guardadas. Em produção: front num endereço
#   próprio (HTTPS) e SÓ ele liberado.
# - Porta 5500: o front servido por um servidor local (ex.: Live Server).
# Para trocar, defina CORS_ORIGENS no arquivo .env, separando por vírgula.
ORIGENS_PADRAO = "null,http://127.0.0.1:5500,http://localhost:5500"


def erro_de_validacao(erro):
    """Converte erros de validação do Pydantic para o formato do contrato.

    Quando um parâmetro falta ou vem no tipo errado (ex.: /api/cotacao sem
    "para"), o flask-openapi3 chama esta função. Por padrão ele responderia
    422 com uma lista em inglês; o contrato pede 400 {"erro": "..."}.
    """
    # erro.errors(): lista de problemas; pegamos o primeiro.
    # "loc" diz onde está o problema, ex.: ("para",) -> campo "para".
    problema = erro.errors()[0]
    campo = ".".join(str(parte) for parte in problema["loc"])
    if problema["type"] == "missing":
        mensagem = f"Campo obrigatório ausente: {campo}."
    else:
        mensagem = f"Valor inválido no campo: {campo}."
    return make_response(jsonify({"erro": mensagem}), 400)


def caminho_banco_padrao():
    """Caminho do banco definido no .env (DATABASE_PATH), ou o padrão.

    Um caminho relativo (ex.: database/conversor.db) é considerado a partir
    da pasta backend/, não da pasta onde o terminal está aberto.
    """
    caminho = os.getenv("DATABASE_PATH", "database/conversor.db")
    return os.path.join(PASTA_BACKEND, caminho)


def create_app(caminho_banco=None):
    """Fábrica da aplicação (app factory).

    Em vez de criar o app "solto" no arquivo, criamos dentro de uma função.
    Vantagem: cada teste do PyTest pode chamar create_app() e ganhar um app
    novinho, sem um teste afetar o outro.

    caminho_banco: opcional. Os testes passam um banco temporário;
    sem ele, o app usa o banco do .env (ou database/conversor.db).
    """
    # OpenAPI é um Flask "turbinado": funciona igual ao Flask, mas também
    # gera a documentação OpenAPI e a tela do Swagger a partir das rotas.
    # validation_error_*: erros de validação saem como 400 {"erro": "..."}
    # (formato do contrato), e o Swagger documenta esse formato.
    app = OpenAPI(__name__, info=INFO,
                  validation_error_status=400,
                  validation_error_model=ErroResposta,
                  validation_error_callback=erro_de_validacao)

    # app.config é um dicionário de configurações do Flask.
    # Guardamos o caminho do banco aqui para as rotas saberem qual usar.
    app.config["CAMINHO_BANCO"] = caminho_banco or caminho_banco_padrao()

    # Cria as tabelas na inicialização (se já existirem, nada muda).
    criar_tabelas(app.config["CAMINHO_BANCO"])

    # Carrega o modelo de ML UMA vez, ao iniciar (não a cada foto: são ~20 MB).
    # Fica guardado no app.config para a rota de leitura usar.
    app.config["MODELO"] = carregar_modelo()

    # Tamanho máximo de uma requisição (a foto da leitura): 5 MB.
    # Acima disso, o Flask recusa SEM ler o arquivo todo -> erro 413 (abaixo).
    app.config["MAX_CONTENT_LENGTH"] = TAMANHO_MAXIMO

    # CORS (Cross-Origin Resource Sharing):
    # front (ex.: porta 5500) e API (porta 5000) são "origens" diferentes, e o
    # navegador bloqueia por padrão uma origem chamando a outra.
    # Aqui liberamos SÓ as origens do nosso front, e só nas rotas /api/...
    # (liberar "*" = qualquer site poderia chamar a API: ponto de segurança).
    origens = os.getenv("CORS_ORIGENS", ORIGENS_PADRAO).split(",")
    CORS(app, resources={r"/api/*": {"origins": origens}})

    # A raiz não tem página própria: manda direto para a documentação.
    # doc_ui=False: esta rota não aparece no Swagger.
    @app.get("/", doc_ui=False)
    def raiz():
        """Redireciona para o Swagger."""
        return redirect("/openapi/swagger")

    # tags: em qual seção do Swagger a rota aparece.
    # responses: o formato da resposta para cada código HTTP (200 = sucesso).
    #   O Swagger usa o schema SaudeResposta para mostrar o exemplo de JSON.
    @app.get("/api/saude", tags=[TAG_SAUDE],
             responses={200: SaudeResposta})
    def saude():
        """Verifica se a API está no ar.

        (No Swagger, a 1ª linha da docstring vira o título da rota.)
        """
        # model_dump() transforma o objeto Pydantic em dicionário;
        # o Flask converte o dicionário em JSON automaticamente.
        resposta = SaudeResposta(status="ok", documentacao="/openapi/swagger")
        return resposta.model_dump()

    # Tratadores globais de erro: garantem o formato {"erro": "..."} do contrato
    # também nos erros que o próprio Flask gera (em vez da página HTML padrão).
    @app.errorhandler(404)
    def nao_encontrado(_erro):
        # Ex.: rota inexistente, ou /api/compras/abc (o id precisa ser número)
        return {"erro": "Recurso não encontrado."}, 404

    @app.errorhandler(405)
    def metodo_nao_permitido(_erro):
        # Ex.: PUT /api/compras/1 (essa rota só aceita GET)
        return {"erro": "Método não permitido nesta rota."}, 405

    @app.errorhandler(413)
    def arquivo_grande_demais(_erro):
        # 413 Payload Too Large: requisição acima do MAX_CONTENT_LENGTH
        return {"erro": "Imagem muito grande. O limite é 5 MB."}, 413

    @app.errorhandler(500)
    def erro_interno(_erro):
        # Mensagem genérica de propósito: detalhes do erro (arquivos, linhas,
        # SQL) não devem chegar ao usuário. Isso é um ponto de segurança.
        return {"erro": "Erro interno no servidor."}, 500

    # Registra os grupos de rotas (APIBlueprints).
    # register_api (e não register_blueprint): assim as rotas entram no Swagger.
    app.register_api(bp_cambio)
    app.register_api(bp_compras)
    app.register_api(bp_leitura)

    return app


# Este bloco só roda quando executamos "python app.py" diretamente
# (não roda quando o PyTest importa o arquivo).
if __name__ == "__main__":
    app = create_app()
    # debug=True: recarrega sozinho ao salvar o código e mostra erros detalhados.
    # Só para desenvolvimento! Em produção, debug fica desligado (segurança).
    app.run(debug=True)
