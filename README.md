# Cifra — conversor de preços por foto (MVP)

 O **para viajantes: o usuário fotografa a etiqueta de preço, o sistema
reconhece o valor com um modelo de machine learning e converte para outra moeda.
Inclui um carrinho de compras com o total convertido.

> MVP da pós-graduação em Engenharia de Software — PUC-Rio,
> disciplina de Engenharia de Sistemas de Software Inteligentes.

- **Notebook (Colab):** _(link a incluir)_
- **Vídeo de apresentação:** _(link a incluir)_

---

## Como funciona

```
foto da etiqueta
   │
   ▼
segmentação (OpenCV)     tons de cinza → binarização de Otsu → contornos
   │                     → descarta os contornos pequenos (texto, vírgula, ponto)
   ▼
preparação (Pillow)      cada dígito no formato do TMNIST: 28×28, centralizado
   │                     pelo centro de massa, 784 pixels
   ▼
modelo de ML (SVC)       classifica cada dígito (10 classes: 0 a 9)
   │
   ▼
montagem do número       os 2 últimos dígitos são os centavos  →  12,99
   │
   ▼
conversão de moeda       cotação da API Frankfurter (com cache no banco)
```

Uma viajante está num supermercado e quer saber quanto custa um produto na sua moeda local. Ela aponta a câmera para a etiqueta, deixa o preço
dentro da moldura e tira a foto.

O sistema separa cada dígito presente na foto, tratando para que cada um fique no mesmo formato das imagens usadas no treinamento do modelo. Em seguida, o
**modelo de machine learning** reconhece cada dígito e o classifica como um
número de 0 a 9. Com os dígitos reconhecidos, o sistema monta o preço, e o converte para a moeda selecionada, de acordo com a cotação do dia.

## O modelo

| Item | Detalhe |
|---|---|
| Dataset | **TMNIST** (Typeface MNIST): dígitos impressos 28×28 em ~2.990 fontes (`backend/data/`) |
| Algoritmos comparados | KNN, Árvore de Decisão, Naive Bayes e SVM, com pipelines, padronização/normalização, validação cruzada e otimização de hiperparâmetros |
| Modelo escolhido | `SVC(C=10, kernel='rbf')` nos dados originais |
| Desempenho | Validação cruzada 0,968 · conjunto de teste 0,983 · maior confusão: 7 → 1 |
| Exportação | `pickle`, em `backend/ml_model/modelo.pkl` (retreinado com todo o dataset) |

## Estrutura


| Pasta | Conteúdo |
|---|---|
| `backend/` | API REST em Flask (Swagger), modelo de ML, banco SQLite, testes e dataset |
| `frontend/` | Interface web em HTML, CSS e JavaScript puros, que consome a API |

Dentro de `backend/`:

| Pasta / arquivo | Conteúdo |
|---|---|
| `app.py` | Ponto de entrada: `create_app()` (app factory), CORS, tratamento de erros |
| `routes/` | Rotas da API, um arquivo por grupo: `leitura`, `cambio`, `compras` |
| `schemas/` | Formato e validação das entradas e saídas (Pydantic) |
| `services/` | Regras de negócio: `segmentacao`, `classificador`, `cambio`, `compras` |
| `db/` | Código do banco (conexão e consultas SQL puro) e `tabelas.sql`, que cria as tabelas. O banco só armazena e consulta; as contas ficam em `services/` |
| `instance/` | Arquivo com os dados (`conversor.db`), criado quando o app roda; não vai para o GitHub |
| `ml_model/` | `modelo.pkl` |
| `data/` | Dataset TMNIST e exemplos (`data/exemplos/`: fotos reais de etiquetas) |
| `tests/` | Testes PyTest e dados não vistos (`tests/dados/`) |

## Como executar

### 1. Back-end (API)

Requer Python 3.13 (testado no Windows).

```bash
cd backend

# Criar e ativar o ambiente virtual (Windows)
python -m venv .venv
.venv\Scripts\activate

# Instalar as dependências
pip install -r requirements.txt

# Configurar as variáveis de ambiente
copy .env.example .env

# Rodar a API
python app.py
```

- API: `http://127.0.0.1:5000`
- Documentação (Swagger): `http://127.0.0.1:5000/openapi/swagger`, onde dá para
  testar todas as rotas, inclusive enviar uma foto em **Leitura**.

### 2. Front-end

Com a API rodando, **abra o arquivo `frontend/index.html` no navegador** (duplo clique).
Não é preciso instalar nada. Na primeira vez, o navegador pede permissão para usar a webcam.

> Também funciona com um servidor local na porta 5500 (ex.: extensão **Live Server**
> do VS Code). Se o front rodar em outra porta, ajuste `CORS_ORIGENS` no `backend/.env`.

## API

Todas as rotas ficam sob `/api` e respondem em JSON. Erros vêm como
`{"erro": "mensagem em português"}`.

| Método | Rota | O que faz |
|---|---|---|
| POST | `/api/leitura` | Recebe a foto (campo `imagem`, JPG/PNG, até 5 MB) e devolve `{"valor": 12.99, "texto": "12,99", "digitos": ["1","2","9","9"]}` |
| GET | `/api/cotacao?de=MXN&para=BRL` | Cotação do dia: `{"de", "para", "taxa", "data", "desatualizada"}` |
| POST | `/api/compras` | Cria uma compra para um par de moedas |
| GET | `/api/compras/<id>` | Compra com itens, subtotais e totais convertidos |
| POST | `/api/compras/<id>/itens` | Adiciona um item (`descricao`, `preco`, `quantidade`) |
| DELETE | `/api/compras/<id>/itens/<item_id>` | Remove um item |
| GET | `/api/saude` | Verifica se a API está no ar |

Moedas suportadas no front-end: BRL, USD, EUR, MXN, GBP, JPY, CAD, CHF, AUD.

A cotação vem da [API Frankfurter](https://frankfurter.dev) (gratuita, sem chave), que publica uma vez por dia útil. Ela fica salva no banco (cache): se a API estiver fora do ar, a última cotação salva é usada e marcada como `"desatualizada": true`.

## Testes

```bash
cd backend
.venv\Scripts\activate
pytest -v
```

São 57 testes, que rodam em cerca de 10 segundos e **não usam a internet**:
a API de cotação é substituída por uma versão falsa, com taxas fixas.

**Desempenho do modelo** (`tests/test_modelo.py`): impede que o `modelo.pkl` seja
trocado por um modelo pior.

| Métrica | Limite mínimo | Resultado |
|---|---|---|
| Acurácia | 0,97 | 1,00 |
| Recall de **cada** dígito (0 a 9) | 0,95 | 1,00 |

- **Dados não vistos:** como o modelo final foi retreinado com todo o TMNIST, o teste
  usa 320 dígitos desenhados com 32 fontes do Windows que **não fazem parte** do TMNIST
  (`tests/dados/digitos_holdout.csv`, gerado por `tests/dados/gerar_holdout.py`).
- **Por que recall por dígito:** a acurácia geral pode esconder um dígito ruim, e num
  preço um único dígito errado já dá um valor errado.
- **Prova de que o teste protege:** um modelo fraco (KNN treinado com 100 amostras)
  teria acurácia 0,881 e seria barrado.
- **Ressalva:** as fontes do Windows são mais "comportadas" que muitas do TMNIST,
  então o resultado 1,00 não garante 100% de acerto em fotos reais.

**Rotas** (`tests/test_rotas.py`): o contrato da API, com sucesso e erros
(400, 404, 405, 413, 422, 503), incluindo leitura de 3 fotos reais de etiquetas.

## Software Seguro

| Prática | Como foi aplicada |
|---|---|
| **Não armazenar fotos** | A foto é lida só em memória (`cv2.imdecode`) e descartada ao fim da requisição: nada vai para o disco nem para o banco. Há um teste que confere isso. Uma foto pode conter rostos, lugares ou outros dados pessoais. |
| **Anonimização** | Não há usuários, login nem dados pessoais no banco. A preferência de moedas fica no navegador (`localStorage`), e não no servidor. |
| **Configurações fora do código** | As configurações ficam em variáveis de ambiente, e não no código. |
| **Desserialização segura** | O `pickle` executa código ao carregar um arquivo. Por isso, a API carrega **só** o `modelo.pkl` do projeto, por um caminho fixo no código (nunca vindo de configuração ou de requisição). |
| **Validação de entrada** | Os schemas Pydantic validam todas as entradas (ex.: preço > 0, quantidade de 1 a 99, código de moeda com 3 letras). O tipo da foto é conferido pela **assinatura** do arquivo (os primeiros bytes), e não pelo nome. Arquivos acima de 5 MB são recusados antes de serem lidos. |
| **SQL Injection** | Todas as consultas usam parâmetros (`?`), nunca valores colados no texto do SQL. |
| **Injeção na API externa** | O código de moeda é validado antes de montar a chamada à Frankfurter. |
| **Controle de acesso aos dados** | Um item só pode ser removido pela compra a que pertence. |
| **CORS restrito** | Só as origens do front-end (`CORS_ORIGENS`) podem chamar a API, e só nas rotas `/api/*`; outros sites são bloqueados. **Escolha consciente do MVP:** a origem `null` é liberada para o `index.html` funcionar aberto direto no navegador (`file://`). Essa origem também é usada por outras páginas especiais (ex.: iframes "sandbox"), o que abre um pouco a API; o risco é baixo porque ela roda só no computador do usuário (`127.0.0.1`), sem login, dados pessoais ou fotos guardadas. Em produção: front num endereço próprio, com HTTPS, e só ele liberado. |
| **Mensagens de erro** | Erros internos (500) devolvem uma mensagem genérica, sem detalhes de arquivos, linhas ou SQL. O modo `debug` do Flask é só para desenvolvimento. |
| **Dependências** | A versão do scikit-learn é fixada (1.6.1), a mesma usada no treino, para que o modelo carregue sem incompatibilidades. |

## Limitações conhecidas e evoluções

| Limitação no MVP | Evolução |
|---|---|
| A etiqueta deve ter **só o preço em números**: o modelo conhece apenas 0 a 9, então um "$" ou uma letra seria lido como algum dígito. | Treinar o modelo com **todos os caracteres** (símbolos de moeda, letras, vírgula e ponto), incluindo uma classe "não é dígito". |
| A vírgula não é localizada na foto: os **2 últimos dígitos são sempre os centavos**. | Com o modelo reconhecendo a vírgula e o ponto, montar o número pela posição real do separador. |
| Uma etiqueta só com texto (ex.: "ARROZ 1KG") é lida como número, em vez de dar erro. | Mesma evolução: uma classe "não é dígito". Mitigação atual: o valor lido aparece num campo **editável**. |
| A segmentação foi calibrada com poucas fotos. | Testar com mais fotos reais (luz, distância, inclinação) e ajustar os limites. |
| A foto precisa mostrar só a área do preço. | Detecção automática do preço na foto e leitura em tempo real pela câmera. |
| O cache de cotação usa a data do Banco Central Europeu: fora do horário de publicação, a API é consultada a cada vez. | Guardar a data e a hora da consulta. |

Fora do escopo do MVP (apenas citados): HTTPS no celular, Docker, GraphQL e outros bancos de dados.

## Como regenerar o modelo

1. Executar o [notebook no Colab](#) (ele lê o dataset pela URL do GitHub).
2. Baixar o `modelo.pkl` exportado e copiá-lo para `backend/ml_model/`.
3. Conferir se a versão do scikit-learn do Colab é a mesma do `requirements.txt`.
4. Rodar `pytest tests/test_modelo.py`: o novo modelo só deve ser usado se passar nos limites.

## Ferramentas utilizadas

Desenvolvido com o auxílio do Claude Code (Anthropic), usado como ferramenta de apoio à programação.
