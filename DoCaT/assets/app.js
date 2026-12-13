"use strict";
// El token permanece solo en memoria; no se guarda en cookies ni localStorage.
let token = null;
let editing = null;
const $ = (selector) => document.querySelector(selector);
const petForm = $("#pet-form");
const activationForm = $("#activation-form");
activationForm.elements.public_id.value = new URLSearchParams(location.search).get("tag") || "";

function message(text, error = false) {
  $("#message").textContent = text;
  $("#message").classList.toggle("error", error);
}

async function api(path, method = "GET", body = undefined, binary = false) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {method, headers, body: body === undefined ? undefined : JSON.stringify(body)});
  if (!response.ok) {
    if (response.status === 401 && token) signedOut();
    const result = await response.json();
    throw new Error(result.error || "No se pudo completar la operación");
  }
  return response.status === 204 ? null : binary ? response.blob() : response.json();
}

function signedOut() {
  token = null; editing = null;
  $("#dashboard").hidden = true; $("#auth").hidden = false;
  $("#pets").replaceChildren(); $("#activation-pet").replaceChildren();
  $("#account").textContent = "";
  activationForm.elements.code.value = "";
  resetPet();
}

function resetPet() {
  editing = null; petForm.reset();
  $("#form-title").textContent = "Crear una mascota";
}

function action(parent, label, callback, className = "secondary") {
  const button = document.createElement("button");
  button.type = "button"; button.className = className; button.textContent = label;
  button.addEventListener("click", () => callback().catch((error) => message(error.message, true)));
  parent.append(button);
}

async function refresh() {
  const pets = await api("/api/pets");
  $("#pets").replaceChildren(); $("#activation-pet").replaceChildren();
  if (!pets.length) $("#pets").textContent = "Todavía no tenés mascotas. Creá la primera abajo.";
  for (const pet of pets) {
    const card = document.createElement("article"); card.className = "pet-card";
    const name = document.createElement("h3"); name.textContent = pet.name;
    const status = document.createElement("p"); status.textContent = pet.status === "perdido" ? "Reportada como perdida" : "Estado normal";
    card.append(name, status);
    const actions = document.createElement("div"); actions.className = "actions";
    action(actions, "Editar", async () => {
      editing = pet.id;
      for (const key of Object.keys(pet)) if (petForm.elements[key]) petForm.elements[key].value = pet[key] ?? "";
      $("#public-consent").checked = true;
      $("#form-title").textContent = `Editar a ${pet.name}`;
      petForm.scrollIntoView({behavior: "smooth"});
    });
    action(actions, "Ficha PDF", async () => {
      const blob = await api(`/api/pets/${pet.id}/report.pdf`, "GET", undefined, true);
      const url = URL.createObjectURL(blob); const link = document.createElement("a");
      link.href = url; link.download = `docat-${pet.id}.pdf`; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
    action(actions, "Eliminar", async () => {
      if (!confirm(`¿Eliminar a ${pet.name}? Su chapita quedará dada de baja y no podrá reasignarse.`)) return;
      await api(`/api/pets/${pet.id}`, "DELETE");
      if (editing === pet.id) resetPet();
      await refresh(); message("Mascota eliminada y chapita dada de baja.");
    }, "danger");
    if (pet.tag_uuid) {
      const link = document.createElement("a"); link.className = "button secondary";
      link.href = `/p/${pet.tag_uuid}`; link.textContent = "Perfil público"; actions.append(link);
    } else {
      const option = document.createElement("option"); option.value = pet.id; option.textContent = pet.name;
      $("#activation-pet").append(option);
    }
    card.append(actions); $("#pets").append(card);
  }
}

$("#auth-form").addEventListener("submit", async (event) => {
  event.preventDefault(); const form = event.currentTarget;
  const body = {email: form.elements.email.value, password: form.elements.password.value};
  try {
    if (event.submitter.value === "register") await api("/api/auth/register", "POST", body);
    const session = await api("/api/auth/login", "POST", body); token = session.access_token;
    const user = await api("/api/auth/me");
    $("#account").textContent = user.email;
    $("#dashboard").hidden = false; $("#auth").hidden = true; form.reset();
    await refresh(); message("Sesión iniciada. Esta es tu cuenta privada.");
  } catch (error) { message(error.message, true); }
});

$("#logout").addEventListener("click", async () => {
  try { await api("/api/auth/logout", "POST"); signedOut(); message("Sesión cerrada."); }
  catch (error) { message(error.message, true); }
});
$("#cancel-edit").addEventListener("click", resetPet);
petForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = Object.fromEntries(new FormData(petForm));
  delete body.public_consent;
  body.alternate_name = body.alternate_name || null;
  body.alternate_phone = body.alternate_phone || null;
  if (!editing) body.public_consent = $("#public-consent").checked;
  try {
    await api(editing ? `/api/pets/${editing}` : "/api/pets", editing ? "PATCH" : "POST", body);
    resetPet(); await refresh(); message("Datos de la mascota guardados.");
  } catch (error) { message(error.message, true); }
});
activationForm.addEventListener("submit", async (event) => {
  event.preventDefault(); const values = Object.fromEntries(new FormData(activationForm));
  try {
    await api(`/api/tags/${encodeURIComponent(values.public_id)}/activate`, "POST", {pet_id: values.pet_id, code: values.code});
    activationForm.elements.code.value = "";
    await refresh(); message("Chapita activada. Ya podés abrir el perfil público.");
  } catch (error) { activationForm.elements.code.value = ""; message(error.message, true); }
});
