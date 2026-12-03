# Comunica Sertão

Projeto de TCC do IFRS – Campus Sertão. A ideia é ajudar os moradores de Sertão/RS a avisar a prefeitura sobre problemas, como buracos e lâmpadas queimadas, e acompanhar cada pedido.

**Equipe:** Fabricio Cardoso de Abreu (parte interna do sistema e conversa automática) e Patrick Telo Irschlinger (telas do painel da prefeitura).
**Orientadora:** Caroline Guterres Silva.

> Esta é uma versão de teste, que funciona no próprio computador. Para testar a conversa, use o simulador no navegador. A ligação com o WhatsApp existe no código, mas só funciona depois de configurar a conta da Meta. O passo a passo está em [GUIA_WHATSAPP.md](GUIA_WHATSAPP.md).

## Como rodar (Windows)

### 1. Instale antes
- [Python](https://www.python.org/downloads/) (versão 3.10 ou mais nova). Na instalação, marque **Add python.exe to PATH**.
- [Node.js](https://nodejs.org) (versão 22.12 ou mais nova).

### 2. Baixe o projeto
Nesta página, clique no botão verde **Code** e depois em **Download ZIP**. Em seguida, clique com o botão direito no arquivo baixado e escolha **Extrair tudo**.

### 3. Inicie
Abra a pasta extraída e dê dois cliques em **`INICIAR_PROJETO.bat`**.

Se o Windows mostrar um aviso de proteção, clique em **Mais informações** e depois em **Executar assim mesmo**.

Na primeira vez, é preciso ter internet e pode levar alguns minutos. Quando terminar, o navegador abre duas páginas:

| Página | Endereço |
|---|---|
| Painel da prefeitura | http://127.0.0.1:5173 |
| Simulador de conversa | http://127.0.0.1:8000/chat |

Para fechar o sistema, feche as duas janelas pretas que ficam minimizadas.

## Acesso ao painel (usuário de teste)

- **E-mail:** `prefeitura@sertao.rs.gov.br`
- **Senha:** `Sertao2026`

Esse usuário existe apenas para testes.

## Como testar

1. No **simulador**, envie `Oi`.
2. Escolha a opção `1` e responda às perguntas. A foto não é obrigatória.
3. Guarde o número do pedido (protocolo) que aparece no final.
4. No **painel**, entre com o usuário de teste e abra **Chamados**.
5. Abra o pedido e mude a situação para **Em Andamento**.
6. Volte ao simulador, envie `Oi`, escolha a opção `2` e digite o número do pedido.

Use apenas informações inventadas.

## O que ainda falta

- Testar e colocar o WhatsApp em uso real, com conta verificada da Meta.
- Melhorar a segurança. Hoje, nem toda área do sistema exige senha, e as senhas ainda não são protegidas.
- Corrigir erros que acontecem quando muitos pedidos são enviados ao mesmo tempo.
- Conferir melhor os arquivos e as informações enviadas.
- Alguns números e telas do painel ainda mostram dados de exemplo.
- Colocar o sistema na internet e testar com a população.

## Pastas

- `app`: parte interna do sistema, conversa automática e simulador.
- `painel-prefeitura`: telas usadas pela prefeitura.

## Colocar na internet

Para o bot e o painel ficarem no ar o tempo todo, veja [GUIA_RAILWAY.md](GUIA_RAILWAY.md). Na internet o sistema exige login em todas as rotas do painel e não usa o usuário de teste acima.

## Banco de dados (3 tabelas)

- `funcionarios`: quem trabalha na prefeitura e usa o painel.
- `clientes`: os cidadãos que abrem pedidos (nome e telefone, sem repetir).
- `ocorrencias`: os pedidos. Cada um pertence a um cliente e guarda o endereço do problema separado em rua, número, bairro, cidade, estado, CEP e ponto de referência.

Se o sistema encontrar um banco do formato antigo, ele converte sozinho ao iniciar e guarda uma cópia de segurança (arquivo `.bak`) ao lado do banco.

## Programas usados

Python e FastAPI (parte interna), SQLite (onde os dados são guardados) e React (telas do painel).

## Se algo der errado

- **Diz que falta o Python ou o Node.js:** instale o programa, feche a janela e abra o arquivo de novo.
- **Erro na instalação:** confira a internet e tente de novo.
- **A página não abre:** veja as mensagens nas janelas minimizadas. Feche outros programas que possam estar usando o sistema e tente de novo.
