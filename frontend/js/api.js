/* ==========================================================================
   api.js — Conversa com o back-end (a API Flask)

   Este arquivo reúne todas as chamadas à API. 
   ========================================================================== */

// Endereço da API
const API_URL = "http://127.0.0.1:5000/api";


/* Erro vindo da API, com a mensagem em português e o status HTTP.*/
class ErroApi extends Error {
  constructor(mensagem, status) {
    super(mensagem);
    this.status = status;
  }
}


/* Função base: faz a requisição e devolve o JSON da resposta.
   - caminho: o final da URL, ex.: "/compras/1"
   - opcoes:  as opções do fetch (method, headers, body...)
   Lança ErroApi se a API responder com erro ou estiver fora do ar. */
async function chamarApi(caminho, opcoes = {}) {
  let resposta;
  try {
    // fetch: faz a requisição HTTP. "await" espera a resposta chegar.
    resposta = await fetch(API_URL + caminho, opcoes);
  } catch {
    // status 0 = "não houve resposta" (não existe status HTTP 0).
    throw new ErroApi("Não foi possível conectar à API. Ela está ligada?", 0);
  }

  // A API sempre responde em JSON, inclusive nos erros: {"erro": "..."}.
  let dados = {};
  try {
    dados = await resposta.json();
  } catch {
    // resposta sem JSON: segue com dados vazio
  }

  // resposta.ok é true para os status 200 a 299 (sucesso)
  if (!resposta.ok) {
    throw new ErroApi(dados.erro || "Erro inesperado na API.", resposta.status);
  }
  return dados;
}


/* Atalho para enviar JSON (usado nos POST de compras).
   JSON.stringify transforma o objeto JavaScript em texto JSON. */
function opcoesJson(metodo, corpo) {
  return {
    method: metodo,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(corpo),
  };
}


/* ---------------------------------------------------------------------------
   Uma função por rota do contrato da API
   --------------------------------------------------------------------------- */

/* POST /api/leitura: envia a foto e devolve {valor, texto, digitos}.
   foto: um arquivo (File) ou Blob com a imagem PNG/JPG. */
async function lerPreco(foto) {
  // FormData monta o "multipart/form-data", o formato de envio de arquivos.
  // (O navegador define o Content-Type, com os separadores certos.)
  const formulario = new FormData();
  formulario.append("imagem", foto, foto.name || "foto.png");
  return chamarApi("/leitura", { method: "POST", body: formulario });
}

/* GET /api/cotacao: {de, para, taxa, data, desatualizada}.
   encodeURIComponent protege a URL contra caracteres especiais. */
async function buscarCotacao(de, para) {
  const consulta = `?de=${encodeURIComponent(de)}&para=${encodeURIComponent(para)}`;
  return chamarApi("/cotacao" + consulta);
}

/* POST /api/compras: cria uma compra vazia para o par de moedas. */
async function criarCompra(moedaOrigem, moedaDestino) {
  return chamarApi("/compras", opcoesJson("POST", {
    moeda_origem: moedaOrigem,
    moeda_destino: moedaDestino,
  }));
}

/* GET /api/compras/<id>: a compra completa, com itens e totais. */
async function obterCompra(compraId) {
  return chamarApi(`/compras/${compraId}`);
}

/* POST /api/compras/<id>/itens: devolve a compra atualizada. */
async function adicionarItem(compraId, descricao, preco, quantidade) {
  return chamarApi(`/compras/${compraId}/itens`, opcoesJson("POST", {
    descricao,
    preco,
    quantidade,
  }));
}

/* DELETE /api/compras/<id>/itens/<item_id>: devolve a compra atualizada. */
async function removerItem(compraId, itemId) {
  return chamarApi(`/compras/${compraId}/itens/${itemId}`, { method: "DELETE" });
}
