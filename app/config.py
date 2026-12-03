"""
Configurações do sistema lidas de variáveis de ambiente (arquivo .env no computador;
painel de variáveis no Railway). Os valores padrão servem para rodar no computador.
"""

import os


def carregar_env(caminho: str = ".env") -> None:
    """Lê o arquivo .env (CHAVE=valor por linha) sem precisar de pacote extra.
    Variáveis já definidas no sistema têm prioridade."""
    try:
        with open(caminho, encoding="utf-8-sig") as arquivo:
            for linha in arquivo:
                linha = linha.strip()
                if not linha or linha.startswith("#") or "=" not in linha:
                    continue
                chave, _, valor = linha.partition("=")
                os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))
    except FileNotFoundError:
        pass


carregar_env()


def ligado(nome: str, padrao: bool) -> bool:
    valor = os.getenv(nome)
    if valor is None or not valor.strip():
        return padrao
    return valor.strip().lower() in ("1", "true", "sim", "yes", "on")


# Pasta das fotos enviadas. No Railway deve ficar dentro do disco permanente (ex.: /data/uploads).
UPLOADS_DIR = os.getenv("UPLOADS_DIR", "uploads").strip() or "uploads"

# Endereço público do sistema, usado nos links das fotos. Vazio = links relativos (/uploads/...).
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000").strip().rstrip("/")
if PUBLIC_BASE_URL in ("/", "relativo"):
    PUBLIC_BASE_URL = ""

# Simulador de conversa (/chat) e envio de foto sem login. Útil no computador; desligar na internet.
SIMULADOR_ATIVO = ligado("SIMULADOR_ATIVO", True)

# Página de documentação automática da API (/docs). Desligar na internet.
DOCS_ATIVO = ligado("DOCS_ATIVO", True)

# Cria os chamados de exemplo e o funcionário de teste "pendente" ao criar o banco vazio.
SEMEAR_EXEMPLOS = ligado("SEMEAR_EXEMPLOS", True)

# Senha dos administradores criados no primeiro uso do banco. Se não for definida, usa a senha
# de teste do README (só aceitável no computador) ou, em produção, gera uma senha aleatória no log.
ADMIN_SENHA_INICIAL = os.getenv("ADMIN_SENHA_INICIAL", "").strip()

# Origens (endereços) que podem chamar a API pelo navegador, separadas por vírgula.
# Em produção o painel e a API ficam no mesmo endereço, então não precisa de nenhuma.
ORIGENS_PERMITIDAS = [
    o.strip() for o in os.getenv(
        "ORIGENS_PERMITIDAS", "http://127.0.0.1:5173,http://localhost:5173"
    ).split(",") if o.strip()
]

# Exige a assinatura da Meta nas mensagens do WhatsApp (requer WHATSAPP_APP_SECRET).
WHATSAPP_EXIGIR_ASSINATURA = ligado("WHATSAPP_EXIGIR_ASSINATURA", False)

# Tamanho máximo de uma foto enviada pelo painel/simulador.
TAMANHO_MAX_FOTO = 5 * 1024 * 1024
