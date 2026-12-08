import { catalogSources } from "./catalog.js";

const batch = document.querySelector("#batch");
const batchForm = document.querySelector("#batch-form");
const batchStatus = document.querySelector("#batch-status");
const batchResults = document.querySelector("#batch-results");
const batchDownload = document.querySelector("#batch-download");
const batchLimit = 20;
const queueKey = "audiophile.youtubeQueue";
let archiveUrl;

if (window.location.origin !== "http://127.0.0.1:8765") {
  batch.hidden = false;
  document.querySelector("#batch-nav").hidden = false;
}

function addYouTubeButton(item, id, index) {
  const open = document.createElement("button");
  open.type = "button";
  open.textContent = `Open YouTube track ${index}`;
  open.addEventListener("click", () => {
    openYouTubeWidget(id);
    widgetPanel.scrollIntoView({ block: "start" });
  });
  item.append(open);
}

// The provider can navigate to a download page. Keep only the public video
// IDs in this tab so Back can restore the queue.
if (!local) {
  try {
    const queued = JSON.parse(sessionStorage.getItem(queueKey) ?? "[]");
    for (const { id, index } of queued) {
      const item = document.createElement("li");
      addYouTubeButton(item, id, index);
      batchResults.append(item);
    }
  } catch {
    // The current batch still works when storage is unavailable.
  }
}

function parseBatchLink(line) {
  let url;
  try {
    url = new URL(line);
  } catch {
    throw new Error("Enter a valid HTTPS track URL.");
  }
  if (url.protocol !== "https:" || url.username || url.password) {
    throw new Error("Enter an HTTPS address without embedded credentials.");
  }
  url.hash = "";
  if (youtubeHosts.has(url.hostname)) {
    const id = youtubeVideoId(url);
    if (!id) throw new Error("Use a single YouTube video link.");
    return { key: id, id };
  }
  if (!audioExtension.test(url.pathname)) throw new Error("Use a direct audio or video file URL.");
  return { key: url.href, url };
}

function trackName(file, index) {
  const base = file.name.replace(/\.[^.]+$/, "").replace(/[^\p{L}\p{N}_. -]/gu, "_").slice(0, 96).trim();
  return `${String(index).padStart(2, "0")}-${base || "track"}.mp3`;
}

batchForm.addEventListener("submit", async event => {
  event.preventDefault();
  const linksInput = document.querySelector("#batch-links");
  const authorization = document.querySelector("#batch-authorized");
  const button = batchForm.querySelector("button");
  if (button.disabled || !authorization.checked) return;
  const lines = linksInput.value.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  if (lines.length === 0 || lines.length > batchLimit) {
    batchStatus.textContent = "Enter between 1 and 20 links.";
    return;
  }

  if (archiveUrl) URL.revokeObjectURL(archiveUrl);
  batchDownload.hidden = true;
  batchDownload.removeAttribute("href");
  batchResults.replaceChildren();
  button.disabled = linksInput.disabled = authorization.disabled = true;
  const seen = new Set();
  const files = {};
  const sources = [];
  let bytes = 0;
  const youtube = [];
  try {
    for (const [offset, line] of lines.entries()) {
      const index = offset + 1;
      const item = document.createElement("li");
      batchResults.append(item);
      batchStatus.textContent = `Preparing track ${index} of ${lines.length}…`;
      try {
        const track = parseBatchLink(line);
        if (seen.has(track.key)) {
          item.textContent = `Track ${index}: duplicate skipped.`;
          continue;
        }
        seen.add(track.key);
        if (track.id) {
          addYouTubeButton(item, track.id, index);
          youtube.push({ id: track.id, index });
          continue;
        }

        const file = await fetchMedia(track.url.href);
        const mp3 = await encode(await decode(file), item);
        if (bytes + mp3.size > maxBytes) throw new Error("The batch ZIP is limited to 100 MiB of MP3 files.");
        bytes += mp3.size;
        const name = trackName(file, index);
        files[name] = new Uint8Array(await mp3.arrayBuffer());
        const source = catalogSources.get(track.url.href);
        if (source) {
          sources.push(`${name}
${source.title}
${source.artist}
${source.license} ${source.licenseUrl}
${source.page}
Converted to MP3 with Audiophile.
`);
        }
        item.textContent = `${name} ready.`;
      } catch (error) {
        item.textContent = `Track ${index}: ${error.message}`;
      }
    }

    try {
      sessionStorage.setItem(queueKey, JSON.stringify(youtube));
    } catch {
      // The current batch still works when storage is unavailable.
    }
    const completed = Object.keys(files).length;
    if (completed) {
      const { zipSync } = await import("./fflate.js");
      if (sources.length) files["sources.txt"] = new TextEncoder().encode(sources.join("\n"));
      archiveUrl = URL.createObjectURL(new Blob([zipSync(files, { level: 0 })], { type: "application/zip" }));
      batchDownload.href = archiveUrl;
      batchDownload.hidden = false;
    }
    batchStatus.textContent = `${completed} MP3 file(s) ready. ${youtube.length} YouTube link(s) queued.`;
  } catch {
    batchStatus.textContent = "Could not create the ZIP. Try again with fewer tracks.";
  } finally {
    button.disabled = linksInput.disabled = authorization.disabled = false;
  }
});
