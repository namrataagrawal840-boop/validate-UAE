"""Model card: what each model does, what it assumes, its limits, and where the method comes from.
Shown on the Methods page and in the PDF report appendix."""
MODELS = [
    dict(name="Synthetic UAE market", what="20,000 simulated adults by emirate, gender, age and income, with category behaviour.",
         assumes="Emirate and gender shares calibrated to official figures; age, income and category behaviour from category priors.",
         limits="Not a census sample; behaviour parameters are not measured. Never reads the idea or the founder's numbers (blinded).",
         refs=["Agent-based computational economics: Tesfatsion (2006), Handbook of Computational Economics vol. 2"]),
    dict(name="Buying model (who would buy)", what="Logit choice model: pain, willingness to pay vs price, competition and digital reach.",
         assumes="Coefficients are expert priors; shifted to match a measured conversion rate when one is logged.",
         limits="Uncalibrated without a measured rate; the range is widened to reflect that.", refs=["McFadden (1974), Conditional logit analysis of qualitative choice behavior"]),
    dict(name="Agent-based market simulation", what="Month-by-month adoption with marketing pull and word of mouth over a friend network, churn, capacity and shocks.",
         assumes="Bass-type diffusion parameters (p, q) from category priors; shocks at the chosen intensity.",
         limits="Each replay is one possible future, not a prediction; results depend on the input ranges.",
         refs=["Bass (1969), A new product growth model for consumer durables", "Rahmandad & Sterman (2008), Heterogeneity and network structure in diffusion"]),
    dict(name="Financial scenarios and payback", what="NPV, payback month and budget risk across all replays; bad/typical/good are the 10th/50th/90th NPV replays.",
         assumes="Payback = first month cumulative cash (after setup and pre-opening costs) is back to zero. Safety standard 6 in 10 futures.",
         limits="Monthly granularity; no tax or financing costs.", refs=["Savage (2009), The Flaw of Averages"]),
    dict(name="Sensitivity (tornado and leak analysis)", what="Regression of NPV on the inputs each replay drew; share of the uncertainty each input explains.",
         assumes="Approximately linear effects within the ranges.", limits="Interactions between inputs are not separated.",
         refs=["Saltelli et al. (2008), Global Sensitivity Analysis: The Primer"]),
    dict(name="Evidence ledger", what="Weight = type × verification × confidence × geography × sample size × recency; areas combine as 1 − Π(1 − w).",
         assumes="Type weights: transactions 1.0, behaviour 0.85, written quotes 0.7, feedback 0.6, observed market data 0.5, secondary research 0.4, AI and simulations 0.",
         limits="Weights are expert judgements, shown openly so they can be challenged.", refs=["Rousseau (2006), Is there such a thing as evidence-based management?",
                                                                                                "Barends, Rousseau & Briner (2014), Evidence-Based Management: The Basic Principles"]),
    dict(name="Hypothesis tests (validation lab)", what="Beta-binomial posterior for each tested rate; validated at P ≥ 0.9, disproved at P ≤ 0.1.",
         assumes="Uniform Beta(1,1) prior; independent trials.", limits="Small samples stay 'needs more data' by design.",
         refs=["Gelman et al. (2013), Bayesian Data Analysis, 3rd ed."]),
    dict(name="Simulated customer panel", what="Personas drawn from the synthetic market; stated intent discounted for the say-do gap; opinions updated in a debate.",
         assumes="Say-do discounts: yes 0.45, maybe 0.12, no 0.01; Friedkin-Johnsen opinion dynamics.",
         limits="Simulated respondents mirror the model that made them and understate the spread of real opinion. Zero evidence weight.",
         refs=["Friedkin & Johnsen (1990), Social influence and opinions", "Argyle et al. (2023), Out of one, many: using language models to simulate human samples",
               "Morwitz, Steckel & Gupta (2007), When do purchase intentions predict sales?"]),
    dict(name="Desk tests", what="Founder-run checks without customers: competitor prices and reviews, written quotes, ad bids, published benchmarks, timed trial runs.",
         assumes="Review-to-customer ratio 1:20 to 1:50; default online conversion 2% when not known.", limits="Show the market and costs, not your own customers' behaviour.",
         refs=["Blank & Dorf (2012), The Startup Owner's Manual", "Ries (2011), The Lean Startup"]),
    dict(name="Validation score", what="Weighted summary of market, customers (simulated), competition and money; also shown as three named parts.",
         assumes="Capped at 49 when the plan misses the founder's money limits.", limits="A summary, not a probability; read the parts and the payback month.",
         refs=[]),
]
LIMITS = ["No retrospective study yet compares the tool's verdicts with what happened to real ventures; the calibration log starts this with projects that log real results.",
          "Simulations show what follows from the assumptions; they do not test them.", "Published figures age: those older than two years are flagged."]


# What changed in the app and how it moved results. Shown in version history when a project is recalculated
# by a newer model version, and on the Methods and Trust pages.
CHANGELOG = [
    dict(version="2026.12.1", date="December 2026", changes=["Nearby competitors page (OpenStreetMap, optional Google Places)", "Can I trust this? page", "Plainer slides and report"],
         effect="No change to the numbers."),
    dict(version="2026.11.2", date="November 2026",
         changes=["UAE population scale set to the official 12.06 million (FCSC) instead of an illustrative 10 million",
                  "Simulated population calibrated to official emirate and gender shares",
                  "Payback asked as a time limit with a fixed 6-in-10 safety standard", "Validation score capped at 49 when the plan misses your money limits",
                  "Desk tests and the desk-checked decision route"],
         effect="Buyers within reach rose by about 20% (more people really live in the UAE than the old scale assumed), so payback chances and values went up for most projects. "
                "Scores of plans that miss their money limits dropped to 49. Measured on the cloud-kitchen example: buyers 18,808 → 22,943, paid back in time 55% → 65%, "
                "value −AED 23k → +AED 89k."),
    dict(version="2026.10", date="October 2026", changes=["Market size, social listening, search demand, customer panel"], effect="First version with published UAE statistics."),
]


def change_between(old, new):
    """Changelog entries a project skipped between two model versions (newest first)."""
    vs = [c["version"] for c in CHANGELOG]
    if old == new: return []
    if new not in vs: return []
    i = vs.index(new); j = vs.index(old) if old in vs else len(vs) - 1
    return CHANGELOG[i:j]
