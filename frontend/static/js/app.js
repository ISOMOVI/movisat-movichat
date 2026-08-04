const API = '/api';

// ── Auth — localStorage + guard sessionStorage ────────────────────────────────
const _GUARD = 'mc_session';

(function _initGuard() {
  if (!sessionStorage.getItem(_GUARD)) {
    localStorage.removeItem('token');
    localStorage.removeItem('tipo');
    localStorage.removeItem('nome');
  }
})();

function getToken() { return localStorage.getItem('token'); }
function getTipo()  { return localStorage.getItem('tipo'); }
function getNome()  { return localStorage.getItem('nome'); }

function logout() {
  localStorage.removeItem('token');
  localStorage.removeItem('tipo');
  localStorage.removeItem('nome');
  sessionStorage.removeItem(_GUARD);
  window.location.href = '/';
}

// ── Rate limit / retry state ──────────────────────────────────────────────────
let _rateLimitUntil = 0;  // timestamp ms after which we allow calls again

function _showRateToast() {
  toast('Muitas requisições — aguarde um momento...', 4000);
}

// ── API fetch com retry em 429/503 ───────────────────────────────────────────
async function api(method, path, body = null, auth = true, _retry = 0) {
  // Se estamos em cooldown por rate limit, aguarda sem nem tentar
  const now = Date.now();
  if (_rateLimitUntil > now) {
    await new Promise(r => setTimeout(r, _rateLimitUntil - now));
  }

  const headers = { 'Content-Type': 'application/json' };
  if (auth) {
    const tok = getToken();
    if (!tok) { logout(); return null; }
    headers['Authorization'] = 'Bearer ' + tok;
  }
  const opts = { method, headers };
  if (body) opts.body = JSON.stringify(body);

  let res;
  try {
    res = await fetch(API + path, opts);
  } catch (e) {
    // Erro de rede (offline, CORS, etc.) — não desloga
    console.warn('api fetch error:', e);
    return null;
  }

  // Autenticação inválida → deslogar
  if (res.status === 401 || res.status === 403) {
    logout();
    return null;
  }

  // Rate limit (429 que configuramos) ou 503 do nginx → retry com backoff
  if ((res.status === 429 || res.status === 503) && _retry < 3) {
    const wait = ((_retry + 1) * 1500);   // 1.5s, 3s, 4.5s
    _rateLimitUntil = Date.now() + wait;
    if (_retry === 0) _showRateToast();
    await new Promise(r => setTimeout(r, wait));
    return api(method, path, body, auth, _retry + 1);
  }

  return res;
}

// ── Toast ─────────────────────────────────────────────────────────────────────
function toast(msg, ms = 3000) {
  let el = document.getElementById('toast');
  if (!el) { el = document.createElement('div'); el.id = 'toast'; el.className = 'toast'; document.body.appendChild(el); }
  el.textContent = msg;
  el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), ms);
}

// ── Login ─────────────────────────────────────────────────────────────────────
async function doLogin(login, senha) {
  const res = await api('POST', '/auth/login', { login, senha }, false);
  if (!res) return 'Erro de conex\xe3o';
  const data = await res.json();
  if (!res.ok) return data.detail || 'Erro desconhecido';
  localStorage.setItem('token', data.access_token);
  localStorage.setItem('tipo',  data.tipo);
  localStorage.setItem('nome',  data.nome);
  sessionStorage.setItem(_GUARD, '1');
  window.location.href = data.tipo === 'admin' ? '/admin/' : '/painel';
  return null;
}

// ── Validar KEY WESO ──────────────────────────────────────────────────────────
async function validarKey(key) {
  const res = await api('POST', '/admin/clientes/validar-key', { weso_key: key });
  if (!res) return { ok: false, msg: 'Erro de conex\xe3o' };
  const data = await res.json();
  if (!res.ok) return { ok: false, msg: data.detail };
  return { ok: true, total: data.total_veiculos, placas: data.placas };
}

// ── Sidebar mobile ─────────────────────────────────────────────────────────────
function toggleSidebarGlobal() {
  const s = document.getElementById('sidebar');
  const o = document.getElementById('overlay');
  if (s) s.classList.toggle('open');
  if (o) o.classList.toggle('open');
}
function closeSidebarGlobal() {
  const s = document.getElementById('sidebar');
  const o = document.getElementById('overlay');
  if (s) s.classList.remove('open');
  if (o) o.classList.remove('open');
}
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.sidebar-nav a').forEach(a => {
    a.addEventListener('click', () => {
      if (window.innerWidth <= 768) closeSidebarGlobal();
    });
  });
});
