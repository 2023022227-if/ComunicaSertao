"""
Converte o banco antigo (2 tabelas: funcionarios e ocorrencias, com nome/telefone/local dentro
da ocorrência) para o novo (3 tabelas: funcionarios, clientes e ocorrencias).

Roda sozinha ao iniciar o sistema e só faz algo se encontrar o formato antigo.
Antes de mexer, guarda uma cópia do arquivo do banco ao lado dele.
"""

import os
import shutil
from datetime import datetime

from sqlalchemy import inspect, text

import app.models  # noqa: F401  (registra as tabelas no Base antes do create_all)
from app.clientes import normalizar_telefone
from app.database import Base, DATABASE_URL, engine
from app.enderecos import separar_endereco


def _banco_antigo() -> bool:
    nomes = inspect(engine).get_table_names()
    if "ocorrencias" not in nomes:
        return False
    colunas = {c["name"] for c in inspect(engine).get_columns("ocorrencias")}
    return "cliente_id" not in colunas and "cidadao_telefone" in colunas


def _copia_de_seguranca() -> str:
    if not DATABASE_URL.startswith("sqlite:///"):
        return ""
    arquivo = DATABASE_URL.replace("sqlite:///", "", 1)
    if not os.path.exists(arquivo):
        return ""
    base, _ = os.path.splitext(arquivo)
    destino = f"{base}_antes_das_3_tabelas_{datetime.now():%Y%m%d_%H%M%S}.bak"
    shutil.copy2(arquivo, destino)
    return destino


def migrar_para_tres_tabelas() -> None:
    if not _banco_antigo():
        return

    copia = _copia_de_seguranca()
    print(f"[migracao] Banco antigo encontrado. Cópia de segurança: {copia or 'não aplicável'}")

    with engine.begin() as conn:
        # Os índices antigos têm os mesmos nomes dos novos; precisam sair antes.
        for indice in ("ix_ocorrencias_id", "ix_ocorrencias_protocolo", "ix_ocorrencias_cidadao_telefone"):
            conn.execute(text(f"DROP INDEX IF EXISTS {indice}"))
        conn.execute(text("ALTER TABLE ocorrencias RENAME TO ocorrencias_antiga"))

        Base.metadata.create_all(bind=conn)  # cria clientes e a nova ocorrencias

        antigas = conn.execute(text("SELECT * FROM ocorrencias_antiga ORDER BY id")).mappings().all()
        clientes = {}  # telefone (só dígitos) -> id

        for o in antigas:
            digitos = normalizar_telefone(o["cidadao_telefone"])
            chave = digitos or f"sem-telefone-{o['id']}"
            if chave not in clientes:
                resultado = conn.execute(
                    text("INSERT INTO clientes (nome, telefone, criado_em) VALUES (:nome, :tel, :criado)"),
                    {"nome": o["cidadao_nome"], "tel": digitos or None, "criado": o["criado_em"]},
                )
                clientes[chave] = resultado.lastrowid
            else:
                # Mesmo telefone em mais de um chamado: vale o nome mais recente
                conn.execute(
                    text("UPDATE clientes SET nome = :nome WHERE id = :id"),
                    {"nome": o["cidadao_nome"], "id": clientes[chave]},
                )

            rua, numero, bairro = separar_endereco(o["localizacao"])
            conn.execute(
                text(
                    "INSERT INTO ocorrencias (id, protocolo, cliente_id, categoria, descricao, rua, numero, bairro, "
                    "cidade, estado, fotos, status, prioridade, criado_em) VALUES (:id, :protocolo, :cliente_id, "
                    ":categoria, :descricao, :rua, :numero, :bairro, 'Sertão', 'RS', :fotos, :status, :prioridade, "
                    ":criado_em)"
                ),
                {
                    "id": o["id"], "protocolo": o["protocolo"], "cliente_id": clientes[chave],
                    "categoria": o["categoria"], "descricao": o["descricao"],
                    "rua": rua, "numero": numero, "bairro": bairro,
                    "fotos": o["fotos"], "status": o["status"], "prioridade": o["prioridade"],
                    "criado_em": o["criado_em"],
                },
            )

        conn.execute(text("DROP TABLE ocorrencias_antiga"))

    print(f"[migracao] Concluída: {len(antigas)} ocorrência(s) e {len(clientes)} cliente(s).")
