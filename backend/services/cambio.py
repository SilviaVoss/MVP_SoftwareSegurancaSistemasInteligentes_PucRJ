"""Serviço de câmbio: busca a cotação na API Frankfurter.

Frankfurter: gratuita, sem chave, dados do Banco Central Europeu (BCE).
Exemplo: GET https://api.frankfurter.dev/v1/latest?from=MXN&to=BRL
Resposta: {"amount": 1.0, "base": "MXN", "date": "2026-12-04", "rates": {"BRL": 0.288}}

Duas funções principais:
- buscar_cotacao(de, para): conversa SÓ com a API externa (não conhece o banco).
- obter_cotacao(caminho_banco, de, para): usa o cache no banco e, se preciso,
  chama buscar_cotacao. É esta que as rotas vão usar.
"""
import os
import re
from datetime import date

import requests

from db.conexao import conectar
from db.consultas import buscar_cotacao_salva, salvar_cotacao

# URL padrão, usada se COTACAO_API_URL não estiver no .env
URL_PADRAO = "https://api.frankfurter.dev/v1"

# Quantos segundos esperar a resposta da API antes de desistir.
# Sem timeout, se a API travar, a nossa rota ficaria esperando para sempre.
TIMEOUT_SEGUNDOS = 10

# Expressão regular: exatamente 3 letras maiúsculas (ex.: "MXN").
# ^ = início, [A-Z]{3} = três letras de A a Z, $ = fim.
FORMATO_MOEDA = re.compile(r"^[A-Z]{3}$")


# ---------------------------------------------------------------------
# Erros próprios do serviço.
# Criar classes de erro permite que a rota trate cada caso de um jeito:
#   MoedaInvalida         -> o front-end enviou uma moeda errada (rota responde 400)
#   CotacaoIndisponivel   -> problema na API externa (rota responde 503)
# ---------------------------------------------------------------------
class MoedaInvalida(Exception):
    """Código de moeda inválido ou não suportado pela Frankfurter."""


class CotacaoIndisponivel(Exception):
    """A API externa não respondeu (fora do ar, sem internet, timeout...)."""


def normalizar_moeda(codigo):
    """Padroniza o código (' mxn ' -> 'MXN') e confere o formato.

    Validar ANTES de montar a requisição é uma regra de segurança:
    nunca repassamos para outro sistema um texto que não conferimos.
    """
    # str(...) protege contra None; strip() tira espaços; upper() deixa maiúsculo
    codigo = str(codigo or "").strip().upper()
    if not FORMATO_MOEDA.match(codigo):
        raise MoedaInvalida(f"Código de moeda inválido: '{codigo}'. Use 3 letras, ex.: MXN.")
    return codigo


def buscar_cotacao(de, para):
    """Busca quanto vale 1 unidade de `de` na moeda `para`.

    Devolve um dicionário no formato do contrato da API:
        {"de": "MXN", "para": "BRL", "taxa": 0.288, "data": "2026-12-04"}
    Lança MoedaInvalida ou CotacaoIndisponivel em caso de problema.
    """
    de = normalizar_moeda(de)
    para = normalizar_moeda(para)

    # Mesma moeda: a taxa é 1, não precisa chamar a API
    # (a Frankfurter responderia erro 422 "bad currency pair").
    if de == para:
        return {"de": de, "para": para, "taxa": 1.0, "data": date.today().isoformat()}

    # os.getenv lê a variável do .env (carregado pelo app.py com load_dotenv).
    # rstrip("/") evita barra dupla se alguém escrever a URL com "/" no final.
    url_base = os.getenv("COTACAO_API_URL", URL_PADRAO).rstrip("/")

    try:
        # params=...: o requests monta "?from=MXN&to=BRL" sozinho (e com segurança)
        resposta = requests.get(f"{url_base}/latest",
                                params={"from": de, "to": para},
                                timeout=TIMEOUT_SEGUNDOS)
    except requests.exceptions.RequestException as erro:
        # RequestException agrupa: sem internet, timeout, DNS, conexão recusada...
        # "from erro" guarda o erro original (ajuda a investigar depois).
        raise CotacaoIndisponivel("Serviço de cotação indisponível. Tente novamente.") from erro

    # 404 = moeda não existe na Frankfurter; 422 = par de moedas inválido
    if resposta.status_code in (404, 422):
        raise MoedaInvalida(f"Moeda não suportada: {de} ou {para}.")

    # Qualquer outro código diferente de 200 = problema do lado da API
    if resposta.status_code != 200:
        raise CotacaoIndisponivel(
            f"Serviço de cotação respondeu com erro (HTTP {resposta.status_code})."
        )

    # .json() transforma o texto da resposta em dicionário Python
    dados = resposta.json()
    return {
        "de": de,
        "para": para,
        "taxa": dados["rates"][para],
        "data": dados["date"],
    }


def obter_cotacao(caminho_banco, de, para):
    """Cotação com cache no banco. É a função que as rotas usam.

    Ordem de tentativa:
      1. Cotação de HOJE já salva no banco  -> usa (não chama a API).
      2. Senão, chama a API Frankfurter     -> salva no banco e usa.
      3. Se a API falhar, a cotação MAIS RECENTE salva -> usa, marcada
         como desatualizada.
      4. Se a API falhar e não houver nada salvo -> CotacaoIndisponivel.

    Devolve {"de", "para", "taxa", "data", "desatualizada"}.
    "desatualizada" = True só no caso 3 (o front pode mostrar um aviso).
    """
    de = normalizar_moeda(de)
    para = normalizar_moeda(para)

    # Mesma moeda: taxa 1, sem banco e sem API
    if de == para:
        return {**buscar_cotacao(de, para), "desatualizada": False}

    con = conectar(caminho_banco)
    try:
        # 1. Cache: existe cotação com a data de hoje?
        # (Limitação aceita no MVP: no fim de semana/feriado a API devolve a
        #  cotação do último dia útil, então o cache "de hoje" não é encontrado
        #  e a API é chamada a cada vez. Funciona, só não economiza chamadas.)
        hoje = date.today().isoformat()
        salva = buscar_cotacao_salva(con, de, para, hoje)
        if salva:
            return {**salva, "desatualizada": False}

        # 2. API externa
        try:
            cotacao = buscar_cotacao(de, para)
        except CotacaoIndisponivel:
            # 3. API fora do ar: plano B = última cotação salva (qualquer data)
            ultima = buscar_cotacao_salva(con, de, para)
            if ultima:
                return {**ultima, "desatualizada": True}
            # 4. Sem plano B: repassa o erro para a rota (vai virar 503)
            raise

        salvar_cotacao(con, cotacao)
        return {**cotacao, "desatualizada": False}
    finally:
        # Fecha a conexão em qualquer caso (sucesso, return no meio ou erro)
        con.close()
