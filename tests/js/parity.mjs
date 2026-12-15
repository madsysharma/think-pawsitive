// Usage: node tests/js/parity.mjs <input.json> <output.json>
// Runs web/js feature code, the Listing Doctor and the fraud features/scores on the same inputs
// the Python test generated, so the two implementations can be compared.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import * as ort from "onnxruntime-web";

const here = path.dirname(fileURLToPath(import.meta.url));
const web = path.resolve(here, "../../web");
// import() needs a file:// URL: a bare Windows path such as C:\... is rejected by Node's ESM loader.
const load = (rel) => import(pathToFileURL(path.join(web, rel)).href);
const { FeatureSpec } = await load("js/features.js");
const { diagnose } = await load("js/doctor.js");
const { userDayFeatures, featureMatrix, FRAUD_FEATURES } = await load("js/points.js");

ort.env.wasm.numThreads = 1;
ort.env.logLevel = "error";
const [inPath, outPath] = process.argv.slice(2);
const input = JSON.parse(fs.readFileSync(inPath, "utf8"));
const readJson = (f) => JSON.parse(fs.readFileSync(path.join(web, "models", f), "utf8"));
const spec = new FeatureSpec(readJson("feature_spec.json"));
const cfg = readJson("app_config.json");
const meta = readJson("fraud_meta.json");
const opts = { executionProviders: ["wasm"], logSeverityLevel: 3 };
const sess = (f) => ort.InferenceSession.create(fs.readFileSync(path.join(web, "models", f)), opts);
const [listingSess, gbm, iso] = await Promise.all([sess("listing_model.onnx"), sess("fraud_gbm.onnx"), sess("fraud_iso.onnx")]);

async function predictProba(listings) {
  const X = spec.transform(listings);
  const out = await listingSess.run({ features: new ort.Tensor("float32", X, [listings.length, spec.nFeatures]) });
  const p = out.probabilities.data;
  return listings.map((_, i) => Array.from(p.slice(i * 5, i * 5 + 5)));
}

const features = input.listings.map((l) => Array.from(spec.transform([l])));
const reports = [];
for (const l of input.listings.slice(0, input.n_diagnose)) reports.push(await diagnose(l, predictProba, cfg));

const rows = userDayFeatures(input.events, cfg.points_policy.points_per_action);
const t = new ort.Tensor("float32", featureMatrix(rows), [rows.length, FRAUD_FEATURES.length]);
const [g, s] = await Promise.all([gbm.run({ features: t }), iso.run({ features: t })]);
const scores = rows.map((_, i) => {
  const pG = g.probabilities.data[i * 2 + 1];
  const raw = -(s.scores.data[i] + meta.iso_offset);
  const pA = 1 / (1 + Math.exp(-(raw - meta.iso_center) / meta.iso_scale));
  return { p_gbm: pG, p_anomaly: pA, score: Math.max(pG, pA) };
});
fs.writeFileSync(outPath, JSON.stringify({ features, reports, fraud_rows: rows, fraud_scores: scores }));
