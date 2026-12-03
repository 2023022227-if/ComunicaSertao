"""Funções de apoio para a tabela de clientes (cidadãos)."""

from typing import Optional
from sqlalchemy.orm import Session
from app.models import ClienteModel


def normalizar_telefone(telefone: Optional[str]) -> str:
    """Guarda só os dígitos, para que '(54) 99988-7766' e '54999887766' sejam o mesmo cliente."""
    return "".join(c for c in (telefone or "") if c.isdigit())


def buscar_cliente_por_telefone(db: Session, telefone: str) -> Optional[ClienteModel]:
    digitos = normalizar_telefone(telefone)
    if not digitos:
        return None
    return db.query(ClienteModel).filter(ClienteModel.telefone == digitos).first()


def obter_ou_criar_cliente(db: Session, nome: str, telefone: str) -> ClienteModel:
    """Devolve o cliente do telefone informado; cria se ainda não existir.
    Se o nome informado for diferente do cadastrado, o cadastro é atualizado."""
    nome = (nome or "").strip()
    cliente = buscar_cliente_por_telefone(db, telefone)
    if cliente:
        if nome and cliente.nome != nome:
            cliente.nome = nome
        return cliente

    cliente = ClienteModel(nome=nome, telefone=normalizar_telefone(telefone) or None)
    db.add(cliente)
    db.flush()  # gera o id sem encerrar a transação
    return cliente
