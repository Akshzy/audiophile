const localOrigin = "http://127.0.0.1:8765";
const local = window.location.origin === localOrigin;
const form = document.querySelector("#acquire");
const video = document.querySelector("#video");
const submit = document.querySelector("#submit");
const status = document.querySelector("#status");
const authorized = document.querySelector("#authorized");

if (local) {
  document.querySelector("#permission").hidden = false;
  document.querySelector("#local-hint").hidden = true;
  submit.textContent = "Download audio";
  authorized.required = true;
  video.value = new URLSearchParams(location.hash.slice(1)).get("url") ?? "";
  if (location.hash) history.replaceState(null, "", location.pathname);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const url = video.value.trim();
  if (!local) {
    const address = localOrigin + "/#" + new URLSearchParams({ url });
    window.open(address, "_blank", "noopener");
    status.textContent = "If the new tab says it can’t connect, start the local app using the setup instructions below, then try again.";
    return;
  }
  submit.disabled = true;
  status.textContent = "Downloading and verifying audio…";
  try {
    const response = await fetch("/acquire", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, authorized: authorized.checked }),
    });
    const data = await response.json();
    status.textContent = response.ok ? `Saved to ${data.path}` : data.error;
  } catch {
    status.textContent = "The local app did not respond. Check the terminal and try again.";
  } finally {
    submit.disabled = false;
  }
});
