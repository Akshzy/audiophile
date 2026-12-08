export const catalogSources = new Map();

const form = document.querySelector("#catalog-form");
const input = document.querySelector("#catalog-titles");
const status = document.querySelector("#catalog-status");
const results = document.querySelector("#catalog-results");
const add = document.querySelector("#catalog-add");
const matches = new Map();
const maxTracks = 20;

function textValue(value = "") {
  const template = document.createElement("template");
  template.innerHTML = value;
  return template.content.textContent.replace(/\s+/g, " ").trim();
}

function candidate(page) {
  const info = page.imageinfo?.[0];
  if (!info || !/^(audio\/|application\/ogg$)/.test(info.mime)) return null;
  const metadata = info.extmetadata ?? {};
  const license = textValue(metadata.LicenseShortName?.value);
  if (!/^(CC BY(?:-SA)? \d|CC0|Public domain)/i.test(license)) return null;
  const url = new URL(info.url);
  if (url.origin !== "https://upload.wikimedia.org") return null;
  url.search = "";
  url.hash = "";
  if (!audioExtension.test(url.pathname)) return null;
  const title = page.title.replace(/^File:/, "");
  return {
    title,
    url: url.href,
    page: `https://commons.wikimedia.org/wiki/${encodeURIComponent(page.title.replaceAll(" ", "_"))}`,
    artist: textValue(metadata.Artist?.value),
    license,
    licenseUrl: textValue(metadata.LicenseUrl?.value),
  };
}

async function search(term) {
  const query = new URL("https://commons.wikimedia.org/w/api.php");
  query.search = new URLSearchParams({
    action: "query", origin: "*", format: "json", generator: "search",
    gsrsearch: `filetype:audio ${term}`, gsrnamespace: "6", gsrlimit: "5",
    prop: "imageinfo", iiprop: "url|mime|extmetadata",
    iiextmetadatafilter: "Artist|LicenseShortName|LicenseUrl",
  });
  const response = await fetch(query, { credentials: "omit", signal: AbortSignal.timeout(12000) });
  if (!response.ok) throw new Error("Catalog unavailable.");
  const data = await response.json();
  if (data.error) throw new Error("Catalog unavailable.");
  return Object.values(data.query?.pages ?? {}).sort((a, b) => a.index - b.index)
    .map(candidate).filter(Boolean);
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  const titles = [...new Set(input.value.split(/\r?\n/).map(line => line.trim()).filter(Boolean))];
  if (!titles.length || titles.length > maxTracks || titles.some(title => title.length > 180)) {
    status.textContent = "Enter 1 to 20 titles, at most 180 characters per line.";
    return;
  }
  const button = form.querySelector("button");
  if (button.disabled) return;
  button.disabled = input.disabled = true;
  add.hidden = true;
  results.replaceChildren();
  matches.clear();
  for (const [index, title] of titles.entries()) {
    status.textContent = `Searching ${index + 1} of ${titles.length}…`;
    const group = document.createElement("fieldset");
    const name = document.createElement("legend");
    name.textContent = title;
    group.append(name);
    results.append(group);
    try {
      const options = await search(title);
      if (!options.length) group.append("No openly licensed match found.");
      for (const [option, match] of options.entries()) {
        const key = `${index}-${option}`;
        matches.set(key, match);
        const row = document.createElement("div");
        const label = document.createElement("label");
        const radio = Object.assign(document.createElement("input"), {
          type: "radio", name: `catalog-${index}`, value: key,
        });
        label.append(radio, ` ${match.title} · ${match.license} `);
        const source = Object.assign(document.createElement("a"), {
          href: match.page, target: "_blank", rel: "noopener noreferrer", textContent: "Source ↗",
        });
        row.append(label, source);
        group.append(row);
      }
    } catch {
      group.append("Could not search this title. Try again later.");
    }
  }
  status.textContent = matches.size ? "Select the recordings you want to add." : "No matches available to add.";
  add.hidden = matches.size === 0;
  button.disabled = input.disabled = false;
});

add.addEventListener("click", () => {
  const chosen = [...results.querySelectorAll("input:checked")].map(radio => matches.get(radio.value));
  if (!chosen.length) {
    status.textContent = "Select at least one recording.";
    return;
  }
  const target = document.querySelector("#batch-links");
  if (target.disabled) {
    status.textContent = "Wait for the current batch to finish.";
    return;
  }
  const existing = new Set(target.value.split(/\r?\n/).map(line => line.trim()).filter(Boolean));
  const next = new Set([...existing, ...chosen.map(match => match.url)]);
  if (next.size > maxTracks) {
    status.textContent = "This would exceed 20 links. Remove some links from the batch first.";
    return;
  }
  for (const match of chosen) catalogSources.set(match.url, match);
  target.value = [...next].join("\n");
  status.textContent = `Added ${next.size - existing.size} track(s). Choose Prepare batch to make the ZIP.`;
});
