// Mirror of pawsitive/advice.py (Listing Doctor). tests/test_parity.py checks both agree.
import { cleanListing, isGenericName } from "./features.js";

const EXAMPLE_NAME = "Mochi";
const MIN_IMPROVEMENT = 0.005;

export function dailyCost(l, costs) {
  const perPet = Number(l.Type) === 2 ? costs.daily_care_cat : costs.daily_care_dog;
  return perPet * Math.max(1, Number(l.Quantity ?? 1));
}

export function sentenceCase(s) {
  return s.toLowerCase().replace(/(^\s*|[.!?]\s+)([a-z])/g, (_m, a, b) => a + b.toUpperCase());
}

export function upperRatio(s) {
  let letters = 0, uppers = 0;
  for (const ch of s) {
    const cp = ch.codePointAt(0);
    if (cp >= 65 && cp <= 90) { letters++; uppers++; } else if (cp >= 97 && cp <= 122) letters++;
  }
  return letters ? uppers / letters : 0;
}

export function factSentences(l) {
  const desc = String(l.Description ?? "").toLowerCase();
  const isCat = Number(l.Type) === 2;
  const qty = Math.trunc(Number(l.Quantity ?? 1));
  const kind = qty > 1 ? (isCat ? "kittens" : "puppies") : (isCat ? "cat" : "dog");
  const age = Math.trunc(Number(l.Age ?? 0));
  const parts = [];
  if (!/\b(month|months|year|years|week|weeks|old)\b/.test(desc)) {
    if (age < 12) parts.push(`${age} month${age !== 1 ? "s" : ""} old ${kind}.`);
    else {
      const years = Math.floor(age / 12);
      parts.push(`About ${years} year${years !== 1 ? "s" : ""} old.`);
    }
  }
  if (Number(l.Vaccinated) === 1 && !desc.includes("vaccin")) parts.push("Vaccinated.");
  if (Number(l.Dewormed) === 1 && !desc.includes("deworm")) parts.push("Dewormed.");
  if (Number(l.Sterilized) === 1 && !/spay|neuter|steril/.test(desc)) parts.push("Already spayed/neutered.");
  if (Number(l.Health) === 1 && !desc.includes("healthy")) parts.push("Healthy and ready for a new home.");
  if (!/contact|call|whatsapp|message|pm\b|email/.test(desc)) parts.push("Serious adopters, please message me to arrange a visit.");
  return parts.join(" ");
}

function levers() {
  return [
    {
      id: "photos", tradeoff: false,
      applies: (x) => x.PhotoAmt < 5,
      edit: (x) => ({ ...x, PhotoAmt: 5 }),
      title: (x) => { const n = Math.trunc(5 - x.PhotoAmt); return `Add ${n} more photo${n !== 1 ? "s" : ""} (aim for 5)`; },
      detail: "Clear, well-lit photos from different angles: face, full body, playing.",
    },
    {
      id: "video", tradeoff: false,
      applies: (x) => x.VideoAmt === 0,
      edit: (x) => ({ ...x, VideoAmt: 1 }),
      title: () => "Add a short video",
      detail: "15-30 seconds of the pet moving or playing.",
    },
    {
      id: "description", tradeoff: false,
      applies: (x) => String(x.Description).split(/\s+/).filter(Boolean).length < 60 && factSentences(x).length > 0,
      edit: (x) => {
        let original = String(x.Description).replace(/\s+$/, "");
        if (original && !".!?".includes(original[original.length - 1])) original += ".";
        return { ...x, Description: (original + " " + factSentences(x)).trim() };
      },
      title: () => "Add the key facts to the description",
      detail: "We drafted sentences from the details you entered. Add 2-3 lines about personality in your own words too.",
    },
    {
      id: "name", tradeoff: false,
      applies: (x) => { const n = String(x.Name).trim(); return !n || isGenericName(n.toLowerCase()); },
      edit: (x) => ({ ...x, Name: EXAMPLE_NAME }),
      title: () => "Give the pet a real name",
      detail: `A name such as "${EXAMPLE_NAME}" instead of a placeholder like "Puppy" or "No name".`,
    },
    {
      id: "sentence_case", tradeoff: false,
      applies: (x) => upperRatio(String(x.Description)) > 0.3,
      edit: (x) => ({ ...x, Description: sentenceCase(String(x.Description)) }),
      title: () => "Avoid ALL CAPS in the description",
      detail: "Write in normal sentence case.",
    },
    {
      id: "fee", tradeoff: true,
      applies: (x) => x.Fee > 0,
      edit: (x) => ({ ...x, Fee: 0 }),
      title: () => "See the effect of waiving the adoption fee",
      detail: "A trade-off, not a must: fees fund care. Some rescuers instead ask adopters to cover vaccination directly.",
    },
  ];
}

export function percentileRank(v, xp) {
  const n = xp.length;
  if (v <= xp[0]) return 0;
  if (v >= xp[n - 1]) return 100;
  for (let i = 0; i < n - 1; i++) {
    if (v >= xp[i] && v < xp[i + 1]) {
      const f0 = (100 * i) / (n - 1), f1 = (100 * (i + 1)) / (n - 1);
      return xp[i + 1] === xp[i] ? f1 : f0 + ((v - xp[i]) * (f1 - f0)) / (xp[i + 1] - xp[i]);
    }
  }
  return 100;
}

const round = (x, d) => { const p = 10 ** d; return Math.round(x * p) / p; };

export function fundingGoals(l, expDays, costs) {
  const qty = Math.max(1, Number(l.Quantity ?? 1));
  const isCat = Number(l.Type) === 2;
  const age = Number(l.Age ?? 0);
  const status = { 1: "done", 2: "not done", 3: "unknown" };
  const goals = [];
  if (Number(l.Vaccinated) !== 1) goals.push({ id: "vaccination", title: "Vaccination", amount_rm: (isCat ? costs.vaccination_cat : costs.vaccination_dog) * qty, why: `Vaccination is ${status[Math.trunc(l.Vaccinated)]}.` });
  if (Number(l.Dewormed) !== 1) goals.push({ id: "deworming", title: "Deworming", amount_rm: costs.deworming * qty, why: `Deworming is ${status[Math.trunc(l.Dewormed)]}.` });
  if (Number(l.Sterilized) !== 1) goals.push({ id: "sterilization", title: age >= 6 ? "Spay/neuter" : "Spay/neuter fund (when old enough)", amount_rm: (isCat ? costs.sterilization_cat : costs.sterilization_dog) * qty, why: "Prevents unwanted litters; most shelters require it." });
  if (Number(l.Health) > 1) goals.push({ id: "vet_check", title: "Vet visit and treatment", amount_rm: costs.vet_check_unhealthy * qty, why: "Listed with an injury." });
  const days = Math.round(Math.min(expDays, costs.max_sponsored_days));
  const per = dailyCost(l, costs);
  if (days >= 1) goals.push({ id: "stay", title: `Sponsor ${days} days of care`, amount_rm: round(days * per, 2), why: `The model expects about ${days} days until adoption (RM${per.toFixed(0)}/day).` });
  return goals;
}

export function needScore(pct, goals) {
  const vet = goals.filter((g) => g.id !== "stay").reduce((a, g) => a + g.amount_rm, 0);
  return round(0.6 * pct + 40 * Math.min(1, vet / 400), 1);
}

// predictProba: async (listings[]) -> array of [p0..p4]
export async function diagnose(raw, predictProba, cfg) {
  const base = cleanListing(raw);
  const active = levers().filter((lv) => lv.applies(base));
  const edited = active.map((lv) => lv.edit(base));
  const presentation = active.filter((lv) => lv.id !== "fee");
  let combined = { ...base };
  for (const lv of presentation) combined = lv.edit(combined);
  const batch = [base, ...edited, ...(presentation.length ? [combined] : [])];
  const probs = await predictProba(batch);
  const days = cfg.class_days;
  const ed = (p) => p.reduce((a, v, k) => a + v * days[k], 0);
  const p0 = probs[0];
  const pLong0 = p0[4], days0 = ed(p0);
  const per = dailyCost(base, cfg.care_costs);

  const suggestions = [];
  active.forEach((lv, i) => {
    const p = probs[i + 1];
    const dLong = p[4] - pLong0, dDays = ed(p) - days0;
    if (dLong > -MIN_IMPROVEMENT && dDays > -0.5) return;
    suggestions.push({
      id: lv.id, title: lv.title(base), detail: lv.detail,
      new_p_long_stay: round(p[4], 4), delta_p_long_stay_pts: round(100 * dLong, 1),
      delta_expected_days: round(dDays, 1), care_cost_saved_rm: round(Math.max(0, -dDays) * per, 2),
      tradeoff: lv.tradeoff,
    });
  });
  suggestions.sort((a, b) => (a.tradeoff - b.tradeoff) || (a.delta_expected_days - b.delta_expected_days));

  let combinedOut = null;
  if (presentation.length) {
    const pc = probs[probs.length - 1];
    combinedOut = {
      p_long_stay: round(pc[4], 4), expected_days: round(ed(pc), 1),
      delta_p_long_stay_pts: round(100 * (pc[4] - pLong0), 1),
      care_cost_saved_rm: round(Math.max(0, days0 - ed(pc)) * per, 2),
      description: combined.Description,
    };
  }
  const goals = fundingGoals(base, days0, cfg.care_costs);
  const pct = percentileRank(pLong0, cfg.p_long_quantiles);
  const expClass = p0.reduce((a, v, k) => a + v * k, 0);
  const cls = cfg.qwk_thresholds.filter((t) => expClass >= t).length;
  const tier = pLong0 >= cfg.risk_cuts.high ? "high" : pLong0 >= cfg.risk_cuts.medium ? "medium" : "low";
  return {
    probabilities: p0.map((v) => round(v, 4)),
    p_long_stay: round(pLong0, 4),
    p_long_stay_percentile: round(pct, 1),
    expected_days: round(days0, 1),
    predicted_class: cls,
    predicted_label: cfg.class_labels[cls],
    risk_tier: tier,
    suggestions,
    combined: combinedOut,
    funding_goals: goals,
    funding_total_rm: round(goals.reduce((a, g) => a + g.amount_rm, 0), 2),
    need_score: needScore(pct, goals),
    disclaimer: "Estimates from a model trained on historical PetFinder.my listings. Suggestions show associations in past data, not guarantees.",
  };
}
