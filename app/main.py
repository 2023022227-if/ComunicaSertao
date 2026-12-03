from fastapi import FastAPI, HTTPException, Depends, File, UploadFile, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import func, text
import os
import re
import secrets
import uuid

from app import config
from app.schemas import (
    OcorrenciaCreate,
    OcorrenciaResponse,
    OcorrenciaUpdateStatus,
    OcorrenciaUpdatePrioridade,
    StatusOcorrencia,
    CategoriaProblema,
    MensagemSimulador,
    LoginRequest,
    FuncionarioCreate,
    FuncionarioUpdateStatus
)
from app.database import engine, Base, get_db, SessionLocal
from app.models import OcorrenciaModel, FuncionarioModel, ClienteModel, formatar_telefone
from app.clientes import obter_ou_criar_cliente
from app.enderecos import separar_endereco
from app.migracao import migrar_para_tres_tabelas
from app.bot_service import processar_mensagem
from app.chat_page import HTML_CHAT
from app.whatsapp import router as whatsapp_router
from app.seguranca import (
    gerar_hash_senha,
    verificar_senha,
    proteger_senhas_antigas,
    criar_token,
    exigir_funcionario,
    exigir_administrador,
    funcionario_opcional,
    exigir_login_se_simulador_desligado,
    login_bloqueado,
    registrar_falha_login,
    limpar_falhas_login,
    buscar_funcionario_por_email,
)

# Se existir um banco no formato antigo (2 tabelas), converte para o novo (3 tabelas)
migrar_para_tres_tabelas()

# Criação automática das tabelas no SQLite ao iniciar a aplicação
Base.metadata.create_all(bind=engine)

# Força mínima da senha: 8 caracteres, com letra maiúscula, minúscula e número
REGEX_SENHA_FORTE = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$")


def popular_banco_se_vazio():
    db = SessionLocal()
    try:
        # Verifica se a coluna status já existe na tabela funcionarios; se não, recria a tabela de funcionários
        try:
            db.execute(text("SELECT status FROM funcionarios LIMIT 1"))
        except Exception:
            db.execute(text("DROP TABLE IF EXISTS funcionarios"))
            db.commit()
            Base.metadata.create_all(bind=engine)

        if db.query(FuncionarioModel).count() == 0:
            # Senha dos administradores criados agora: a do ambiente, a de teste (só no computador,
            # com o simulador ligado) ou, em produção sem senha definida, uma aleatória mostrada no log.
            if config.ADMIN_SENHA_INICIAL:
                senha_inicial = config.ADMIN_SENHA_INICIAL
            elif config.SIMULADOR_ATIVO:
                senha_inicial = "Sertao2026"
            else:
                senha_inicial = secrets.token_urlsafe(12) + "aA1"
                print("=" * 60)
                print("[seguranca] Administradores criados. Senha inicial gerada (anote e troque):")
                print(f"            {senha_inicial}")
                print("=" * 60)
            senha_protegida = gerar_hash_senha(senha_inicial)

            funcionarios_iniciais = [
                FuncionarioModel(
                    nome="Fabricio de Abreu",
                    matricula="202302",
                    email="fabricio@sertao.rs.gov.br",
                    senha=senha_protegida,
                    cargo="Administrador",
                    status="Aprovado"
                ),
                FuncionarioModel(
                    nome="Patrick Telo Irschlinger",
                    matricula="202303",
                    email="patrick@sertao.rs.gov.br",
                    senha=senha_protegida,
                    cargo="Administrador",
                    status="Aprovado"
                ),
                FuncionarioModel(
                    nome="Prefeitura Municipal de Sertão",
                    matricula="10001",
                    email="prefeitura@sertao.rs.gov.br",
                    senha=senha_protegida,
                    cargo="Administrador",
                    status="Aprovado"
                ),
            ]
            if config.SEMEAR_EXEMPLOS:
                funcionarios_iniciais.append(
                    FuncionarioModel(
                        nome="Lucas Almeida (Setor de Obras)",
                        matricula="20450",
                        email="lucas@sertao.rs.gov.br",
                        senha=senha_protegida,
                        cargo="Servidor Municipal",
                        status="Pendente"
                    )
                )
            db.add_all(funcionarios_iniciais)
            db.commit()

        # Banco antigo: senhas que estavam em texto puro passam a ser guardadas protegidas
        proteger_senhas_antigas(db)

        if config.SEMEAR_EXEMPLOS and db.query(OcorrenciaModel).count() == 0:
            exemplos = [
                ("Maria Oliveira", "(54) 99123-4567", "CMS-2026-0001", CategoriaProblema.ILUMINACAO,
                 "Três postes seguidos com lâmpadas queimadas na rua principal do bairro, deixando o trecho muito escuro à noite.",
                 dict(rua="Av. Getúlio Vargas", numero="s/n", bairro="Centro"),
                 "", StatusOcorrencia.PENDENTE, "ALTA"),
                ("João Silva", "(54) 99876-5432", "CMS-2026-0002", CategoriaProblema.PAVIMENTACAO,
                 "Buraco grande na pista próximo à esquina da praça central, dificultando a passagem dos carros.",
                 dict(rua="Rua Flores da Cunha", numero="420", bairro="Centro", complemento="Esquina da praça central"),
                 "https://images.unsplash.com/photo-1515162816999-a0c47dc192f7?w=500", StatusOcorrencia.EM_ANDAMENTO, "ALTA"),
                ("Carlos Ferreira", "(54) 99345-6789", "CMS-2026-0003", CategoriaProblema.LIMPEZA,
                 "Acúmulo de galhos e entulhos na calçada após a chuva da última semana.",
                 dict(rua="Rua Sete de Setembro", numero="115", bairro="São José"),
                 "", StatusOcorrencia.CONCLUIDO, "BAIXA"),
            ]
            for nome, telefone, protocolo, categoria, descricao, endereco, fotos, status, prioridade in exemplos:
                cliente = obter_ou_criar_cliente(db, nome, telefone)
                db.add(OcorrenciaModel(
                    protocolo=protocolo,
                    cliente_id=cliente.id,
                    categoria=categoria.value,
                    descricao=descricao,
                    fotos=fotos,
                    status=status.value,
                    prioridade=prioridade,
                    criado_em=datetime.now(),
                    **endereco,
                ))
            db.commit()
    finally:
        db.close()

popular_banco_se_vazio()

app = FastAPI(
    title="ComunicaSertão - API de Ocorrências",
    description="Back-end para recebimento de chamados via WhatsApp e integração com o Dashboard da Prefeitura de Sertão - RS.",
    version="1.0.0",
    # Na internet a documentação automática fica desligada (DOCS_ATIVO=0)
    docs_url="/docs" if config.DOCS_ATIVO else None,
    redoc_url=None,
    openapi_url="/openapi.json" if config.DOCS_ATIVO else None,
)

# CORS: só os endereços listados podem chamar a API pelo navegador (o painel local em desenvolvimento).
# O login usa um token no cabeçalho, sem cookies.
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ORIGENS_PERMITIDAS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Proteção para quando o sistema é aberto na internet por um túnel temporário (testes).
# Pedidos que chegam por um endereço público só podem usar o webhook do WhatsApp.
# O painel e o simulador continuam funcionando em 127.0.0.1 / localhost.
# Na hospedagem definitiva (Railway), o login protege as rotas e esta trava é desligada
# com EXPOR_PAINEL_NA_INTERNET=1.
@app.middleware("http")
async def limitar_acesso_publico(request, call_next):
    host = (request.headers.get("host") or "").split(":")[0].lower()
    local = host in ("127.0.0.1", "localhost", "[::1]", "testserver")
    if not local and os.getenv("EXPOR_PAINEL_NA_INTERNET") != "1" and request.url.path != "/webhook/whatsapp":
        return JSONResponse(status_code=404, content={"detail": "Não encontrado"})
    return await call_next(request)


# Rotas do WhatsApp (webhook da API oficial da Meta)
app.include_router(whatsapp_router)

# Garantir existência e montar pasta de arquivos de uploads
os.makedirs(config.UPLOADS_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=config.UPLOADS_DIR), name="uploads")


def buscar_por_id_ou_protocolo(identificador: str, db: Session) -> OcorrenciaModel:
    """Permite buscar um chamado tanto pelo ID numérico quanto pelo protocolo (ex: CMS-2026-0001)."""
    identificador_limpo = identificador.strip().lstrip("#")
    ocorrencia = db.query(OcorrenciaModel).filter(OcorrenciaModel.protocolo == identificador_limpo).first()
    if not ocorrencia and identificador_limpo.isdigit():
        ocorrencia = db.query(OcorrenciaModel).filter(OcorrenciaModel.id == int(identificador_limpo)).first()
    if not ocorrencia:
        raise HTTPException(status_code=404, detail="Ocorrência não encontrada")
    return ocorrencia


FRONTEND_DIR = os.getenv("PAINEL_DIST", os.path.join("painel-prefeitura", "dist"))
SERVIR_PAINEL = config.ligado("SERVIR_PAINEL", False) and os.path.isdir(FRONTEND_DIR)

if not SERVIR_PAINEL:
    @app.get("/", tags=["Status"])
    def root():
        return {
            "sistema": "ComunicaSertão API",
            "status": "online",
            "banco_de_dados": "SQLite (comunicasertao.db)",
            "simulador_chat": "/chat" if config.SIMULADOR_ATIVO else "desligado",
            "documentacao": "/docs" if config.DOCS_ATIVO else "desligada"
        }


@app.get("/saude", tags=["Status"])
def saude():
    """Usada pela hospedagem para saber se o sistema está de pé."""
    return {"status": "ok"}


# ----------------------------------------------------------------------------
# Login e funcionários
# ----------------------------------------------------------------------------
@app.post("/auth/login", tags=["Funcionários (Login)"])
def login_funcionario(credenciais: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Autentica um funcionário da prefeitura no painel administrativo e devolve o token de acesso."""
    email_limpo = credenciais.email.strip().lower()

    if login_bloqueado(request, email_limpo):
        raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde alguns minutos e tente de novo.")

    funcionario = buscar_funcionario_por_email(db, email_limpo)

    if not funcionario or not verificar_senha(credenciais.senha, funcionario.senha):
        registrar_falha_login(request, email_limpo)
        raise HTTPException(status_code=401, detail="E-mail institucional ou senha incorretos.")

    if (funcionario.status or "Aprovado").lower() == "pendente":
        raise HTTPException(
            status_code=403,
            detail="O seu cadastro aguarda aprovação de um Administrador (Fabricio, Patrick ou Prefeitura)."
        )

    if (funcionario.status or "Aprovado").lower() == "bloqueado":
        raise HTTPException(
            status_code=403,
            detail="Este acesso foi bloqueado pelo Administrador do sistema."
        )

    limpar_falhas_login(request, email_limpo)
    return {
        "mensagem": "Login realizado com sucesso",
        "token": criar_token(funcionario.id),
        "funcionario": funcionario.to_dict()
    }

@app.get("/funcionarios", tags=["Funcionários (Login)"], dependencies=[Depends(exigir_administrador)])
def listar_funcionarios(db: Session = Depends(get_db)):
    """Lista todos os funcionários (aprovados e pendentes de aprovação). Somente administradores."""
    funcionarios = db.query(FuncionarioModel).order_by(FuncionarioModel.id.asc()).all()
    return [f.to_dict() for f in funcionarios]

@app.post("/funcionarios", status_code=201, tags=["Funcionários (Login)"])
def cadastrar_funcionario(
    dados: FuncionarioCreate,
    db: Session = Depends(get_db),
    quem_chama: Optional[FuncionarioModel] = Depends(funcionario_opcional),
):
    """Registra uma solicitação de acesso. Fica Pendente até um Administrador aprovar.
    Só um administrador logado pode definir cargo e status na criação."""
    email_limpo = dados.email.strip().lower()
    existente = buscar_funcionario_por_email(db, email_limpo)
    if existente:
        raise HTTPException(status_code=400, detail="Este e-mail institucional já possui solicitação ou acesso cadastrado.")

    if not REGEX_SENHA_FORTE.match(dados.senha or ""):
        raise HTTPException(
            status_code=422,
            detail="A senha precisa ter pelo menos 8 caracteres, com letra maiúscula, minúscula e número."
        )

    eh_admin = bool(quem_chama and (quem_chama.cargo or "").strip().lower() == "administrador")
    cargo = (dados.cargo or "Servidor Municipal") if eh_admin else "Servidor Municipal"
    status = (dados.status or "Pendente") if eh_admin else "Pendente"

    novo = FuncionarioModel(
        nome=dados.nome.strip(),
        matricula=dados.matricula.strip(),
        email=email_limpo,
        senha=gerar_hash_senha(dados.senha),
        cargo=cargo,
        status=status
    )
    db.add(novo)
    db.commit()
    db.refresh(novo)
    return novo.to_dict()

@app.patch("/funcionarios/{funcionario_id}/status", tags=["Funcionários (Login)"], dependencies=[Depends(exigir_administrador)])
def atualizar_status_funcionario(funcionario_id: int, payload: FuncionarioUpdateStatus, db: Session = Depends(get_db)):
    """Permite que os Administradores aprovem ou bloqueiem o acesso de um funcionário."""
    funcionario = db.query(FuncionarioModel).filter(FuncionarioModel.id == funcionario_id).first()
    if not funcionario:
        raise HTTPException(status_code=404, detail="Funcionário não encontrado")

    funcionario.status = payload.status
    if payload.cargo:
        funcionario.cargo = payload.cargo
    db.commit()
    db.refresh(funcionario)
    return funcionario.to_dict()

@app.delete("/funcionarios/{funcionario_id}", tags=["Funcionários (Login)"])
def remover_funcionario(
    funcionario_id: int,
    db: Session = Depends(get_db),
    admin: FuncionarioModel = Depends(exigir_administrador),
):
    """Remove uma solicitação ou acesso de funcionário."""
    if admin.id == funcionario_id:
        raise HTTPException(status_code=400, detail="Você não pode remover o seu próprio acesso.")
    funcionario = db.query(FuncionarioModel).filter(FuncionarioModel.id == funcionario_id).first()
    if not funcionario:
        raise HTTPException(status_code=404, detail="Funcionário não encontrado")
    db.delete(funcionario)
    db.commit()
    return {"mensagem": "Funcionário removido com sucesso"}


# ----------------------------------------------------------------------------
# Simulador de conversa (só no computador; na internet fica desligado)
# ----------------------------------------------------------------------------
if config.SIMULADOR_ATIVO:
    @app.get("/chat", response_class=HTMLResponse, tags=["Simulador WhatsApp"])
    def chat_visual():
        """Interface web visual estilo WhatsApp para demonstrar o fluxo conversacional."""
        return HTMLResponse(content=HTML_CHAT)

    @app.post("/simulador/chat", tags=["Simulador WhatsApp"])
    def simular_chat(dados: MensagemSimulador, db: Session = Depends(get_db)):
        """
        Simulador interativo para testar o bot de WhatsApp.
        As mensagens enviadas pelo cidadão gravam as ocorrências diretamente no banco de dados.
        """
        resposta = processar_mensagem(
            telefone=dados.telefone,
            texto=dados.mensagem,
            url_foto=dados.url_foto,
            db_session=db
        )
        return {
            "telefone": dados.telefone,
            "mensagem_enviada": dados.mensagem,
            "resposta_bot": resposta
        }


# ----------------------------------------------------------------------------
# Ocorrências, clientes e indicadores (exigem login)
# ----------------------------------------------------------------------------
@app.get("/ocorrencias", response_model=List[OcorrenciaResponse], tags=["Ocorrências"], dependencies=[Depends(exigir_funcionario)])
def listar_ocorrencias(db: Session = Depends(get_db)):
    """Retorna todas as ocorrências cadastradas para o dashboard da prefeitura."""
    ocorrencias = db.query(OcorrenciaModel).order_by(OcorrenciaModel.id.desc()).all()
    return [o.to_dict() for o in ocorrencias]

@app.get("/ocorrencias/{identificador}", response_model=OcorrenciaResponse, tags=["Ocorrências"], dependencies=[Depends(exigir_funcionario)])
def obter_ocorrencia(identificador: str, db: Session = Depends(get_db)):
    """Busca uma ocorrência específica pelo ID numérico ou código de protocolo."""
    ocorrencia = buscar_por_id_ou_protocolo(identificador, db)
    return ocorrencia.to_dict()

@app.post("/ocorrencias", response_model=OcorrenciaResponse, status_code=201, tags=["Ocorrências"], dependencies=[Depends(exigir_funcionario)])
def criar_ocorrencia(dados: OcorrenciaCreate, db: Session = Depends(get_db)):
    """Cria uma nova ocorrência manualmente pelo painel da prefeitura."""
    total = db.query(OcorrenciaModel).count() + 1
    protocolo = f"CMS-2026-{total:04d}"
    fotos_str = ",".join(dados.fotos) if dados.fotos else ""

    # Endereço do problema: usa os campos separados; se vier só o texto único, separa automaticamente
    rua, numero, bairro = (dados.rua or "").strip(), (dados.numero or "").strip() or None, (dados.bairro or "").strip() or None
    if not rua:
        rua, numero_texto, bairro_texto = separar_endereco(dados.localizacao)
        numero, bairro = numero or numero_texto, bairro or bairro_texto

    cliente = obter_ou_criar_cliente(db, dados.cidadao_nome, dados.cidadao_telefone)

    nova = OcorrenciaModel(
        protocolo=protocolo,
        cliente_id=cliente.id,
        categoria=dados.categoria,
        descricao=dados.descricao,
        rua=rua,
        numero=numero,
        bairro=bairro,
        complemento=(dados.complemento or "").strip() or None,
        cep=(dados.cep or "").strip() or None,
        cidade=(dados.cidade or "Sertão").strip(),
        estado=(dados.estado or "RS").strip().upper(),
        fotos=fotos_str,
        status=StatusOcorrencia.PENDENTE.value,
        prioridade=dados.prioridade or "MÉDIA"
    )
    db.add(nova)
    db.commit()
    db.refresh(nova)
    return nova.to_dict()

@app.patch("/ocorrencias/{identificador}/status", response_model=OcorrenciaResponse, tags=["Ocorrências"], dependencies=[Depends(exigir_funcionario)])
def atualizar_status(identificador: str, payload: OcorrenciaUpdateStatus, db: Session = Depends(get_db)):
    """Permite alterar o status no Dashboard (Pendente, Em Andamento, Concluído, Cancelado)."""
    ocorrencia = buscar_por_id_ou_protocolo(identificador, db)
    ocorrencia.status = payload.status
    db.commit()
    db.refresh(ocorrencia)
    return ocorrencia.to_dict()

@app.patch("/ocorrencias/{identificador}/prioridade", response_model=OcorrenciaResponse, tags=["Ocorrências"], dependencies=[Depends(exigir_funcionario)])
def atualizar_prioridade(identificador: str, payload: OcorrenciaUpdatePrioridade, db: Session = Depends(get_db)):
    """Permite alterar a prioridade do chamado no Dashboard (BAIXA, MÉDIA, ALTA)."""
    ocorrencia = buscar_por_id_ou_protocolo(identificador, db)
    ocorrencia.prioridade = payload.prioridade
    db.commit()
    db.refresh(ocorrencia)
    return ocorrencia.to_dict()

@app.get("/estatisticas", tags=["Dashboard"], dependencies=[Depends(exigir_funcionario)])
def obter_estatisticas(db: Session = Depends(get_db)):
    """Retorna os indicadores consolidados para a tela inicial do Dashboard."""
    ocorrencias = db.query(OcorrenciaModel).order_by(OcorrenciaModel.id.desc()).all()
    lista = [o.to_dict() for o in ocorrencias]

    total = len(lista)
    pendentes = sum(1 for o in lista if o["status"].lower() == "pendente")
    em_andamento = sum(1 for o in lista if o["status"].lower() == "em andamento")
    concluidos = sum(1 for o in lista if o["status"].lower() == "concluído")
    cancelados = sum(1 for o in lista if o["status"].lower() == "cancelado")

    categorias_padrao = [
        "Iluminação Pública",
        "Pavimentação",
        "Limpeza Urbana",
        "Água e Esgoto",
        "Poda de Árvores",
        "Outros"
    ]
    contagem_categorias = {cat: 0 for cat in categorias_padrao}
    for o in lista:
        cat = o["categoria"]
        contagem_categorias[cat] = contagem_categorias.get(cat, 0) + 1

    return {
        "total": total,
        "pendentes": pendentes,
        "em_andamento": em_andamento,
        "concluidos": concluidos,
        "cancelados": cancelados,
        "por_categoria": [
            {"nome": nome, "total": qtd} for nome, qtd in contagem_categorias.items()
        ],
        "recentes": lista[:5]
    }

@app.get("/cidadaos", tags=["Dashboard"], dependencies=[Depends(exigir_funcionario)])
def listar_cidadaos(db: Session = Depends(get_db)):
    """Agrupa os cidadãos que já abriram chamados no sistema para a aba Cidadãos do painel."""
    clientes = db.query(ClienteModel).order_by(ClienteModel.id.desc()).all()
    resultado = []
    for c in clientes:
        if not c.ocorrencias:
            continue
        iniciais = "".join([parte[0].upper() for parte in c.nome.split()[:2] if parte]) or "CS"
        email_base = c.nome.lower().split()[0] if c.nome.split() else "cidadao"
        resultado.append({
            "id": c.id,
            "iniciais": iniciais,
            "nome": c.nome,
            "status": "Ativo",
            "telefone": formatar_telefone(c.telefone),
            "email": f"{email_base}@email.com",
            "endereco": c.ocorrencias[-1].localizacao,  # local do chamado mais recente
            "chamados": len(c.ocorrencias),
            "cadastro": c.criado_em.strftime("%d/%m/%Y") if c.criado_em else "Recente"
        })
    return resultado


@app.get("/clientes", tags=["Clientes"], dependencies=[Depends(exigir_funcionario)])
def listar_clientes(db: Session = Depends(get_db)):
    """Lista os clientes (cidadãos) cadastrados, com a quantidade de chamados de cada um."""
    clientes = db.query(ClienteModel).order_by(ClienteModel.id.asc()).all()
    return [{**c.to_dict(), "chamados": len(c.ocorrencias)} for c in clientes]


# ----------------------------------------------------------------------------
# Envio de fotos
# ----------------------------------------------------------------------------
def _formato_de_imagem(inicio: bytes) -> Optional[str]:
    """Confere o conteúdo do arquivo (não só o nome): JPEG, PNG ou WEBP."""
    if inicio.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if inicio.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if inicio[:4] == b"RIFF" and inicio[8:12] == b"WEBP":
        return ".webp"
    return None


@app.post("/upload/foto", tags=["Uploads"], dependencies=[Depends(exigir_login_se_simulador_desligado)])
async def upload_foto(arquivo: UploadFile = File(...)):
    """
    Recebe uma foto (painel ou simulador) e armazena gerando a URL para exibição no Dashboard.
    Aceita JPG, PNG e WEBP de até 5 MB, conferindo o conteúdo real do arquivo.
    """
    conteudo = await arquivo.read(config.TAMANHO_MAX_FOTO + 1)
    if len(conteudo) > config.TAMANHO_MAX_FOTO:
        raise HTTPException(status_code=413, detail="A foto é maior que 5 MB.")

    extensao = _formato_de_imagem(conteudo[:16])
    if not extensao:
        raise HTTPException(
            status_code=400,
            detail="Formato de imagem inválido. Formatos aceitos: JPG, PNG, WEBP."
        )

    nome_arquivo = f"foto_{uuid.uuid4().hex[:16]}{extensao}"
    with open(os.path.join(config.UPLOADS_DIR, nome_arquivo), "wb") as destino:
        destino.write(conteudo)

    return {
        "mensagem": "Foto salva com sucesso!",
        "url": f"/uploads/{nome_arquivo}",
        "filename": nome_arquivo
    }


# ----------------------------------------------------------------------------
# Painel da prefeitura (arquivos prontos do React), servido junto com a API.
# Deve ficar por último: responde a qualquer endereço que as rotas acima não tratam.
# ----------------------------------------------------------------------------
if SERVIR_PAINEL:
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="painel")
