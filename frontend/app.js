// Frontend for the Users API. No build step, no dependencies.
const API_BASE = "http://127.0.0.1:8000";
const TOKEN_KEY = "users.token";

const els = {
  status: document.getElementById("api-status"),
  session: document.getElementById("session"),
  sessionEmail: document.getElementById("session-email"),
  logout: document.getElementById("logout-btn"),
  flash: document.getElementById("flash"),
  authView: document.getElementById("auth-view"),
  appView: document.getElementById("app-view"),
  tabs: { login: document.getElementById("tab-login"), register: document.getElementById("tab-register") },
  loginForm: document.getElementById("login-form"),
  loginEmail: document.getElementById("login-email"),
  loginPassword: document.getElementById("login-password"),
  loginBtn: document.getElementById("login-btn"),
  loginMessage: document.getElementById("login-message"),
  registerForm: document.getElementById("register-form"),
  registerName: document.getElementById("register-name"),
  registerEmail: document.getElementById("register-email"),
  registerPassword: document.getElementById("register-password"),
  registerBtn: document.getElementById("register-btn"),
  registerMessage: document.getElementById("register-message"),
  profileForm: document.getElementById("profile-form"),
  profileName: document.getElementById("profile-name"),
  profileEmail: document.getElementById("profile-email"),
  profileSave: document.getElementById("profile-save"),
  profileMessage: document.getElementById("profile-message"),
  deleteAccount: document.getElementById("delete-account"),
  deleteMessage: document.getElementById("delete-message"),
  refresh: document.getElementById("refresh-btn"),
  listMessage: document.getElementById("list-message"),
  empty: document.getElementById("list-empty"),
  table: document.getElementById("users-table"),
  body: document.getElementById("users-body"),
};

const hints = {
  loginEmail: document.getElementById("login-email-hint"),
  loginPassword: document.getElementById("login-password-hint"),
  registerName: document.getElementById("register-name-hint"),
  registerEmail: document.getElementById("register-email-hint"),
  registerPassword: document.getElementById("register-password-hint"),
  profileName: document.getElementById("profile-name-hint"),
  profileEmail: document.getElementById("profile-email-hint"),
};

let token = localStorage.getItem(TOKEN_KEY) || "";
let me = null;

// ---------- helpers ----------

function setMessage(el, text, kind) {
  el.textContent = text || "";
  if (kind) {
    el.dataset.kind = kind;
  } else {
    delete el.dataset.kind;
  }
}

function setFlash(text, kind) {
  els.flash.hidden = !text;
  setMessage(els.flash, text, kind);
}

function setBadge(state, text) {
  els.status.dataset.state = state;
  els.status.textContent = text;
}

function errorText(status, data) {
  const detail = data && data.detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => {
        const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
        return field ? `${field}: ${item.msg}` : item.msg;
      })
      .join("; ");
  }
  if (status === 409) {
    return "This email is already used by another account.";
  }
  if (status === 401) {
    return "Your session ended. Log in again.";
  }
  return `Request failed (${status}). Is the backend running?`;
}

async function api(path, { method = "GET", body, withToken = true } = {}) {
  const headers = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (withToken && token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    setBadge("offline", "API offline");
    throw new Error("Cannot reach the API at " + API_BASE + ". Is it running?");
  }

  setBadge("online", "API online");

  if (response.status === 204) {
    return null;
  }

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && withToken) {
      endSession("Your session ended. Log in again.", "error");
    }
    throw new Error(errorText(response.status, data));
  }
  return data;
}

function tokenUserId(value) {
  const part = value.split(".")[1];
  if (!part) {
    return null;
  }
  try {
    const base64 = part.replace(/-/g, "+").replace(/_/g, "/");
    // atob needs the padding that a JWT drops.
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
    const payload = JSON.parse(atob(padded));
    const id = Number(payload.sub);
    return Number.isInteger(id) && id > 0 ? id : null;
  } catch {
    return null;
  }
}

function formatDate(iso) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleString();
}

const hintInputs = [
  [els.loginEmail, hints.loginEmail],
  [els.loginPassword, hints.loginPassword],
  [els.registerName, hints.registerName],
  [els.registerEmail, hints.registerEmail],
  [els.registerPassword, hints.registerPassword],
  [els.profileName, hints.profileName],
  [els.profileEmail, hints.profileEmail],
];

function clearHints() {
  for (const [input, hint] of hintInputs) {
    hint.hidden = true;
    input.removeAttribute("aria-invalid");
  }
}

function markInvalid(input, hint) {
  hint.hidden = false;
  input.setAttribute("aria-invalid", "true");
}

// ---------- views ----------

function showAuth() {
  els.authView.hidden = false;
  els.appView.hidden = true;
  els.session.hidden = true;
  els.loginForm.reset();
  els.registerForm.reset();
  setMessage(els.loginMessage, "");
  setMessage(els.registerMessage, "");
  clearHints();
  switchTab("login");
}

function showApp() {
  els.authView.hidden = true;
  els.appView.hidden = false;
  els.session.hidden = false;
  els.sessionEmail.textContent = me.email;
  els.sessionEmail.title = me.email;
  els.profileName.value = me.name;
  els.profileEmail.value = me.email;
  els.deleteAccount.disabled = false;
  setMessage(els.profileMessage, "");
  setMessage(els.deleteMessage, "");
  setMessage(els.listMessage, "");
  clearHints();
}

function switchTab(name) {
  const isLogin = name === "login";
  els.loginForm.hidden = !isLogin;
  els.registerForm.hidden = isLogin;
  els.tabs.login.classList.toggle("is-active", isLogin);
  els.tabs.register.classList.toggle("is-active", !isLogin);
  els.tabs.login.setAttribute("aria-selected", String(isLogin));
  els.tabs.register.setAttribute("aria-selected", String(!isLogin));
  setMessage(els.loginMessage, "");
  setMessage(els.registerMessage, "");
  clearHints();
  (isLogin ? els.loginEmail : els.registerName).focus();
}

function renderUsers(users) {
  els.body.replaceChildren(
    ...users.map((user) => {
      const tr = document.createElement("tr");
      for (const value of [user.id, user.name, user.email, formatDate(user.updated_at)]) {
        const td = document.createElement("td");
        td.textContent = String(value);
        tr.append(td);
      }
      if (me && user.id === me.id) {
        tr.firstElementChild.append(Object.assign(document.createElement("span"), {
          className: "you",
          textContent: "You",
        }));
      }
      return tr;
    }),
  );
  els.table.hidden = users.length === 0;
  els.empty.hidden = users.length > 0;
}

async function loadUsers() {
  els.refresh.disabled = true;
  try {
    renderUsers(await api("/users"));
    setMessage(els.listMessage, "");
  } catch (error) {
    renderUsers([]);
    setMessage(els.listMessage, error.message, "error");
  } finally {
    els.refresh.disabled = false;
  }
}

function endSession(message, kind) {
  token = "";
  me = null;
  localStorage.removeItem(TOKEN_KEY);
  showAuth();
  setFlash(message, kind);
}

async function startSession(newToken, message) {
  token = newToken;
  localStorage.setItem(TOKEN_KEY, newToken);
  const userId = tokenUserId(newToken);
  if (!userId) {
    endSession("The login answer was not usable. Try again.", "error");
    return;
  }
  me = await api(`/users/${userId}`);
  showApp();
  setFlash(message, "ok");
  await loadUsers();
}

// ---------- signed-out actions ----------

els.tabs.login.addEventListener("click", () => switchTab("login"));
els.tabs.register.addEventListener("click", () => switchTab("register"));

els.loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearHints();
  const email = els.loginEmail.value.trim();
  const password = els.loginPassword.value;

  let valid = true;
  if (!email || !els.loginEmail.checkValidity()) {
    markInvalid(els.loginEmail, hints.loginEmail);
    valid = false;
  }
  if (!password) {
    markInvalid(els.loginPassword, hints.loginPassword);
    valid = false;
  }
  if (!valid) {
    setMessage(els.loginMessage, "Check the fields above.", "error");
    return;
  }

  els.loginBtn.disabled = true;
  setMessage(els.loginMessage, "Logging in…");
  try {
    const data = await api("/auth/login", {
      method: "POST",
      withToken: false,
      body: { email, password },
    });
    await startSession(data.access_token, "You are logged in.");
  } catch (error) {
    setMessage(els.loginMessage, error.message, "error");
  } finally {
    els.loginBtn.disabled = false;
  }
});

els.registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearHints();
  const name = els.registerName.value.trim();
  const email = els.registerEmail.value.trim();
  const password = els.registerPassword.value;

  let valid = true;
  if (!name) {
    markInvalid(els.registerName, hints.registerName);
    valid = false;
  }
  if (!email || !els.registerEmail.checkValidity()) {
    markInvalid(els.registerEmail, hints.registerEmail);
    valid = false;
  }
  if (password.length < 8 || password.length > 72) {
    markInvalid(els.registerPassword, hints.registerPassword);
    valid = false;
  }
  if (!valid) {
    setMessage(els.registerMessage, "Check the fields above.", "error");
    return;
  }

  els.registerBtn.disabled = true;
  setMessage(els.registerMessage, "Creating the account…");
  try {
    await api("/auth/register", {
      method: "POST",
      withToken: false,
      body: { name, email, password },
    });
    const data = await api("/auth/login", {
      method: "POST",
      withToken: false,
      body: { email, password },
    });
    els.registerForm.reset();
    await startSession(data.access_token, "Your account is ready. You are logged in.");
  } catch (error) {
    setMessage(els.registerMessage, error.message, "error");
  } finally {
    els.registerBtn.disabled = false;
  }
});

// ---------- signed-in actions ----------

els.profileForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearHints();
  const name = els.profileName.value.trim();
  const email = els.profileEmail.value.trim();

  let valid = true;
  if (!name) {
    markInvalid(els.profileName, hints.profileName);
    valid = false;
  }
  if (!email || !els.profileEmail.checkValidity()) {
    markInvalid(els.profileEmail, hints.profileEmail);
    valid = false;
  }
  if (!valid) {
    setMessage(els.profileMessage, "Check the fields above.", "error");
    return;
  }

  els.profileSave.disabled = true;
  setMessage(els.profileMessage, "Saving…");
  try {
    me = await api(`/users/${me.id}`, { method: "PATCH", body: { name, email } });
    els.sessionEmail.textContent = me.email;
    setMessage(els.profileMessage, "Profile saved.", "ok");
    await loadUsers();
  } catch (error) {
    setMessage(els.profileMessage, error.message, "error");
  } finally {
    els.profileSave.disabled = false;
  }
});

els.deleteAccount.addEventListener("click", async () => {
  if (!me) {
    return;
  }
  const ok = window.confirm(
    `Delete the account ${me.email}? This cannot be undone.`,
  );
  if (!ok) {
    return;
  }

  els.deleteAccount.disabled = true;
  setMessage(els.deleteMessage, "Deleting…");
  try {
    await api(`/users/${me.id}`, { method: "DELETE" });
    endSession("Your account was deleted.", "ok");
  } catch (error) {
    setMessage(els.deleteMessage, error.message, "error");
    els.deleteAccount.disabled = false;
  }
});

els.refresh.addEventListener("click", loadUsers);

els.logout.addEventListener("click", () => {
  endSession("You are logged out.", "ok");
});

// ---------- start ----------

(async function init() {
  try {
    const health = await fetch(`${API_BASE}/health`).then((r) => r.json());
    setBadge(health.status === "ok" ? "online" : "offline", health.status === "ok" ? "API online" : "API problem");
  } catch {
    setBadge("offline", "API offline");
  }

  if (!token) {
    showAuth();
    return;
  }
  try {
    const userId = tokenUserId(token);
    if (!userId) {
      throw new Error("bad token");
    }
    me = await api(`/users/${userId}`);
    showApp();
    await loadUsers();
  } catch {
    endSession("Log in to continue.", "error");
  }
})();
