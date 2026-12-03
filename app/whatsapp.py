"""
Integração do ComunicaSertão com a API oficial do WhatsApp (WhatsApp Cloud API, da Meta).

Fluxo:
  1. A Meta chama GET /webhook/whatsapp uma vez, para confirmar que o endereço é nosso.
  2. A cada mensagem do cidadão, a Meta chama POST /webhook/whatsapp.
  3. Entregamos a mensagem ao mesmo bot usado pelo simulador (processar_mensagem)
     e devolvemos a resposta ao cidadão pela API de envio da Meta.

As chaves ficam em variáveis de ambiente (arquivo .env, que não vai para o GitHub).
Veja .env.example e o arquivo GUIA_WHATSAPP.md.
"""

import hashlib
import hmac
import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from collections import OrderedDict
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import PlainTextResponse

from app.bot_service import processar_mensagem
from app.database import SessionLocal


from app import config  # carrega o arquivo .env e as configurações

log =logging.getLogger("comunicasertao.whatsapp")
if not log.handlers:
    # Faz as mensagens do WhatsApp aparecerem no console do servidor (o uvicorn só mostra as próprias).
    _console = logging.StreamHandler()
    _console.setFormatter(logging.Formatter("[whatsapp] %(levelname)s: %(message)s"))
    log.addHandler(_console)
    log.setLevel(logging.INFO)
    log.propagate = False
router = APIRouter(tags=["WhatsApp"])

GRAPH_URL = "https://graph.facebook.com"
TAMANHO_MAX_FOTO = config.TAMANHO_MAX_FOTO  # 5 MB
EXTENSOES_FOTO = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}

# A Meta reenvia o aviso se não recebe resposta rápida; guardamos os últimos IDs para não repetir.
_mensagens_vistas: "OrderedDict[str, bool]" = OrderedDict()


def _config(nome: str, padrao: str = "") -> str:
    # Lido a cada uso, para que mudanças no .env valham após reiniciar sem mexer no código.
    return os.getenv(nome, padrao).strip()


# ----------------------------------------------------------------------------
# Envio para o WhatsApp
# ----------------------------------------------------------------------------
def _requisicao_graph(url: str, dados: Optional[dict] = None, binario: bool = False):
    token = _config("WHATSAPP_TOKEN")
    cabecalhos = {"Authorization": f"Bearer {token}"}
    corpo = None
    if dados is not None:
        corpo = json.dumps(dados).encode("utf-8")
        cabecalhos["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=corpo, headers=cabecalhos)
    with urllib.request.urlopen(req, timeout=20) as resp:
        conteudo = resp.read(TAMANHO_MAX_FOTO + 1 if binario else None)
        tipo = resp.headers.get("Content-Type", "")
    return conteudo if binario else json.loads(conteudo.decode("utf-8")), tipo


def _com_nono_digito(numero: str) -> Optional[str]:
    """Números de celular do Brasil chegam do WhatsApp sem o 9 (55 + DDD + 8 dígitos), mas a lista de
    destinatários de teste da Meta guarda com o 9. Devolve a versão com o 9, ou None se não se aplica."""
    if numero.startswith("55") and len(numero) == 12 and numero[4] in "6789":
        return numero[:4] + "9" + numero[4:]
    return None


def _enviar_uma_vez(destino: str, texto: str):
    """Faz uma tentativa de envio. Devolve (aceito, codigo_de_erro_da_meta)."""
    versao = _config("WHATSAPP_API_VERSION", "v21.0")
    url = f"{GRAPH_URL}/{versao}/{_config('WHATSAPP_PHONE_NUMBER_ID')}/messages"
    dados = {
        "messaging_product": "whatsapp",
        "to": destino,
        "type": "text",
        "text": {"preview_url": False, "body": texto[:4000]},
    }
    try:
        _requisicao_graph(url, dados)
        return True, None
    except urllib.error.HTTPError as erro:
        # A Meta explica o motivo no corpo da resposta (ex.: código 130497, 131030, 131047, 190).
        detalhe = erro.read().decode("utf-8", errors="replace")
        log.error("Meta recusou o envio para %s (HTTP %s): %s", destino, erro.code, detalhe)
        try:
            return False, json.loads(detalhe).get("error", {}).get("code")
        except ValueError:
            return False, None
    except Exception as erro:  # rede fora do ar, tempo esgotado etc.
        log.error("Falha ao enviar mensagem pelo WhatsApp: %s", erro)
        return False, None


def enviar_texto(destino: str, texto: str) -> bool:
    """Envia uma mensagem de texto pelo WhatsApp. Retorna True se a Meta aceitou."""
    if not _config("WHATSAPP_TOKEN") or not _config("WHATSAPP_PHONE_NUMBER_ID"):
        log.warning("WHATSAPP_TOKEN ou WHATSAPP_PHONE_NUMBER_ID não configurados. Resposta NÃO enviada: %r", texto[:80])
        return False

    aceito, codigo = _enviar_uma_vez(destino, texto)
    if not aceito and codigo == 131030:
        # "Número fora da lista de destinatários": tenta de novo com o 9 (caso do Brasil)
        alternativo = _com_nono_digito(destino)
        if alternativo:
            log.info("Tentando de novo com o nono dígito: %s", alternativo)
            aceito, _ = _enviar_uma_vez(alternativo, texto)
    if aceito:
        log.info("Resposta enviada para %s", destino)
    return aceito


def baixar_foto(media_id: str) -> Optional[str]:
    """Baixa a foto enviada pelo cidadão, salva em uploads/ e devolve a URL relativa (/uploads/...)."""
    versao = _config("WHATSAPP_API_VERSION", "v21.0")
    try:
        info, _ = _requisicao_graph(f"{GRAPH_URL}/{versao}/{media_id}")
        mime = info.get("mime_type", "")
        extensao = EXTENSOES_FOTO.get(mime)
        url_arquivo = info.get("url", "")
        if not extensao or not url_arquivo.startswith("https://"):
            log.warning("Tipo de imagem não aceito: %r", mime)
            return None

        conteudo, _ = _requisicao_graph(url_arquivo, binario=True)
        if len(conteudo) > TAMANHO_MAX_FOTO:
            log.warning("Foto maior que 5 MB, descartada.")
            return None

        os.makedirs(config.UPLOADS_DIR, exist_ok=True)
        nome = f"foto_{uuid.uuid4().hex[:16]}{extensao}"
        with open(os.path.join(config.UPLOADS_DIR, nome), "wb") as arquivo:
            arquivo.write(conteudo)
        return f"/uploads/{nome}"
    except Exception as erro:
        log.error("Falha ao baixar a foto do WhatsApp: %s", erro)
        return None


# ----------------------------------------------------------------------------
# Tratamento das mensagens recebidas
# ----------------------------------------------------------------------------
def _assinatura_valida(corpo: bytes, cabecalho: str) -> bool:
    segredo = _config("WHATSAPP_APP_SECRET")
    if not segredo:
        if config.WHATSAPP_EXIGIR_ASSINATURA:
            log.error("WHATSAPP_EXIGIR_ASSINATURA ligado, mas WHATSAPP_APP_SECRET não foi definido: mensagem recusada.")
            return False
        log.warning("WHATSAPP_APP_SECRET não configurado: assinatura da Meta NÃO está sendo conferida.")
        return True
    esperado = "sha256=" + hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, cabecalho or "")


def _ja_processada(mensagem_id: str) -> bool:
    if not mensagem_id:
        return False
    if mensagem_id in _mensagens_vistas:
        return True
    _mensagens_vistas[mensagem_id] = True
    while len(_mensagens_vistas) > 1000:
        _mensagens_vistas.popitem(last=False)
    return False


def tratar_mensagem(mensagem: dict) -> None:
    """Converte uma mensagem do WhatsApp para o formato do bot e envia a resposta."""
    telefone = mensagem.get("from", "")
    tipo = mensagem.get("type", "")
    if not telefone or _ja_processada(mensagem.get("id", "")):
        return
    log.info("Mensagem recebida de %s (tipo: %s)", telefone, tipo)

    texto = ""
    url_foto = None

    if tipo == "text":
        texto = mensagem.get("text", {}).get("body", "")
    elif tipo == "image":
        imagem = mensagem.get("image", {})
        url_foto = baixar_foto(imagem.get("id", ""))
        if not url_foto:
            enviar_texto(telefone, "⚠️ Não consegui receber essa foto. Envie outra imagem (JPG, PNG ou WEBP) ou digite *PULAR*.")
            return
        texto = imagem.get("caption", "") or "Foto enviada"
    elif tipo == "location":
        # O bot pede o endereço em campos separados (rua, número, bairro), então por enquanto
        # a localização do mapa não é usada. (Será tratada na etapa de integração do WhatsApp.)
        enviar_texto(telefone, "📍 Recebi a localização, mas preciso do endereço escrito. Por favor, responda à pergunta anterior digitando o texto.")
        return
    else:
        enviar_texto(telefone, "Desculpe, só consigo ler *texto* e *fotos*. Digite *Oi* para começar.")
        return

    db = SessionLocal()
    try:
        resposta = processar_mensagem(telefone=telefone, texto=texto, url_foto=url_foto, db_session=db)
    except Exception:
        log.exception("Erro ao processar mensagem do WhatsApp")
        resposta = "Desculpe, ocorreu uma instabilidade. Digite *Oi* para reiniciar o atendimento."
    finally:
        db.close()

    enviar_texto(telefone, resposta)


def tratar_payload(payload: dict) -> None:
    for entrada in payload.get("entry", []):
        for mudanca in entrada.get("changes", []):
            for mensagem in mudanca.get("value", {}).get("messages", []):
                try:
                    tratar_mensagem(mensagem)
                except Exception:
                    log.exception("Erro inesperado ao tratar mensagem")


# ----------------------------------------------------------------------------
# Rotas
# ----------------------------------------------------------------------------
@router.get("/webhook/whatsapp", response_class=PlainTextResponse)
def verificar_webhook(request: Request):
    """A Meta chama esta rota ao cadastrar o webhook. Devolvemos o 'challenge' se o token conferir."""
    params = request.query_params
    token_esperado = _config("WHATSAPP_VERIFY_TOKEN")
    if (
        token_esperado
        and params.get("hub.mode") == "subscribe"
        and hmac.compare_digest(params.get("hub.verify_token", ""), token_esperado)
    ):
        return PlainTextResponse(params.get("hub.challenge", ""))
    raise HTTPException(status_code=403, detail="Token de verificação inválido.")


@router.post("/webhook/whatsapp")
async def receber_webhook(request: Request, tarefas: BackgroundTasks):
    """Recebe as mensagens dos cidadãos. Responde 200 logo e processa em segundo plano."""
    corpo = await request.body()
    if not _assinatura_valida(corpo, request.headers.get("X-Hub-Signature-256", "")):
        raise HTTPException(status_code=403, detail="Assinatura inválida.")
    try:
        payload = json.loads(corpo)
    except ValueError:
        raise HTTPException(status_code=400, detail="JSON inválido.")
    tarefas.add_task(tratar_payload, payload)
    return {"status": "recebido"}
