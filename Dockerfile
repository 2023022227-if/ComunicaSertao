# Receita para o Railway montar o sistema (painel + API + bot) em um só lugar.

# ---- 1) Gera o painel da prefeitura (React) ----
FROM node:22-slim AS painel
WORKDIR /painel
COPY painel-prefeitura/package.json painel-prefeitura/package-lock.json ./
RUN npm ci
COPY painel-prefeitura/ ./
RUN npm run build

# ---- 2) Sistema em Python ----
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    # O painel é entregue pelo próprio sistema, no mesmo endereço da API
    SERVIR_PAINEL=1 \
    PAINEL_DIST=/app/painel-dist \
    PUBLIC_BASE_URL=relativo \
    # Na internet: sem simulador, sem documentação aberta e sem dados de exemplo
    SIMULADOR_ATIVO=0 \
    DOCS_ATIVO=0 \
    SEMEAR_EXEMPLOS=0 \
    EXPOR_PAINEL_NA_INTERNET=1 \
    # Banco e fotos ficam no disco permanente (volume do Railway montado em /data)
    DATABASE_URL=sqlite:////data/comunicasertao.db \
    UPLOADS_DIR=/data/uploads

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY --from=painel /painel/dist ./painel-dist

RUN mkdir -p /data/uploads

# O Railway informa a porta pela variável PORT
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
