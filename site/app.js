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
const audioExtension = /\.(aac|aiff?|alac|flac|m4a|m4v|mp3|mp4|oga|ogg|opus|wav|webm|wma|wv)$/i;

if (local) {
  submit.textContent = "Download audio";
}

async function convertLink(url) {
  status.textContent = "Fetching media in your browser…";
  const response = await fetch(url, {
    credentials: "omit",
    referrerPolicy: "no-referrer",
    signal: AbortSignal.timeout(45000),
  }).catch(() => {
    throw new Error("The browser could not fetch this link. Open the source file, save it if permitted, and choose it above.");
  });
  if (!response.ok || !response.body) throw new Error("The source did not return a media file.");
  if (Number(response.headers.get("Content-Length")) > maxBytes) {
    await response.body.cancel();
    throw new Error("Choose a media file up to 100 MiB.");
  }
  const chunks = [];
  let bytes = 0;
  for await (const chunk of response.body) {
    bytes += chunk.byteLength;
    if (bytes > maxBytes) throw new Error("Choose a media file up to 100 MiB.");
    chunks.push(chunk);
  }
  const name = new URL(url).pathname.split("/").pop() || "audio";
  await convertMedia(new File(chunks, name, {
    type: response.headers.get("Content-Type") ?? "",
  }), status);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  result.hidden = true;
  const url = new URL(video.value.trim());
  if (url.protocol !== "https:" || url.username || url.password) {
    status.textContent = "Enter an HTTPS address without embedded credentials.";
    return;
  }
  const direct = !local && !youtubeHosts.has(url.hostname);
  if (direct && !audioExtension.test(url.pathname)) {
    status.textContent = "Enter a YouTube video URL or a direct HTTPS media file URL.";
    return;
  }

  submit.disabled = true;
  status.textContent = local ? "Downloading and verifying audio…" : "Checking for an audio stream…";
  try {
    if (direct) {
      link.href = url.href;
      result.hidden = false;
      await convertLink(url.href);
      return;
    }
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
      link.href = data.url;
      result.hidden = false;
      await convertLink(data.url);
    }
  } catch (error) {
    status.textContent = error instanceof SyntaxError ? "Audiophile did not receive a response. Try again." : error.message;
  } finally {
    submit.disabled = false;
  }
});
