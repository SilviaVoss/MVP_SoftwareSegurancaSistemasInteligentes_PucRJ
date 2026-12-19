/* ==========================================================================
   app.js — Liga a página: botões, campos e chamadas à API

   Usa as funções dos outros arquivos (carregados antes, no index.html):
     api.js      -> lerPreco, buscarCotacao, criarCompra, obterCompra,
                    adicionarItem, removerItem, ErroApi
     camera.js   -> ligarCamera, capturarFoto, mostrarImagem, voltarParaCamera
     carrinho.js -> desenharCarrinho, formatarMoeda
   ========================================================================== */

// Moedas oferecidas nos <select> (as do contrato com a API)
const MOEDAS = ["BRL", "USD", "EUR", "MXN", "GBP", "JPY", "CAD", "CHF", "AUD"];
const MOEDAS_PADRAO = { origem: "USD", destino: "BRL" };

// Nomes das "gavetas" no localStorage do navegador
const CHAVE_MOEDAS = "conversor.moedas";
const CHAVE_COMPRA = "conversor.compraId";

// Mesmo limite da API (5 MB). 
// Um arquivo grande recusado pelo servidor pode aparecer no navegador como "falha de conexão".
const TAMANHO_MAXIMO = 5 * 1024 * 1024;

/* ESTADO: guarda "como a página está agora".
   As funções leem e atualizam este objeto; a tela é desenhada a partir dele. */
const estado = {
  origem: MOEDAS_PADRAO.origem,   // moeda dos preços
  destino: MOEDAS_PADRAO.destino, // moeda para converter
  compra: null,                   // compra em andamento (null = ainda não criada)
  taxa: null,                     // cotação atual (null = indisponível)
  cameraLigada: false,            // a webcam ligou? (senão, só "Enviar foto")
};

// Atalho: document.getElementById("x") -> el("x")
const el = (id) => document.getElementById(id);


/* ==========================================================================
   Utilidades
   ========================================================================== */

/* Aviso rápido no rodapé (ex.: "Item adicionado."). Some sozinho em 3 s. */
let temporizadorAviso = null;
function mostrarAviso(mensagem, ehErro = false) {
  const aviso = el("aviso");
  aviso.textContent = mensagem;
  // classList.toggle(classe, condição): põe a classe se a condição for true
  aviso.classList.toggle("aviso--erro", ehErro);
  aviso.hidden = false;
  // Se já havia um aviso contando tempo, reinicia a contagem
  clearTimeout(temporizadorAviso);
  temporizadorAviso = setTimeout(() => { aviso.hidden = true; }, 3000);
}

/* localStorage: um local no computador do usuário que guarda textos do navegador entre visitas.
   Em janela anônima, ou quando o usuário bloqueia o armazenamento de dados
   nas configurações, o navegador pode recusar o acesso ao localStorage e
   lançar um erro. O try/catch captura esse erro. Assim, a página continua
   funcionando, mas não lembra das moedas escolhidas nem da compra em
   andamento na próxima visita. */
function guardar(chave, valor) {
  try {
    if (valor === null) {
      localStorage.removeItem(chave);
    } else {
      // localStorage só guarda texto: JSON.stringify transforma em texto
      localStorage.setItem(chave, JSON.stringify(valor));
    }
  } catch {
    // O navegador recusou o acesso ao localStorage: a função termina sem guardar.
  }
}

function recuperar(chave) {
  try {
    const texto = localStorage.getItem(chave);
    return texto === null ? null : JSON.parse(texto);
  } catch {
    return null;
  }
}

/* Uma compra vazia, só para desenhar o carrinho antes de existir compra no banco. */
function compraVazia() {
  return {
    moeda_origem: estado.origem, moeda_destino: estado.destino,
    itens: [], total_origem: 0, total_destino: 0,
  };
}

/* Redesenha o carrinho a partir do estado (usa o carrinho.js). */
function atualizarCarrinho() {
  desenharCarrinho(estado.compra || compraVazia(), aoRemoverItem);
}


/* ==========================================================================
   Moedas e cotação
   ========================================================================== */

/* Preenche os dois <select> com as moedas. */
function preencherMoedas() {
  for (const id of ["moeda-origem", "moeda-destino"]) {
    const select = el(id);
    for (const moeda of MOEDAS) {
      // new Option(texto, valor) cria um <option>
      select.add(new Option(moeda, moeda));
    }
  }
}

/* Mostra nos <select> as moedas que estão no estado. */
function mostrarMoedas() {
  el("moeda-origem").value = estado.origem;
  el("moeda-destino").value = estado.destino;
}

/* Busca a cotação do par de moedas atual e mostra embaixo do valor convertido.
   Ex.: "1 MXN = 0,2882 BRL · cotação de 11/12/2026" */
async function atualizarCotacao() {
  const info = el("info-cotacao");
  try {
    const cotacao = await buscarCotacao(estado.origem, estado.destino);
    estado.taxa = cotacao.taxa;

    if (estado.origem === estado.destino) {
      info.textContent = "Mesma moeda: sem conversão.";
    } else {
      // A data vem como "2026-12-11"; split("-") separa em ano, mês e dia
      const [ano, mes, dia] = cotacao.data.split("-");
      const taxa = cotacao.taxa.toLocaleString("pt-BR", { maximumFractionDigits: 4 });
      info.textContent = `1 ${estado.origem} = ${taxa} ${estado.destino} · cotação de ${dia}/${mes}/${ano}`;
      if (cotacao.desatualizada) {
        info.textContent += " (desatualizada: serviço de cotação fora do ar)";
      }
    }
  } catch (erro) {
    estado.taxa = null;
    info.textContent = "Cotação indisponível no momento.";
    mostrarAviso(erro.message, true);
  }
  atualizarConversao();
}

/* Troca de moeda (nos <select> ou no botão ⇄).
   Cada compra tem um par de moedas fixo no banco: trocar começa uma compra
   nova. Se já houver itens, PERGUNTA antes (decisão do projeto). */
async function trocarMoedas(novaOrigem, novaDestino) {
  const temItens = estado.compra && estado.compra.itens.length > 0;
  if (temItens) {
    const quantidade = estado.compra.itens.length;
    const continuar = confirm(
      `Trocar a moeda começa uma nova compra. ` +
      `Os ${quantidade} item(ns) atual(is) serão descartados. Continuar?`);
    if (!continuar) {
      mostrarMoedas(); // cancelou: os <select> voltam para as moedas de antes
      return;
    }
  }

  estado.origem = novaOrigem;
  estado.destino = novaDestino;
  guardar(CHAVE_MOEDAS, { origem: novaOrigem, destino: novaDestino });
  descartarCompra();
  mostrarMoedas();
  await atualizarCotacao();
}

/* Esquece a compra em andamento (no estado e no localStorage). */
function descartarCompra() {
  estado.compra = null;
  guardar(CHAVE_COMPRA, null);
  atualizarCarrinho();
}


/* ==========================================================================
   Leitura do preço (câmera ou arquivo) e prévia da conversão
   ========================================================================== */

/* Envia a foto para a API e coloca o valor lido no campo "Valor lido". */
async function lerFoto(foto) {
  const botao = el("botao-capturar");
  const textoOriginal = botao.textContent;
  // Enquanto a API trabalha: botão desligado e com "Lendo..."
  botao.disabled = true;
  botao.textContent = "Lendo o preço...";
  try {
    const resultado = await lerPreco(foto);
    el("valor-lido").value = resultado.texto; // ex.: "12,99"
    atualizarConversao();
    mostrarAviso(`Preço lido: ${resultado.texto}. Confira antes de adicionar.`);
  } catch (erro) {
    // A mensagem vem pronta da API (ex.: "Não foi possível ler o preço...")
    mostrarAviso(erro.message, true);
  } finally {
    // finally: roda dando certo OU errado (o botão sempre volta ao normal)
    botao.disabled = !estado.cameraLigada;
    botao.textContent = textoOriginal;
  }
}

/* Botão "Capturar preço" / "Tirar outra foto". */
async function aoClicarCapturar() {
  const botao = el("botao-capturar");
  // Se a foto está congelada na tela, o botão serve para voltar ao vivo
  if (!el("foto-capturada").hidden) {
    voltarParaCamera();
    botao.textContent = "Capturar preço";
    return;
  }
  const foto = await capturarFoto();
  await lerFoto(foto);
  botao.textContent = "Tirar outra foto";
}

/* Plano B: "Enviar foto" (escolher um arquivo). */
async function aoEscolherArquivo(evento) {
  const entrada = evento.target;
  const arquivo = entrada.files[0];
  // value = "": permite escolher o MESMO arquivo de novo depois
  entrada.value = "";
  if (!arquivo) {
    return; // o usuário fechou a janela sem escolher
  }
  if (arquivo.size > TAMANHO_MAXIMO) {
    mostrarAviso("Imagem muito grande. O limite é 5 MB.", true);
    return;
  }
  mostrarImagem(arquivo, false); // false: sem moldura (a foto já vem pronta)
  if (estado.cameraLigada) {
    el("botao-capturar").textContent = "Tirar outra foto";
  }
  await lerFoto(arquivo);
}

/* Lê o número digitado no campo "Valor lido".
   Aceita o jeito brasileiro e o internacional:
     "12,99" -> 12.99    "1.299,00" -> 1299    "12.99" -> 12.99
   Devolve null se não for um número maior que zero. */
function lerValorDigitado() {
  let texto = el("valor-lido").value.trim().replace(/\s/g, ""); // tira espaços
  if (texto.includes(",")) {
    // Com vírgula, ela é o decimal e os pontos são de milhar:
    // tira os pontos e troca a vírgula por ponto (o JavaScript usa ponto).
    texto = texto.replace(/\./g, "").replace(",", ".");
  }
  const valor = Number(texto);
  // Number.isFinite: descarta NaN (texto inválido) e Infinity
  return Number.isFinite(valor) && valor > 0 ? valor : null;
}

/* Prévia do "Valor convertido", recalculada a cada tecla digitada.
   É só valor x taxa (a taxa veio do GET /api/cotacao). Os valores OFICIAIS
   do carrinho são calculados pelo back-end ao adicionar o item. */
function atualizarConversao() {
  const valor = lerValorDigitado();
  const saida = el("valor-convertido");
  if (valor === null || estado.taxa === null) {
    saida.textContent = "—";
  } else {
    saida.textContent = formatarMoeda(valor * estado.taxa, estado.destino);
  }
}


/* ==========================================================================
   Carrinho: adicionar, remover e nova compra
   ========================================================================== */

/* "Adicionar à compra" (envio do formulário). */
async function aoAdicionarItem(evento) {
  // preventDefault: impede o navegador de recarregar a página ao enviar o form
  evento.preventDefault();

  // 1) Confere os campos ANTES de chamar a API (resposta imediata ao usuário).
  //    A API confere de novo: nunca confiar só na validação do navegador.
  const valor = lerValorDigitado();
  const campoValor = el("valor-lido");
  // aria-invalid="true": o CSS pinta o campo de vermelho (e leitores de tela avisam)
  campoValor.setAttribute("aria-invalid", valor === null ? "true" : "false");
  if (valor === null) {
    mostrarAviso("Informe um valor maior que zero.", true);
    campoValor.focus();
    return;
  }
  const quantidade = Number(el("quantidade").value);
  if (!Number.isInteger(quantidade) || quantidade < 1 || quantidade > 99) {
    mostrarAviso("A quantidade deve ser de 1 a 99.", true);
    return;
  }
  const descricao = el("descricao").value.trim();

  const botao = el("botao-adicionar");
  botao.disabled = true;
  try {
    // 2) A compra só é criada no banco no PRIMEIRO item (evita compras vazias)
    if (!estado.compra) {
      estado.compra = await criarCompra(estado.origem, estado.destino);
      guardar(CHAVE_COMPRA, estado.compra.id);
    }
    // 3) Adiciona e recebe a compra atualizada (com subtotais e totais do back-end)
    estado.compra = await adicionarItem(estado.compra.id, descricao, valor, quantidade);
    atualizarCarrinho();

    // 4) Limpa o formulário para o próximo produto
    el("form-item").reset(); // volta os campos ao valor inicial (quantidade = 1)
    atualizarConversao();
    mostrarAviso("Item adicionado.");
  } catch (erro) {
    if (erro.status === 404) {
      // A compra sumiu do banco (ex.: banco apagado): começa outra
      descartarCompra();
      mostrarAviso("A compra não existe mais. Tente adicionar de novo.", true);
    } else {
      mostrarAviso(erro.message, true);
    }
  } finally {
    botao.disabled = false;
  }
}

/* Botão "×" de um item (o carrinho.js chama esta função com o id do item). */
async function aoRemoverItem(itemId) {
  try {
    estado.compra = await removerItem(estado.compra.id, itemId);
    atualizarCarrinho();
    mostrarAviso("Item removido.");
  } catch (erro) {
    mostrarAviso(erro.message, true);
  }
}

/* "Nova compra": descarta a atual (pergunta antes, se houver itens). */
function aoClicarNovaCompra() {
  const temItens = estado.compra && estado.compra.itens.length > 0;
  if (temItens && !confirm("Começar uma nova compra? Os itens atuais serão descartados.")) {
    return;
  }
  descartarCompra();
  mostrarAviso("Nova compra iniciada.");
}


/* ==========================================================================
   Inicialização: roda uma vez, quando a página abre
   ========================================================================== */

/* Recupera a compra salva no localStorage (se ainda existir no banco). */
async function recuperarCompra() {
  const compraId = recuperar(CHAVE_COMPRA);
  if (compraId === null) {
    return;
  }
  try {
    estado.compra = await obterCompra(compraId);
    // As moedas da compra mandam (é o par gravado no banco)
    estado.origem = estado.compra.moeda_origem;
    estado.destino = estado.compra.moeda_destino;
  } catch (erro) {
    // 404: a compra não existe mais -> esquece o id salvo e começa do zero
    if (erro.status === 404) {
      guardar(CHAVE_COMPRA, null);
    } else {
      mostrarAviso(erro.message, true);
    }
  }
}

async function iniciar() {
  // 1) Moedas: as salvas na última visita, ou as padrão
  preencherMoedas();
  const salvas = recuperar(CHAVE_MOEDAS);
  if (salvas && MOEDAS.includes(salvas.origem) && MOEDAS.includes(salvas.destino)) {
    estado.origem = salvas.origem;
    estado.destino = salvas.destino;
  }

  // 2) Liga os botões e campos às funções ("quando acontecer X, chame Y")
  el("moeda-origem").addEventListener("change",
    (e) => trocarMoedas(e.target.value, estado.destino));
  el("moeda-destino").addEventListener("change",
    (e) => trocarMoedas(estado.origem, e.target.value));
  el("botao-inverter").addEventListener("click",
    () => trocarMoedas(estado.destino, estado.origem));
  el("botao-capturar").addEventListener("click", aoClicarCapturar);
  el("arquivo-foto").addEventListener("change", aoEscolherArquivo);
  el("valor-lido").addEventListener("input", atualizarConversao); // a cada tecla
  el("form-item").addEventListener("submit", aoAdicionarItem);
  el("botao-nova-compra").addEventListener("click", aoClicarNovaCompra);

  // 3) Câmera: o botão "Capturar" fica desligado até ela ligar.
  //    Sem await: o pedido de permissão não trava o resto da página.
  el("botao-capturar").disabled = true;
  ligarCamera().then((ligou) => {
    estado.cameraLigada = ligou;
    el("botao-capturar").disabled = !ligou;
  });

  // 4) Compra da última visita (se houver), moedas e cotação
  await recuperarCompra();
  mostrarMoedas();
  atualizarCarrinho();
  await atualizarCotacao();
}

// Começa! (O "defer" no index.html garante que o HTML já existe neste ponto.)
iniciar();
