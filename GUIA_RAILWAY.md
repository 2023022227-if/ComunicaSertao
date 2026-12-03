# Colocar o Comunica Sertão no ar (Railway)

Com isso, o **bot do WhatsApp** e o **painel da prefeitura** ficam no ar o tempo todo, sem depender de um computador ligado, em um endereço fixo com HTTPS.

O sistema inteiro roda em **um só serviço**: o painel e a API usam o mesmo endereço.

## Antes de começar
- Conta no [Railway](https://railway.com) e o projeto no GitHub.
- Número de WhatsApp já registrado na Meta (veja o `GUIA_WHATSAPP.md`).
- **Valores e custos do Railway mudam.** Confira o plano atual no site antes de assinar.

## 1. Criar o projeto
1. No Railway, clique em **New Project** → **Deploy from GitHub repo**.
2. Escolha o repositório **ComunicaSertao** (o Railway pede permissão para ler o repositório).
3. O Railway encontra o arquivo `Dockerfile` e começa a montar o sistema. **A primeira montagem pode falhar ou ficar sem dados.** Isso é esperado: faltam o disco e as variáveis dos próximos passos.

## 2. Criar o disco permanente (obrigatório)
Sem o disco, **o banco de dados e as fotos são apagados** a cada atualização.

1. Abra o serviço e vá em **Settings → Volumes** (ou clique com o botão direito na tela do projeto → **Volume**).
2. Crie um volume com o caminho de montagem (**Mount path**) igual a `/data`.

## 3. Definir as variáveis
No serviço, abra a aba **Variables** e crie:

| Variável | Valor |
|---|---|
| `SECRET_KEY` | Texto longo e aleatório. Para gerar, rode no PowerShell o comando abaixo e copie o resultado. |
| `ADMIN_SENHA_INICIAL` | A senha que você quer para entrar no painel (mínimo 8 caracteres, com maiúscula, minúscula e número). **Não use a senha do README.** |
| `WHATSAPP_TOKEN` | O token de acesso da Meta (veja o aviso abaixo). |
| `WHATSAPP_PHONE_NUMBER_ID` | O ID do número de telefone do bot. |
| `WHATSAPP_APP_SECRET` | A chave secreta do app da Meta. |
| `WHATSAPP_VERIFY_TOKEN` | Uma senha inventada por você (a mesma que irá no cadastro do webhook). |
| `WHATSAPP_EXIGIR_ASSINATURA` | `1` (só depois de preencher `WHATSAPP_APP_SECRET`). |

```powershell
[Convert]::ToBase64String((1..48 | ForEach-Object { Get-Random -Maximum 256 }) -as [byte[]])
```

**Preencha as variáveis antes da primeira vez que o sistema subir com sucesso.** A senha `ADMIN_SENHA_INICIAL` só vale quando o banco é criado. Se você esquecer, o sistema gera uma senha aleatória e a mostra uma única vez na aba **Deployments → Logs**.

**Digite essas chaves direto no Railway.** Não coloque no GitHub nem em mensagens.

> **Token permanente.** O token temporário da Meta dura só 24 horas, e depois disso o bot para de responder. Para ficar no ar, crie um token permanente: na Meta, em **Configurações do negócio → Usuários do sistema**, crie um usuário do sistema, dê acesso ao aplicativo e à conta de WhatsApp, e gere um token com as permissões `whatsapp_business_messaging` e `whatsapp_business_management`.

## 4. Gerar o endereço público
Em **Settings → Networking**, clique em **Generate Domain**. Você recebe um endereço como `https://comunicasertao-production.up.railway.app`.

Aguarde o serviço ficar **Active** (aba Deployments). Abra o endereço: deve aparecer a tela de login do painel.

## 5. Avisar a Meta do novo endereço
Na Meta, em **Configurar webhooks**, troque:

- **URL de retorno de chamada:** `https://SEU-ENDERECO.up.railway.app/webhook/whatsapp`
- **Token de verificação:** o valor que você colocou em `WHATSAPP_VERIFY_TOKEN`

Clique em **Verificar e salvar**. Confira também que **messages** continua como "Assinado".

## 6. Testar
1. Mande **Oi** para o número do bot. Ele deve responder.
2. Abra um chamado pelo WhatsApp até o fim.
3. Entre no painel com `prefeitura@sertao.rs.gov.br` e a senha de `ADMIN_SENHA_INICIAL`. O chamado deve aparecer.

Depois do teste, **desligue o túnel e o servidor do seu computador**, porque o WhatsApp passa a falar com o Railway.

## O que o sistema na internet faz de diferente
- **Exige login** em todas as rotas do painel. Os chamados e os telefones dos cidadãos não ficam abertos.
- **Guarda as senhas protegidas** (não em texto puro) e trava após várias tentativas erradas.
- **Não tem o simulador de conversa** nem a página `/docs`.
- **Não cria chamados de exemplo.** O painel começa vazio.
- Só administradores veem e gerenciam a lista de funcionários.

## Se algo der errado
| O que acontece | O que fazer |
|---|---|
| A montagem (build) falha | Abra **Deployments → Build Logs** e me envie o final do texto. |
| O painel abre, mas não entra | Confira se `ADMIN_SENHA_INICIAL` foi definida antes do primeiro início. Se não, veja a senha gerada em **Logs**. |
| Os chamados somem depois de atualizar | O volume `/data` não foi criado. Crie o disco e refaça o passo 2. |
| O bot não responde | Veja **Logs**: o motivo recusado pela Meta aparece com o código do erro. Confira o token (24 horas) e se `messages` está assinado. |
| A Meta não aceita o webhook | O token de verificação diferente do que está no Railway, ou o endereço não termina em `/webhook/whatsapp`. |

## Limites desta versão
- **Uma única cópia do serviço.** As conversas em andamento ficam na memória e se perdem se o serviço reiniciar. O cidadão só precisa mandar **Oi** de novo.
- **SQLite em um disco só.** Serve para um município pequeno. Para muitos acessos, o próximo passo seria migrar para PostgreSQL.
- O uso real pela prefeitura pode exigir um Provedor de Soluções da Meta (veja o `GUIA_WHATSAPP.md`).
