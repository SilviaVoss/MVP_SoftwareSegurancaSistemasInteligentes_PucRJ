# Conversor de Preços por Foto — MVP

Ferramenta para viajantes: fotografa a etiqueta de preço, reconhece o valor
com um modelo de machine learning e converte para outra moeda.

> MVP da pós-graduação em Engenharia de Software — PUC-Rio.

## Estrutura

O projeto tem duas partes independentes:

| Pasta       | Conteúdo |
|-------------|----------|
| `backend/`  | API REST em Flask (documentada com Swagger), modelo de ML embarcado, banco SQLite, testes, dataset e notebook |
| `frontend/` | Interface web (HTML, CSS e JavaScript), que consome a API |

Dentro de `backend/`:

| Pasta        | Conteúdo |
|--------------|----------|
| `data/`      | Dataset TMNIST (dígitos impressos) usado no notebook |
| `notebook/`  | Notebook Colab: treino, avaliação e exportação do modelo |
| `database/`  | `schema.sql` com a criação das tabelas SQLite |
| `ml_model/`  | Modelo treinado (`modelo.pkl`) |
| `routes/`, `schemas/`, `services/`, `db/` | Código da API |
| `tests/`     | Testes PyTest |

## Como executar

### 1. Back-end (API)

```bash
cd backend

# Criar e ativar o ambiente virtual (Windows)
python -m venv .venv
.venv\Scripts\activate

# Instalar as dependências
pip install -r requirements.txt

# Configurar variáveis de ambiente
copy .env.example .env

# Rodar a API
python app.py
```

A API fica em `http://127.0.0.1:5000`.
A documentação (Swagger) fica em `http://127.0.0.1:5000/openapi/swagger`.

### 2. Front-end

Abra a pasta `frontend/` com um servidor local, por exemplo a extensão
**Live Server** do VS Code (botão direito em `index.html` → *Open with Live Server*).
Ele abre em `http://127.0.0.1:5500`.

> Não abra o `index.html` com duplo clique (`file://`): o navegador bloqueia a webcam
> fora de `localhost`/`127.0.0.1`/HTTPS. Se o front rodar em outra porta, ajuste
> `CORS_ORIGENS` no `backend/.env`.

## Como rodar os testes

```bash
cd backend
pytest tests
```

## Como regenerar o modelo

_(a completar: executar o notebook no Colab, baixar `modelo.pkl` e a amostra
de teste, e copiá-los para `backend/ml_model/` e `backend/tests/dados/`)_
