"""
Search queries specialized in VINTAGE WATCHES.
Optimized for finding undervalued timepieces on EU resale platforms for the Moroccan market.
"""

SEARCH_QUERIES = {
    # === MONTRES SUISSES VINTAGE (le gros du business) ===
    "swiss_vintage": {
        "queries": [
            # Omega — le plus souvent sous-évalué
            "Omega Seamaster vintage", "Omega Genève", "Omega De Ville ancien",
            "Omega Constellation vintage", "Omega Speedmaster",
            "montre Omega ancienne", "Omega automatique",
            # Tissot
            "Tissot vintage", "Tissot Seastar", "Tissot PRX ancien",
            "Tissot automatique vintage",
            # Longines
            "Longines vintage", "Longines Conquest ancien",
            "Longines automatique",
            # Universal Genève
            "Universal Genève montre", "Universal Geneve vintage",
            # Eterna, Mido, Certina
            "Eterna Matic vintage", "Mido vintage", "Certina DS vintage",
            "Certina automatique ancien",
        ],
        "max_price_eur": 500,
        "expected_margin_pct": 60,
        "priority": 1,
    },

    # === SEIKO VINTAGE (pépites cachées partout) ===
    "seiko_vintage": {
        "queries": [
            "Seiko 5 vintage", "Seiko 5 ancien",
            "Seiko automatique vintage", "Seiko diver vintage",
            "Seiko chronographe vintage", "Seiko 6139",
            "Seiko Pogue", "Seiko Pepsi vintage",
            "Seiko Lord Matic", "Seiko King Seiko",
            "Seiko Presage", "Seiko Bell-Matic",
            "Seiko SKX", "Seiko Turtle vintage",
            "montre Seiko ancienne", "lot Seiko",
        ],
        "max_price_eur": 300,
        "expected_margin_pct": 80,
        "priority": 1,
    },

    # === CASIO & G-SHOCK VINTAGE ===
    "casio_vintage": {
        "queries": [
            "Casio vintage", "Casio ancien",
            "G-Shock vintage", "G-Shock DW-5600",
            "Casio Databank", "Casio Calculator watch",
            "Casio lot", "G-Shock lot",
            "Casio World Time vintage",
            "Casio Edifice ancien",
        ],
        "max_price_eur": 150,
        "expected_margin_pct": 50,
        "priority": 2,
    },

    # === MONTRES SOVIÉTIQUES / MILITAIRES (niche très rentable) ===
    "military_soviet": {
        "queries": [
            "Vostok vintage", "Vostok Komandirskie",
            "Vostok Amphibia vintage", "Raketa montre",
            "Pobeda montre", "montre soviétique",
            "montre militaire vintage", "montre pilote vintage",
            "Molnija montre", "Slava montre vintage",
            "montre russe ancienne",
        ],
        "max_price_eur": 100,
        "expected_margin_pct": 100,
        "priority": 2,
    },

    # === MONTRES DE LUXE (Rolex, Cartier — gros coups) ===
    "luxury_vintage": {
        "queries": [
            "Rolex Datejust vintage", "Rolex Oyster ancien",
            "Rolex Air King", "Tudor vintage",
            "Tudor Prince Date", "Tudor Submariner",
            "Cartier Tank vintage", "Cartier Must vintage",
            "Cartier Santos ancien",
            "Jaeger LeCoultre vintage", "JLC ancien",
            "IWC vintage", "Zenith vintage",
            "Breitling ancien", "Breitling Navitimer vintage",
        ],
        "max_price_eur": 2000,
        "expected_margin_pct": 40,
        "priority": 2,
    },

    # === LOTS & PIÈCES (les vraies pépites) ===
    "lots_pieces": {
        "queries": [
            "lot montres vintage", "lot montres anciennes",
            "lot montres homme", "lot montres automatiques",
            "boîte montres lot", "montre pour pièces",
            "montre à réviser", "lot bracelets montre vintage",
            "lot cadrans montre", "mouvement montre vintage",
            "lot montres mécaniques",
        ],
        "max_price_eur": 200,
        "expected_margin_pct": 100,
        "priority": 1,
    },

    # === RECHERCHES GÉNÉRIQUES (attraper les mal catégorisés) ===
    "generic_catches": {
        "queries": [
            # Titres vagues = vendeurs qui ne savent pas ce qu'ils ont
            "vieille montre", "montre grand-père",
            "montre grenier", "montre succession",
            "montre ancienne homme", "montre collection",
            "montre mécanique ancienne", "montre à remontoir",
            "montre gousset", "montre trouvée",
            # Fautes d'orthographe courantes
            "Omeaga montre", "montre Ommega",
            "Rolek montre", "Tizot montre",
            "Seyko montre", "Casyo montre",
            "montre Longine", "Breightling montre",
            "montre Cartié", "montre Jaeger Lecoultre",
        ],
        "max_price_eur": 300,
        "expected_margin_pct": 80,
        "priority": 1,
    },

    # === ACCESSOIRES MONTRES (bonus marge) ===
    "accessories": {
        "queries": [
            "bracelet NATO vintage", "bracelet cuir montre vintage",
            "bracelet Omega vintage", "bracelet Seiko vintage",
            "boîte montre vintage", "écrin montre",
            "boucle déployante vintage", "verre montre vintage",
        ],
        "max_price_eur": 50,
        "expected_margin_pct": 60,
        "priority": 3,
    },
}

# Platform priority per category
PLATFORM_PRIORITY = {
    "swiss_vintage": ["leboncoin", "interencheres", "ebay", "catawiki"],
    "seiko_vintage": ["vinted", "leboncoin", "ebay"],
    "casio_vintage": ["vinted", "leboncoin", "ebay"],
    "military_soviet": ["ebay", "leboncoin", "interencheres"],
    "luxury_vintage": ["catawiki", "interencheres", "ebay"],
    "lots_pieces": ["leboncoin", "interencheres", "ebay", "vinted"],
    "generic_catches": ["leboncoin", "vinted", "interencheres"],
    "accessories": ["ebay", "vinted", "leboncoin"],
}


def get_queries_for_platform(platform: str) -> list[str]:
    """Return all search queries relevant to a given platform."""
    queries = []
    for category, platforms in PLATFORM_PRIORITY.items():
        if platform in platforms:
            queries.extend(SEARCH_QUERIES[category]["queries"])
    return queries


def get_max_price_for_query(query: str) -> float | None:
    """Return the max price configured for a query's category."""
    for category, config in SEARCH_QUERIES.items():
        if query in config["queries"]:
            return config["max_price_eur"]
    return None
