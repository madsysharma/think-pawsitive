// Page 2: Sponsor Match (for donors). Swipe a few pets; the matcher learns your taste in-browser
// and ranks pets you like by how much they need funding.
import { OnlineMatcher, petVector } from "./match.js";
import { $, ageText, avatarSvg, h, modal, rm, shareCard, toast } from "./ui.js";

export function logEvent(state, action, pet, extra = {}) {
  const ageDays = (Date.now() / 1000 - state.user.created_ts) / 86400;
  state.events.push({ user_id: state.user.user_id, ts: Date.now() / 1000, action, pet_id: pet?.id || "",
    shelter_id: pet?.shelter_id || "", dwell_s: extra.dwell_s ?? 8, caption: extra.caption || "",
    device_id: state.user.device_id, ip: "this-browser", account_age_days: Math.max(0, ageDays) });
  state.save();
  document.dispatchEvent(new CustomEvent("eventslogged"));
}

export function donate(state, pet, goal) {
  const amounts = [10, 30, 50, Math.round(goal?.amount_rm || 100)];
  modal(`Sponsor ${pet.Name}`, h("div", {},
    h("p", {}, goal ? `Goal: ${goal.title} (${rm(goal.amount_rm)}). ${goal.why}` : "Support this pet's care."),
    h("p", {}, `In production the payment link belongs to ${pet.shelter}: money goes straight to the shelter, Pawsitive never holds it.`),
    h("div", { class: "row" }, ...amounts.map((a) => h("button", { class: "btn primary", onclick: () => {
      state.pledges.push({ pet_id: pet.id, shelter_id: pet.shelter_id, amount_rm: a, goal_id: goal?.id || "", ts: Date.now() / 1000 });
      pet.raised_rm = Math.min(pet.goal_rm, (pet.raised_rm || 0) + a);
      state.save();
      document.dispatchEvent(new CustomEvent("pledged"));
      document.querySelector(".modal-wrap")?.remove();
      toast(`Thank you! ${rm(a)} pledged to ${pet.Name} (demo, no payment taken)`);
    } }, rm(a)))),
    h("p", { class: "fine" }, "Demo mode: no payment is taken.")));
}

export async function sharePet(state, pet) {
  const goal = pet.funding_goals?.find((g) => g.id !== "stay") || pet.funding_goals?.[0];
  const png = await shareCard(pet, goal);
  logEvent(state, "share_card", pet);
  modal(`Share ${pet.Name}`, h("div", {},
    h("img", { src: png, class: "share-preview", alt: `Share card for ${pet.Name}` }),
    h("p", {}, "Post it anywhere. Each verified share earns 5 Paw Points, which the sponsor turns into money for this pet's shelter."),
    h("a", { class: "btn primary", href: png, download: `${pet.Name}_card.png` }, "Download card")),
    [{ label: "Close" }]);
}

export function initMatch({ state, catalog }) {
  const root = $("#match");
  const matcher = new OnlineMatcher();
  const seen = new Set();
  let current = null, shownAt = 0;

  const deck = h("div", { class: "deck" });
  const side = h("div", { class: "card matches" });
  root.append(
    h("div", { class: "page-head" }, h("h2", {}, "Sponsor Match"),
      h("p", {}, "For donors. Tap Sponsor or Skip on a few pets. Pawsitive learns what you like in your browser, then lists the pets you'd love who need help most.")),
    h("div", { class: "two-col match-layout" }, deck, side));

  function petCard(p) {
    const pctRaised = p.goal_rm ? Math.min(100, (100 * (p.raised_rm || 0)) / p.goal_rm) : 0;
    return h("article", { class: "card pet" },
      h("div", { class: "pet-top" },
        h("div", { class: "avatar", html: avatarSvg(p, 120) }),
        h("div", {},
          h("h3", {}, p.Name, " ", h("span", { class: `badge small ${p.risk_tier}` }, `${p.risk_tier} need`)),
          h("p", { class: "meta" }, `${p.breed} · ${ageText(p.Age)} · ${p.shelter}, ${p.state}`),
          h("p", { class: "meta" }, `Expected wait ≈ ${Math.round(p.expected_days)} days`))),
      h("p", {}, p.Description),
      h("div", { class: "progress", title: `${rm(p.raised_rm || 0)} of ${rm(p.goal_rm)}` }, h("i", { style: `width:${pctRaised}%` })),
      h("p", { class: "meta" }, `${rm(p.raised_rm || 0)} raised of ${rm(p.goal_rm)} · `,
        (p.funding_goals || []).map((g) => g.title).join(", ")));
  }

  function next() {
    current = matcher.nextCard(catalog.pets, seen);
    if (!current) {
      deck.replaceChildren(h("div", { class: "card empty" }, h("h3", {}, "You've seen every pet"),
        h("p", {}, "Your matches are on the right."),
        h("button", { class: "btn", onclick: () => { seen.clear(); next(); } }, "Start over")));
      return;
    }
    shownAt = Date.now();
    deck.replaceChildren(petCard(current),
      h("div", { class: "row swipe" },
        h("button", { class: "btn big", onclick: () => answer(false) }, "Skip"),
        h("button", { class: "btn big", onclick: () => sharePet(state, current) }, "Share"),
        h("button", { class: "btn primary big", onclick: () => answer(true) }, "Sponsor ♥")));
  }

  function answer(liked) {
    matcher.update(petVector(current), liked);
    logEvent(state, "view_pet", current, { dwell_s: (Date.now() - shownAt) / 1000 });
    seen.add(current.id);
    if (liked) donate(state, current, current.funding_goals?.find((g) => g.id !== "stay") || current.funding_goals?.[0]);
    next();
    renderSide();
  }

  function renderSide() {
    const ranked = matcher.rank(catalog.pets.filter((p) => !seen.has(p.id) && p !== current)).slice(0, 5);
    const why = matcher.explain();
    side.replaceChildren(h("h3", {}, "Your top matches"),
      h("p", { class: "meta" }, seen.size < 3 ? "Answer a few more cards to personalise this list."
        : why.length ? `You seem to like: ${why.join(", ")}.` : "Still learning your taste."),
      h("ol", { class: "match-list" }, ...ranked.map((p) => h("li", {},
        h("span", { class: "avatar sm", html: avatarSvg(p, 44) }),
        h("div", {}, h("b", {}, p.Name), h("small", {}, `${p.breed} · need ${Math.round(p.need_score)}/100`)),
        h("button", { class: "btn small", onclick: () => donate(state, p, p.funding_goals?.find((g) => g.id !== "stay") || p.funding_goals?.[0]) }, "Fund")))),
      h("p", { class: "fine" }, "Ranking = how likely you are to like the pet × how much it needs funding. Your swipes stay in this browser."));
  }

  document.addEventListener("catalogchanged", () => { renderSide(); next(); });
  document.addEventListener("pledged", renderSide);
  renderSide();
  next();
}
