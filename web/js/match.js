// Mirror of pawsitive/matching.py: a per-donor online logistic regression over pet attributes.

export function petVector(pet) {
  const age = Number(pet.Age ?? 12);
  const g = age < 6 ? 0 : age < 24 ? 1 : age < 84 ? 2 : 3;
  const v = [1];
  v.push(Number(pet.Type) === 1 ? 1 : 0, Number(pet.Type) === 2 ? 1 : 0);
  for (let k = 0; k < 4; k++) v.push(g === k ? 1 : 0);
  for (const k of [1, 2, 3, 4]) v.push(Math.trunc(pet.MaturitySize ?? 2) === k ? 1 : 0);
  for (const k of [1, 2, 3]) v.push(Math.trunc(pet.FurLength ?? 1) === k ? 1 : 0);
  for (const k of [1, 2, 3]) v.push(Math.trunc(pet.Gender ?? 1) === k ? 1 : 0);
  for (let k = 1; k <= 7; k++) v.push(Math.trunc(pet.Color1 ?? 1) === k ? 1 : 0);
  for (const t of ["low", "medium", "high"]) v.push((pet.risk_tier ?? "medium") === t ? 1 : 0);
  return v;
}

const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
const sigmoid = (z) => 1 / (1 + Math.exp(-z));

export class OnlineMatcher {
  constructor({ lr = 0.5, l2 = 0.01, explore = 0.15 } = {}) {
    this.w = new Array(27).fill(0); // = N_DIM in matching.py
    Object.assign(this, { lr, l2, explore });
  }
  pLike(x) { return sigmoid(dot(this.w, x)); }
  update(x, liked) {
    const err = (liked ? 1 : 0) - this.pLike(x);
    this.w = this.w.map((w, i) => w + this.lr * err * x[i] - this.lr * this.l2 * w);
  }
  nextCard(pets, seen) {
    const unseen = pets.filter((p) => !seen.has(p.id));
    if (!unseen.length) return null;
    if (Math.random() < this.explore) return unseen[Math.floor(Math.random() * unseen.length)];
    return unseen.reduce((best, p) => (this.pLike(petVector(p)) > this.pLike(petVector(best)) ? p : best));
  }
  rank(pets) {
    const score = (p) => this.pLike(petVector(p)) * (0.6 + (0.4 * p.need_score) / 100);
    return [...pets].sort((a, b) => score(b) - score(a));
  }
  explain() {
    const names = ["bias", "dogs", "cats", "babies (<6m)", "young (6-24m)", "adults (2-7y)", "seniors (7y+)",
      "small", "medium", "large", "extra large", "short fur", "medium fur", "long fur",
      "males", "females", "groups", "black", "brown", "golden", "yellow", "cream", "gray", "white",
      "low-need", "medium-need", "high-need"];
    return this.w.map((w, i) => ({ name: names[i], w })).slice(1)
      .sort((a, b) => b.w - a.w).filter((x) => x.w > 0.15).slice(0, 3).map((x) => x.name);
  }
}
