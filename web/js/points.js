// Paw Points: per-user-day features (mirror of pawsitive/engagement.user_day_features),
// settlement (mirror of pawsitive/ledger.Ledger.settle_day) and attack simulators for the demo.

export const FRAUD_FEATURES = [
  "n_events", "n_view", "n_vote", "n_share", "n_caption", "n_referral", "points_raw",
  "share_ratio", "gap_median", "gap_cv", "gap_min", "frac_gaps_lt2", "dwell_mean", "dwell_cv",
  "night_frac", "pet_diversity", "top_pet_share", "accounts_on_device", "accounts_on_ip",
  "account_age_days", "caption_dup_ratio",
];
const MYT_OFFSET_H = 8;

const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;
const pstd = (a) => { const m = mean(a); return Math.sqrt(mean(a.map((v) => (v - m) ** 2))); };
const median = (a) => {
  const s = [...a].sort((x, y) => x - y), n = s.length;
  return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
};

function gapStats(ts) {
  if (ts.length < 2) return [600, 1, 600, 0];
  const s = [...ts].sort((a, b) => a - b);
  const gaps = s.slice(1).map((v, i) => v - s[i]);
  const m = mean(gaps);
  const cv = m > 0 ? pstd(gaps) / m : 0;
  return [median(gaps), cv, Math.min(...gaps), gaps.filter((g) => g < 2).length / gaps.length];
}

export function userDayFeatures(events, pointsPerAction) {
  const ev = events.map((e) => {
    const ts = Number(e.ts);
    const hour = (((ts % 86400) / 3600) + MYT_OFFSET_H) % 24;
    return { ...e, ts, day: Math.floor(ts / 86400), points: pointsPerAction[e.action] ?? 0,
             night: hour < 6 ? 1 : 0, caption: String(e.caption ?? "") };
  });
  const uniq = (keyFn) => {
    const m = new Map();
    for (const e of ev) {
      const k = keyFn(e);
      if (!m.has(k)) m.set(k, new Set());
      m.get(k).add(String(e.user_id));
    }
    return m;
  };
  const dev = uniq((e) => `${e.day}|${e.device_id}`);
  const ip = uniq((e) => `${e.day}|${e.ip}`);
  const capUsers = uniq((e) => (e.caption.length > 0 ? `${e.day}|${e.caption}` : "__none__"));
  const groups = new Map();
  for (const e of ev) {
    const k = `${e.user_id}|${e.day}`;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(e);
  }
  const rows = [];
  for (const g of groups.values()) {
    const n = g.length;
    const count = (a) => g.filter((e) => e.action === a).length;
    const [gm, gcv, gmin, glt2] = gapStats(g.map((e) => e.ts));
    const dw = g.map((e) => Number(e.dwell_s));
    const dwm = mean(dw);
    const petCounts = new Map();
    for (const e of g) petCounts.set(String(e.pet_id), (petCounts.get(String(e.pet_id)) || 0) + 1);
    const nCap = count("caption_written");
    const capDup = g.filter((e) => e.action === "caption_written" && e.caption.length > 0 &&
      capUsers.get(`${e.day}|${e.caption}`).size >= 2).length;
    rows.push({
      user_id: String(g[0].user_id), day: g[0].day,
      n_events: n, n_view: count("view_pet"), n_vote: count("vote_duel"),
      n_share: count("share_card"), n_caption: nCap, n_referral: count("referral_signup"),
      points_raw: g.reduce((s, e) => s + e.points, 0),
      share_ratio: count("share_card") / n,
      gap_median: gm, gap_cv: gcv, gap_min: gmin, frac_gaps_lt2: glt2,
      dwell_mean: dwm, dwell_cv: dwm > 0 ? pstd(dw) / dwm : 0,
      night_frac: mean(g.map((e) => e.night)),
      pet_diversity: petCounts.size / n,
      top_pet_share: Math.max(...petCounts.values()) / n,
      accounts_on_device: Math.max(...g.map((e) => dev.get(`${e.day}|${e.device_id}`).size)),
      accounts_on_ip: Math.max(...g.map((e) => ip.get(`${e.day}|${e.ip}`).size)),
      account_age_days: Number(g[0].account_age_days ?? 0),
      caption_dup_ratio: nCap ? capDup / nCap : 0,
    });
  }
  return rows;
}

export function featureMatrix(rows) {
  const X = new Float32Array(rows.length * FRAUD_FEATURES.length);
  rows.forEach((r, i) => FRAUD_FEATURES.forEach((f, j) => { X[i * FRAUD_FEATURES.length + j] = r[f]; }));
  return X;
}

// scores: [{score, flagged}] aligned with rows. Returns the same structure as the Python ledger.
export function settle(events, rows, scores, policy, poolRm) {
  const cap = policy.daily_point_cap_per_user, rate = policy.rm_per_point;
  const per = rows.map((r, i) => {
    const capped = Math.min(r.points_raw, cap);
    const paid = scores[i].flagged ? 0 : capped;
    return { ...r, ...scores[i], points_capped: capped, points_paid: paid };
  });
  const verifiedRm = per.reduce((s, r) => s + r.points_paid, 0) * rate;
  const scale = verifiedRm > 0 ? Math.min(1, poolRm / verifiedRm) : 0;
  per.forEach((r) => { r.rm_paid = r.points_paid * rate * scale; });
  const rmByUserDay = new Map(per.map((r) => [`${r.user_id}|${r.day}`, r.rm_paid]));
  // attribute each user-day's RM to shelters by the points earned on each shelter's pets
  const pts = new Map();
  for (const e of events) {
    const day = Math.floor(Number(e.ts) / 86400);
    const k = `${e.user_id}|${day}`;
    const p = policy.points_per_action[e.action] ?? 0;
    if (!pts.has(k)) pts.set(k, new Map());
    const m = pts.get(k);
    m.set(e.shelter_id || "", (m.get(e.shelter_id || "") || 0) + p);
  }
  const shelters = {};
  for (const [k, m] of pts) {
    const total = [...m.values()].reduce((a, b) => a + b, 0);
    const rm = rmByUserDay.get(k) || 0;
    for (const [sid, p] of m) {
      if (!sid) continue;
      shelters[sid] = (shelters[sid] || 0) + (total > 0 ? (p / total) * rm : 0);
    }
  }
  return {
    users: per.length,
    flagged_users: per.filter((r) => r.flagged).length,
    points_raw: per.reduce((s, r) => s + r.points_raw, 0),
    points_verified: per.reduce((s, r) => s + r.points_paid, 0),
    points_withheld: per.filter((r) => r.flagged).reduce((s, r) => s + r.points_capped, 0),
    pool_scale: scale,
    rm_total: per.reduce((s, r) => s + r.rm_paid, 0),
    shelters,
    rows: per,
  };
}

// ---------------------------------------------------------------- attack simulators (demo)
function rng(seed) {
  let s = seed >>> 0;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}

export function simulateScriptedBot(pets, startTs, seed = 1) {
  const r = rng(seed), out = [];
  let t = startTs;
  const id = `bot-${seed}`;
  for (let i = 0; i < 300; i++) {
    t += 5 + (r() - 0.5) * 0.6;
    const pet = pets[Math.floor(r() * pets.length)];
    const a = r() < 0.5 ? "vote_duel" : r() < 0.8 ? "share_card" : "view_pet";
    out.push({ user_id: id, ts: t, action: a, pet_id: pet.id, shelter_id: pet.shelter_id,
               dwell_s: 0.8 + r(), caption: "", device_id: `dev-${id}`, ip: "dc-7", account_age_days: 1 });
  }
  return out;
}

export function simulateClickFarm(pets, startTs, seed = 2) {
  const r = rng(seed), out = [];
  const targets = [pets[Math.floor(r() * pets.length)], pets[Math.floor(r() * pets.length)]];
  for (let a = 0; a < 20; a++) {
    let t = startTs + a * 30;
    const id = `farm-${seed}-${a}`;
    for (let i = 0; i < 60; i++) {
      t += 4 + r() * 8;
      const pet = r() < 0.8 ? targets[i % 2] : pets[Math.floor(r() * pets.length)];
      out.push({ user_id: id, ts: t, action: r() < 0.55 ? "vote_duel" : "share_card", pet_id: pet.id,
                 shelter_id: pet.shelter_id, dwell_s: 3 + r() * 3, caption: "",
                 device_id: `farmdev-${a % 3}`, ip: "farm-ip-1", account_age_days: 2 + r() * 5 });
    }
  }
  return out;
}

export function simulateCaptionFarmer(pets, startTs, seed = 3) {
  // Human-like timing; recycles captions with other accounts in its ring.
  const r = rng(seed), out = [];
  for (let a = 0; a < 3; a++) {
    const id = `ring-${seed}-${a}`;
    let t = startTs + a * 400;
    for (let i = 0; i < 45; i++) {
      t += 6 + Math.exp(Math.log(14) + (r() - 0.5) * 1.6);
      const pet = pets[Math.floor(r() * pets.length)];
      const roll = r();
      const action = roll < 0.25 ? "view_pet" : roll < 0.5 ? "vote_duel" : roll < 0.75 ? "share_card" : "caption_written";
      out.push({ user_id: id, ts: t, action, pet_id: pet.id, shelter_id: pet.shelter_id,
                 dwell_s: 5 + r() * 8, caption: action === "caption_written" ? `template caption ${i % 3}` : "",
                 device_id: `ringdev-${a}`, ip: `home-${a}`, account_age_days: 10 + a });
    }
  }
  return out;
}

export function parseEventsCsv(textData) {
  const lines = textData.trim().split(/\r?\n/);
  const head = lines[0].split(",").map((h) => h.trim());
  const need = ["user_id", "ts", "action"];
  for (const k of need) if (!head.includes(k)) throw new Error(`CSV needs column "${k}"`);
  return lines.slice(1).filter(Boolean).map((line) => {
    const cells = line.split(",");
    const o = {};
    head.forEach((h, i) => { o[h] = (cells[i] ?? "").trim(); });
    return { user_id: o.user_id, ts: Number(o.ts), action: o.action, pet_id: o.pet_id || "",
             shelter_id: o.shelter_id || "", dwell_s: Number(o.dwell_s || 0), caption: o.caption || "",
             device_id: o.device_id || o.user_id, ip: o.ip || "csv", account_age_days: Number(o.account_age_days || 0) };
  });
}
