// Pawsitive web app: loads the models once, then wires up the four pages.
import { FeatureSpec } from "./features.js";
import { FRAUD_FEATURES, featureMatrix, userDayFeatures } from "./points.js";
import { $, $$ } from "./ui.js";
import { initDoctor } from "./page_doctor.js";
import { initMatch } from "./page_match.js";
import { initPoints } from "./page_points.js";
import { initImpact } from "./page_impact.js";

const STORE_KEY = "pawsitive-demo-v1";

function loadStore() {
  try { return JSON.parse(localStorage.getItem(STORE_KEY)) || null; } catch { return null; }
}

export const state = {
  user: null, // {user_id, device_id, created_ts}
  events: [], // engagement events (this browser + simulated attackers)
  pledges: [], // demo donations {pet_id, shelter_id, amount_rm, goal_id, ts}
  boosts: [], // demo Boost Pack purchases {amount_rm, ts}
  save() {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify({ user: this.user, events: this.events.slice(-5000),
        pledges: this.pledges, boosts: this.boosts }));
    } catch { /* storage can be unavailable (private mode); the demo still works in memory */ }
  },
  reset() { try { localStorage.removeItem(STORE_KEY); } catch { /* ignore */ } location.reload(); },
};

async function json(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

async function boot() {
  const saved = loadStore();
  Object.assign(state, saved || {});
  if (!state.user) {
    const id = (crypto.randomUUID?.() || String(Math.random()).slice(2)).slice(0, 8);
    state.user = { user_id: `you-${id}`, device_id: `dev-${id}`, created_ts: Date.now() / 1000 };
  }
  state.events ||= []; state.pledges ||= []; state.boosts ||= [];

  ort.env.wasm.numThreads = 1;
  ort.env.logLevel = "error"; // hide a harmless warning about the unused 'label' output's shape
  ort.env.wasm.wasmPaths = new URL("vendor/ort/", location.href).href; // absolute: a bare path is read as a module name
  const [specJson, cfg, fraudMeta, catalog, metrics] = await Promise.all([
    json("models/feature_spec.json"), json("models/app_config.json"), json("models/fraud_meta.json"),
    json("data/demo_pets.json"), json("data/metrics.json"),
  ]);
  const opts = { executionProviders: ["wasm"], logSeverityLevel: 3 };
  const [listingSess, gbmSess, isoSess] = await Promise.all([
    ort.InferenceSession.create("models/listing_model.onnx", opts),
    ort.InferenceSession.create("models/fraud_gbm.onnx", opts),
    ort.InferenceSession.create("models/fraud_iso.onnx", opts),
  ]);
  const spec = new FeatureSpec(specJson);

  const models = {
    spec, cfg, fraudMeta,
    async predictProba(listings) {
      const X = spec.transform(listings);
      const out = await listingSess.run({ features: new ort.Tensor("float32", X, [listings.length, spec.nFeatures]) });
      const p = out.probabilities.data;
      return listings.map((_, i) => Array.from(p.slice(i * 5, i * 5 + 5)));
    },
    async scoreUserDays(rows) {
      if (!rows.length) return [];
      const X = featureMatrix(rows);
      const t = new ort.Tensor("float32", X, [rows.length, FRAUD_FEATURES.length]);
      const [g, iso] = await Promise.all([gbmSess.run({ features: t }), isoSess.run({ features: t })]);
      return rows.map((_, i) => {
        const pG = g.probabilities.data[i * 2 + 1];
        const raw = -(iso.scores.data[i] + fraudMeta.iso_offset);
        const pA = 1 / (1 + Math.exp(-(raw - fraudMeta.iso_center) / fraudMeta.iso_scale));
        const score = Math.max(pG, pA);
        return { p_gbm: pG, p_anomaly: pA, score, flagged: score >= fraudMeta.threshold };
      });
    },
    async scoreEvents(events) {
      const rows = userDayFeatures(events, cfg.points_policy.points_per_action);
      return { rows, scores: await this.scoreUserDays(rows) };
    },
  };

  const ctx = { state, models, catalog, metrics };
  initDoctor(ctx); initMatch(ctx); initPoints(ctx); initImpact(ctx);
  $("#loading").remove();
  $("#app").hidden = false;
  route();
}

function route() {
  const tab = (location.hash || "#doctor").slice(1);
  $$(".tab").forEach((t) => t.setAttribute("aria-selected", t.dataset.tab === tab ? "true" : "false"));
  $$("main > section").forEach((s) => { s.hidden = s.id !== tab; });
  document.dispatchEvent(new CustomEvent("tabshown", { detail: tab }));
}

window.addEventListener("hashchange", route);
$("#reset-demo")?.addEventListener("click", () => state.reset());
boot().catch((err) => {
  console.error(err);
  $("#loading").textContent = `Could not load the models: ${err.message}. If you opened index.html from disk, serve the folder instead (see README).`;
});
