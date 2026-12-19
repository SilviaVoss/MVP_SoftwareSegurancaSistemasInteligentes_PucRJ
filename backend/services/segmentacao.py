"""Segmentação: separa os dígitos da foto da etiqueta e os prepara para o modelo.

Pipeline:
    1. foto -> tons de cinza -> binarização (Otsu invertida) -> contornos   (OpenCV)
    2. filtro: descarta todos os elementos que são menores do que a metade do maior contorno.
       (textos menores que o preço, vírgula, ponto e sujeira da foto)
    3. cada dígito -> formato do TMNIST (28x28, centro de massa no meio)  (Pillow)
    4. classificação de cada dígito (services/classificador.py)

A foto é processada SÓ EM MEMÓRIA: nada é salvo em disco (requisito de
Software Seguro. A foto pode conter rostos, lugares etc.).

Escopo do MVP:
- O preço é escrito só com números (dígitos, vírgula e ponto), sem "$" ou
  outros símbolos. O modelo só conhece os dígitos de 0 a 9, então um símbolo
  seria lido como um dígito.
- O preço precisa ser o maior texto da etiqueta. Os outros textos, como o nome
  do produto, são descartados pelo filtro da etapa 2 por serem menores.
- A vírgula não é localizada: os 2 últimos dígitos são sempre os centavos
  (a montagem do número fica em services/classificador.py).
Evolução: treinar o modelo com todos os caracteres (símbolos, vírgula, ponto).
"""
import cv2
import numpy as np
from PIL import Image

# ---------------------------------------------------------------------
# Limites dos filtros (calibrados em etiquetas artificiais; podem precisar
# de ajuste com fotos reais da webcam).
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
    """Desenha um contorno em volta de cada grupo de pixels brancos da imagem.

    Na imagem binária, cada pixel é preto (fundo) ou branco (texto). Os pixels
    brancos que se encostam formam um grupo, como uma "mancha". 
    A função cv2.findContours encontra o contorno de cada mancha. Depois, a função cv2.boundingRect desenha o menor retângulo que
    cabe em volta de cada contorno. Esta função devolve a lista desses
    retângulos, cada um com (x, y, largura, altura). A etapa 2 usa a altura
    de cada retângulo para separar os dígitos do preço.
    """
    # RETR_EXTERNAL: a função cv2.findContours guarda só a borda de fora de
    # cada mancha. Assim, o "buraco" de dentro do 0, do 6, do 8 e do 9 não
    # vira um contorno a mais.
    contornos, _ = cv2.findContours(binaria, cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_SIMPLE)
    return [cv2.boundingRect(contorno) for contorno in contornos]


# ---------------------------------------------------------------------
# Etapa 2: filtro
# ---------------------------------------------------------------------

def _separar_digitos(caixas):
    """Mantém só os dígitos do preço, ordenados da esquerda para a direita.

    Regra: o preço é o MAIOR texto da etiqueta. A função compara a altura de
    cada contorno com a altura do maior contorno da imagem. Os contornos com
    pelo menos 50% dessa altura são considerados dígitos do preço e entram na
    lista. Os contornos mais baixos são descartados: textos menores que o
    preço, a vírgula, o ponto e as sujeiras da foto.
    A regra também funciona quando os centavos são escritos menores que os números reais. Por exemplo, no preço "1,79", o "79" tem 2/3 da altura do "1".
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

    recorte: array numpy 2D (tons de cinza), dígito BRANCO sobre fundo PRETO
             (binarização invertida da imagem).
    Devolve: array numpy com 784 valores de 0 a 255 (uma "linha" do TMNIST).
    """
    # O OpenCV guarda a imagem como uma tabela de números (um array do numpy).
    # O Pillow guarda a imagem num objeto próprio, o Image, que tem as funções
    # crop e thumbnail usadas abaixo. A função Image.fromarray cria esse objeto
    # a partir da tabela, com os mesmos pixels.
    # mode="L" avisa ao Pillow que cada número é um tom de cinza (0 = preto,
    # 255 = branco), e não uma cor.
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
