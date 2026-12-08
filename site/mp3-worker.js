// LAME.js 1.2.7 (LGPL-3.0), https://github.com/shijinyu/lamejs
import { Mp3Encoder } from "./lamejs.js";

function int16(samples, offset, limit) {
  const pcm = new Int16Array(limit - offset);
  for (let index = offset; index < limit; index++) {
    const sample = Math.max(-1, Math.min(1, samples[index]));
    pcm[index - offset] = sample < 0 ? sample * 32768 : sample * 32767;
  }
  return pcm;
}

self.onmessage = ({ data: { channels, sampleRate } }) => {
  try {
    const encoder = new Mp3Encoder(channels.length, sampleRate, 320);
    const chunks = [];
    const frames = channels[0].length;
    const block = 1152;
    let lastProgress = -1;
    for (let offset = 0; offset < frames; offset += block) {
      const limit = Math.min(offset + block, frames);
      const pcm = channels.map(channel => int16(channel, offset, limit));
      const output = encoder.encodeBuffer(...pcm);
      if (output.length) chunks.push(output);
      const progress = Math.floor((limit / frames) * 20) * 5;
      if (progress !== lastProgress) {
        self.postMessage({ progress });
        lastProgress = progress;
      }
    }
    const tail = encoder.flush();
    if (tail.length) chunks.push(tail);
    self.postMessage({ mp3: new Blob(chunks, { type: "audio/mpeg" }) });
  } catch {
    self.postMessage({ error: "The audio could not be encoded as MP3." });
  }
};
