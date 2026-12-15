// Page 4: Impact & transparency: where money goes, what the models achieve, what it costs.
import { $, h, pct, rm } from "./ui.js";

export function initImpact({ state, catalog, metrics }) {
  const root = $("#impact");
  const L = metrics.listing, F = metrics.fraud, M = metrics.matching, E = metrics.economics;
  const session = h("div", { class: "card" });

  const flow = h("div", { class: "card" }, h("h3", {}, "Where the money goes"),
    h("div", { class: "flow" },
      h("div", { class: "node" }, h("b", {}, "Donors"), h("small", {}, "Sponsor a pet's goal")),
      h("div", { class: "arrow" }, "shelter's own FPX link →"),
      h("div", { class: "node dest" }, h("b", {}, "Shelters & rescuers"), h("small", {}, "receive 100% minus the RM1 FPX fee")),
      h("div", { class: "node" }, h("b", {}, "Sponsors"), h("small", {}, "brands' CSR budget")),
      h("div", { class: "arrow" }, "monthly statement of verified points →"),
      h("div", { class: "node dest" }, h("b", {}, "Shelters"), h("small", {}, "paid directly by the sponsor")),
      h("div", { class: "node" }, h("b", {}, "Rescuers"), h("small", {}, "buy a Boost Pack (pay what you can)")),
      h("div", { class: "arrow" }, "→"),
      h("div", { class: "node dest" }, h("b", {}, "Community vet fund"), h("small", {}, "run by PetFinder.my, granted to shelters"))),
    h("p", { class: "fine" }, "Pawsitive never holds donors' money: every payment goes to the recipient's own account."));

  const tr = (cells, head = false) => h("tr", {}, ...cells.map((c) => h(head ? "th" : "td", {}, c)));
  const s = L.shipped;
  const ab = L.ablations;
  const listing = h("div", { class: "card" }, h("h3", {}, "Adoption-speed model (real PetFinder.my data)"),
    h("p", { class: "meta" }, `${L.n_rows.toLocaleString()} listings from ${L.n_rescuers.toLocaleString()} rescuers. 5-fold cross-validation grouped by rescuer: every score is on rescuers the model never saw.`),
    h("table", {}, h("thead", {}, tr(["Variant", "QWK", "Long-stay AUC", "Log loss"], true)),
      h("tbody", {},
        tr(["Shipped: listing fields + rescuer volume", s.qwk.toFixed(3), s.long_stay_auc.toFixed(3), s.multi_logloss.toFixed(3)]),
        tr(["Without rescuer volume", ab.without_rescuer_listings.qwk.toFixed(3), ab.without_rescuer_listings.long_stay_auc.toFixed(3), ab.without_rescuer_listings.multi_logloss.toFixed(3)]),
        tr(["+ 1,500 description words", ab.plus_tfidf_1500_words.qwk.toFixed(3), ab.plus_tfidf_1500_words.long_stay_auc.toFixed(3), ab.plus_tfidf_1500_words.multi_logloss.toFixed(3)]),
        tr(["Leaky random split (not used)", ab.leaky_random_kfold_same_features.qwk.toFixed(3), ab.leaky_random_kfold_same_features.long_stay_auc.toFixed(3), ab.leaky_random_kfold_same_features.multi_logloss.toFixed(3)]))),
    h("p", { class: "fine" }, `Calibration error for the long-stay probability: ${s.long_stay_ece.toFixed(3)}. Predicting the class mix alone gives log loss ${s.prior_logloss.toFixed(3)}.`));

  const fr = F.test_all_families, fa = F.after_one_review_cycle;
  const fraud = h("div", { class: "card" }, h("h3", {}, "Paw Points abuse filter (simulated attacks)"),
    h("table", {}, h("tbody", {},
      tr(["Known attacks caught (bots, click farms)", pct(F.test_seen_families_only.fraud_user_days_caught, 1)]),
      tr(["New attack never seen in training", `${pct(fr.per_family_flag_rate.point_farmer)} → ${pct(fa.per_family_flag_rate.point_farmer)} after one review cycle`]),
      tr(["Honest user-days held for review", pct(fa.honest_user_days_flagged, 2)]),
      tr(["Sponsor money reaching fraud", `${pct(fr.share_of_unfiltered_payout_to_fraud)} with no filter → ${pct(fr.share_of_filtered_payout_to_fraud)} filtered → ${pct(fa.share_of_filtered_payout_to_fraud, 1)} after one review cycle`]))),
    h("p", { class: "fine" }, "No labelled abuse data exists for PetFinder.my, so these figures come from a simulator. Production retrains on reviewed cases."));

  const by = M.by_policy;
  const matching = h("div", { class: "card" }, h("h3", {}, "Sponsor Match (simulated donors)"),
    h("table", {}, h("thead", {}, tr(["Policy", "Liked while swiping", "Need-weighted value of top 5"], true)),
      h("tbody", {}, ...["pawsitive", "need_only", "random"].map((k) => tr([
        { pawsitive: "Pawsitive (learns + need)", need_only: "Neediest first", random: "Random" }[k],
        pct(by[k].like_rate_during_swipes), by[k].top5_need_weighted_value.toFixed(1)])))));

  const fund = E.funds_per_1k_mau_rm;
  const econ = h("div", { class: "card" }, h("h3", {}, "Cost vs. funds per 1,000 monthly users"),
    h("table", {}, h("thead", {}, tr(["Stream (RM / month)", "Pessimistic (p5)", "Typical (p50)", "Optimistic (p95)"], true)),
      h("tbody", {}, ...[["Donations (after RM1 FPX fee)", "donations_net_rm"], ["Sponsor points", "sponsor_points_rm"],
        ["Boost Packs", "boost_pack_net_rm"], ["Total", "total_rm"], ["Total without any sponsor", "total_without_sponsor_rm"]]
        .map(([lab, k]) => tr([lab, rm(fund[k].p5), rm(fund[k].p50), rm(fund[k].p95)])))),
    h("table", {}, h("thead", {}, tr(["Monthly users", "Server tier", "Infra cost (RM / month)"], true)),
      h("tbody", {}, ...E.infra_cost_by_scale.map((c) => tr([c.mau.toLocaleString(), c.workers_tier, rm(c.infra_rm)])))),
    h("p", { class: "fine" }, "Inference runs on visitors' devices and the site is static, so hosting is free up to about 200k monthly users. Fund figures are assumption ranges, not measurements: see docs/BUSINESS_MODEL.md."));

  function renderSession() {
    const total = state.pledges.reduce((a, p) => a + p.amount_rm, 0);
    const byShelter = {};
    for (const p of state.pledges) byShelter[p.shelter_id] = (byShelter[p.shelter_id] || 0) + p.amount_rm;
    const names = Object.fromEntries(catalog.shelters.map((x) => [x.id, x.name]));
    session.replaceChildren(h("h3", {}, "This browser's demo ledger"),
      h("div", { class: "stat-row" },
        h("div", { class: "stat" }, h("b", {}, rm(total)), h("small", {}, `${state.pledges.length} pledge${state.pledges.length === 1 ? "" : "s"}`)),
        h("div", { class: "stat" }, h("b", {}, rm(state.boosts.reduce((a, b) => a + b.amount_rm, 0))), h("small", {}, "Boost Packs")),
        h("div", { class: "stat" }, h("b", {}, String(state.events.filter((e) => e.user_id === state.user.user_id).length)), h("small", {}, "your actions"))),
      h("ul", { class: "goals" }, ...Object.entries(byShelter).map(([id, v]) => h("li", {}, h("span", {}, names[id] || id), h("span", { class: "amt" }, rm(v))))));
  }

  root.append(h("div", { class: "page-head" }, h("h2", {}, "Impact & transparency"),
    h("p", {}, "How money moves, how well each model works, and what it costs to run.")),
    flow, h("div", { class: "two-col" }, h("div", {}, session, listing, matching), h("div", {}, fraud, econ)));
  document.addEventListener("tabshown", (e) => { if (e.detail === "impact") renderSession(); });
  renderSession();
}
