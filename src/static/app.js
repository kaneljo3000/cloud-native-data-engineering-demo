const TOKEN_KEY = "classic-token";
const $ = (id) => document.getElementById(id);
const FIELDS = ["customername", "contactFirstName", "contactLastName", "city", "state", "country"];

function showView(loggedIn) {
  $("login-view").hidden = loggedIn;
  $("app-view").hidden = !loggedIn;
  $("logout").hidden = !loggedIn;
}

function logout() {
  sessionStorage.removeItem(TOKEN_KEY);
  showView(false);
}

function say(text, isError = false) {
  const el = $("message");
  el.textContent = text;
  el.className = isError ? "error" : "";
}

// Every call goes through here: adds the token, returns to login on 401.
async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const token = sessionStorage.getItem(TOKEN_KEY);
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`/api${path}`, { ...options, headers });
  if (response.status === 401 && path !== "/login") {
    logout();
    throw new Error("Session expired. Please log in again.");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(body.detail) ? "Invalid input" : body.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return body;
}

function cell(row, text) {
  const td = document.createElement("td");
  td.textContent = text ?? "";
  row.appendChild(td);
}

function renderCustomers(customers) {
  const body = $("customer-rows");
  body.replaceChildren();
  for (const c of customers) {
    const row = document.createElement("tr");
    cell(row, c.id);
    cell(row, c.customername);
    cell(row, `${c.contactFirstName} ${c.contactLastName}`);
    cell(row, c.city);
    cell(row, c.state);
    cell(row, c.country);
    const actions = document.createElement("td");
    const edit = document.createElement("button");
    edit.textContent = "Edit";
    edit.addEventListener("click", () => openEdit(c));
    actions.appendChild(edit);
    row.appendChild(actions);
    body.appendChild(row);
  }
}

function openEdit(customer) {
  const form = $("edit-form");
  $("edit-id").textContent = `#${customer.id}`;
  form.dataset.id = customer.id;
  form.dataset.hadState = customer.state == null ? "" : "1";
  for (const name of FIELDS) form.elements[name].value = customer[name] ?? "";
  form.hidden = false;
  form.elements.customername.focus();
}

async function loadList() {
  try {
    const customers = await api("/customers");
    renderCustomers(customers);
    say(`${customers.length} customers`);
  } catch (err) {
    say(err.message, true);
  }
}

async function loadHealth() {
  try {
    $("health-output").textContent = JSON.stringify(await api("/health"), null, 2);
  } catch (err) {
    $("health-output").textContent = err.message;
  }
}

function showTab(name) {
  for (const tab of ["list", "lookup", "health"]) $(`tab-${tab}`).hidden = tab !== name;
  for (const b of document.querySelectorAll("nav button")) b.classList.toggle("active", b.dataset.tab === name);
  $("edit-form").hidden = true;
  say("");
  if (name === "list") loadList();
  if (name === "health") loadHealth();
}

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("login-error").textContent = "";
  try {
    const { token } = await api("/login", {
      method: "POST",
      body: JSON.stringify({ username: $("username").value, password: $("password").value }),
    });
    sessionStorage.setItem(TOKEN_KEY, token);
    $("password").value = "";
    showView(true);
    showTab("list");
  } catch (err) {
    $("login-error").textContent = err.message;
  }
});

$("lookup-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = $("lookup-id").value.trim();
  if (!/^\d+$/.test(id)) {
    say("Enter a numeric customer ID.", true);
    return;
  }
  try {
    const customer = await api(`/customers/${id}`);
    renderCustomers([customer]);
    $("tab-list").hidden = false;
    say(`Found customer ${id}`);
    openEdit(customer);
  } catch (err) {
    say(err.message, true);
  }
});

$("edit-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const payload = {};
  for (const name of FIELDS) payload[name] = form.elements[name].value.trim();
  // Keep a missing state missing (null) instead of turning it into an empty string.
  if (payload.state === "" && form.dataset.hadState === "") payload.state = null;
  try {
    const updated = await api(`/customers/${form.dataset.id}`, { method: "PUT", body: JSON.stringify(payload) });
    showTab("list");
    say(`Saved customer ${updated.id}`);
  } catch (err) {
    say(err.message, true);
  }
});

$("edit-cancel").addEventListener("click", () => ($("edit-form").hidden = true));
$("logout").addEventListener("click", logout);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("edit-form").hidden = true; });
for (const b of document.querySelectorAll("nav button")) b.addEventListener("click", () => showTab(b.dataset.tab));

if (sessionStorage.getItem(TOKEN_KEY)) {
  showView(true);
  showTab("list");
} else {
  showView(false);
}
