const convertForm = document.querySelector("#convert");
const mediaFile = document.querySelector("#media-file");
const convertButton = document.querySelector("#convert-button");
const convertStatus = document.querySelector("#convert-status");
const download = document.querySelector("#mp3-download");
const maxBytes = 100 * 1024 * 1024;
const maxSeconds = 10 * 60;
const sampleRate = 48000;
let downloadUrl;

if (window.location.origin === "http://127.0.0.1:8765") {
  const hostedConverter = document.createElement("a");
  hostedConverter.className = "button";
  hostedConverter.href = "https://audiophile-lime-five.vercel.app/";
  hostedConverter.textContent = "Open MP4 to MP3 converter";
  convertForm.replaceWith(hostedConverter);
}

async function duration(file) {
  const source = URL.createObjectURL(file);
  const video = document.createElement("video");
  try {
    return await new Promise((resolve, reject) => {
      video.preload = "metadata";
      video.onloadedmetadata = () => resolve(video.duration);
      video.onerror = () => reject(new Error("Your browser could not read this media file."));
      video.src = source;
    });
  } finally {
    video.removeAttribute("src");
    video.load();
    URL.revokeObjectURL(source);
  }
}

async function decode(file, durationLimit = maxSeconds) {
  const seconds = await duration(file);
  if (!Number.isFinite(seconds) || seconds <= 0 || seconds > durationLimit) {
    throw new Error(`Choose a media file up to ${durationLimit / 60} minutes.`);
  }

  const context = new OfflineAudioContext(2, 1, sampleRate);
  let audio;
  try {
    audio = await context.decodeAudioData(await file.arrayBuffer());
  } catch {
    throw new Error("Your browser could not decode the audio in this file.");
  }
  if (audio.length > durationLimit * sampleRate || audio.numberOfChannels > 2) {
    throw new Error(`Choose mono or stereo audio no longer than ${durationLimit / 60} minutes.`);
  }
  return Array.from({ length: audio.numberOfChannels }, (_, index) =>
    audio.getChannelData(index).slice());
}

function encode(channels, progressStatus) {
  return new Promise((resolve, reject) => {
    const worker = new Worker("mp3-worker.js", { type: "module" });
    worker.onerror = () => {
      worker.terminate();
      reject(new Error("The MP3 encoder could not load. Check your connection and try again."));
    };
    worker.onmessage = ({ data }) => {
      if (data.progress !== undefined) {
        progressStatus.textContent = `Encoding MP3… ${data.progress}%`;
        return;
      }
      worker.terminate();
      if (data.error) reject(new Error(data.error));
      else resolve(data.mp3);
    };
    worker.postMessage({ channels, sampleRate }, channels.map(channel => channel.buffer));
  });
}

async function convertMedia(file, progressStatus) {
  if (convertButton.disabled) throw new Error("Wait for the current conversion to finish.");
  if (file.size > maxBytes) throw new Error("Choose a media file up to 100 MiB.");
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  download.hidden = true;
  convertButton.disabled = true;
  mediaFile.disabled = true;
  progressStatus.textContent = "Reading the audio…";
  try {
    const channels = await decode(file);
    const mp3 = await encode(channels, progressStatus);
    downloadUrl = URL.createObjectURL(mp3);
    download.href = downloadUrl;
    download.download = `${file.name.replace(/\.[^.]+$/, "")}.mp3`;
    progressStatus.after(download);
    download.hidden = false;
    progressStatus.textContent = "MP3 ready · 320 kbps · 48 kHz";
  } finally {
    convertButton.disabled = false;
    mediaFile.disabled = false;
  }
}

convertForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = mediaFile.files[0];
  if (!file) return;
  try {
    await convertMedia(file, convertStatus);
  } catch (error) {
    convertStatus.textContent = error.message;
  }
});
