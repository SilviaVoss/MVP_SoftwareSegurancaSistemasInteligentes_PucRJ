"""Testes das rotas da API (o contrato combinado com o front-end).

Cada teste usa o `cliente` (conftest.py): um app novo, com banco temporário
e o "falso Frankfurter" (taxas fixas, ex.: MXN -> BRL = 0,3; sem internet).

Organização: um bloco por grupo de rotas (saúde, cotação, compras, leitura).
"""
import io
import os

import pytest
from PIL import Image, ImageDraw, ImageFont

from db import consultas
from db.conexao import conectar


# =====================================================================
# Funções auxiliares
# =====================================================================

def criar_compra(cliente, origem="MXN", destino="BRL"):
    """Cria uma compra pela API e devolve o JSON da resposta."""
    resposta = cliente.post("/api/compras",
                            json={"moeda_origem": origem, "moeda_destino": destino})
    assert resposta.status_code == 201
    return resposta.get_json()


def foto_etiqueta(preco, formato="PNG"):
    """Desenha uma etiqueta de preço e devolve os bytes do arquivo (em memória).

    load_default(size=...): fonte que já vem dentro do Pillow (Aileron),
    então o teste funciona em qualquer computador, sem depender de fontes
    instaladas. Tem um texto pequeno de propósito ("ARROZ 1KG"), como numa
    etiqueta real, para a segmentação ter que ignorá-lo.
    """
    imagem = Image.new("RGB", (480, 200), (255, 220, 60))  # fundo amarelo
    desenho = ImageDraw.Draw(imagem)
    desenho.text((20, 15), "ARROZ 1KG", fill=(20, 20, 20),
                 font=ImageFont.load_default(size=22))
    desenho.text((40, 70), preco, fill=(20, 20, 20),
                 font=ImageFont.load_default(size=80))
    arquivo = io.BytesIO()  # um "arquivo" na memória
    imagem.save(arquivo, formato)
    return arquivo.getvalue()


def enviar_foto(cliente, dados, nome="etiqueta.png"):
    """POST /api/leitura com um arquivo no campo "imagem" (multipart)."""
    return cliente.post("/api/leitura",
                        data={"imagem": (io.BytesIO(dados), nome)},
                        content_type="multipart/form-data")


# =====================================================================
# Saúde e erros gerais
# =====================================================================

def test_saude(cliente):
    resposta = cliente.get("/api/saude")
    assert resposta.status_code == 200
    assert resposta.get_json() == {"status": "ok", "documentacao": "/openapi/swagger"}


def test_raiz_redireciona_para_swagger(cliente):
    resposta = cliente.get("/")
    assert resposta.status_code == 302  # 302 = redirecionamento
    assert resposta.headers["Location"].endswith("/openapi/swagger")


def test_rota_inexistente_responde_json(cliente):
    resposta = cliente.get("/api/nao-existe")
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Recurso não encontrado."}


def test_metodo_nao_permitido(cliente):
    resposta = cliente.put("/api/saude")
    assert resposta.status_code == 405
    assert "erro" in resposta.get_json()


# =====================================================================
# Cotação: GET /api/cotacao
# =====================================================================

def test_cotacao_sucesso(cliente):
    resposta = cliente.get("/api/cotacao?de=MXN&para=BRL")
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["de"] == "MXN" and dados["para"] == "BRL"
    assert dados["taxa"] == 0.3
    assert dados["desatualizada"] is False


def test_cotacao_aceita_minusculas(cliente):
    resposta = cliente.get("/api/cotacao?de=mxn&para=brl")
    assert resposta.status_code == 200
    assert resposta.get_json()["de"] == "MXN"


def test_cotacao_mesma_moeda_taxa_1_sem_chamar_api(cliente, frankfurter):
    resposta = cliente.get("/api/cotacao?de=BRL&para=BRL")
    assert resposta.get_json()["taxa"] == 1.0
    assert frankfurter.chamadas == 0


def test_cotacao_usa_cache_do_dia(cliente, frankfurter):
    """A 2ª consulta do mesmo par no mesmo dia vem do banco, sem chamar a API."""
    cliente.get("/api/cotacao?de=MXN&para=BRL")
    cliente.get("/api/cotacao?de=MXN&para=BRL")
    assert frankfurter.chamadas == 1


# parametrize: o mesmo teste com várias entradas inválidas
@pytest.mark.parametrize("consulta", [
    "de=XYZ&para=BRL",      # moeda que não existe (a API responde 404)
    "de=MX1&para=BRL",      # formato errado (nem chega na API)
    "de=MXN&to=USD",        # falta o parâmetro "para"
    "de=MXN%26to%3DUSD&para=BRL",  # tentativa de injetar parâmetro na URL da API
])
def test_cotacao_invalida_400(cliente, consulta):
    resposta = cliente.get(f"/api/cotacao?{consulta}")
    assert resposta.status_code == 400
    assert "erro" in resposta.get_json()


def test_cotacao_api_fora_sem_cache_503(cliente, frankfurter):
    frankfurter.fora = True
    resposta = cliente.get("/api/cotacao?de=MXN&para=BRL")
    assert resposta.status_code == 503
    assert "erro" in resposta.get_json()


def test_cotacao_api_fora_usa_ultima_salva(cliente, app, frankfurter):
    """API fora + cotação antiga no banco -> usa a antiga, marcada como desatualizada."""
    con = conectar(app.config["CAMINHO_BANCO"])
    consultas.salvar_cotacao(con, {"de": "MXN", "para": "BRL",
                                   "taxa": 0.25, "data": "2026-01-02"})
    con.close()
    frankfurter.fora = True

    dados = cliente.get("/api/cotacao?de=MXN&para=BRL").get_json()
    assert dados["taxa"] == 0.25
    assert dados["data"] == "2026-01-02"
    assert dados["desatualizada"] is True


# =====================================================================
# Compras: o carrinho
# =====================================================================

def test_criar_compra_vazia(cliente):
    compra = criar_compra(cliente)
    assert compra["moeda_origem"] == "MXN" and compra["moeda_destino"] == "BRL"
    assert compra["itens"] == []
    assert compra["total_origem"] == 0 and compra["total_destino"] == 0


def test_criar_compra_moeda_invalida_400(cliente):
    resposta = cliente.post("/api/compras",
                            json={"moeda_origem": "XYZ", "moeda_destino": "BRL"})
    assert resposta.status_code == 400


def test_criar_compra_api_fora_sem_cache_503(cliente, frankfurter):
    frankfurter.fora = True
    resposta = cliente.post("/api/compras",
                            json={"moeda_origem": "MXN", "moeda_destino": "BRL"})
    assert resposta.status_code == 503


def test_obter_compra_inexistente_404(cliente):
    """O front usa este 404 para descartar um id antigo salvo no localStorage."""
    resposta = cliente.get("/api/compras/999")
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Compra não encontrada."}


def test_id_que_nao_e_numero_404(cliente):
    assert cliente.get("/api/compras/abc").status_code == 404


def test_adicionar_itens_e_totais_convertidos(cliente):
    """Totais = SUM(preco * quantidade); convertido com a taxa falsa 0,3."""
    compra = criar_compra(cliente)
    url = f"/api/compras/{compra['id']}/itens"
    cliente.post(url, json={"descricao": "Arroz", "preco": 10.0, "quantidade": 2})
    resposta = cliente.post(url, json={"descricao": "Feijão", "preco": 5.5})  # quantidade padrão 1

    assert resposta.status_code == 201
    compra = resposta.get_json()
    assert len(compra["itens"]) == 2
    arroz = compra["itens"][0]
    assert arroz["subtotal_origem"] == 20.0      # 10 x 2
    assert arroz["subtotal_destino"] == 6.0      # 20 x 0,3
    assert compra["itens"][1]["quantidade"] == 1
    assert compra["total_origem"] == 25.5        # 20 + 5,5
    assert compra["total_destino"] == 7.65       # 25,5 x 0,3


def test_obter_compra_com_itens(cliente):
    compra = criar_compra(cliente)
    cliente.post(f"/api/compras/{compra['id']}/itens", json={"preco": 12.99, "quantidade": 2})
    dados = cliente.get(f"/api/compras/{compra['id']}").get_json()
    assert dados["total_origem"] == 25.98
    assert dados["itens"][0]["descricao"] is None  # descrição é opcional


@pytest.mark.parametrize("item", [
    {"preco": 0},                        # preço tem que ser > 0
    {"preco": -5},
    {"preco": 10, "quantidade": 0},      # quantidade de 1 a 99
    {"preco": 10, "quantidade": 100},
    {"preco": 10, "descricao": "x" * 61},  # descrição até 60 caracteres
    {"descricao": "Sem preço"},          # preço é obrigatório
])
def test_adicionar_item_invalido_400(cliente, item):
    compra = criar_compra(cliente)
    resposta = cliente.post(f"/api/compras/{compra['id']}/itens", json=item)
    assert resposta.status_code == 400
    assert "erro" in resposta.get_json()


def test_adicionar_item_em_compra_inexistente_404(cliente):
    resposta = cliente.post("/api/compras/999/itens", json={"preco": 10})
    assert resposta.status_code == 404


def test_remover_item(cliente):
    compra = criar_compra(cliente)
    compra = cliente.post(f"/api/compras/{compra['id']}/itens",
                          json={"preco": 10}).get_json()
    item_id = compra["itens"][0]["id"]

    resposta = cliente.delete(f"/api/compras/{compra['id']}/itens/{item_id}")
    assert resposta.status_code == 200
    assert resposta.get_json()["itens"] == []
    assert resposta.get_json()["total_origem"] == 0


def test_remover_item_inexistente_404(cliente):
    compra = criar_compra(cliente)
    resposta = cliente.delete(f"/api/compras/{compra['id']}/itens/999")
    assert resposta.status_code == 404


def test_nao_remove_item_de_outra_compra(cliente):
    """Segurança: pela compra A, não dá para apagar um item da compra B."""
    compra_a = criar_compra(cliente)
    compra_b = criar_compra(cliente)
    compra_b = cliente.post(f"/api/compras/{compra_b['id']}/itens",
                            json={"preco": 10}).get_json()
    item_de_b = compra_b["itens"][0]["id"]

    resposta = cliente.delete(f"/api/compras/{compra_a['id']}/itens/{item_de_b}")
    assert resposta.status_code == 404
    # O item continua na compra B
    assert len(cliente.get(f"/api/compras/{compra_b['id']}").get_json()["itens"]) == 1


def test_compra_mesma_moeda_converte_com_taxa_1(cliente):
    compra = criar_compra(cliente, "BRL", "BRL")
    compra = cliente.post(f"/api/compras/{compra['id']}/itens",
                          json={"preco": 10, "quantidade": 3}).get_json()
    assert compra["total_destino"] == 30.0


# =====================================================================
# Leitura: POST /api/leitura (o ML)
# =====================================================================

@pytest.mark.parametrize("preco, texto, valor", [
    ("12,99", "12,99", 12.99),
    ("47,50", "47,50", 47.5),
    ("30,86", "30,86", 30.86),
    ("1.299,00", "1299,00", 1299.0),   # ponto de milhar: o decimal é a vírgula
])
def test_leitura_png(cliente, preco, texto, valor):
    resposta = enviar_foto(cliente, foto_etiqueta(preco))
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["texto"] == texto
    assert dados["valor"] == valor
    assert dados["digitos"] == list(texto.replace(",", ""))


def test_leitura_jpg(cliente):
    resposta = enviar_foto(cliente, foto_etiqueta("12,99", "JPEG"), "etiqueta.jpg")
    assert resposta.status_code == 200
    assert resposta.get_json()["valor"] == 12.99


def test_leitura_sem_arquivo_400(cliente):
    resposta = cliente.post("/api/leitura", data={}, content_type="multipart/form-data")
    assert resposta.status_code == 400


def test_leitura_arquivo_que_nao_e_imagem_400(cliente):
    """Um texto renomeado para .png é recusado pela assinatura (não pelo nome)."""
    resposta = enviar_foto(cliente, b"isto nao e uma imagem", "falsa.png")
    assert resposta.status_code == 400
    assert resposta.get_json() == {"erro": "Envie uma imagem JPG ou PNG."}


def test_leitura_sem_preco_422(cliente):
    """Imagem sem nenhum texto -> 422.

    LIMITAÇÃO CONHECIDA DO MVP: uma etiqueta só com texto (ex.: "ARROZ 1KG",
    sem preço) NÃO dá 422. A segmentação assume que o preço é o maior texto e
    o modelo só conhece 0-9, então as letras viram dígitos (lido: 499021,86).
    Mitigação: o valor aparece num campo editável no front.
    Evolução: treinar o modelo com letras e símbolos (classe "não é dígito").
    """
    arquivo = io.BytesIO()
    Image.new("RGB", (480, 200), (255, 220, 60)).save(arquivo, "PNG")  # só o fundo
    resposta = enviar_foto(cliente, arquivo.getvalue())
    assert resposta.status_code == 422
    assert resposta.get_json() == {"erro": "Não foi possível ler o preço. Tente outra foto."}


def test_leitura_maior_que_5mb_413(cliente):
    grande = b"\x89PNG\r\n\x1a\n" + b"0" * (6 * 1024 * 1024)  # "PNG" de 6 MB
    resposta = enviar_foto(cliente, grande)
    assert resposta.status_code == 413


# Fotos REAIS de etiquetas (backend/data/exemplos/): fundo com degradê,
# vírgula afastada, centavos menores que os reais, fundo cinza com sombra.
PASTA_EXEMPLOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "data", "exemplos")


@pytest.mark.parametrize("arquivo, texto, valor", [
    ("etiqueta_99_99.png", "99,99", 99.99),
    ("etiqueta_1_79.png", "1,79", 1.79),     # centavos menores que o "1"
    ("etiqueta_25_84.png", "25,84", 25.84),  # fundo cinza, bordas com sombra
])
def test_leitura_fotos_reais(cliente, arquivo, texto, valor):
    with open(os.path.join(PASTA_EXEMPLOS, arquivo), "rb") as foto:
        resposta = enviar_foto(cliente, foto.read(), arquivo)
    assert resposta.status_code == 200
    assert resposta.get_json()["texto"] == texto
    assert resposta.get_json()["valor"] == valor


def test_leitura_nao_salva_a_foto(cliente, tmp_path):
    """Segurança: a foto é processada só em memória; nenhum arquivo é criado."""
    antes = set(tmp_path.rglob("*"))
    enviar_foto(cliente, foto_etiqueta("12,99"))
    depois = set(tmp_path.rglob("*"))
    assert depois == antes
