"""What each known fact key means, and which are worth researching on the web.

Descriptions tell the research agent what to look for. RESEARCHABLE marks the
keys that are external/benchmarkable (market data, competitors, pricing norms) —
as opposed to founder-only facts (team, ask, your own traction) that no web
search can supply. ``ce research`` with no ``--fill`` targets only researchable
gaps; an explicit ``--fill`` overrides this.
"""

from __future__ import annotations

FACT_DESCRIPTIONS: dict[str, str] = {
    "company.name": "The company's name.",
    "company.tagline": "A one-line description of what the company does.",
    "company.stage": "Funding stage (Pre-Seed, Seed, Series A, ...).",
    "problem.headline": "The core problem the company addresses.",
    "solution.description": "How the product solves the problem.",
    "market.target_customer": "The primary customer segment and who typically buys.",
    "market.size": "Total addressable / serviceable market size (TAM/SAM), figure and year.",
    "market.competition": "The main competitors or alternative solutions in this space.",
    "business_model.pricing": "Typical pricing models and price points for this category.",
    "traction.summary": "Current traction (users, revenue, pilots, LOIs).",
    "traction.metrics": "Key traction metrics and their values.",
    "team.founders": "The founding team, names and roles.",
    "team.size": "Current headcount.",
    "fundraising.ask": "The fundraising ask (amount and instrument).",
    "finance.revenue": "Current revenue.",
    "contact.email": "The primary contact email.",
    # Proposals
    "proposal.client": "The client or party the proposal is addressed to.",
    "proposal.summary": "One-line summary of the proposal.",
    "proposal.client_need": "The client's need or goal the proposal addresses.",
    "proposal.approach": "The proposed approach.",
    "proposal.deliverables": "The concrete deliverables.",
    "proposal.pricing": "The pricing or investment for the proposal.",
    # Events
    "event.name": "The event name.",
    "event.summary": "One-line summary of the event.",
    "event.date": "The event date.",
    "event.location": "The event location.",
    "event.format": "The event format (in-person, virtual, hybrid).",
    "event.audience": "The expected audience.",
    "event.reach": "The expected reach or attendance.",
    "event.sponsorship_ask": "The sponsorship ask.",
    "event.sponsor_benefits": "What a sponsor receives.",
    # Product
    "product.how_it_works": "How the product works at a high level.",
    "product.capabilities": "The product's key capabilities.",
    "product.security": "The product's security and trust posture.",
}

# External facts the web can actually answer. Founder-only keys are excluded.
RESEARCHABLE: set[str] = {
    "market.size",
    "market.competition",
    "market.target_customer",
    "business_model.pricing",
}


def describe(key: str) -> str:
    return FACT_DESCRIPTIONS.get(key, key)
