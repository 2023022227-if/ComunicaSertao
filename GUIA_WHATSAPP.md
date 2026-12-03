# Ligar o Comunica Sertão ao WhatsApp

O código já está pronto. Falta configurar a conta da Meta (dona do WhatsApp) e passar as chaves para o sistema.
Os nomes dos menus da Meta mudam de tempos em tempos; se algum for diferente, procure o mais parecido.

## O que você vai precisar
- Uma conta no Facebook.
- Um celular com WhatsApp para testar.
- O sistema rodando (`INICIAR_PROJETO.bat`).

## Passo a passo (versão de teste)

### 1. Criar o aplicativo na Meta
1. Entre em https://developers.facebook.com e clique em **Meus aplicativos** → **Criar aplicativo**.
2. Escolha o tipo **Empresa** (Business) e conclua.
3. Dentro do aplicativo, adicione o produto **WhatsApp**.

### 2. Pegar as chaves
Em **WhatsApp → Configuração da API** (API Setup), copie:
- **Token de acesso temporário** (vale por 24 horas).
- **ID do número de telefone** (Phone number ID) do número de teste que a Meta oferece.

Na mesma tela, no campo **Para** (To), cadastre o **seu número de celular** e confirme o código que chegar. Sem isso, o número de teste não conversa com você.

Em **Configurações do app → Básico**, copie a **Chave secreta do app** (App secret).

### 3. Colocar as chaves no sistema
1. Na pasta do projeto, copie o arquivo `.env.example` e dê o nome `.env`.
2. Abra o `.env` no Bloco de Notas e preencha:
   - `WHATSAPP_TOKEN`: o token de acesso
   - `WHATSAPP_PHONE_NUMBER_ID`: o ID do número
   - `WHATSAPP_APP_SECRET`: a chave secreta do app
   - `WHATSAPP_VERIFY_TOKEN`: uma senha que você inventa (use texto difícil de adivinhar)
3. Feche as janelas do sistema e abra o `INICIAR_PROJETO.bat` de novo.

**Nunca envie o `.env` para ninguém nem para o GitHub.** Ele já está bloqueado no `.gitignore`.

### 4. Dar um endereço na internet ao seu computador
A Meta precisa alcançar o seu sistema. Para teste, use um túnel gratuito. Em um terminal:

```powershell
winget install Cloudflare.cloudflared
```

Feche e abra o terminal e rode:

```powershell
cloudflared tunnel --url http://127.0.0.1:8000
```

Vai aparecer um endereço como `https://alguma-coisa.trycloudflare.com`. **Ele muda toda vez** que você abre o túnel. Deixe a janela aberta.

O túnel libera **apenas o webhook** do WhatsApp. O painel, os chamados e os dados dos cidadãos continuam acessíveis somente no seu computador.

### 5. Cadastrar o webhook na Meta
Em **WhatsApp → Configuração** (Configuration), clique em **Editar** no Webhook e preencha:
- **URL de retorno de chamada:** `https://alguma-coisa.trycloudflare.com/webhook/whatsapp`
- **Token de verificação:** o mesmo valor de `WHATSAPP_VERIFY_TOKEN`

Clique em **Verificar e salvar**. Depois, em **Campos do webhook**, clique em **Gerenciar** e ative **messages**.

### 6. Testar
Do seu celular, mande **Oi** para o número de teste da Meta. O bot deve responder com o menu. Registre um chamado e veja ele aparecer no painel.

## Se algo der errado

| O que acontece | O que fazer |
|---|---|
| A Meta não aceita o webhook ao verificar | O token do `.env` é diferente do digitado na Meta, ou o sistema não foi reiniciado depois de preencher o `.env`. O endereço do túnel também precisa terminar em `/webhook/whatsapp`. |
| Você manda mensagem e nada responde | Veja a janela minimizada "Servidor ComunicaSertao". Ela mostra o motivo que a Meta informou. Confira se o campo **messages** está ativado no webhook. |
| Erro `190` ou "token expirado" | O token temporário vale 24 horas. Gere outro no painel e atualize o `.env`. |
| Erro `131030` | O seu número não está na lista do campo **Para** (passo 2). |
| Erro `131047` | Passaram 24 horas desde a última mensagem do cidadão. O bot só responde dentro desse prazo. |
| Erro `130497` | A Meta informa que a conta está restrita para aquele destino. O texto completo aparece na janela do servidor. Confirme ali o motivo exato antes de mudar qualquer coisa. |
| O endereço do túnel parou de funcionar | Ele muda a cada vez. Abra o túnel, copie o novo endereço e atualize o webhook na Meta. |

## Para uso real com a população
O modo de teste serve para demonstração. Para o público usar de verdade, ainda é preciso:

1. **Conta empresarial verificada** na Meta, em nome da prefeitura.
2. **Número de telefone próprio**, que não esteja em uso no aplicativo WhatsApp comum.
3. **Token permanente** (usuário do sistema), no lugar do token de 24 horas.
4. **Aplicativo em modo "Ativo"** e nome de exibição aprovado.
5. **Servidor ligado o tempo todo**, e não o seu computador.
6. **Login em todas as rotas do sistema** e senhas protegidas, antes de deixar a API aberta na internet. Hoje a proteção é só o filtro do túnel.
7. **Cuidado com os dados pessoais (LGPD):** os telefones e nomes dos cidadãos são guardados. É preciso aviso de privacidade.
8. **Guardar as conversas em andamento no banco.** Hoje elas ficam na memória e se perdem quando o sistema reinicia.
9. **Prefeitura é entidade governamental:** pela política da Meta (atualizada em 23/09/2026), entidades governamentais podem usar a plataforma, mas o acesso é **exigido por meio de um Provedor de Soluções** (empresa parceira autorizada pela Meta). Ou seja, o uso real pela prefeitura provavelmente não será pelo aplicativo próprio na Meta, como neste teste.
10. **Caminho para falar com uma pessoa:** a política permite respostas automáticas, mas exige um caminho claro para atendimento humano (telefone, e-mail, site, formulário, visita ou transferência para atendente). O bot ainda não oferece isso.
11. **Perfil do WhatsApp Business** com contato de suporte (e-mail, site ou telefone) e **política de privacidade publicada**.

## O que o sistema entende
- Texto e fotos (JPG, PNG, WEBP até 5 MB).
- Localização enviada pelo botão de mapa do WhatsApp: por enquanto o bot pede o endereço escrito (rua, número e bairro). Usar o mapa será feito depois.
- Áudio, vídeo e figurinhas: o bot responde que só lê texto e fotos.
