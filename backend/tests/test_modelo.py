"""Teste de DESEMPENHO do modelo de ML (requisito da disciplina).

Objetivo: impedir que o modelo.pkl seja trocado por um modelo PIOR.
Se alguém exportar um modelo novo que não atinja os limites abaixo,
o PyTest falha e o problema aparece antes de chegar ao usuário.

Dados: tests/dados/digitos_holdout.csv, 320 dígitos (0 a 9) desenhados com
32 fontes do Windows que NÃO estão no TMNIST, ou seja, dados que o modelo
nunca viu no treino (o retreino final usou o TMNIST inteiro).
Como foram gerados: tests/dados/gerar_holdout.py

Limites (thresholds) escolhidos:
- Acurácia >= 0,97: no notebook o modelo teve 0,983 no teste; 0,97 dá uma
  pequena folga, mas barra um modelo claramente pior.
- Recall de CADA dígito >= 0,95: a acurácia geral pode esconder um dígito
  ruim (ex.: o 7 sendo lido como 1, a maior confusão no notebook). Num preço,
  errar um único dígito já dá um valor errado.
"""
import csv
import os

import numpy as np
import pytest
from sklearn.metrics import accuracy_score, recall_score

from tests.conftest import PASTA_DADOS

ACURACIA_MINIMA = 0.97
RECALL_MINIMO = 0.95


@pytest.fixture(scope="module")
def dados_holdout():
    """Lê o CSV: X = pixels (320 x 784), y = dígito correto de cada linha."""
    caminho = os.path.join(PASTA_DADOS, "digitos_holdout.csv")
    with open(caminho, encoding="utf-8") as arquivo:
        leitor = csv.reader(arquivo)
        next(leitor)  # pula o cabeçalho (names, labels, 1..784)
        linhas = list(leitor)
    # Coluna 0 = nome da fonte, coluna 1 = dígito, colunas 2 em diante = pixels
    y = np.array([int(linha[1]) for linha in linhas])
    X = np.array([[int(valor) for valor in linha[2:]] for linha in linhas])
    return X, y


@pytest.fixture(scope="module")
def predicoes(modelo, dados_holdout):
    """O modelo classifica todos os dígitos do holdout (uma vez para o arquivo)."""
    X, y = dados_holdout
    return y, modelo.predict(X)


def test_dados_holdout_tem_todos_os_digitos(dados_holdout):
    """Confere os dados: 784 pixels por linha e todos os dígitos de 0 a 9."""
    X, y = dados_holdout
    assert X.shape[1] == 784
    assert set(y) == set(range(10))


def test_acuracia_minima(predicoes):
    """Acurácia geral (acertos / total) >= 0,97."""
    y_real, y_previsto = predicoes
    acuracia = accuracy_score(y_real, y_previsto)
    assert acuracia >= ACURACIA_MINIMA, f"Acurácia {acuracia:.3f} abaixo de {ACURACIA_MINIMA}"


# parametrize: roda o MESMO teste 10 vezes, uma para cada dígito.
# Assim o relatório mostra exatamente QUAL dígito falhou (ex.: test_recall[7]).
@pytest.mark.parametrize("digito", range(10))
def test_recall_minimo_por_digito(predicoes, digito):
    """Recall do dígito (dos que ERAM esse dígito, quantos o modelo acertou) >= 0,95."""
    y_real, y_previsto = predicoes
    # average=None: um recall para cada classe, na ordem 0, 1, ..., 9
    recalls = recall_score(y_real, y_previsto, average=None, labels=range(10))
    assert recalls[digito] >= RECALL_MINIMO, (
        f"Recall do dígito {digito} = {recalls[digito]:.3f}, abaixo de {RECALL_MINIMO}"
    )
