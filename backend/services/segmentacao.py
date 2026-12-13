"""Segmentação: separa os dígitos da foto da etiqueta e os prepara para o modelo.

Pipeline (este arquivo cuida das etapas 1 a 3):
    1. foto -> tons de cinza -> binarização (Otsu invertida) -> contornos   (OpenCV)
    2. filtro: descarta o que é pequeno (texto da etiqueta, vírgula, ponto)
    3. cada dígito -> formato do TMNIST (28x28, centro de massa no meio)  (Pillow)
    4. classificação de cada dígito (services/classificador.py)

A foto é processada SÓ EM MEMÓRIA: nada é salvo em disco (requisito de
Software Seguro: a foto pode conter rostos, lugares etc.).

Rascunho de onde estas regras saíram: backend/prototipo/segmentar.py

Escopo do MVP:
- A etiqueta tem só o preço em números (dígitos + vírgula/ponto), SEM "$" ou
  outros símbolos. O modelo só conhece 0-9: um símbolo seria lido como dígito.
- A vírgula não é localizada: os 2 ÚLTIMOS dígitos são sempre os centavos
  (a montagem do número fica em services/classificador.py).
Evolução: treinar o modelo com todos os caracteres (símbolos, vírgula, ponto).
"""
import cv2
import numpy as np
from PIL import Image

# ---------------------------------------------------------------------
# Limites dos filtros (calibrados em etiquetas artificiais; podem precisar
# de ajuste com fotos reais da webcam, por isso ficam aqui no topo).
# ---------------------------------------------------------------------
LIMITE_ALTURA = 0.5    # menor que 50% do maior contorno = texto pequeno, vírgula ou ponto
MINIMO_DIGITOS = 3     # um preço tem pelo menos 1 dígito de reais + 2 de centavos


class ImagemIlegivel(Exception):
    """Não foi possível achar um preço na imagem (a rota responde 422)."""


# ---------------------------------------------------------------------
# Etapa 1: da foto aos contornos (OpenCV)
# ---------------------------------------------------------------------

def _binarizar(imagem_bytes):
    """Lê a foto da memória e devolve a imagem binária (texto branco, fundo preto)."""
    # np.frombuffer: transforma os bytes do arquivo (jpg/png) num array do numpy.
    # cv2.imdecode: "abre" esse array como imagem, sem passar por um arquivo em disco.
    dados = np.frombuffer(imagem_bytes, dtype=np.uint8)
    imagem = cv2.imdecode(dados, cv2.IMREAD_GRAYSCALE)  # já lê em tons de cinza
    if imagem is None:
        # imdecode devolve None se os bytes não forem uma imagem válida
        raise ImagemIlegivel("O arquivo enviado não é uma imagem válida.")

    # Otsu escolhe sozinho o limite entre fundo e texto;
    # BINARY_INV inverte: texto BRANCO sobre fundo PRETO (como o TMNIST).
    _, binaria = cv2.threshold(imagem, 0, 255,
                               cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return binaria


def _caixas_dos_contornos(binaria):
    """Retângulo (x, y, largura, altura) de cada "mancha" branca da imagem."""
    # RETR_EXTERNAL: só o contorno de fora (ignora o "buraco" do 0, do 9...)
    contornos, _ = cv2.findContours(binaria, cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_SIMPLE)
    return [cv2.boundingRect(contorno) for contorno in contornos]


# ---------------------------------------------------------------------
# Etapa 2: filtro
# ---------------------------------------------------------------------

def _separar_digitos(caixas):
    """Mantém só os dígitos do preço, ordenados da esquerda para a direita.

    Regra: o preço é o texto MAIOR da etiqueta. Fica só o que tem pelo menos
    50% da altura do maior contorno; o resto (texto pequeno, vírgula, ponto,
    sujeira da foto) é descartado.
    Funciona também com centavos menores que os reais (ex.: "1,79" em que o
    "79" tem 2/3 da altura do "1").
    """
    altura_maxima = max(altura for (_, _, _, altura) in caixas)
    digitos = [c for c in caixas if c[3] >= LIMITE_ALTURA * altura_maxima]

    # Ordem de leitura: da esquerda para a direita (pelo x)
    digitos.sort(key=lambda c: c[0])
    return digitos


# ---------------------------------------------------------------------
# Etapa 3: cada dígito no formato do TMNIST (Pillow)
# ---------------------------------------------------------------------

def preparar_digito(recorte):
    """Converte um dígito recortado para o formato do TMNIST (784 pixels).

    É a mesma receita da função criar_imagem_digito, que gerou os dígitos de
    validação do modelo (backend/data/exemplos/gerar_digitos_novos.py).
    A única diferença: lá o dígito era DESENHADO com uma fonte; aqui ele já
    vem recortado da foto.

    recorte: array numpy 2D (tons de cinza), dígito BRANCO sobre fundo PRETO
             (é assim que a binarização invertida deixa a imagem).
    Devolve: array numpy com 784 valores de 0 a 255 (uma "linha" do TMNIST).
    """
    # Converte o array do numpy (OpenCV) em imagem do Pillow.
    # 'L' = imagem em tons de cinza, 1 número por pixel.
    imagem = Image.fromarray(recorte.astype(np.uint8), mode="L")

    # Recorta só a área do dígito e reduz para caber em 20x20 (mantendo a proporção).
    # getbbox(): a menor caixa que contém todos os pixels não pretos.
    imagem = imagem.crop(imagem.getbbox())
    imagem.thumbnail((20, 20))

    # Centro de massa: o "centro de gravidade" dos pixels claros.
    # np.indices dá, para cada pixel, o número da sua linha e da sua coluna;
    # a média dessas posições, pesada pelo brilho, é o centro de massa.
    pixels = np.array(imagem, dtype=float)
    linhas, colunas = np.indices(pixels.shape)
    centro_y = (linhas * pixels).sum() / pixels.sum()
    centro_x = (colunas * pixels).sum() / pixels.sum()

    # Cola o dígito numa imagem 28x28 com o centro de massa no meio (14, 14),
    # do mesmo jeito que o TMNIST (e o MNIST) foram construídos.
    # (Centralizar pela caixa, em vez do centro de massa, fez o 7 virar 2.)
    final = Image.new("L", (28, 28), 0)
    final.paste(imagem, (round(14 - centro_x), round(14 - centro_y)))

    # "Achata" a imagem 28x28 em uma linha de 784 pixels: o formato que o modelo espera.
    return np.array(final).reshape(784)


# ---------------------------------------------------------------------
# Função principal (usada pela rota POST /api/leitura)
# ---------------------------------------------------------------------

def segmentar(imagem_bytes):
    """Da foto (bytes do jpg/png) aos dígitos prontos para o modelo.

    Devolve uma lista de arrays de 784 pixels (um por dígito), na ordem de leitura.
    Lança ImagemIlegivel se não achar um preço.
    """
    binaria = _binarizar(imagem_bytes)
    caixas = _caixas_dos_contornos(binaria)
    if not caixas:
        raise ImagemIlegivel("Nenhum texto encontrado na imagem.")

    digitos = _separar_digitos(caixas)
    if len(digitos) < MINIMO_DIGITOS:
        raise ImagemIlegivel("Dígitos insuficientes para formar um preço.")

    # Recorta cada dígito da imagem binária e põe no formato do TMNIST.
    # binaria[y:y+h, x:x+w]: fatia do array = só o retângulo daquele dígito.
    return [preparar_digito(binaria[y:y + h, x:x + w]) for (x, y, w, h) in digitos]
