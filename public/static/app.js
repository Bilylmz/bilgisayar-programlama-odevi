"use strict";
const $ = id => document.getElementById(id);
let csrf = "";
let profile = null;
let resetToken = "";
const titles = { dashboard: "Genel bakış", print: "Belge yazdır", history: "İşlem geçmişi" };

function notice(id, message, type = "success") {
  const element = $(id);
  element.textContent = message || "";
  element.className = "notice " + (type === "success" ? "" : type);
  element.hidden = !message;
}

async function api(path, data) {
  const options = { credentials: "same-origin" };
  if (data !== undefined) {
    options.method = "POST";
    options.headers = { "Content-Type": "application/json", "X-CSRF-Token": csrf };
    options.body = JSON.stringify(data);
  }
  const response = await fetch("/api/" + path, options);
  const result = await response.json();
  if (result.csrf) csrf = result.csrf;
  return result;
}

function switchAuth(view) {
  for (const name of ["login", "register", "forgot", "sent", "checking", "reset", "expired"]) {
    $(name + "-view").hidden = name !== view;
  }
  if (!["checking", "reset"].includes(view)) {
    resetToken = "";
    $("reset-form").reset();
    updatePasswordRules();
    for (const toggle of document.querySelectorAll("[data-password-target]")) {
      $(toggle.dataset.passwordTarget).type = "password";
      toggle.textContent = "Göster";
      toggle.setAttribute("aria-pressed", "false");
    }
  }
  notice("auth-message", "");
}

function switchTab(tab) {
  for (const name of Object.keys(titles)) $(name + "-view").hidden = name !== tab;
  for (const button of document.querySelectorAll(".nav-button[data-tab]")) {
    button.classList.toggle("active", button.dataset.tab === tab);
    if (button.dataset.tab === tab) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  $("breadcrumb").textContent = titles[tab];
  notice("portal-message", "");
  updateCalculation();
}

function formData(form) {
  return Object.fromEntries(new FormData(form));
}

function handleForm(id, action, handler) {
  $(id).addEventListener("submit", async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const button = form.querySelector("button[type=submit]");
    const scope = id === "print-form" ? "portal-message" : "auth-message";
    notice(scope, "");
    button.disabled = true;
    try {
      const result = await api(action, formData(form));
      if (result.ok) await handler(result, form);
      else {
        notice(scope, result.message || "İşlem tamamlanamadı.", "error");
        if (result.clear_password && form.elements.password) form.elements.password.value = "";
      }
    } catch {
      notice(scope, "Sunucuya ulaşılamadı. Lütfen tekrar deneyiniz.", "error");
    } finally {
      button.disabled = false;
    }
  });
}

function showAuth() {
  $("portal").hidden = true;
  $("auth").hidden = false;
  profile = null;
  switchAuth("login");
}

function historyTable(target, jobs) {
  target.replaceChildren();
  if (!jobs.length) {
    const outer = document.createElement("div");
    outer.className = "empty";
    const inner = document.createElement("div");
    const icon = document.createElement("div");
    icon.className = "stat-icon";
    icon.textContent = "▤";
    const title = document.createElement("strong");
    title.textContent = "Henüz işlem bulunmuyor";
    const subtitle = document.createElement("span");
    subtitle.textContent = "İlk yazdırmanızdan sonra işlem özeti burada görünecek.";
    inner.append(icon, title, subtitle);
    outer.append(inner);
    target.append(outer);
    return;
  }
  const wrapper = document.createElement("div");
  wrapper.className = "table-wrap";
  const table = document.createElement("table");
  const head = table.createTHead().insertRow();
  ["Tarih", "Sayfa", "Kopya", "Tür", "Kâğıt", "Durum"].forEach(title => {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = title;
    head.append(cell);
  });
  const body = table.createTBody();
  jobs.forEach(job => {
    const row = body.insertRow();
    const date = new Intl.DateTimeFormat("tr-TR", {
      dateStyle: "medium", timeStyle: "short", timeZone: "Europe/Istanbul"
    }).format(new Date(job.created * 1000));
    [date, job.pages, job.copies, job.mode === "C" ? "Çift taraflı" : "Tek taraflı", job.sheets].forEach(value => {
      row.insertCell().textContent = String(value);
    });
    const state = document.createElement("span");
    state.className = "table-status";
    state.textContent = "Tamamlandı";
    row.insertCell().append(state);
  });
  wrapper.append(table);
  target.append(wrapper);
}

async function refreshDashboard() {
  const result = await api("dashboard");
  if (!result.ok) {
    showAuth();
    return false;
  }
  profile = result.student;
  const initial = (profile.first_name[0] + profile.last_name[0]).toLocaleUpperCase("tr-TR");
  $("avatar").textContent = initial;
  $("student-name").textContent = profile.first_name + " " + profile.last_name;
  $("student-number").textContent = profile.number;
  $("greeting").textContent = "Hoş geldiniz, " + profile.first_name + ".";
  $("quota").textContent = profile.quota;
  $("quota-bar").value = profile.quota;
  $("quota-label").textContent = profile.quota + " kâğıt kullanılabilir";
  $("quota-percent").textContent = Math.round(profile.quota / 30 * 100) + "%";
  $("stat-sheets").textContent = result.stats.sheets;
  $("stat-pages").textContent = result.stats.pages;
  $("stat-jobs").textContent = result.stats.jobs;
  historyTable($("recent-history"), result.history.slice(0, 5));
  historyTable($("all-history"), result.history);
  updateCalculation();
  $("auth").hidden = true;
  $("portal").hidden = false;
  return true;
}

function printData() {
  const raw = formData($("print-form"));
  return { pages: Number(raw.pages), copies: Number(raw.copies), mode: raw.mode };
}

function updateCalculation() {
  if (!profile) return;
  const { pages, copies, mode } = printData();
  const valid = Number.isInteger(pages) && Number.isInteger(copies) && pages > 0 && copies > 0;
  const sheets = valid ? (mode === "C" ? Math.ceil(pages / 2) : pages) * copies : 0;
  $("required-sheets").textContent = valid ? sheets : "—";
  $("current-quota").textContent = profile.quota;
  $("after-quota").textContent = valid && sheets <= profile.quota ? profile.quota - sheets : "—";
  $("calc-warning").hidden = !valid || sheets <= profile.quota;
}

document.querySelectorAll("[data-view]").forEach(button => button.addEventListener("click", () => switchAuth(button.dataset.view)));
document.querySelectorAll("[data-tab]").forEach(button => button.addEventListener("click", () => switchTab(button.dataset.tab)));
handleForm("login-form", "login", async () => {
  if (await refreshDashboard()) switchTab("dashboard");
});
handleForm("register-form", "register", (result, form) => {
  $("login-number").value = form.elements.number.value;
  form.reset();
  switchAuth("login");
  notice("auth-message", result.message);
});
handleForm("forgot-form", "forgot", (result, form) => {
  form.reset();
  switchAuth("sent");
});

function updatePasswordRules() {
  const password = $("reset-password").value;
  $("requirement-length").classList.toggle("satisfied", password.length >= 8);
  $("requirement-digit").classList.toggle("satisfied", /[0-9]/.test(password));
}

$("reset-password").addEventListener("input", updatePasswordRules);
document.querySelectorAll("[data-password-target]").forEach(toggle => {
  toggle.addEventListener("click", () => {
    const input = $(toggle.dataset.passwordTarget);
    const visible = input.type === "password";
    input.type = visible ? "text" : "password";
    toggle.textContent = visible ? "Gizle" : "Göster";
    toggle.setAttribute("aria-pressed", String(visible));
  });
});

$("reset-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button[type=submit]");
  notice("auth-message", "");
  if (form.elements.password.value !== form.elements.confirm_password.value) {
    notice("auth-message", "Girdiğiniz parolalar aynı değil.", "error");
    form.elements.confirm_password.focus();
    return;
  }
  if (!/[0-9]/.test(form.elements.password.value)) {
    notice("auth-message", "Parolanız en az bir rakam içermelidir.", "error");
    return;
  }
  button.disabled = true;
  try {
    const result = await api("reset", { ...formData(form), token: resetToken });
    if (result.ok) {
      resetToken = "";
      form.reset();
      switchAuth("login");
    } else if (result.invalid_token) {
      switchAuth("expired");
      return;
    }
    notice("auth-message", result.message, result.ok ? "success" : "error");
  } catch {
    notice("auth-message", "Sunucuya ulaşılamadı.", "error");
  } finally {
    button.disabled = false;
  }
});

$("print-form").addEventListener("input", updateCalculation);
$("print-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    const result = await api("print", printData());
    if (result.ok) {
      await refreshDashboard();
      notice("portal-message", result.message);
    } else notice("portal-message", result.message, "error");
  } catch {
    notice("portal-message", "İşlem tamamlanamadı. Tekrar deneyiniz.", "error");
  } finally {
    button.disabled = false;
  }
});
$("logout").addEventListener("click", async () => {
  try {
    await api("logout", {});
    showAuth();
    $("login-password").value = "";
  } catch {
    notice("portal-message", "Oturum kapatılamadı.", "error");
  }
});

async function start() {
  // Strip the one-use credential from the visible URL and history immediately.
  // Keep only a memory copy for the current reset flow.
  const resetRequested = location.hash.startsWith("#reset=");
  const incomingToken = resetRequested ? location.hash.slice(7) : "";
  if (resetRequested) {
    history.replaceState(null, "", location.pathname);
    showAuth();
    resetToken = incomingToken;
    switchAuth("checking");
  }
  try {
    const state = await api("state");
    if (resetRequested) {
      if (!/^[A-Za-z0-9_-]{43}$/.test(resetToken)) {
        switchAuth("expired");
        return;
      }
      const result = await api("reset/check", { token: resetToken });
      if (result.ok) {
        switchAuth("reset");
        $("reset-password").focus();
      } else if (result.invalid_token) {
        switchAuth("expired");
      } else {
        switchAuth("forgot");
        notice("auth-message", result.message || "Bağlantı doğrulanamadı.", "error");
      }
    } else if (state.authenticated) await refreshDashboard();
  } catch {
    if (resetRequested) switchAuth("forgot");
    notice("auth-message", "Sunucu bağlantısı kurulamadı. Sayfayı daha sonra yenileyiniz.", "error");
  }
}
// A recovery link opened in a tab already displaying the portal changes only
// the fragment; handle it as a fresh recovery flow as well.
window.addEventListener("hashchange", () => {
  if (location.hash.startsWith("#reset=")) start();
});
start();
