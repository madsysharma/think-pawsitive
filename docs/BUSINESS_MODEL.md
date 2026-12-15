# Business model: who pays, how money flows, what it costs

## Principles

- **Think Pawsitive never holds donors' money.** Every payment goes to the recipient's own account, which removes custody risk and the regulatory burden of a payments business.
- **Every model is tied to a ringgit.** Each one either reduces cost (shorter stays), raises money (donations, sponsor points, Boost Packs) or protects money (the abuse filter).

## Who pays, for what

| Payer | Pays for | Goes to | How |
|---|---|---|---|
| **Donors** | a specific pet's goal (vaccination, spay/neuter, days of care) | that pet's shelter or rescuer | the shelter's own payment link (FPX through toyyibPay, Billplz or similar) |
| **Sponsors** (brands' CSR or marketing budgets) | verified engagement: shares, votes and intro lines on shelter pets | shelters, in proportion to verified points earned on their pets | direct transfer against Think Pawsitive's monthly settlement statement |
| **Rescuers** (optional) | Boost Pack: drafted description, share card, goal page (pay what you can, RM5–20) | a community vet fund run by PetFinder.my and granted to shelters | FPX to the fund's account |

**Why sponsors would pay.**

- They get reach among pet lovers that can be audited, because every point is bot-checked and reported per shelter.
- They get a transparent CSR story to tell.
- They set a fixed monthly pool, so their cost is capped however popular the programme becomes.

## Money flow for Paw Points

1. A user acts: shares a card, votes or writes an intro line. The browser reports the event.
2. Each night the server builds one feature row per user-day, scores it, withholds flagged rows for review and caps verified points at 150 per user per day.
3. Verified points × RM0.02 gives the amount owed. If it exceeds the sponsor's pool, every payout scales down pro rata.
4. Each user's share is attributed to the shelters whose pets they engaged with.
5. The statement lists RM per shelter. The sponsor pays the shelters, and the statement is published on the Impact page.

## Unit economics (per 1,000 monthly active users)

Costs were built bottom-up from published prices, checked in December 2026:

| Item | Assumption | Monthly cost |
|---|---|---|
| Static hosting (site, ONNX models, WebAssembly runtime) | Cloudflare Pages (static requests free and unlimited) or GitHub Pages | RM0 |
| Inference | runs on visitors' devices | RM0 |
| Event API | about 12 requests per user per month; Cloudflare Workers free tier allows 100,000 requests per day | RM0 up to about 200,000 users |
| Event API at 1 million users | Workers paid plan: USD 5 including 10 million requests, then USD 0.30 per million (USD 1 = RM4.2, an assumption) | RM23.52 in total, RM0.024 per 1,000 users |
| Payment fees | RM1 per FPX transaction through toyyibPay, paid out of each gift | about 4% of a RM25 gift |
| Human review | flag rate 0.29% of honest user-days plus attackers, about 1 minute each | roughly 10–60 volunteer minutes |

The review time comes from this estimate: 1,000 users × 25% earning points × about 10 active days = 2,500 user-days a month. At 0.29% honest flags that is about 7 reviews, plus however many attacker user-days are flagged. A farm of 20 accounts adds 20 per day, but they can be reviewed as one batch.

**Funds reaching shelters.** These come from a Monte Carlo with 20,000 draws over triangular ranges (low / most likely / high), given in RM per month per 1,000 users. The ranges are **assumptions**:

- donors per month: 0.5% / 1.5% / 4% of users;
- average gift: RM10 / RM25 / RM80;
- users earning points: 10% / 25% / 45%, with 40 / 120 / 300 verified points each;
- users who are rescuers: 3% / 8% / 15%; of those, 3% / 10% / 25% buy a Boost Pack at RM5 / RM10 / RM20.

| Stream | p5 | p50 | p95 |
|---|---|---|---|
| Donations (after the RM1 fee) | RM235 | RM658 | RM1,578 |
| Sponsor points | RM324 | RM760 | RM1,530 |
| Boost Packs (after fees) | RM37 | RM102 | RM248 |
| **Total** | **RM888** | **RM1,614** | **RM2,729** |
| **Total without any sponsor** | **RM337** | **RM777** | **RM1,704** |

**Margin.** Even in the pessimistic case with no sponsor, funds exceed infrastructure cost by more than 10,000 times. So the business question is not cost but **adoption by users**, and the live demo and the A/B plan in the model card are built to measure that.

**Indirect savings.** These are not counted above. Across 2,000 real listings, the Listing Doctor's free fixes are associated with about 3.8 fewer expected care-days per listing (about RM33 at the assumed daily care cost). That comes to roughly RM33,000 per 1,000 listings that adopt the fixes. It is an association to be confirmed by A/B test.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| No sponsor signs up | The product still works on donations and Boost Packs (no-sponsor p5 is RM337 per 1,000 users a month) |
| Point fraud | Layered filter, daily cap, fixed sponsor pool, pro-rata scaling, human review of withheld points |
| Donor fatigue from "need" messaging | Matching shows pets donors like first; need is a tie-breaker weight (0.4), not the whole ranking |
| Model drift | Retrain monthly on new listings; the Impact page shows the current validation metrics |
| Payment provider fees change | Gateway is pluggable: any FPX provider with payment links works |

## Sources (checked December 2026)

- Cloudflare Workers pricing: developers.cloudflare.com/workers/platform/pricing (free plan 100,000 requests per day; paid plan USD 5 per month including 10 million requests, then USD 0.30 per million; static asset requests free and unlimited).
- Hugging Face Spaces: huggingface.co/docs/hub/spaces-overview (static Spaces are free; Docker and Gradio Spaces on compute now need a paid plan, which is why Think Pawsitive is static-first).
- toyyibPay fees: RM1 per FPX transaction (toyyibPay pricing as reported by merchants and integrators, e.g. EasyStore's guide; check toyyibpay.com/pricing before launch).
- SPCA Selangor low-cost clinic prices: spca.org.my (spay/neuter RM120 for cats, RM180 for dogs; vaccination RM50; deworming RM5).
- Daily care cost (RM6 per dog, RM4 per cat): **assumption**; shelters set their own in `pawsitive/config.py`.
