const local = window.location.origin === "http://127.0.0.1:8765";
const form = document.querySelector("#acquire");
const video = document.querySelector("#video");
const submit = document.querySelector("#submit");
const status = document.querySelector("#status");
const authorized = document.querySelector("#authorized");
const result = document.querySelector("#open-audio");
const link = document.querySelector("#audio-link");
const youtubeHosts = new Set(["youtu.be", "youtube.com", "www.youtube.com",
  "m.youtube.com", "music.youtube.com"]);
const audioExtension = /\.(aac|aiff?|alac|flac|m4a|mp3|oga|ogg|opus|wav|webm|wma|wv)$/i;

if (local) {
  submit.textContent = "Download audio";
}

function showAudio(url) {
  link.href = url;
  result.hidden = false;
  status.textContent = "Open the audio file, then save it using your browser.";
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  result.hidden = true;
  const url = new URL(video.value.trim());
  if (url.protocol !== "https:" || url.username || url.password) {
    status.textContent = "Enter an HTTPS address without embedded credentials.";
    return;
  }
  if (!youtubeHosts.has(url.hostname) && !local) {
    if (!audioExtension.test(url.pathname)) {
      status.textContent = "Enter a YouTube video URL or a direct HTTPS audio file URL.";
      return;
    }
    showAudio(url.href);
    return;
  }

  submit.disabled = true;
  status.textContent = local ? "Downloading and verifying audio…" : "Checking for an audio stream…";
  try {
    const response = await fetch(local ? "/acquire" : "/api/youtube", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: url.href, authorized: authorized.checked }),
    });
    const data = await response.json();
    if (!response.ok) {
      status.textContent = data.error ?? "No audio stream was available.";
    } else if (local) {
      status.textContent = `Saved to ${data.path}`;
    } else {
      showAudio(data.url);
    }
  } catch {
    status.textContent = "Audiophile did not receive a response. Try again.";
  } finally {
    submit.disabled = false;
  }
});
