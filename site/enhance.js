const enhanceForm = document.querySelector("#enhance-form");
const enhanceFile = document.querySelector("#enhance-file");
const enhanceButton = enhanceForm.querySelector("button");
const enhanceStatus = document.querySelector("#enhance-status");
const enhanceResult = document.querySelector("#enhance-result");
const originalPreview = document.querySelector("#original-preview");
const enhancedPreview = document.querySelector("#enhanced-preview");
const enhanceDownload = document.querySelector("#enhance-download");
const enhanceMeasurement = document.querySelector("#enhance-measurement");
const peakCeiling = 10 ** (-1 / 20);

originalPreview.addEventListener("play", () => enhancedPreview.pause());
enhancedPreview.addEventListener("play", () => originalPreview.pause());

async function clarityEQ(channels) {
  const context = new OfflineAudioContext(channels.length, channels[0].length, sampleRate);
  const input = context.createBuffer(channels.length, channels[0].length, sampleRate);
  channels.forEach((samples, index) => input.copyToChannel(samples, index));
  const source = context.createBufferSource();
  source.buffer = input;
  const filter = context.createBiquadFilter();
  filter.type = "peaking";
  filter.frequency.value = 3000;
  filter.Q.value = 0.7;
  filter.gain.value = 1.5;
  source.connect(filter).connect(context.destination);
  source.start();
  const rendered = await context.startRendering();
  return channels.map((_, index) => rendered.getChannelData(index));
}

function levels(channels) {
  let peak = 0;
  let sum = 0;
  for (const channel of channels) {
    for (const sample of channel) {
      if (!Number.isFinite(sample)) throw new Error("The decoded audio contains invalid samples.");
      peak = Math.max(peak, Math.abs(sample));
      sum += sample * sample;
    }
  }
  return { peak, rms: Math.sqrt(sum / (channels.length * channels[0].length)) };
}

function matchedGains(before, after) {
  if (before.rms === 0 || after.rms === 0) return [1, 1];
  const target = Math.min(
    before.rms, after.rms,
    peakCeiling * before.rms / before.peak,
    peakCeiling * after.rms / after.peak,
  );
  return [target / before.rms, target / after.rms];
}

function wav24(channels, gain) {
  const blockAlign = channels.length * 3;
  const size = channels[0].length * blockAlign;
  const bytes = new Uint8Array(44 + size + (size % 2));
  const header = new DataView(bytes.buffer, 0, 44);
  bytes.set([82, 73, 70, 70], 0); // RIFF
  header.setUint32(4, bytes.length - 8, true);
  bytes.set([87, 65, 86, 69, 102, 109, 116, 32], 8); // WAVEfmt
  header.setUint32(16, 16, true);
  header.setUint16(20, 1, true);
  header.setUint16(22, channels.length, true);
  header.setUint32(24, sampleRate, true);
  header.setUint32(28, sampleRate * blockAlign, true);
  header.setUint16(32, blockAlign, true);
  header.setUint16(34, 24, true);
  bytes.set([100, 97, 116, 97], 36); // data
  header.setUint32(40, size, true);
  let offset = 44;
  let peak = 0;
  for (let frame = 0; frame < channels[0].length; frame++) {
    for (const channel of channels) {
      const sample = Math.round(channel[frame] * gain * 8388607);
      peak = Math.max(peak, Math.abs(sample));
      bytes[offset++] = sample;
      bytes[offset++] = sample >> 8;
      bytes[offset++] = sample >> 16;
    }
  }
  return { blob: new Blob([bytes], { type: "audio/wav" }), peak: peak / 8388608 };
}

function clearPreviews() {
  for (const player of [originalPreview, enhancedPreview]) {
    if (player.hasAttribute("src")) URL.revokeObjectURL(player.src);
    player.removeAttribute("src");
    player.load();
  }
  enhanceDownload.removeAttribute("href");
  enhanceResult.hidden = true;
}

enhanceForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = enhanceFile.files[0];
  if (!file || enhanceButton.disabled) return;
  clearPreviews();
  if (file.size > maxBytes) {
    enhanceStatus.textContent = "Choose a media file up to 100 MiB.";
    return;
  }

  enhanceButton.disabled = enhanceFile.disabled = true;
  enhanceStatus.textContent = "Decoding audio and applying Clarity EQ…";
  try {
    const original = await decode(file, 5 * 60);
    const enhanced = await clarityEQ(original);
    const [originalGain, enhancedGain] = matchedGains(levels(original), levels(enhanced));
    const originalWav = wav24(original, originalGain);
    const enhancedWav = wav24(enhanced, enhancedGain);
    originalPreview.src = URL.createObjectURL(originalWav.blob);
    enhancedPreview.src = URL.createObjectURL(enhancedWav.blob);
    enhanceDownload.href = enhancedPreview.src;
    enhanceDownload.download = `${file.name.replace(/\.[^.]+$/, "")}-clarity.wav`;
    const peak = enhancedWav.peak ? `${(20 * Math.log10(enhancedWav.peak)).toFixed(1)} dBFS` : "silence";
    enhanceMeasurement.textContent = `24-bit PCM WAV · 48 kHz · ${original.length === 1 ? "mono" : "stereo"} · sample peak ${peak}`;
    enhanceStatus.textContent = "Ready to compare. Both previews are level-matched by RMS.";
    enhanceResult.hidden = false;
  } catch (error) {
    enhanceStatus.textContent = error.message;
  } finally {
    enhanceButton.disabled = enhanceFile.disabled = false;
  }
});

enhanceFile.addEventListener("change", () => {
  clearPreviews();
  enhanceStatus.textContent = "";
});
