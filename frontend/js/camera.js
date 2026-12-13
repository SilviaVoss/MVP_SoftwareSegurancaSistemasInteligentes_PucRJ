/* ==========================================================================
   camera.js — Webcam e captura da foto (bloco 1, "Fotografe o preço")

   - Liga a webcam e mostra a imagem ao vivo no <video>.
   - Ao capturar, recorta SÓ a área da moldura (onde o usuário enquadrou o
     preço) e devolve essa imagem como arquivo PNG, pronta para a API.
   - Plano B (sem câmera): mostra a foto enviada pelo botão "Enviar foto".

   SEGURANÇA: a foto fica só na memória do navegador e vai direto para a API
   (que também não salva). Nada é gravado no computador do usuário.

   A webcam só funciona em localhost, 127.0.0.1 ou HTTPS (regra do navegador).
   ========================================================================== */

// Posição da moldura dentro da caixa da câmera, em frações (igual ao CSS:
// ".camera__moldura { inset: 35% 25% }" -> 35% em cima/embaixo, 25% nos lados,
// sobrando 50% de largura e 30% de altura para a moldura).
// Se mudar a moldura no CSS, mude aqui também.
const MOLDURA = { esquerda: 0.25, topo: 0.35, largura: 0.50, altura: 0.30 };

// Endereço temporário da foto mostrada na tela (ver mostrarImagem)
let enderecoFotoNaTela = null;


/* Liga a webcam. Devolve true se ligou; false se não deu (e mostra o motivo).
   "async" porque o navegador pergunta ao usuário se libera a câmera. */
async function ligarCamera() {
  // navigator.mediaDevices não existe fora de localhost/HTTPS (ex.: file://)
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    avisarCamera("A câmera só funciona em localhost ou HTTPS. Use o botão “Enviar foto”.");
    return false;
  }

  try {
    // getUserMedia: pede a câmera ao navegador (ele mostra o pedido de permissão).
    // facingMode "environment": no celular, prefere a câmera de TRÁS.
    // ideal: resolução desejada; se a câmera não tiver, o navegador escolhe a mais próxima.
    const fluxo = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 960 } },
      audio: false,
    });
    // srcObject: liga o fluxo da câmera ao <video> (a imagem aparece ao vivo)
    document.getElementById("video").srcObject = fluxo;
    return true;
  } catch (erro) {
    // erro.name diz o motivo da falha
    if (erro.name === "NotAllowedError") {
      avisarCamera("Acesso à câmera negado. Libere nas permissões do navegador ou use “Enviar foto”.");
    } else if (erro.name === "NotFoundError") {
      avisarCamera("Nenhuma câmera encontrada. Use o botão “Enviar foto”.");
    } else {
      avisarCamera("Não foi possível ligar a câmera. Use o botão “Enviar foto”.");
    }
    return false;
  }
}


/* Mostra uma mensagem por cima da área da câmera (ex.: câmera negada). */
function avisarCamera(mensagem) {
  const aviso = document.getElementById("camera-aviso");
  aviso.textContent = mensagem;
  aviso.hidden = false;
}


/* Calcula qual pedaço do VÍDEO corresponde à moldura vista na TELA.

   Só matemática (não mexe na tela), por isso dá para testar sozinha.
   Por que a conta? O CSS usa "object-fit: cover": o vídeo é ampliado até
   cobrir a caixa inteira, e o que sobra é cortado. Ex.: uma webcam 16:9 numa
   caixa 4:3 tem as laterais cortadas. Então a moldura na tela não está na
   mesma posição, em pixels, que no vídeo original.

   caixa: tamanho da caixa na tela {largura, altura}
   video: tamanho real do vídeo   {largura, altura}
   Devolve o retângulo no vídeo: {x, y, largura, altura} (em pixels do vídeo). */
function calcularRecorte(caixa, video) {
  // "cover": usa a MAIOR escala, para cobrir a caixa nas duas direções
  const escala = Math.max(caixa.largura / video.largura, caixa.altura / video.altura);

  // Quanto do vídeo ampliado "vazou" para fora da caixa, de cada lado
  const sobraX = (video.largura * escala - caixa.largura) / 2;
  const sobraY = (video.altura * escala - caixa.altura) / 2;

  // Posição da moldura na tela -> soma a parte cortada -> divide pela escala
  return {
    x: Math.round((MOLDURA.esquerda * caixa.largura + sobraX) / escala),
    y: Math.round((MOLDURA.topo * caixa.altura + sobraY) / escala),
    largura: Math.round((MOLDURA.largura * caixa.largura) / escala),
    altura: Math.round((MOLDURA.altura * caixa.altura) / escala),
  };
}


/* Tira a foto: congela a imagem na tela e devolve o RECORTE da moldura.
   Devolve um File (arquivo PNG em memória), no formato que a API espera. */
async function capturarFoto() {
  const video = document.getElementById("video");
  // getBoundingClientRect: tamanho da caixa na tela, em pixels
  const caixa = video.getBoundingClientRect();
  const recorte = calcularRecorte(
    { largura: caixa.width, altura: caixa.height },
    { largura: video.videoWidth, altura: video.videoHeight },
  );

  // 1) Foto inteira, só para mostrar congelada na tela
  const telaInteira = desenharNoCanvas(video, 0, 0, video.videoWidth, video.videoHeight);
  mostrarImagem(await canvasParaArquivo(telaInteira, "tela.png"));

  // 2) Só a área da moldura: é ESTA que vai para a API
  const soMoldura = desenharNoCanvas(video, recorte.x, recorte.y, recorte.largura, recorte.altura);
  return canvasParaArquivo(soMoldura, "etiqueta.png");
}


/* Copia um pedaço do vídeo para um <canvas> (uma "folha" de desenho na memória).
   (x, y, largura, altura): o retângulo do vídeo que será copiado. */
function desenharNoCanvas(video, x, y, largura, altura) {
  const canvas = document.createElement("canvas");
  canvas.width = largura;
  canvas.height = altura;
  // drawImage(origem, pedaço da origem..., posição e tamanho no canvas...)
  canvas.getContext("2d").drawImage(video, x, y, largura, altura, 0, 0, largura, altura);
  return canvas;
}


/* Transforma o desenho do canvas num arquivo PNG (em memória).
   toBlob é assíncrono: "new Promise" deixa usar com await. */
function canvasParaArquivo(canvas, nome) {
  return new Promise((resolver) => {
    canvas.toBlob((blob) => resolver(new File([blob], nome, { type: "image/png" })), "image/png");
  });
}


/* Mostra uma foto (capturada ou enviada) no lugar do vídeo ao vivo.
   comMoldura: false para foto ENVIADA (a moldura não faz sentido nela). */
function mostrarImagem(arquivo, comMoldura = true) {
  // Libera o endereço da foto anterior (senão ela fica presa na memória)
  if (enderecoFotoNaTela) {
    URL.revokeObjectURL(enderecoFotoNaTela);
  }
  // createObjectURL: um endereço temporário para o <img> exibir o arquivo
  enderecoFotoNaTela = URL.createObjectURL(arquivo);

  const imagem = document.getElementById("foto-capturada");
  imagem.src = enderecoFotoNaTela;
  imagem.hidden = false;
  document.getElementById("video").hidden = true;
  document.querySelector(".camera__moldura").hidden = !comMoldura;
}


/* Volta para a imagem ao vivo (para tirar outra foto). */
function voltarParaCamera() {
  document.getElementById("foto-capturada").hidden = true;
  document.getElementById("video").hidden = false;
  document.querySelector(".camera__moldura").hidden = false;
}
