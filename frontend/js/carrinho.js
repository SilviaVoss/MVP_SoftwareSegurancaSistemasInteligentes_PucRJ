/* ==========================================================================
   carrinho.js — Desenha a compra na tela (bloco 3, "Sua compra")

   Recebe a compra no formato que a API devolve e atualiza a lista de itens
   e os totais. Este arquivo não chama a API: só mostra. O arquivo app.js
   chama a API e depois entrega a compra para este arquivo desenhar.

   Formato da compra (contrato da API):
     {id, moeda_origem, moeda_destino, total_origem, total_destino,
      itens: [{id, descricao, preco, quantidade, subtotal_origem, subtotal_destino}]}
   ========================================================================== */


/* Formata um número como dinheiro, no padrão brasileiro.
   Ex.: formatarMoeda(12.99, "BRL") -> "R$ 12,99"
        formatarMoeda(12.99, "MXN") -> "MX$ 12,99"
   Intl.NumberFormat já vem no navegador: sabe o símbolo de cada moeda,
   a vírgula decimal e as casas decimais certas (o iene, JPY, não tem centavos).
   null ou undefined (ex.: sem cotação) vira "—". */
function formatarMoeda(valor, moeda) {
  if (valor === null || valor === undefined) {
    return "—";
  }
  return new Intl.NumberFormat("pt-BR", { style: "currency", currency: moeda }).format(valor);
}


/* Cria um elemento HTML com uma classe CSS e um texto.
   Ex.: criarElemento("span", "item__nome", "Arroz") -> <span class="item__nome">Arroz</span>

   SEGURANÇA: o texto entra com textContent, nunca com innerHTML.
   A descrição é digitada pelo usuário; com innerHTML, um texto como
   <img src=x onerror=alert(1)> seria EXECUTADO como código (ataque XSS).
   Com textContent, ele aparece na tela como texto comum. */
function criarElemento(tag, classe, texto = "") {
  const elemento = document.createElement(tag);
  elemento.className = classe;
  elemento.textContent = texto;
  return elemento;
}


/* Monta a linha de um item: [nome e detalhe] [valor convertido] [remover].
   aoRemover: função chamada com o id do item quando clicam no "×". */
function criarLinhaItem(item, compra, aoRemover) {
  const origem = compra.moeda_origem;
  const destino = compra.moeda_destino;

  const linha = criarElemento("li", "item");

  // Coluna 1: nome do produto e, embaixo, a conta na moeda de origem
  // Ex.: "Arroz" / "2 × MX$ 12,99 = MX$ 25,98"
  const info = criarElemento("div", "item__info");
  info.append(
    criarElemento("span", "item__nome", item.descricao || "Produto sem nome"),
    criarElemento("span", "item__detalhe",
      `${item.quantidade} × ${formatarMoeda(item.preco, origem)}` +
      ` = ${formatarMoeda(item.subtotal_origem, origem)}`),
  );

  // Coluna 2: o subtotal já convertido (o que o viajante quer saber)
  const valor = criarElemento("span", "item__valor",
    formatarMoeda(item.subtotal_destino, destino));

  // Coluna 3: botão de remover
  const botao = criarElemento("button", "item__remover", "×");
  botao.type = "button";
  // aria-label: o que leitores de tela falam (só "×" não diz nada)
  botao.setAttribute("aria-label", `Remover ${item.descricao || "produto"}`);
  // Ao clicar, este arquivo avisa o app.js QUAL item remover;
  // o app.js chama a API para remover o item
  botao.addEventListener("click", () => aoRemover(item.id));

  linha.append(info, valor, botao);
  return linha;
}


/* Desenha a compra inteira: lista de itens + totais.
   Chamada pelo app.js sempre que a compra muda (abrir, adicionar, remover). */
function desenharCarrinho(compra, aoRemover) {
  const lista = document.getElementById("lista-itens");

  // replaceChildren(...linhas): troca TODO o conteúdo da lista pelas linhas novas.
  // (Mais simples e seguro que ir apagando e inserindo um por um.)
  // map: transforma cada item da compra numa linha <li>.
  lista.replaceChildren(
    ...compra.itens.map((item) => criarLinhaItem(item, compra, aoRemover)),
  );

  // Mensagem "Nenhum produto adicionado ainda.": só aparece com a lista vazia
  document.getElementById("carrinho-vazio").hidden = compra.itens.length > 0;

  // Totais (total_destino é null se nunca houve cotação para o par de moedas)
  document.getElementById("total-origem").textContent =
    formatarMoeda(compra.total_origem, compra.moeda_origem);
  document.getElementById("total-destino").textContent =
    formatarMoeda(compra.total_destino, compra.moeda_destino);
}
