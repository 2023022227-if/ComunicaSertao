"""
Definição das Tabelas do Banco de Dados Relacional (SQLAlchemy Models).
Estes modelos representam a estrutura de dados persistida em disco.

Tabelas:
  1. funcionarios - servidores da prefeitura que acessam o painel
  2. clientes     - cidadãos que abrem chamados (nome e telefone, sem repetição)
  3. ocorrencias  - chamados; cada um pertence a um cliente (chave estrangeira)
                    e guarda o endereço do problema em campos separados
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base
from app.config import PUBLIC_BASE_URL

# Endereço usado nos links das fotos. No computador é http://127.0.0.1:8000; na internet,
# o endereço do sistema (ou vazio, para links relativos).
API_BASE_URL = PUBLIC_BASE_URL

CIDADE_PADRAO = "Sertão"
ESTADO_PADRAO = "RS"


def formatar_telefone(telefone: str) -> str:
    """Mostra o telefone de forma legível: (54) 99999-8888 ou +55 (54) 99999-8888."""
    d = "".join(c for c in (telefone or "") if c.isdigit())
    if len(d) in (12, 13) and d.startswith("55"):
        return f"+55 {formatar_telefone(d[2:])}"
    if len(d) == 11:
        return f"({d[:2]}) {d[2:7]}-{d[7:]}"
    if len(d) == 10:
        return f"({d[:2]}) {d[2:6]}-{d[6:]}"
    return telefone or ""


class FuncionarioModel(Base):
    __tablename__ = "funcionarios"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    nome = Column(String(120), nullable=False)
    matricula = Column(String(30), nullable=False)
    email = Column(String(120), unique=True, index=True, nullable=False)
    senha = Column(String(120), nullable=False)
    cargo = Column(String(80), default="Servidor Municipal", nullable=False)
    status = Column(String(30), default="Pendente", nullable=False)  # Aprovado | Pendente | Bloqueado
    criado_em = Column(DateTime, default=datetime.now, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "matricula": self.matricula,
            "email": self.email,
            "cargo": self.cargo,
            "status": self.status or "Aprovado",
            "criado_em": self.criado_em.strftime("%d/%m/%Y") if self.criado_em else "Hoje"
        }


class ClienteModel(Base):
    __tablename__ = "clientes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    nome = Column(String(120), nullable=False)
    # Somente dígitos (ex.: 5554999887766). É a identificação do cidadão; único quando informado.
    telefone = Column(String(25), unique=True, index=True, nullable=True)
    criado_em = Column(DateTime, default=datetime.now, nullable=False)

    ocorrencias = relationship("OcorrenciaModel", back_populates="cliente", order_by="OcorrenciaModel.id")

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "telefone": formatar_telefone(self.telefone),
            "criado_em": self.criado_em.strftime("%d/%m/%Y") if self.criado_em else "Recente",
        }


class OcorrenciaModel(Base):
    __tablename__ = "ocorrencias"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    protocolo = Column(String(30), unique=True, index=True, nullable=False)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), index=True, nullable=False)
    categoria = Column(String(60), nullable=False)
    descricao = Column(Text, nullable=False)

    # Endereço do problema (não é a residência do cliente), em campos separados
    rua = Column(String(150), nullable=False)
    numero = Column(String(15), nullable=True)          # aceita "s/n"
    bairro = Column(String(80), nullable=True)
    complemento = Column(String(150), nullable=True)    # ponto de referência
    cep = Column(String(9), nullable=True)
    cidade = Column(String(80), default=CIDADE_PADRAO, nullable=False)
    estado = Column(String(2), default=ESTADO_PADRAO, nullable=False)

    fotos = Column(Text, default="", nullable=True)  # URLs separadas por vírgula
    status = Column(String(30), default="Pendente", nullable=False)
    prioridade = Column(String(20), default="MÉDIA", nullable=False)
    criado_em = Column(DateTime, default=datetime.now, nullable=False)

    cliente = relationship("ClienteModel", back_populates="ocorrencias")

    @property
    def cidadao_nome(self) -> str:
        return self.cliente.nome if self.cliente else ""

    @property
    def cidadao_telefone(self) -> str:
        return formatar_telefone(self.cliente.telefone) if self.cliente else ""

    @property
    def localizacao(self) -> str:
        """Endereço montado em uma linha, para exibir no painel e nas mensagens do bot."""
        via = self.rua or ""
        if self.numero:
            via = f"{via}, {self.numero}"
        texto = via
        if self.bairro:
            texto = f"{texto} - {self.bairro}"
        texto = f"{texto}, {self.cidade or CIDADE_PADRAO}/{self.estado or ESTADO_PADRAO}"
        if self.complemento:
            texto = f"{texto} (Ref.: {self.complemento})"
        return texto

    def to_dict(self):
        """Converte o objeto do banco para dicionário compatível com a API e o Painel da Prefeitura."""
        brutas = [f.strip() for f in self.fotos.split(",") if f.strip()] if self.fotos else []
        lista_fotos = [
            f"{API_BASE_URL}{f}" if f.startswith("/uploads/") else f
            for f in brutas
        ]
        data_formatada = self.criado_em.strftime("%d/%m/%Y %H:%M") if self.criado_em else "Hoje"

        return {
            "id": self.protocolo,
            "numeric_id": self.id,
            "protocolo": self.protocolo,
            "cliente_id": self.cliente_id,
            "autor": self.cidadao_nome,
            "cidadao_nome": self.cidadao_nome,
            "cidadao_telefone": self.cidadao_telefone,
            "titulo": self.categoria,
            "categoria": self.categoria,
            "descricao": self.descricao,
            "rua": self.rua,
            "numero": self.numero,
            "bairro": self.bairro,
            "complemento": self.complemento,
            "cep": self.cep,
            "cidade": self.cidade,
            "estado": self.estado,
            "local": self.localizacao,
            "localizacao": self.localizacao,
            "fotos": lista_fotos,
            "status": self.status,
            "prioridade": self.prioridade or "MÉDIA",
            "tempo": data_formatada,
            "mensagens": 1,
            "anexos": len(lista_fotos),
            "criado_em": self.criado_em
        }
