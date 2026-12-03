"""
Segurança do login do painel: proteção das senhas e token de acesso.
Usa só a biblioteca padrão do Python (sem pacotes extras).

- Senhas: guardadas com PBKDF2-SHA256, sal aleatório e muitas repetições (nunca em texto puro).
- Token: texto assinado (HMAC-SHA256) com validade; só quem conhece a SECRET_KEY consegue criar um.
- Limite de tentativas de login por e-mail e por endereço de origem.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Optional

from fastapi import Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.models import FuncionarioModel

PREFIXO_HASH = "pbkdf2_sha256"
ITERACOES = 240_000
VALIDADE_TOKEN_SEGUNDOS = 12 * 60 * 60  # 12 horas

# Chave que assina os tokens. Em produção, defina SECRET_KEY (texto longo e aleatório).
# Sem ela, uma chave nova é criada a cada início do servidor (todos precisam entrar de novo).
_secret = os.getenv("SECRET_KEY", "").strip()
if not _secret:
    _secret = secrets.token_urlsafe(48)
    print("[seguranca] SECRET_KEY não definida: usando chave temporária (logins valem só até reiniciar).")
SECRET_KEY = _secret.encode("utf-8")


# ----------------------------------------------------------------------------
# Senhas
# ----------------------------------------------------------------------------
def gerar_hash_senha(senha: str) -> str:
    sal = secrets.token_hex(16)
    resumo = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), bytes.fromhex(sal), ITERACOES).hex()
    return f"{PREFIXO_HASH}${ITERACOES}${sal}${resumo}"


def senha_ja_protegida(valor: str) -> bool:
    return (valor or "").startswith(PREFIXO_HASH + "$")


def verificar_senha(senha: str, guardada: str) -> bool:
    if not senha_ja_protegida(guardada):
        return False
    try:
        _, iteracoes, sal, resumo = guardada.split("$")
        calculado = hashlib.pbkdf2_hmac(
            "sha256", senha.encode("utf-8"), bytes.fromhex(sal), int(iteracoes)
        ).hex()
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calculado, resumo)


def proteger_senhas_antigas(db: Session) -> int:
    """Converte senhas que ainda estão em texto puro (banco antigo) para o formato protegido."""
    convertidas = 0
    for f in db.query(FuncionarioModel).all():
        if not senha_ja_protegida(f.senha):
            f.senha = gerar_hash_senha(f.senha)
            convertidas += 1
    if convertidas:
        db.commit()
        print(f"[seguranca] {convertidas} senha(s) em texto puro foram protegidas.")
    return convertidas


# ----------------------------------------------------------------------------
# Token de acesso
# ----------------------------------------------------------------------------
def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode("ascii").rstrip("=")


def _b64_ler(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def criar_token(funcionario_id: int) -> str:
    corpo = _b64(json.dumps({"id": funcionario_id, "exp": int(time.time()) + VALIDADE_TOKEN_SEGUNDOS}).encode())
    assinatura = _b64(hmac.new(SECRET_KEY, corpo.encode("ascii"), hashlib.sha256).digest())
    return f"{corpo}.{assinatura}"


def ler_token(token: str) -> Optional[int]:
    """Devolve o id do funcionário se o token for válido e não tiver vencido."""
    try:
        corpo, assinatura = token.split(".")
        esperada = _b64(hmac.new(SECRET_KEY, corpo.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(assinatura, esperada):
            return None
        dados = json.loads(_b64_ler(corpo))
        if int(dados["exp"]) < time.time():
            return None
        return int(dados["id"])
    except (ValueError, KeyError, TypeError):
        return None


# ----------------------------------------------------------------------------
# Quem está chamando a API
# ----------------------------------------------------------------------------
def _funcionario_do_pedido(request: Request, db: Session) -> Optional[FuncionarioModel]:
    cabecalho = request.headers.get("Authorization", "")
    if not cabecalho.lower().startswith("bearer "):
        return None
    funcionario_id = ler_token(cabecalho[7:].strip())
    if funcionario_id is None:
        return None
    funcionario = db.query(FuncionarioModel).filter(FuncionarioModel.id == funcionario_id).first()
    if not funcionario or (funcionario.status or "").lower() != "aprovado":
        return None
    return funcionario


def exigir_funcionario(request: Request, db: Session = Depends(get_db)) -> FuncionarioModel:
    """Rotas do painel: só entra quem fez login e tem acesso aprovado."""
    funcionario = _funcionario_do_pedido(request, db)
    if not funcionario:
        raise HTTPException(status_code=401, detail="Faça login para continuar.")
    return funcionario


def exigir_administrador(funcionario: FuncionarioModel = Depends(exigir_funcionario)) -> FuncionarioModel:
    """Rotas de gestão de funcionários: só administradores."""
    if (funcionario.cargo or "").strip().lower() != "administrador":
        raise HTTPException(status_code=403, detail="Apenas administradores podem fazer isso.")
    return funcionario


def funcionario_opcional(request: Request, db: Session = Depends(get_db)) -> Optional[FuncionarioModel]:
    return _funcionario_do_pedido(request, db)


def exigir_login_se_simulador_desligado(request: Request, db: Session = Depends(get_db)) -> Optional[FuncionarioModel]:
    """Envio de foto: aberto no computador (simulador), exige login quando o simulador está desligado."""
    if config.SIMULADOR_ATIVO:
        return _funcionario_do_pedido(request, db)
    return exigir_funcionario(request, db)


# ----------------------------------------------------------------------------
# Limite de tentativas de login (por e-mail e por origem)
# ----------------------------------------------------------------------------
_falhas: dict = {}
MAX_FALHAS_POR_EMAIL = 6     # protege cada conta contra adivinhação de senha
MAX_FALHAS_POR_ORIGEM = 30   # limite maior: na prefeitura todos podem usar a mesma internet
JANELA_SEGUNDOS = 15 * 60


def _chaves(request: Request, email: str):
    origem = request.client.host if request.client else "?"
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return (f"email:{email}", f"ip:{forwarded or origem}")


def login_bloqueado(request: Request, email: str) -> bool:
    agora = time.time()
    for chave in _chaves(request, email):
        limite = MAX_FALHAS_POR_EMAIL if chave.startswith("email:") else MAX_FALHAS_POR_ORIGEM
        _falhas[chave] = [t for t in _falhas.get(chave, []) if agora - t < JANELA_SEGUNDOS]
        if len(_falhas[chave]) >= limite:
            return True
    return False


def registrar_falha_login(request: Request, email: str) -> None:
    agora = time.time()
    for chave in _chaves(request, email):
        _falhas.setdefault(chave, []).append(agora)


def limpar_falhas_login(request: Request, email: str) -> None:
    _falhas.pop(f"email:{email}", None)


def buscar_funcionario_por_email(db: Session, email: str) -> Optional[FuncionarioModel]:
    return db.query(FuncionarioModel).filter(func.lower(FuncionarioModel.email) == email.strip().lower()).first()
