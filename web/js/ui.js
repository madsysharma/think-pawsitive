// Small DOM helpers, the generated pet avatar, the share card and the photo checker.

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") el.className = v;
    else if (k === "html") el.innerHTML = v;
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (v !== false && v !== null && v !== undefined) el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

export const rm = (x) => `RM${Number(x).toLocaleString("en-MY", { maximumFractionDigits: x < 100 ? 2 : 0 })}`;
export const pct = (x, d = 0) => `${(100 * x).toFixed(d)}%`;
export const ageText = (m) => (m < 12 ? `${m} month${m === 1 ? "" : "s"}` : `${Math.floor(m / 12)} yr${m >= 24 ? "s" : ""}`);

const FUR = { 1: "#2b2b2b", 2: "#8a5a35", 3: "#d9a441", 4: "#e8c95a", 5: "#efdcb8", 6: "#9a9a9a", 7: "#f4f1ec" };
const BG = ["#fde7d4", "#dff1ee", "#e8e4f7", "#fbe3e8", "#e6f0d8", "#fff1c9"];

function hash(s) { let x = 0; for (const c of String(s)) x = (x * 31 + c.charCodeAt(0)) >>> 0; return x; }

// Original, generic drawing: a round face with ears; cats get pointed ears, dogs floppy ones.
export function avatarSvg(pet, size = 96) {
  const fur = FUR[Math.trunc(pet.Color1 ?? 1)] || "#c49a6c";
  const bg = BG[hash(pet.id || pet.Name) % BG.length];
  const dark = ["#2b2b2b", "#8a5a35"].includes(fur);
  const eye = dark ? "#fff7e0" : "#2b2b2b";
  const inner = dark ? "#5b4a42" : "#f3b5b5";
  const cat = Number(pet.Type) === 2;
  const ears = cat
    ? `<path d="M22 40 L28 12 L44 30 Z" fill="${fur}"/><path d="M78 40 L72 12 L56 30 Z" fill="${fur}"/>
       <path d="M27 34 L30 19 L39 30 Z" fill="${inner}"/><path d="M73 34 L70 19 L61 30 Z" fill="${inner}"/>`
    : `<ellipse cx="22" cy="44" rx="11" ry="20" fill="${fur}" transform="rotate(18 22 44)"/>
       <ellipse cx="78" cy="44" rx="11" ry="20" fill="${fur}" transform="rotate(-18 78 44)"/>`;
  const whiskers = cat
    ? `<g stroke="${dark ? "#e8e0d0" : "#6b6b6b"}" stroke-width="1.2" stroke-linecap="round">
       <line x1="20" y1="62" x2="36" y2="60"/><line x1="20" y1="68" x2="36" y2="64"/>
       <line x1="80" y1="62" x2="64" y2="60"/><line x1="80" y1="68" x2="64" y2="64"/></g>` : "";
  const label = String(pet.Name || "pet").replace(/[<>&"]/g, "");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="${size}" height="${size}" role="img" aria-label="${label} illustration">
    <circle cx="50" cy="50" r="50" fill="${bg}"/>${ears}
    <ellipse cx="50" cy="56" rx="30" ry="27" fill="${fur}" stroke="rgba(0,0,0,.12)"/>
    <ellipse cx="50" cy="66" rx="14" ry="10" fill="${dark ? "#6d5b52" : "#fffaf2"}" opacity=".9"/>
    <circle cx="39" cy="52" r="4.2" fill="${eye}"/><circle cx="61" cy="52" r="4.2" fill="${eye}"/>
    <circle cx="40.4" cy="50.6" r="1.3" fill="#fff"/><circle cx="62.4" cy="50.6" r="1.3" fill="#fff"/>
    <path d="M46 62 Q50 66 54 62 Q50 60 46 62 Z" fill="#3a2a2a"/>
    <path d="M50 64 Q47 70 43 68 M50 64 Q53 70 57 68" stroke="#3a2a2a" stroke-width="1.4" fill="none" stroke-linecap="round"/>
    ${whiskers}</svg>`;
}

export function modal(title, body, actions = []) {
  const close = () => wrap.remove();
  const wrap = h("div", { class: "modal-wrap", onclick: (e) => { if (e.target === wrap) close(); } },
    h("div", { class: "modal", role: "dialog", "aria-modal": "true", "aria-label": title },
      h("div", { class: "modal-head" }, h("h3", {}, title), h("button", { class: "icon-btn", "aria-label": "Close", onclick: close }, "×")),
      h("div", { class: "modal-body" }, body),
      actions.length ? h("div", { class: "modal-actions" }, ...actions.map((a) =>
        h("button", { class: a.primary ? "btn primary" : "btn", onclick: () => { if (a.onClick?.() !== false) close(); } }, a.label))) : null));
  document.body.append(wrap);
  return close;
}

export function toast(msg) {
  const t = h("div", { class: "toast", role: "status" }, msg);
  document.body.append(t);
  setTimeout(() => t.classList.add("show"), 10);
  setTimeout(() => { t.classList.remove("show"); setTimeout(() => t.remove(), 300); }, 2600);
}

// ------------------------------------------------------------------ share card (canvas -> PNG)
export async function shareCard(pet, goal, photoDataUrl = null) {
  const c = document.createElement("canvas");
  c.width = 1080; c.height = 1080;
  const g = c.getContext("2d");
  g.fillStyle = "#fff8f0"; g.fillRect(0, 0, 1080, 1080);
  g.fillStyle = "#0f5257"; g.fillRect(0, 0, 1080, 150);
  g.fillStyle = "#fff"; g.font = "bold 54px system-ui, sans-serif";
  g.fillText("Pawsitive", 60, 98);
  g.font = "32px system-ui, sans-serif"; g.fillText("Help me get ready for my forever home", 420, 96);
  const img = new Image();
  img.src = photoDataUrl || "data:image/svg+xml;charset=utf-8," + encodeURIComponent(avatarSvg(pet, 520));
  await img.decode().catch(() => {});
  const s = 520, x = 280, y = 190;
  g.save(); g.beginPath(); g.arc(x + s / 2, y + s / 2, s / 2, 0, Math.PI * 2); g.clip();
  if (photoDataUrl) {
    const r = Math.max(s / img.width, s / img.height);
    g.drawImage(img, x + (s - img.width * r) / 2, y + (s - img.height * r) / 2, img.width * r, img.height * r);
  } else g.drawImage(img, x, y, s, s);
  g.restore();
  g.fillStyle = "#1d1d1d"; g.font = "bold 72px system-ui, sans-serif"; g.textAlign = "center";
  g.fillText(pet.Name || "Rescue pet", 540, 800);
  g.font = "36px system-ui, sans-serif"; g.fillStyle = "#444";
  g.fillText(`${pet.breed || ""} · ${ageText(pet.Age)} · ${pet.shelter || ""}`.replace(/^ · | · $/g, ""), 540, 856);
  if (goal) {
    g.fillStyle = "#e8743b"; g.font = "bold 40px system-ui, sans-serif";
    g.fillText(`Goal: ${goal.title} (${rm(goal.amount_rm)})`, 540, 930);
  }
  g.fillStyle = "#0f5257"; g.font = "30px system-ui, sans-serif";
  g.fillText("Every share and vote funds shelter care.", 540, 1000);
  return c.toDataURL("image/png");
}

// ------------------------------------------------------------------ photo quality (heuristics)
export async function checkPhoto(file) {
  const url = URL.createObjectURL(file);
  const img = new Image(); img.src = url; await img.decode();
  const W = 256, H = Math.max(1, Math.round((img.height / img.width) * 256));
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d"); g.drawImage(img, 0, 0, W, H);
  const d = g.getImageData(0, 0, W, H).data;
  const gray = new Float32Array(W * H);
  let sum = 0;
  for (let i = 0; i < W * H; i++) { gray[i] = 0.299 * d[4 * i] + 0.587 * d[4 * i + 1] + 0.114 * d[4 * i + 2]; sum += gray[i]; }
  const brightness = sum / (W * H);
  let lapSum = 0, lapSq = 0, n = 0;
  for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) {
    const i = y * W + x;
    const lap = gray[i - 1] + gray[i + 1] + gray[i - W] + gray[i + W] - 4 * gray[i];
    lapSum += lap; lapSq += lap * lap; n++;
  }
  const sharpness = lapSq / n - (lapSum / n) ** 2;
  const tips = [];
  if (Math.min(img.width, img.height) < 400) tips.push("low resolution: use the original photo, not a screenshot");
  if (brightness < 70) tips.push("too dark: try daylight near a window");
  if (brightness > 200) tips.push("overexposed: avoid direct flash or harsh sun");
  if (sharpness < 60) tips.push("blurry: hold still and tap to focus on the eyes");
  const dataUrl = c.toDataURL("image/jpeg", 0.85);
  const CW = Math.min(720, img.width), CH = Math.round((img.height / img.width) * CW);
  const big = document.createElement("canvas"); big.width = CW; big.height = CH;
  big.getContext("2d").drawImage(img, 0, 0, CW, CH);
  const card = big.toDataURL("image/jpeg", 0.88);
  URL.revokeObjectURL(url);
  return { name: file.name, width: img.width, height: img.height, brightness: Math.round(brightness),
           sharpness: Math.round(sharpness), tips, ok: tips.length === 0, thumb: dataUrl, card };
}
