"use strict";
// Tokens are intentionally kept in memory, never in cookies or localStorage.
let token = null;
let editing = null;
let removing = null;
let authMode = "login";
let messageTimer;
const $ = (selector) => document.querySelector(selector);
const petForm = $("#pet-form");
const activationForm = $("#activation-form");
const pendingTag = new URLSearchParams(location.search).get("tag") || "";
activationForm.elements.public_id.value = pendingTag;

const errorCopy = {
  "No se pudo registrar esa cuenta": "An account with this email may already exist. Try logging in instead.",
  "Email o contraseña incorrectos": "That email and password don’t match. Please try again.",
  "Iniciá sesión nuevamente": "Your session has ended. Please log in again.",
  "Mascota no encontrada": "This pet’s profile is no longer available in your account.",
  "Chapita no encontrada": "We couldn’t find that tag. Check the tag ID and try again.",
  "La chapita ya fue utilizada o dada de baja": "This tag has already been used or deactivated. It cannot be activated again.",
  "No se pudo activar la chapita con esos datos": "The activation code doesn’t match this tag. Check the code supplied with it.",
  "La mascota ya tiene una chapita activa": "This pet already has an active tag. Each pet can have one tag.",
  "El contacto alternativo requiere nombre y teléfono": "Add both a name and a phone number for the alternative contact.",
  "Debés aceptar que los datos de rescate sean públicos": "Please agree to share the rescue details before creating the profile.",
  "Enviá al menos un campo para modificar": "Change at least one detail before saving.",
};

function readableError(result, response) {
  if (response.status === 429) {
    const wait = Number(response.headers.get("Retry-After")) || 60;
    const minutes = Math.ceil(wait / 60);
    return `Too many attempts. Please wait ${minutes} ${minutes === 1 ? "minute" : "minutes"} before trying again.`;
  }
  const raw = String(result.error || "").replace(/^Datos inválidos: /, "").replace(/^Value error, /, "");
  if (errorCopy[raw]) return errorCopy[raw];
  if (response.status === 401) return "Your session has ended. Please log in again.";
  if (response.status === 400) return "Please check your details. Names cannot be empty, and phone numbers need a country code starting with +.";
  if (response.status === 404) return "We couldn’t find that profile. Refresh your pets and try again.";
  if (response.status === 409) return "These details conflict with an existing record. Refresh your account and check the tag.";
  return "We couldn’t complete that request. Please try again in a moment.";
}

function message(text, error = false) {
  clearTimeout(messageTimer);
  $("#message-text").textContent = text;
  $("#message").classList.toggle("error", error);
  $("#message").hidden = !text;
  if (text && !error) messageTimer = setTimeout(() => { $("#message").hidden = true; }, 6500);
}
$("#dismiss-message").addEventListener("click", () => message(""));

function formError(selector, text = "") {
  $(selector).textContent = text;
  $(selector).hidden = !text;
}

async function api(path, method = "GET", body = undefined, binary = false) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(path, {method, headers, body: body === undefined ? undefined : JSON.stringify(body)});
  } catch {
    throw new Error("We couldn’t reach DoCaT. Check your connection and try again.");
  }
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    if (response.status === 401 && token) {
      signedOut();
      message(readableError(result, response), true);
    }
    throw new Error(readableError(result, response));
  }
  return response.status === 204 ? null : binary ? response.blob() : response.json();
}

function validate(form) {
  for (const field of form.elements) {
    if (!field.willValidate || field.validity.valid) continue;
    field.focus();
    const label = document.querySelector(`label[for="${field.id}"]`);
    const name = label ? label.textContent.replace(/\(optional\)/, "").trim() : "this field";
    if (field.validity.valueMissing) return field.type === "checkbox" ? "Please agree to share the rescue details before saving." : `Please complete ${name.toLowerCase()}.`;
    if (field.validity.typeMismatch) return "Please enter a valid email address.";
    if (field.validity.tooShort) return `${name} needs at least ${field.minLength} characters.`;
    if (field.validity.patternMismatch) return "Use an international phone number with + and the country code, without spaces.";
    return `Please check ${name.toLowerCase()} and try again.`;
  }
  return "";
}
for (const form of document.forms) form.noValidate = true;

function setMode(mode) {
  authMode = mode;
  const register = mode === "register";
  $("#mode-login").setAttribute("aria-pressed", String(!register));
  $("#mode-register").setAttribute("aria-pressed", String(register));
  $("#auth-title").textContent = register ? "A home for their story." : "Good to see you.";
  $("#auth-description").textContent = register ? "Create your account, then introduce us to your little family." : "Log in to look after their little corner of the world.";
  $("#account-password").autocomplete = register ? "new-password" : "current-password";
  $("#auth-submit span").textContent = register ? "Create my account" : "Log in to DoCaT";
  formError("#auth-form-error");
}
$("#mode-login").addEventListener("click", () => setMode("login"));
$("#mode-register").addEventListener("click", () => setMode("register"));
$("#toggle-password").addEventListener("click", () => {
  const visible = $("#account-password").type === "password";
  $("#account-password").type = visible ? "text" : "password";
  $("#toggle-password").setAttribute("aria-pressed", String(visible));
  $("#toggle-password").setAttribute("aria-label", visible ? "Hide password" : "Show password");
});

function openDialog(id) {
  const dialog = document.getElementById(id);
  if (!dialog.open) dialog.showModal();
}
function closeDialogs() { for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close(); }
for (const button of document.querySelectorAll("[data-close]")) {
  button.addEventListener("click", () => document.getElementById(button.dataset.close).close());
}
for (const button of document.querySelectorAll("[data-open]")) {
  button.addEventListener("click", () => { formError("#activation-form-error"); openDialog(button.dataset.open); });
}
$("#activation-dialog").addEventListener("close", () => { activationForm.elements.code.value = ""; });

function signedOut() {
  token = null; editing = null; removing = null;
  closeDialogs();
  $("#dashboard").hidden = true; $("#owner-nav").hidden = true;
  $("#guest-view").hidden = false; $("#guest-nav").hidden = false;
  $("#pets").replaceChildren(); $("#activation-pet").replaceChildren();
  $("#account").textContent = "";
  activationForm.elements.code.value = "";
  petForm.reset();
}

function openPet(pet = null) {
  petForm.reset(); editing = pet ? pet.id : null;
  formError("#pet-form-error");
  $("#form-title").textContent = pet ? `Edit ${pet.name}’s profile` : "Add a pet";
  if (pet) {
    for (const [key, value] of Object.entries(pet)) {
      const field = petForm.elements.namedItem(key);
      if (field) field.value = value ?? "";
    }
    $("#public-consent").checked = true;
  }
  openDialog("pet-dialog");
  $("#pet-name").focus();
}
$("#new-pet").addEventListener("click", () => openPet());
$("#cancel-edit").addEventListener("click", () => $("#pet-dialog").close());

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.classList.add("icon"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("focusable", "false");
  const use = document.createElementNS(svg.namespaceURI, "use"); use.setAttribute("href", `#i-${name}`);
  svg.append(use); return svg;
}
function action(parent, label, callback, className = "button secondary", iconName = null, accessibleName = null) {
  const button = element("button", className); button.type = "button";
  if (iconName) button.append(icon(iconName));
  if (label) button.append(document.createTextNode(label));
  if (accessibleName) { button.setAttribute("aria-label", accessibleName); button.title = accessibleName; }
  button.addEventListener("click", async () => {
    button.disabled = true;
    try { await callback(); } catch (error) { message(error.message, true); }
    finally { button.disabled = false; }
  });
  parent.append(button); return button;
}

async function refresh() {
  const pets = await api("/api/pets");
  $("#pets").replaceChildren(); $("#activation-pet").replaceChildren();
  if (!pets.length) {
    const empty = element("div", "empty-pets");
    empty.append(icon("paw"), element("h2", "", "Every little family starts somewhere."), element("p", "", "Add your pet’s rescue details, then connect their tag when you’re ready."));
    action(empty, "Add your first pet", () => openPet(), "button", "plus");
    $("#pets").append(empty);
  }
  for (const pet of pets) {
    const card = element("article", `pet-card${pet.photo === "cat" ? " is-cat" : ""}`);
    const portrait = element("div", "pet-card-portrait");
    const image = element("img"); image.src = `/assets/${pet.photo}.png`; image.alt = `Demo portrait of ${pet.name}`; image.width = 144; image.height = 144;
    const status = element("span", `pet-card-status${pet.status === "perdido" ? " is-missing" : ""}`);
    status.append(element("span", "status-dot"), document.createTextNode(pet.status === "perdido" ? "Reported missing" : "Not reported missing"));
    portrait.append(image, status); card.append(portrait);
    const body = element("div", "pet-card-body");
    const title = element("div", "pet-name-row"); title.append(element("h2", "", pet.name));
    action(title, "", () => {
      removing = pet;
      $("#delete-description").textContent = `${pet.name}’s profile and its public rescue page will no longer be available.`;
      formError("#delete-error"); openDialog("delete-dialog");
    }, "icon-button card-remove", "trash", `Remove ${pet.name}’s profile`);
    body.append(title);
    const area = element("p", "pet-card-area"); area.append(icon("location"), document.createTextNode(pet.area || "Neighbourhood not added")); body.append(area);
    const tag = element("div", `tag-state${pet.tag_uuid ? "" : " pending"}`);
    tag.append(icon("tag"), document.createTextNode(pet.tag_uuid ? "Tag connected. Ready for a helping hand." : "No tag connected yet.")); body.append(tag);
    const actions = element("div", "pet-card-actions");
    action(actions, "Edit", () => openPet(pet), "button secondary", "edit");
    action(actions, "Pet sheet", async () => {
      const blob = await api(`/api/pets/${pet.id}/report.pdf`, "GET", undefined, true);
      const url = URL.createObjectURL(blob); const link = element("a");
      link.href = url; link.download = `docat-${pet.id}.pdf`; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }, "button secondary", "download");
    body.append(actions);
    if (pet.tag_uuid) {
      const link = element("a", "button full public-profile-link", "View public profile");
      link.href = `/p/${pet.tag_uuid}`; link.append(icon("arrow")); body.append(link);
    } else {
      action(body, "Connect a tag", () => { $("#activation-pet").value = pet.id; formError("#activation-form-error"); openDialog("activation-dialog"); }, "button full secondary public-profile-link", "tag");
      const option = element("option", "", pet.name); option.value = pet.id; $("#activation-pet").append(option);
    }
    card.append(body); $("#pets").append(card);
  }
  const hasUnlinkedPets = $("#activation-pet").options.length > 0;
  $("#activation-empty").hidden = hasUnlinkedPets;
  $("#activation-empty").textContent = pets.length ? "All your pets already have a tag. Add a new pet to connect another one." : "Add a pet first, then come back to connect their tag.";
  $("#activate-submit").disabled = !hasUnlinkedPets;
}

$("#auth-form").addEventListener("submit", async (event) => {
  event.preventDefault(); const form = event.currentTarget;
  const invalid = validate(form); formError("#auth-form-error", invalid); if (invalid) return;
  const button = $("#auth-submit"); button.disabled = true;
  const body = {email: form.elements.email.value.trim(), password: form.elements.password.value};
  try {
    if (authMode === "register") await api("/api/auth/register", "POST", body);
    const session = await api("/api/auth/login", "POST", body); token = session.access_token;
    const user = await api("/api/auth/me");
    $("#account").textContent = user.email;
    $("#dashboard").hidden = false; $("#owner-nav").hidden = false;
    $("#guest-view").hidden = true; $("#guest-nav").hidden = true;
    form.reset(); $("#account-password").type = "password";
    $("#toggle-password").setAttribute("aria-label", "Show password"); $("#toggle-password").setAttribute("aria-pressed", "false");
    await refresh();
    window.scrollTo({top: 0, behavior: "instant"});
    $("#dashboard-title").setAttribute("tabindex", "-1"); $("#dashboard-title").focus();
    message(authMode === "register" ? "Your account is ready. Let’s meet your first pet." : "Welcome back. Your little family is right here.");
    if (pendingTag && $("#activation-pet").options.length) openDialog("activation-dialog");
  } catch (error) {
    if (token) signedOut();
    formError("#auth-form-error", error.message);
  } finally { button.disabled = false; }
});

$("#logout").addEventListener("click", async () => {
  $("#logout").disabled = true;
  try { await api("/api/auth/logout", "POST"); signedOut(); message("You’ve logged out."); }
  catch (error) { message(error.message, true); }
  finally { $("#logout").disabled = false; }
});
petForm.addEventListener("submit", async (event) => {
  event.preventDefault(); const invalid = validate(petForm);
  formError("#pet-form-error", invalid); if (invalid) return;
  const button = petForm.querySelector('[type="submit"]'); button.disabled = true;
  const body = Object.fromEntries(new FormData(petForm)); delete body.public_consent;
  body.alternate_name = body.alternate_name || null; body.alternate_phone = body.alternate_phone || null;
  if (!editing) body.public_consent = $("#public-consent").checked;
  try {
    await api(editing ? `/api/pets/${editing}` : "/api/pets", editing ? "PATCH" : "POST", body);
    await refresh(); $("#pet-dialog").close(); editing = null; petForm.reset(); message("Your pet’s details have been saved.");
  } catch (error) { formError("#pet-form-error", error.message); }
  finally { button.disabled = false; }
});
activationForm.addEventListener("submit", async (event) => {
  event.preventDefault(); const invalid = validate(activationForm);
  formError("#activation-form-error", invalid); if (invalid) return;
  const button = $("#activate-submit"); button.disabled = true;
  const values = Object.fromEntries(new FormData(activationForm));
  try {
    await api(`/api/tags/${encodeURIComponent(values.public_id.trim())}/activate`, "POST", {pet_id: values.pet_id, code: values.code});
    activationForm.elements.code.value = ""; await refresh(); $("#activation-dialog").close(); message("Their tag is connected. The public profile is ready to open.");
  } catch (error) { activationForm.elements.code.value = ""; formError("#activation-form-error", error.message); }
  finally { button.disabled = $("#activation-pet").options.length === 0; }
});
$("#confirm-delete").addEventListener("click", async () => {
  if (!removing) return;
  const button = $("#confirm-delete"); button.disabled = true;
  try {
    await api(`/api/pets/${removing.id}`, "DELETE"); await refresh(); $("#delete-dialog").close(); removing = null;
    message("Profile removed. Its tag has been permanently deactivated.");
  } catch (error) { formError("#delete-error", error.message); }
  finally { button.disabled = false; }
});
