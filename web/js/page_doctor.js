// Page 1: Listing Doctor (for rescuers). Free diagnosis + Boost Pack (pay-what-you-can).
import { diagnose } from "./doctor.js";
import { $, checkPhoto, h, modal, rm, shareCard, toast } from "./ui.js";

const EXAMPLES = {
  adultDog: { Type: 1, Name: "puppy", Age: 30, Breed1: 307, Breed2: 0, Gender: 2, Color1: 1, Color2: 7, Color3: 0,
    MaturitySize: 2, FurLength: 1, Vaccinated: 1, Dewormed: 1, Sterilized: 2, Health: 1, Quantity: 1, Fee: 150,
    State: 41326, VideoAmt: 0, PhotoAmt: 1, RescuerListings: 1,
    Description: "FOUND THIS DOG NEAR MY HOUSE. VERY GOOD. PLEASE ADOPT" },
  kitten: { Type: 2, Name: "Luna", Age: 2, Breed1: 266, Breed2: 0, Gender: 2, Color1: 6, Color2: 7, Color3: 0,
    MaturitySize: 1, FurLength: 1, Vaccinated: 2, Dewormed: 1, Sterilized: 2, Health: 1, Quantity: 1, Fee: 0,
    State: 41401, VideoAmt: 0, PhotoAmt: 3, RescuerListings: 4,
    Description: "Luna is a playful kitten who loves to chase string and cuddle at night. Litter trained." },
};

const SELECTS = {
  Gender: [[1, "Male"], [2, "Female"], [3, "Group (mixed)"]],
  MaturitySize: [[1, "Small"], [2, "Medium"], [3, "Large"], [4, "Extra large"], [0, "Not sure"]],
  FurLength: [[1, "Short"], [2, "Medium"], [3, "Long"], [0, "Not sure"]],
  Vaccinated: [[1, "Yes"], [2, "No"], [3, "Not sure"]],
  Dewormed: [[1, "Yes"], [2, "No"], [3, "Not sure"]],
  Sterilized: [[1, "Yes"], [2, "No"], [3, "Not sure"]],
  Health: [[1, "Healthy"], [2, "Minor injury"], [3, "Serious injury"]],
};
const COLORS = [[1, "Black"], [2, "Brown"], [3, "Golden"], [4, "Yellow"], [5, "Cream"], [6, "Gray"], [7, "White"]];
const STATES = [[41326, "Selangor"], [41401, "Kuala Lumpur"], [41327, "Pulau Pinang"], [41336, "Johor"],
  [41330, "Perak"], [41332, "Negeri Sembilan"], [41324, "Melaka"], [41325, "Kedah"], [41335, "Pahang"],
  [41361, "Terengganu"], [41345, "Sabah"], [41367, "Kelantan"], [41342, "Sarawak"], [41415, "Labuan"], [41380, "Perlis"]];

function select(name, options, value) {
  return h("select", { name, id: `f-${name}` }, ...options.map(([v, t]) => h("option", { value: v, selected: Number(v) === Number(value) }, t)));
}
function field(label, control, hint) {
  return h("label", { class: "field" }, h("span", {}, label), control, hint ? h("small", {}, hint) : null);
}

export function initDoctor({ state, models, catalog }) {
  const root = $("#doctor");
  let breeds = [];
  let photos = [];
  let lastReport = null, lastListing = null;

  const form = h("form", { class: "card form", id: "listing-form", onsubmit: (e) => { e.preventDefault(); run(); } });
  const results = h("div", { class: "results", id: "doctor-results", "aria-live": "polite" },
    h("div", { class: "card empty" }, h("h3", {}, "Your report appears here"),
      h("p", {}, "Fill in the listing (or try an example) and press Diagnose. The model runs in your browser: nothing you type or upload leaves this device.")));

  root.append(
    h("div", { class: "page-head" },
      h("h2", {}, "Listing Doctor"),
      h("p", {}, "For rescuers. See how long a listing is likely to wait for adoption, which free fixes help most, and which care costs donors can sponsor.")),
    h("div", { class: "two-col" }, form, results));

  function breedOptions(type, selected) {
    const list = breeds.filter((b) => b.type === Number(type));
    return list.map((b) => [b.id, b.name]).concat([[307, "Mixed Breed"]]).filter((v, i, a) => a.findIndex((x) => x[0] === v[0]) === i)
      .map(([v, t]) => h("option", { value: v, selected: Number(v) === Number(selected) }, t));
  }

  function buildForm(v) {
    form.replaceChildren(
      h("div", { class: "examples" }, h("span", {}, "Try an example:"),
        h("button", { type: "button", class: "chip", onclick: () => buildForm(EXAMPLES.adultDog) }, "Overlooked adult dog"),
        h("button", { type: "button", class: "chip", onclick: () => buildForm(EXAMPLES.kitten) }, "Kitten")),
      h("div", { class: "grid" },
        field("Pet type", select("Type", [[1, "Dog"], [2, "Cat"]], v.Type)),
        field("Name", h("input", { name: "Name", value: v.Name, placeholder: "e.g. Mochi" })),
        field("Age (months)", h("input", { name: "Age", type: "number", min: 0, max: 300, value: v.Age })),
        field("Gender", select("Gender", SELECTS.Gender, v.Gender)),
        field("Main breed", h("select", { name: "Breed1", id: "f-Breed1" }, ...breedOptions(v.Type, v.Breed1))),
        field("Main colour", select("Color1", COLORS, v.Color1)),
        field("Second colour", select("Color2", [[0, "None"], ...COLORS], v.Color2)),
        field("Size when grown", select("MaturitySize", SELECTS.MaturitySize, v.MaturitySize)),
        field("Fur length", select("FurLength", SELECTS.FurLength, v.FurLength)),
        field("Vaccinated", select("Vaccinated", SELECTS.Vaccinated, v.Vaccinated)),
        field("Dewormed", select("Dewormed", SELECTS.Dewormed, v.Dewormed)),
        field("Spayed / neutered", select("Sterilized", SELECTS.Sterilized, v.Sterilized)),
        field("Health", select("Health", SELECTS.Health, v.Health)),
        field("Pets in this listing", h("input", { name: "Quantity", type: "number", min: 1, max: 20, value: v.Quantity })),
        field("Adoption fee (RM)", h("input", { name: "Fee", type: "number", min: 0, max: 5000, value: v.Fee })),
        field("State", select("State", STATES, v.State)),
        field("Photos in listing", h("input", { name: "PhotoAmt", type: "number", min: 0, max: 30, value: v.PhotoAmt })),
        field("Videos in listing", h("input", { name: "VideoAmt", type: "number", min: 0, max: 10, value: v.VideoAmt })),
        field("Pets you've listed so far", h("input", { name: "RescuerListings", type: "number", min: 1, max: 1000, value: v.RescuerListings }),
          "Including this one. Shelters list many; first-time rescuers list one.")),
      field("Description", h("textarea", { name: "Description", rows: 5, placeholder: "Personality, habits, health, how to contact you…" }, v.Description)),
      field("Photos (optional): checked for quality and used on your share card",
        h("input", { type: "file", accept: "image/*", multiple: true, id: "photo-input", onchange: onPhotos })),
      h("div", { id: "photo-report" }),
      h("button", { class: "btn primary big", type: "submit" }, "Diagnose listing"));
    $("#f-Type", form).addEventListener("change", (e) => {
      const def = Number(e.target.value) === 2 ? 266 : 307;
      $("#f-Breed1", form).replaceChildren(...breedOptions(e.target.value, def));
    });
  }

  async function onPhotos(e) {
    const files = [...e.target.files].slice(0, 10);
    photos = [];
    for (const f of files) { try { photos.push(await checkPhoto(f)); } catch { /* unreadable image */ } }
    const box = $("#photo-report", form);
    box.replaceChildren(h("div", { class: "photo-grid" }, ...photos.map((p) =>
      h("figure", { class: p.ok ? "ok" : "warn" }, h("img", { src: p.thumb, alt: p.name }),
        h("figcaption", {}, p.ok ? "Looks good" : p.tips.join("; "))))));
    const n = form.elements.PhotoAmt;
    if (Number(n.value) < photos.length) n.value = photos.length;
  }

  function readForm() {
    const fd = new FormData(form);
    const o = Object.fromEntries(fd.entries());
    for (const k of Object.keys(o)) if (!["Name", "Description"].includes(k)) o[k] = Number(o[k]);
    o.Breed2 = 0; o.Color3 = 0;
    return o;
  }

  async function run() {
    const listing = readForm();
    results.replaceChildren(h("div", { class: "card" }, "Running the model in your browser…"));
    const r = await diagnose(listing, (b) => models.predictProba(b), models.cfg);
    lastReport = r; lastListing = listing;
    render(r, listing);
  }

  function render(r, listing) {
    const cls = r.probabilities;
    const bars = h("div", { class: "probs" }, ...models.cfg.class_labels.map((lab, k) =>
      h("div", { class: `prob ${k === r.predicted_class ? "on" : ""}` },
        h("span", {}, lab), h("div", { class: "bar" }, h("i", { style: `width:${(100 * cls[k]).toFixed(1)}%` })),
        h("b", {}, `${Math.round(100 * cls[k])}%`))));
    const tierText = { low: "Low risk", medium: "Medium risk", high: "High risk" }[r.risk_tier];
    const head = h("div", { class: "card verdict" },
      h("div", { class: "verdict-top" },
        h("div", {}, h("small", {}, "Most likely wait"), h("h3", {}, r.predicted_label),
          h("p", {}, `About ${Math.round(r.expected_days)} days expected · ${Math.round(100 * r.p_long_stay)}% chance of no adoption within 100 days`)),
        h("div", { class: `badge ${r.risk_tier}` }, tierText,
          h("small", {}, `riskier than ${Math.round(r.p_long_stay_percentile)}% of listings`))),
      bars);

    const fixes = h("div", { class: "card" }, h("h3", {}, "Free fixes, ranked"),
      r.suggestions.length ? h("ol", { class: "fixes" }, ...r.suggestions.map((s) =>
        h("li", { class: s.tradeoff ? "tradeoff" : "" },
          h("div", {}, h("b", {}, s.title), h("p", {}, s.detail)),
          h("div", { class: "delta" },
            h("span", { class: "down" }, `${s.delta_p_long_stay_pts} pts risk`),
            h("small", {}, `${Math.abs(s.delta_expected_days)} fewer days ≈ ${rm(s.care_cost_saved_rm)} of care`)))))
        : h("p", {}, "This listing already does the basics well. Keep photos fresh and reply to enquiries quickly."),
      r.combined ? h("p", { class: "combined" },
        `All fixes together: risk ${Math.round(100 * r.p_long_stay)}% → ${Math.round(100 * r.combined.p_long_stay)}%, `,
        `about ${Math.max(0, Math.round(r.expected_days - r.combined.expected_days))} fewer days in care.`) : null,
      h("p", { class: "fine" }, r.disclaimer));

    const goals = h("div", { class: "card" }, h("h3", {}, "Care donors can sponsor"),
      h("ul", { class: "goals" }, ...r.funding_goals.map((g) =>
        h("li", {}, h("div", {}, h("b", {}, g.title), h("small", {}, g.why)), h("span", { class: "amt" }, rm(g.amount_rm))))),
      h("p", { class: "total" }, `Total: ${rm(r.funding_total_rm)} · need score ${Math.round(r.need_score)}/100`),
      h("button", { class: "btn", onclick: () => publish(r, listing) }, "Publish to Sponsor Match (demo)"));

    const boost = h("div", { class: "card boost" },
      h("h3", {}, "Boost Pack: pay what you can"),
      h("p", {}, "Unlocks the drafted description, a share card with your own photo, and a goal page for donors. Every ringgit goes to the community vet fund."),
      h("div", { class: "row" }, ...[5, 10, 20].map((amt) =>
        h("button", { class: "btn primary", onclick: () => buyBoost(amt) }, rm(amt)))),
      h("div", { id: "boost-out" }));
    results.replaceChildren(head, fixes, goals, boost);
  }

  function petFromListing(r, listing) {
    return {
      id: `mine-${Date.now()}`, Name: listing.Name || "Unnamed", Type: listing.Type, Age: listing.Age,
      Gender: listing.Gender, MaturitySize: listing.MaturitySize, FurLength: listing.FurLength,
      Color1: listing.Color1, Breed1: listing.Breed1, Description: r.combined?.description || listing.Description,
      breed: $("#f-Breed1 option:checked", form)?.textContent || "", shelter_id: "you", shelter: "Your listing",
      state: $("#f-State option:checked", form)?.textContent || "", p_long_stay: r.p_long_stay,
      expected_days: r.expected_days, risk_tier: r.risk_tier, need_score: r.need_score,
      funding_goals: r.funding_goals, raised_rm: 0, goal_rm: r.funding_total_rm,
    };
  }

  function publish(r, listing) {
    catalog.pets.unshift(petFromListing(r, listing));
    document.dispatchEvent(new CustomEvent("catalogchanged"));
    toast("Added to the Sponsor Match feed in this browser");
  }

  function buyBoost(amount) {
    modal("Boost Pack (demo)", h("div", {},
      h("p", {}, `In production this opens a ${rm(amount)} FPX payment (toyyibPay, RM1 fee) that goes straight to the community vet fund. `),
      h("p", { class: "fine" }, "Demo mode: no payment is taken.")), [
      { label: "Cancel" },
      { label: "Unlock (demo)", primary: true, onClick: () => { state.boosts.push({ amount_rm: amount, ts: Date.now() / 1000 }); state.save(); unlock(); } },
    ]);
  }

  async function unlock() {
    const out = $("#boost-out", results);
    const pet = petFromListing(lastReport, lastListing);
    const goal = lastReport.funding_goals.find((g) => g.id !== "stay") || lastReport.funding_goals[0];
    const big = photos[0]?.card || photos[0]?.thumb || null;
    const png = await shareCard(pet, goal, big);
    const draft = lastReport.combined?.description || lastListing.Description;
    out.replaceChildren(
      h("h4", {}, "Drafted description"),
      h("textarea", { rows: 4, readonly: true }, draft),
      h("button", { class: "btn", onclick: () => { navigator.clipboard?.writeText(draft); toast("Copied"); } }, "Copy text"),
      h("h4", {}, "Share card"),
      h("img", { src: png, alt: "Share card", class: "share-preview" }),
      h("a", { class: "btn primary", href: png, download: `${(pet.Name || "pet").replace(/[^a-z0-9]+/gi, "_")}_card.png` }, "Download card"));
    toast("Boost Pack unlocked (demo)");
  }

  fetch("data/breeds.json").then((r) => r.json()).then((b) => { breeds = b; buildForm(EXAMPLES.adultDog); });
}
