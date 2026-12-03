// Endereço da API.
// - No computador (npm run dev): http://127.0.0.1:8000
// - Na internet (painel publicado junto com a API): o próprio endereço do site ('' = mesmo endereço)
// Pode ser trocado definindo VITE_API_URL ao gerar o painel.
export const API_URL =
  import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '');

// O token de acesso fica guardado só enquanto a aba do navegador estiver aberta.
const CHAVE_TOKEN = 'comunica_sertao_token';

function lerToken() {
  try {
    return sessionStorage.getItem(CHAVE_TOKEN) || '';
  } catch {
    return '';
  }
}

function salvarToken(token) {
  try {
    sessionStorage.setItem(CHAVE_TOKEN, token);
  } catch {
    // Sem armazenamento disponível: o login vale só até recarregar a página
  }
}

export function sairDaApi() {
  try {
    sessionStorage.removeItem(CHAVE_TOKEN);
  } catch {
    // Ignora
  }
}

// Chamada à API com o token de acesso. Se a API disser que a sessão não vale mais (401),
// o painel é avisado para voltar à tela de login.
async function chamarApi(caminho, opcoes = {}) {
  const cabecalhos = { ...(opcoes.headers || {}) };
  const token = lerToken();
  if (token) {
    cabecalhos.Authorization = `Bearer ${token}`;
  }

  const resposta = await fetch(`${API_URL}${caminho}`, { ...opcoes, headers: cabecalhos });

  if (resposta.status === 401 && token && caminho !== '/auth/login') {
    sairDaApi();
    window.dispatchEvent(new Event('comunica:sessao-expirada'));
  }
  return resposta;
}

const JSON_HEADERS = { 'Content-Type': 'application/json' };

export async function autenticarFuncionario(email, senha) {
  const response = await chamarApi('/auth/login', {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify({ email, senha }),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || 'E-mail institucional ou senha incorretos.');
  }
  if (data.token) {
    salvarToken(data.token);
  }
  return data;
}

export async function buscarFuncionarios() {
  const response = await chamarApi('/funcionarios');
  if (!response.ok) {
    throw new Error('Erro ao buscar lista de funcionários');
  }
  return response.json();
}

export async function cadastrarFuncionario(dados) {
  const response = await chamarApi('/funcionarios', {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify(dados),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || 'Erro ao cadastrar funcionário.');
  }
  return data;
}

export async function atualizarStatusFuncionario(id, status, cargo = null) {
  const payload = { status };
  if (cargo) payload.cargo = cargo;

  const response = await chamarApi(`/funcionarios/${id}/status`, {
    method: 'PATCH',
    headers: JSON_HEADERS,
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error('Erro ao atualizar status do funcionário');
  }
  return response.json();
}

export async function removerFuncionario(id) {
  const response = await chamarApi(`/funcionarios/${id}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    throw new Error('Erro ao remover funcionário');
  }
  return response.json();
}

export async function buscarChamados() {
  const response = await chamarApi('/ocorrencias');
  if (!response.ok) {
    throw new Error('Erro ao buscar chamados da API');
  }
  return response.json();
}

export async function criarChamado(dados) {
  const response = await chamarApi('/ocorrencias', {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify(dados),
  });
  if (!response.ok) {
    throw new Error('Erro ao criar chamado');
  }
  return response.json();
}

export async function atualizarStatusChamado(id, status) {
  const response = await chamarApi(`/ocorrencias/${encodeURIComponent(id)}/status`, {
    method: 'PATCH',
    headers: JSON_HEADERS,
    body: JSON.stringify({ status }),
  });
  if (!response.ok) {
    throw new Error('Erro ao atualizar status');
  }
  return response.json();
}

export async function atualizarPrioridadeChamado(id, prioridade) {
  const response = await chamarApi(`/ocorrencias/${encodeURIComponent(id)}/prioridade`, {
    method: 'PATCH',
    headers: JSON_HEADERS,
    body: JSON.stringify({ prioridade }),
  });
  if (!response.ok) {
    throw new Error('Erro ao atualizar prioridade');
  }
  return response.json();
}

export async function enviarFotoChamado(arquivo) {
  const formData = new FormData();
  formData.append('arquivo', arquivo);

  const response = await chamarApi('/upload/foto', {
    method: 'POST',
    body: formData,
  });
  if (!response.ok) {
    throw new Error('Erro ao enviar foto');
  }
  return response.json();
}

export async function buscarCidadaos() {
  const response = await chamarApi('/cidadaos');
  if (!response.ok) {
    throw new Error('Erro ao buscar cidadãos');
  }
  return response.json();
}
