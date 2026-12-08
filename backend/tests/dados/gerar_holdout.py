"""Gera tests/dados/digitos_holdout.csv: dígitos NUNCA vistos pelo modelo.

Por que é preciso? O modelo final foi retreinado com TODO o TMNIST (como na
aula), inclusive a parte de teste. Então, para medir o desempenho de verdade,
o PyTest precisa de dígitos de fontes que NÃO estão no TMNIST.

Fontes usadas: fontes do Windows (Arial, Calibri, Times New Roman...). O TMNIST
usa só fontes do Google Fonts, e conferimos que estas ficam de fora dele.

Cada dígito passa pela MESMA função do app (preparar_digito), então fica no
mesmo formato que o modelo recebe na leitura de uma foto.

Como rodar (só no Windows, a partir da pasta backend/, com o venv ativado):
    python tests/dados/gerar_holdout.py
O CSV gerado vai para o GitHub: o teste roda em qualquer computador, sem as fontes.
"""
import csv
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Deixa o Python achar o pacote "services" (que está em backend/)
PASTA_DADOS = os.path.dirname(os.path.abspath(__file__))
PASTA_BACKEND = os.path.dirname(os.path.dirname(PASTA_DADOS))
sys.path.insert(0, PASTA_BACKEND)

from services.segmentacao import preparar_digito  # noqa: E402 (import depois do sys.path)

# 32 arquivos de fonte do Windows (normal e negrito), nenhum no TMNIST
FONTES = [
    "arial.ttf", "arialbd.ttf", "calibri.ttf", "calibrib.ttf",
    "cambria.ttc", "cambriab.ttf", "consola.ttf", "consolab.ttf",
    "segoeui.ttf", "segoeuib.ttf", "tahoma.ttf", "tahomabd.ttf",
    "times.ttf", "timesbd.ttf", "verdana.ttf", "verdanab.ttf",
    "georgia.ttf", "georgiab.ttf", "trebuc.ttf", "trebucbd.ttf",
    "cour.ttf", "courbd.ttf", "Candara.ttf", "Candarab.ttf",
    "constan.ttf", "constanb.ttf", "corbel.ttf", "corbelb.ttf",
    "framd.ttf", "lucon.ttf", "bahnschrift.ttf", "pala.ttf",
]
ARQUIVO_SAIDA = os.path.join(PASTA_DADOS, "digitos_holdout.csv")


def desenhar_digito(digito, fonte):
    """Desenha o dígito em branco sobre fundo preto, grande (como no TMNIST)."""
    imagem = Image.new("L", (200, 200), 0)
    ImageDraw.Draw(imagem).text((40, 10), digito, fill=255, font=fonte)
    return np.array(imagem)


def main():
    # Mesmo formato do TMNIST_Data.csv: names, labels, 1..784
    cabecalho = ["names", "labels"] + [str(i) for i in range(1, 785)]
    linhas = []
    for arquivo in FONTES:
        fonte = ImageFont.truetype(arquivo, 100)
        nome = os.path.splitext(arquivo)[0]  # "arial.ttf" -> "arial"
        for digito in "0123456789":
            pixels = preparar_digito(desenhar_digito(digito, fonte))
            linhas.append([nome, digito] + pixels.tolist())

    # newline="": evita linhas em branco extras no Windows
    with open(ARQUIVO_SAIDA, "w", newline="", encoding="utf-8") as saida:
        escritor = csv.writer(saida)
        escritor.writerow(cabecalho)
        escritor.writerows(linhas)
    print(f"{len(linhas)} dígitos ({len(FONTES)} fontes) salvos em {ARQUIVO_SAIDA}")


if __name__ == "__main__":
    main()
