"""Configurações compartilhadas pelos testes (o PyTest lê este arquivo sozinho).

Fixtures = "peças prontas" que os testes pedem pelo nome no parâmetro.
Ex.: def test_algo(cliente): ...  -> o PyTest cria o cliente e entrega ao teste.

Como rodar (a partir da pasta backend/, com o venv ativado):
    pytest            -> roda tudo
    pytest -v         -> mostra o nome de cada teste
"""
import os
from datetime import date

import pytest
import requests

import app as modulo_app
from services import cambio
from services.classificador import carregar_modelo

PASTA_DADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados")

# Taxas fixas do "falso Frankfurter": os testes sabem o resultado exato da conta
TAXAS_FALSAS = {("MXN", "BRL"): 0.3, ("USD", "BRL"): 5.0, ("EUR", "BRL"): 6.0}


# ---------------------------------------------------------------------
# Modelo de ML
# ---------------------------------------------------------------------

@pytest.fixture(scope="session")
def modelo():
    """O modelo.pkl, carregado UMA vez para todos os testes (scope="session").

    Carregar leva ~2 s; em cada teste, a suíte ficaria lenta à toa.
    """
    return carregar_modelo()


# ---------------------------------------------------------------------
# Falso Frankfurter (os testes NÃO usam a internet)
# ---------------------------------------------------------------------

class RespostaFalsa:
    """Imita o objeto de resposta do requests (só o que o cambio.py usa)."""

    def __init__(self, status_code, dados=None):
        self.status_code = status_code
        self.dados = dados

    def json(self):
        return self.dados


class FrankfurterFalso:
    """Substituto do requests.get no services/cambio.py.

    fora = True -> simula a API fora do ar (sem internet).
    chamadas    -> quantas vezes a "API" foi chamada (para testar o cache).
    """

    def __init__(self):
        self.fora = False
        self.chamadas = 0

    def get(self, url, params=None, timeout=None):
        self.chamadas += 1
        if self.fora:
            raise requests.exceptions.ConnectionError("sem internet (simulado)")
        par = (params["from"], params["to"])
        if par not in TAXAS_FALSAS:
            # Mesmo formato da API real para moeda inexistente
            return RespostaFalsa(404, {"message": "not found"})
        return RespostaFalsa(200, {
            "amount": 1.0,
            "base": par[0],
            "date": date.today().isoformat(),
            "rates": {par[1]: TAXAS_FALSAS[par]},
        })


@pytest.fixture(autouse=True)
def frankfurter(monkeypatch):
    """Troca a API real pela falsa em TODOS os testes (autouse=True).

    monkeypatch: ferramenta do PyTest que troca algo só durante o teste
    e desfaz a troca sozinha no final.
    """
    falso = FrankfurterFalso()
    monkeypatch.setattr(cambio.requests, "get", falso.get)
    return falso


# ---------------------------------------------------------------------
# App e cliente HTTP
# ---------------------------------------------------------------------

@pytest.fixture
def app(tmp_path, modelo, monkeypatch):
    """Um app novo por teste, com banco temporário (tmp_path é apagado depois).

    O create_app() carregaria o modelo de novo; aqui ele reaproveita o da sessão.
    """
    monkeypatch.setattr(modulo_app, "carregar_modelo", lambda: modelo)
    return modulo_app.create_app(str(tmp_path / "teste.db"))


@pytest.fixture
def cliente(app):
    """Cliente de testes do Flask: faz requisições sem abrir um servidor de verdade."""
    return app.test_client()
