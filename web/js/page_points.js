// Page 3: Paw Points (community). Earn points with useful actions; a sponsor turns VERIFIED
// points into money for shelters. The Fraud Lab lets anyone attack the system and watch the
// filter withhold fake points.
import { logEvent, sharePet } from "./page_match.js";
import { parseEventsCsv, settle, simulateCaptionFarmer, simulateClickFarm, simulateScriptedBot } from "./points.js";
import { $, avatarSvg, h, rm, toast } from "./ui.js";

export function initPoints({ state, models, catalog }) {
  const root = $("#points");
  const policy = models.cfg.points_policy;
  let poolRm = 50;

  const mine = h("div", { class: "card mine" });
  const duel = h("div", { class: "card duel" });
  const caption = h("div", { class: "card" });
  const lab = h("div", { class: "card lab" });
  root.append(
    h("div", { class: "page-head" }, h("h2", {}, "Paw Points"),
      h("p", {}, `For everyone. Useful actions earn points; our sponsor pays shelters ${rm(policy.rm_per_point * 100)} per 100 verified points. Every user-day is checked for bots before any money moves.`)),
    h("div", { class: "two-col" }, h("div", {}, mine, duel, caption), lab));

  const randPets = (n) => [...catalog.pets].sort(() => Math.random() - 0.5).slice(0, n);

  async function renderMine() {
    const today = Math.floor(Date.now() / 1000 / 86400);
    const myEvents = state.events.filter((e) => e.user_id === state.user.user_id && Math.floor(e.ts / 86400) === today);
    let status = h("span", { class: "badge small low" }, "no activity yet");
    let pts = 0;
    if (myEvents.length) {
      const { rows, scores } = await models.scoreEvents(myEvents);
      pts = Math.min(rows[0].points_raw, policy.daily_point_cap_per_user);
      status = scores[0].flagged
        ? h("span", { class: "badge small high" }, `held for review (score ${scores[0].score.toFixed(2)})`)
        : h("span", { class: "badge small low" }, `verified (score ${scores[0].score.toFixed(2)})`);
    }
    mine.replaceChildren(h("h3", {}, "Your points today"),
      h("div", { class: "stat-row" },
        h("div", { class: "stat" }, h("b", {}, String(pts)), h("small", {}, `of ${policy.daily_point_cap_per_user} daily cap`)),
        h("div", { class: "stat" }, h("b", {}, rm(pts * policy.rm_per_point)), h("small", {}, "for shelters")),
        h("div", { class: "stat" }, status, h("small", {}, "bot check"))),
      h("p", { class: "fine" }, "Share = 5 · caption = 10 · duel vote = 1. Points are checked by the same model the server uses at settlement."));
  }

  function renderDuel() {
    const [a, b] = randPets(2);
    const side = (p, other) => h("button", { class: "duel-side", onclick: () => {
      logEvent(state, "vote_duel", p, { dwell_s: 6 });
      toast(`+1 point for voting · ${p.Name} wins this round`);
      renderDuel();
    } }, h("span", { class: "avatar", html: avatarSvg(p, 96) }), h("b", {}, p.Name),
      h("small", {}, `${p.breed}`), h("p", {}, p.Description.slice(0, 110) + (p.Description.length > 110 ? "…" : "")));
    duel.replaceChildren(h("h3", {}, "Listing duel"),
      h("p", { class: "meta" }, "Which listing makes you want to meet the pet? Votes become training labels for a future listing-appeal model."),
      h("div", { class: "duel-row" }, side(a, b), h("span", { class: "vs" }, "vs"), side(b, a)));
  }

  function renderCaption() {
    const p = [...catalog.pets].sort((x, y) => y.need_score - x.need_score)[Math.floor(Math.random() * 8)];
    const ta = h("textarea", { rows: 2, maxlength: 280, placeholder: `One warm, honest line about ${p.Name}…` });
    caption.replaceChildren(h("h3", {}, "Write an intro line"),
      h("p", { class: "meta" }, `${p.Name} (${p.breed}, ${p.shelter}) needs a stronger listing. Shelters can use the best lines.`),
      ta,
      h("div", { class: "row" },
        h("button", { class: "btn primary", onclick: () => {
          const text = ta.value.trim();
          if (text.length < 20) { toast("Write at least 20 characters"); return; }
          logEvent(state, "caption_written", p, { caption: text, dwell_s: 40 });
          toast("+10 points · sent to the shelter's suggestion box");
          renderCaption();
        } }, "Submit (+10)"),
        h("button", { class: "btn", onclick: () => sharePet(state, p) }, "Share instead (+5)")));
  }

  // ---------------------------------------------------------------- Fraud Lab
  const table = h("div", { class: "table-wrap" });
  const summary = h("div", {});
  // Uploaded logs are shifted by whole days so their last day becomes "today" (time of day and
  // relative timing are kept, so every feature is unchanged).
  async function loadCsvText(text) {
    try {
      const evs = parseEventsCsv(text);
      const today = Math.floor(Date.now() / 1000 / 86400);
      const lastDay = Math.floor(Math.max(...evs.map((e) => e.ts)) / 86400);
      const shift = (today - lastDay) * 86400;
      evs.forEach((e) => { e.ts += shift; });
      state.events.push(...evs); state.save();
      toast(`Loaded ${evs.length} events`);
      await runSettlement();
    } catch (err) { toast(err.message); }
  }
  const csvInput = h("input", { type: "file", accept: ".csv", onchange: async (e) => {
    const f = e.target.files[0];
    if (f) await loadCsvText(await f.text());
  } });

  function addAttack(kind) {
    const start = Date.now() / 1000 - 3000;
    const seed = Math.floor(Math.random() * 1e6);
    const evs = kind === "bot" ? simulateScriptedBot(catalog.pets, start, seed)
      : kind === "farm" ? simulateClickFarm(catalog.pets, start, seed)
        : simulateCaptionFarmer(catalog.pets, start, seed);
    state.events.push(...evs); state.save();
    toast(`Added ${evs.length} simulated events`);
    runSettlement();
  }

  async function runSettlement() {
    const today = Math.floor(Date.now() / 1000 / 86400);
    const evs = state.events.filter((e) => Math.floor(e.ts / 86400) === today);
    if (!evs.length) { summary.replaceChildren(h("p", {}, "No events today yet: use the site or add an attacker.")); table.replaceChildren(); return; }
    const { rows, scores } = await models.scoreEvents(evs);
    const res = settle(evs, rows, scores, policy, poolRm);
    const shelters = Object.fromEntries(catalog.shelters.map((s) => [s.id, s.name]));
    const kind = (u) => (u.startsWith("you-") ? "you" : u.startsWith("bot-") ? "scripted bot" : u.startsWith("farm-") ? "click farm"
      : u.startsWith("ring-") ? "caption ring" : `uploaded (${u.split("-")[0].replace("_", " ")})`);
    summary.replaceChildren(
      h("div", { class: "stat-row" },
        h("div", { class: "stat" }, h("b", {}, String(Math.round(res.points_verified))), h("small", {}, "points verified")),
        h("div", { class: "stat" }, h("b", {}, String(Math.round(res.points_withheld))), h("small", {}, "points withheld for review")),
        h("div", { class: "stat" }, h("b", {}, rm(res.rm_total)), h("small", {}, `paid from a ${rm(poolRm)} pool`))),
      h("ul", { class: "goals" }, ...Object.entries(res.shelters).sort((a, b) => b[1] - a[1]).map(([id, v]) =>
        h("li", {}, h("span", {}, shelters[id] || id), h("span", { class: "amt" }, rm(v))))));
    table.replaceChildren(h("table", {},
      h("thead", {}, h("tr", {}, ...["Account", "Type", "Events", "Points", "Known-pattern", "Anomaly", "Status", "RM"].map((c) => h("th", {}, c)))),
      h("tbody", {}, ...res.rows.sort((a, b) => b.score - a.score).slice(0, 60).map((r) => h("tr", { class: r.flagged ? "flagged" : "" },
        h("td", {}, r.user_id.slice(0, 14)), h("td", {}, kind(r.user_id)), h("td", {}, String(r.n_events)),
        h("td", {}, String(Math.round(r.points_capped))), h("td", {}, r.p_gbm.toFixed(2)), h("td", {}, r.p_anomaly.toFixed(2)),
        h("td", {}, r.flagged ? "withheld" : "verified"), h("td", {}, rm(r.rm_paid)))))));
  }

  lab.append(h("h3", {}, "Fraud Lab: try to cheat"),
    h("p", { class: "meta" }, "Add attackers to today's log, then see who gets paid. Flagged accounts are withheld for human review, never silently paid."),
    h("div", { class: "row wrap" },
      h("button", { class: "btn", onclick: () => addAttack("bot") }, "+ Scripted bot"),
      h("button", { class: "btn", onclick: () => addAttack("farm") }, "+ Click farm (20 accounts)"),
      h("button", { class: "btn", onclick: () => addAttack("ring") }, "+ Caption ring (human-like)"),
      h("label", { class: "btn file" }, "Upload events CSV", csvInput),
      h("button", { class: "btn", onclick: async () => loadCsvText(await (await fetch("data/sample_events.csv")).text()) }, "Load sample CSV")),
    h("label", { class: "field inline" }, h("span", {}, "Sponsor pool today (RM)"),
      h("input", { type: "number", min: 0, value: poolRm, onchange: (e) => { poolRm = Number(e.target.value) || 0; runSettlement(); } })),
    h("button", { class: "btn primary", onclick: runSettlement }, "Run settlement"),
    summary, table,
    h("p", { class: "fine" }, "CSV columns: user_id, ts (unix seconds), action (view_pet | vote_duel | share_card | caption_written | referral_signup), pet_id, shelter_id, dwell_s, caption, device_id, ip, account_age_days."),
    h("button", { class: "btn small", onclick: () => {
      state.events = state.events.filter((e) => e.user_id.startsWith("you-")); state.save(); runSettlement();
    } }, "Remove simulated and uploaded events"));

  document.addEventListener("eventslogged", renderMine);
  document.addEventListener("tabshown", (e) => { if (e.detail === "points") { renderMine(); runSettlement(); } });
  renderMine(); renderDuel(); renderCaption();
}
