# 06 — Gartally Application Pitch & Interview Talking Points

Dokumen ini disiapkan khusus untuk melamar posisi **Remote Algorithm Engineer — Gartally** (WhatsApp-first garage management & auto-parts marketplace in Qatar & GCC).

---

## 1. Short Cold Email / Application Cover Note (English)

**Subject:** Algorithm Engineer Application — Built a Working Garage & Auto-Parts Ranking Prototype for Gartally

Hi [Founder / Hiring Team Name],

I came across Gartally's opening for a Remote Algorithm Engineer and loved the problem you're solving — building a WhatsApp-first matching and parts-ranking engine for garages, suppliers, and scrap warehouses across Qatar and the GCC.

Rather than just sending a resume, I built a working **Python + SQL prototype** tailored to Gartally's exact marketplace dynamics (**AutoRank GCC**):

- **Garage Matching Engine:** Scores repair requests by distance (Haversine), price fit, vehicle specialty, slot availability, Bayesian-smoothed ratings (to solve cold-start fairly for new garages), and WhatsApp response speed.
- **Parts Priority Allocator:** Resolves multi-garage contention for scarce parts using plan tier, response time, completion rate, distance, and stock confidence — with timed hold windows so high-performing garages win fast without starving smaller workshops.
- **Supplier & Scrap Quote Ranker + Anti-Gaming:** Ranks OEM, aftermarket, and scrap quotes by price, delivery ETA, warranty, and reliability while automatically flagging/penalizing fake lowball quotes (<45% of market median), duplicate spam listings, and high-ghosting accounts.
- **Demand Radar (SQL):** Forecasts 7-day spare-part hotspots by zone (e.g., Doha Industrial Area, Lusail, Al Wakrah) from RFQ and job card velocity.
- **Rule-Based v1 → ML-Assisted v2 A/B Simulator:** Shows how to start with transparent, founder-auditable rule weights and smoothly evolve into a learned logistic scorer as booking data grows — with plain-English explanations for every ranking decision.

**GitHub Repo:** `[LINK_REPO_GITHUB_KAMU]`  
**Live Demo / Walkthrough:** `[LINK_DEMO_ATAU_LOOM_2_MENIT]`

I'd love to walk you through how I'd adapt this architecture to Gartally's live WhatsApp data and marketplace KPIs. Are you open to a quick 15-minute chat this week?

Best regards,  
**Muhammad Yusron Abdillah**  
Portfolio: `[LINK_PORTFOLIO_KAMU]` | GitHub: `[LINK_GITHUB_KAMU]`

---

## 2. Short LinkedIn / WhatsApp DM Version (Under 90 Words)

> Hi [Name]! Saw Gartally is hiring a Remote Algorithm Engineer for your garage & parts marketplace in Qatar/GCC.
>
> Because ranking marketplaces is all about balancing conversion, fairness, and anti-gaming, I built a quick **Python + SQL prototype** modeling Gartally's core loops: **Garage Matching, Scarce Parts Priority, Supplier/Scrap Quote Ranking, Demand Radar, and Rule-Based → ML A/B testing** — complete with plain-English score explanations for non-technical stakeholders.
>
> Would love to share the repo/2-min walkthrough if you're still reviewing candidates: `[LINK_REPO]`

---

## 3. Cara Menjelaskan Algoritma ke Founder Non-Teknis (Interview Cheat Sheet)

Di JD Gartally tertulis: *"Able to explain algorithm decisions simply to non-technical founders"*. Gunakan 4 analogi ini saat interview:

1. **Cold Start (Bayesian Smoothing):**
   *"If a brand-new garage gets one 5-star review from a friend, a naive average puts them above a garage with 200 reviews at 4.8 stars. We use Bayesian smoothing so ratings reflect real trust, while giving verified new garages a small 'discovery boost' so they still get their first jobs."*
2. **Anti-Gaming (Fake Lowball & Ghosting):**
   *"In parts marketplaces, bad sellers post fake cheap prices just to appear #1, then waste the garage's time on WhatsApp. Our rule compares every quote against the real market median — anything suspiciously cheap (<45% of median) gets flagged and pushed down automatically."*
3. **Rule-Based v1 → ML v2 Evolution:**
   *"On Day 1, we don't need a black-box AI — we start with clear, adjustable business weights you can actually inspect. Once we log thousands of real WhatsApp bookings and cancellations, we train a lightweight model on what actually converts, and prove it beats v1 in an A/B test before rolling it out."*
4. **Fairness vs. Monetization (Parts Priority):**
   *"Paid-tier garages should feel a clear advantage when competing for scarce parts, but if they ignore messages or cancel often, fast and reliable garages still beat them. That keeps both revenue and marketplace health strong."*
