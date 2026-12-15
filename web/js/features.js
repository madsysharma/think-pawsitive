// Mirror of pawsitive/features.py. Keep the two in lock-step: tests/test_parity.py checks them.

export const MIXED_BREED_ID = 307;
const TOKEN_RE = /[a-z0-9]{2,}/g;
const GENERIC_NAME_RE =
  /(no\s*name|unnamed|not\s*named|puppy|puppies|pup|kitten|kittens|kitty|kitties|dog|dogs|cat|cats|baby|babies|anak|\d)/;

export const LISTING_FIELDS = [
  "Type", "Name", "Age", "Breed1", "Breed2", "Gender", "Color1", "Color2", "Color3",
  "MaturitySize", "FurLength", "Vaccinated", "Dewormed", "Sterilized", "Health",
  "Quantity", "Fee", "State", "VideoAmt", "PhotoAmt", "Description", "RescuerListings",
];

const DEFAULTS = {
  Type: 1, Age: 3, Breed1: MIXED_BREED_ID, Breed2: 0, Gender: 1, Color1: 1, Color2: 0,
  Color3: 0, MaturitySize: 2, FurLength: 1, Vaccinated: 3, Dewormed: 3, Sterilized: 3,
  Health: 1, Quantity: 1, Fee: 0, State: 41326, VideoAmt: 0, PhotoAmt: 0, RescuerListings: 1,
};

export function num(listing, key) {
  const v = listing[key];
  const d = DEFAULTS[key] ?? 0;
  if (v === undefined || v === null || v === "") return d;
  const n = Number(v);
  return Number.isNaN(n) ? d : n;
}

export function text(listing, key) {
  const v = listing[key];
  if (v === undefined || v === null) return "";
  if (typeof v === "number" && Number.isNaN(v)) return "";
  return String(v);
}

export function tokenize(s) {
  return (s || "").toLowerCase().match(TOKEN_RE) || [];
}

const codePoints = (s) => [...s];
export const isGenericName = (nameLower) => GENERIC_NAME_RE.test(nameLower);

const CATEGORICAL_RULES = [
  ["Gender", [1, 2, 3], 1], ["MaturitySize", [0, 1, 2, 3, 4], 0], ["FurLength", [0, 1, 2, 3], 0],
  ["Vaccinated", [1, 2, 3], 3], ["Dewormed", [1, 2, 3], 3], ["Sterilized", [1, 2, 3], 3],
  ["Health", [1, 2, 3], 1],
];

export function cleanListing(raw) {
  const out = {};
  for (const k of LISTING_FIELDS) {
    if (k === "Name" || k === "Description") out[k] = codePoints(text(raw, k)).slice(0, 5000).join("");
    else out[k] = num(raw, k);
  }
  out.Type = out.Type === 2 ? 2 : 1;
  for (const [key, allowed, fallback] of CATEGORICAL_RULES) {
    if (!allowed.includes(out[key])) out[key] = fallback;
  }
  out.Age = Math.min(Math.max(out.Age, 0), 300);
  out.Quantity = Math.min(Math.max(out.Quantity, 1), 20);
  out.Fee = Math.min(Math.max(out.Fee, 0), 5000);
  out.PhotoAmt = Math.min(Math.max(out.PhotoAmt, 0), 30);
  out.VideoAmt = Math.min(Math.max(out.VideoAmt, 0), 10);
  out.RescuerListings = Math.min(Math.max(out.RescuerListings, 1), 1000);
  return out;
}

export class FeatureSpec {
  constructor(spec) {
    this.breedFreq = spec.breed_freq;
    this.vocab = spec.vocab;
    this.idf = spec.idf;
    this.tabFeatures = spec.tab_features;
    this.index = new Map(this.vocab.map((w, i) => [w, i]));
  }

  get nFeatures() { return this.tabFeatures.length + this.vocab.length; }

  tabular(l) {
    const b1 = Math.trunc(num(l, "Breed1"));
    const b2 = Math.trunc(num(l, "Breed2"));
    const isMixed = b1 === MIXED_BREED_ID || (b2 !== 0 && b2 !== b1) ? 1 : 0;
    const colors = ["Color1", "Color2", "Color3"].map((c) => num(l, c));
    const quantity = Math.max(1, num(l, "Quantity"));
    const fee = Math.max(0, num(l, "Fee"));
    const name = text(l, "Name").trim();
    const desc = text(l, "Description");
    let nChars = 0, letters = 0, uppers = 0, nonascii = 0;
    for (const ch of desc) {
      nChars += 1;
      const cp = ch.codePointAt(0);
      if (cp > 127) nonascii += 1;
      if (cp >= 65 && cp <= 90) { letters += 1; uppers += 1; }
      else if (cp >= 97 && cp <= 122) letters += 1;
    }
    const words = desc.split(/\s+/).filter((w) => w.length > 0);
    return [
      num(l, "Type") === 2 ? 1 : 0,
      num(l, "Age"),
      b1,
      b2,
      this.breedFreq[String(b1)] ?? 0,
      b2 ? (this.breedFreq[String(b2)] ?? 0) : 0,
      isMixed,
      isMixed === 0 && b1 !== MIXED_BREED_ID ? 1 : 0,
      num(l, "Gender"),
      colors[0], colors[1], colors[2],
      colors.filter((c) => c > 0).length,
      num(l, "MaturitySize"),
      num(l, "FurLength"),
      num(l, "Vaccinated"),
      num(l, "Dewormed"),
      num(l, "Sterilized"),
      num(l, "Health"),
      quantity,
      fee,
      fee / quantity,
      fee === 0 ? 1 : 0,
      num(l, "State"),
      num(l, "VideoAmt"),
      num(l, "PhotoAmt"),
      name ? 1 : 0,
      codePoints(name).length,
      !name || isGenericName(name.toLowerCase()) ? 1 : 0,
      nChars,
      words.length,
      nChars ? nonascii / nChars : 0,
      letters ? uppers / letters : 0,
      desc.split("!").length - 1,
      Math.max(1, num(l, "RescuerListings")),
    ];
  }

  textVector(s) {
    const vec = new Float64Array(this.vocab.length);
    const counts = new Map();
    for (const tok of tokenize(s)) {
      const j = this.index.get(tok);
      if (j !== undefined) counts.set(j, (counts.get(j) || 0) + 1);
    }
    let norm = 0;
    for (const [j, c] of counts) {
      vec[j] = (1 + Math.log(c)) * this.idf[j];
      norm += vec[j] * vec[j];
    }
    norm = Math.sqrt(norm);
    if (norm > 0) for (const [j] of counts) vec[j] /= norm;
    return vec;
  }

  transform(listings) {
    const F = this.nFeatures;
    const out = new Float32Array(listings.length * F);
    listings.forEach((l, r) => {
      const tab = this.tabular(l);
      for (let i = 0; i < tab.length; i++) out[r * F + i] = tab[i];
      if (this.vocab.length) {
        const tv = this.textVector(text(l, "Description"));
        for (let i = 0; i < tv.length; i++) out[r * F + tab.length + i] = tv[i];
      }
    });
    return out;
  }
}
