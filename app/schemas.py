from pydantic import BaseModel, Field, model_validator
from typing import Optional, List
from datetime import datetime
from enum import Enum

class StatusOcorrencia(str, Enum):
    PENDENTE = "Pendente"
    EM_ANDAMENTO = "Em Andamento"
    CONCLUIDO = "Concluído"
    CANCELADO = "Cancelado"

class PrioridadeOcorrencia(str, Enum):
    BAIXA = "BAIXA"
    MEDIA = "MÉDIA"
    ALTA = "ALTA"

class CategoriaProblema(str, Enum):
    ILUMINACAO = "Iluminação Pública"
    PAVIMENTACAO = "Pavimentação"
    LIMPEZA = "Limpeza Urbana"
    AGUA_ESGOTO = "Água e Esgoto"
    PODA_ARVORES = "Poda de Árvores"
    OUTROS = "Outros"

class LoginRequest(BaseModel):
    email: str = Field(..., example="fabricio@sertao.rs.gov.br")
    senha: str = Field(..., example="Sertao2026")

class FuncionarioCreate(BaseModel):
    nome: str = Field(..., example="Novo Servidor")
    matricula: str = Field(..., example="202601")
    email: str = Field(..., example="servidor@sertao.rs.gov.br")
    senha: str = Field(..., example="Sertao2026")
    cargo: Optional[str] = Field(default="Servidor Municipal", example="Secretaria de Obras")
    status: Optional[str] = Field(default="Pendente", example="Pendente")

class FuncionarioUpdateStatus(BaseModel):
    status: str = Field(..., example="Aprovado")
    cargo: Optional[str] = Field(default=None, example="Administrador")

class Cidadao(BaseModel):
    nome: str = Field(..., description="Nome do cidadão")
    telefone: str = Field(..., description="Número de WhatsApp com DDD")
    bairro: Optional[str] = Field(None, description="Bairro de residência")

class OcorrenciaBase(BaseModel):
    categoria: str
    descricao: str = Field(..., description="Descrição detalhada do problema")
    fotos: List[str] = Field(default=[], description="URLs das fotos anexadas")
    prioridade: Optional[str] = Field(default="MÉDIA", description="Prioridade do chamado")

class OcorrenciaCreate(OcorrenciaBase):
    cidadao_nome: str
    cidadao_telefone: str
    # Endereço do problema. Envie os campos separados (rua, numero, bairro...)
    # ou, por compatibilidade, apenas 'localizacao' em texto único.
    localizacao: Optional[str] = Field(default=None, description="Endereço em texto único (alternativa aos campos abaixo)")
    rua: Optional[str] = Field(default=None, example="Rua Flores da Cunha")
    numero: Optional[str] = Field(default=None, example="420")
    bairro: Optional[str] = Field(default=None, example="Centro")
    complemento: Optional[str] = Field(default=None, description="Ponto de referência", example="Em frente à praça")
    cep: Optional[str] = Field(default=None, example="99170-000")
    cidade: Optional[str] = Field(default="Sertão")
    estado: Optional[str] = Field(default="RS", max_length=2)

    @model_validator(mode="after")
    def exigir_endereco(self):
        if not (self.rua or "").strip() and not (self.localizacao or "").strip():
            raise ValueError("Informe o endereço do problema (rua ou localizacao).")
        return self

class OcorrenciaUpdateStatus(BaseModel):
    status: str

class OcorrenciaUpdatePrioridade(BaseModel):
    prioridade: str

class OcorrenciaResponse(BaseModel):
    id: str
    numeric_id: int
    protocolo: str
    cliente_id: int
    rua: str
    numero: Optional[str] = None
    bairro: Optional[str] = None
    complemento: Optional[str] = None
    cep: Optional[str] = None
    cidade: str
    estado: str
    autor: str
    cidadao_nome: str
    cidadao_telefone: str
    titulo: str
    categoria: str
    descricao: str
    local: str
    localizacao: str
    fotos: List[str]
    status: str
    prioridade: str
    tempo: str
    mensagens: int
    anexos: int
    criado_em: datetime

class MensagemSimulador(BaseModel):
    telefone: str = Field(..., example="54999887766", description="Número de telefone do cidadão")
    mensagem: str = Field(..., example="Oi", description="Texto da mensagem enviada")
    url_foto: Optional[str] = Field(None, example=None, description="URL da foto se houver")
