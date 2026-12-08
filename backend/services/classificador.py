"""Classificador: lê os dígitos com o modelo de ML e monta o preço.

Pipeline completo de leitura (usado pela rota POST /api/leitura):
    foto -> segmentação (services/segmentacao.py) -> dígitos no formato TMNIST
         -> modelo (SVC, 10 classes: 0 a 9) -> montagem do número

O modelo é o SVC(C=10, kernel='rbf') treinado no notebook do Colab com o
dataset TMNIST e exportado com pickle (como na Aula 3).
"""
import os
from pickle import load

from services.segmentacao import segmentar

# Caminho FIXO do modelo, dentro do projeto: backend/ml_model/modelo.pkl.
# SEGURANÇA: o pickle executa código ao carregar um arquivo. Por isso só
# carregamos o modelo do próprio projeto; o caminho não vem do .env nem de
# nenhuma requisição (assim ninguém consegue fazer a API abrir outro arquivo).
PASTA_BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMINHO_MODELO = os.path.join(PASTA_BACKEND, "ml_model", "modelo.pkl")


def carregar_modelo():
    """Carrega o modelo treinado. Chamada UMA vez, ao iniciar o app (create_app).

    Carregar a cada foto seria lento: o arquivo tem ~20 MB.
    """
    # "rb" = read binary: o pickle é um arquivo binário, não texto
    with open(CAMINHO_MODELO, "rb") as arquivo:
        return load(arquivo)


def montar_valor(digitos, posicao_decimal):
    """Junta os dígitos lidos e a posição da vírgula no formato do contrato.

    Ex.: digitos ["1","2","9","9"], posicao_decimal 2 ->
         {"valor": 12.99, "texto": "12,99", "digitos": ["1","2","9","9"]}
    """
    inteiro = "".join(digitos[:posicao_decimal])    # antes da vírgula: "12"
    centavos = "".join(digitos[posicao_decimal:])   # depois da vírgula: "99"

    # int(): tira zeros à esquerda ("012" -> 12), e o texto fica "12,99".
    # O float usa ponto (padrão do Python/JSON); o texto usa vírgula (padrão BR).
    inteiro = str(int(inteiro))
    return {
        "valor": float(f"{inteiro}.{centavos}"),
        "texto": f"{inteiro},{centavos}",
        "digitos": digitos,
    }


def ler_preco(modelo, imagem_bytes):
    """Da foto ao preço: segmenta, classifica cada dígito e monta o valor.

    Lança segmentacao.ImagemIlegivel se não achar um preço na foto.
    """
    resultado = segmentar(imagem_bytes)

    # predict recebe TODOS os dígitos de uma vez (uma linha de 784 pixels por
    # dígito) e devolve a classe de cada um, na mesma ordem: ex. [1, 2, 9, 9].
    classes = modelo.predict(resultado["digitos"])

    # Cada classe vira texto ("1", "2"...), formato do contrato da API
    digitos = [str(classe) for classe in classes]
    return montar_valor(digitos, resultado["posicao_decimal"])
