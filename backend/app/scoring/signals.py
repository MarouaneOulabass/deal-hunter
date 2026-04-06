"""
Signal detectors for the Deal Hunter scoring engine.

Each detector is a function that takes a listing dict and returns:
    {"name": str, "weight": int, "confidence": float 0-1, "detail": str}
    or None if the signal is not detected.

Rule: zéro hypothèse, zéro interpolation — missing data is logged, never invented.
"""

import logging
import re
from datetime import datetime, timezone
from typing import Optional

from fuzzywuzzy import fuzz

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Type alias
# ---------------------------------------------------------------------------
SignalResult = Optional[dict]

# ---------------------------------------------------------------------------
# Brand misspelling dictionary (50+ entries)
# Maps common misspelling → correct brand name
# ---------------------------------------------------------------------------
BRAND_MISSPELLINGS: dict[str, str] = {
    # Watches
    "rollex": "Rolex",
    "rolek": "Rolex",
    "roleks": "Rolex",
    "omegga": "Omega",
    "ommega": "Omega",
    "breiling": "Breitling",
    "brietling": "Breitling",
    "cartier": "Cartier",
    "cartié": "Cartier",
    "patek philip": "Patek Philippe",
    "patek philipe": "Patek Philippe",
    "tag heuer": "TAG Heuer",
    "tag hauer": "TAG Heuer",
    "tag heurer": "TAG Heuer",
    # Fashion houses
    "guchi": "Gucci",
    "guci": "Gucci",
    "guccci": "Gucci",
    "luis vuitton": "Louis Vuitton",
    "louis vuton": "Louis Vuitton",
    "louis vuiton": "Louis Vuitton",
    "louis vuitto": "Louis Vuitton",
    "lui vuitton": "Louis Vuitton",
    "loui vuitton": "Louis Vuitton",
    "vuiton": "Louis Vuitton",
    "herme": "Hermès",
    "hermess": "Hermès",
    "hermes": "Hermès",
    "hermès": "Hermès",
    "balenciagga": "Balenciaga",
    "balenciga": "Balenciaga",
    "balenciag": "Balenciaga",
    "balanciaga": "Balenciaga",
    "prada": "Prada",
    "pradda": "Prada",
    "chanell": "Chanel",
    "channe": "Chanel",
    "channell": "Chanel",
    "diorr": "Dior",
    "diore": "Dior",
    "versacce": "Versace",
    "versachi": "Versace",
    "versaché": "Versace",
    "givency": "Givenchy",
    "givenchi": "Givenchy",
    "givenchie": "Givenchy",
    "saint laurant": "Saint Laurent",
    "saint lorant": "Saint Laurent",
    "yves saint laurant": "Yves Saint Laurent",
    # Sportswear
    "adiddas": "Adidas",
    "addidas": "Adidas",
    "adidass": "Adidas",
    "adidda": "Adidas",
    "nikee": "Nike",
    "nikke": "Nike",
    "nik": "Nike",
    "pumma": "Puma",
    "rebok": "Reebok",
    "rebock": "Reebok",
    "reebok": "Reebok",
    "new ballance": "New Balance",
    "new balence": "New Balance",
    # Electronics / other
    "samsug": "Samsung",
    "samsunng": "Samsung",
    "aple": "Apple",
    "appel": "Apple",
    "sonny": "Sony",
    "bose": "Bose",
    "bosse": "Bose",
    "canoon": "Canon",
    "nikkon": "Nikon",
    "leica": "Leica",
    "leika": "Leica",
    # Furniture / design
    "le corbusier": "Le Corbusier",
    "le corbusié": "Le Corbusier",
    "eames": "Eames",
    "eammes": "Eames",
    "knol": "Knoll",
}

# Canonical brand names for fuzzy matching fallback
KNOWN_BRANDS: list[str] = sorted(set(BRAND_MISSPELLINGS.values()))

# Valuable brands that might appear in wrong categories
VALUABLE_BRANDS: set[str] = {
    b.lower()
    for b in [
        "Rolex", "Omega", "Breitling", "Cartier", "Patek Philippe",
        "TAG Heuer", "Gucci", "Louis Vuitton", "Hermès", "Balenciaga",
        "Prada", "Chanel", "Dior", "Versace", "Givenchy",
        "Saint Laurent", "Yves Saint Laurent",
        "Nike", "Adidas", "Leica", "Eames", "Knoll", "Le Corbusier",
    ]
}

# Categories considered generic / likely wrong for valuable brands
GENERIC_CATEGORIES: set[str] = {
    "divers", "autres", "autre", "brocante", "vide-grenier", "lot",
    "débarras", "occasion", "non classé", "sans catégorie", "general",
    "miscellaneous", "other",
}

# Hidden-edition patterns
HIDDEN_EDITION_PATTERNS: list[re.Pattern] = [
    re.compile(r"[ée]dition\s+limit[ée]e", re.IGNORECASE),
    re.compile(r"num[ée]rot[ée]", re.IGNORECASE),
    re.compile(r"s[ée]rie\s+sp[ée]ciale", re.IGNORECASE),
    re.compile(r"\bcollector\b", re.IGNORECASE),
    re.compile(r"\blimited\b", re.IGNORECASE),
    re.compile(r"\b1\s*/\s*\d{2,}", re.IGNORECASE),  # 1/500 etc.
    re.compile(r"\b\d{1,4}\s*/\s*\d{2,}", re.IGNORECASE),  # 42/500
    re.compile(r"hors[- ]s[ée]rie", re.IGNORECASE),
    re.compile(r"tirage\s+limit[ée]", re.IGNORECASE),
]

# Vintage keywords
VINTAGE_KEYWORDS: list[str] = [
    "ancien", "ancienne", "vintage", "rétro", "retro",
    "années", "annees", "year", "époque", "epoque",
    "antique", "antiquité", "old", "vieux", "vieille",
]

# Lot / bundle keywords
LOT_PATTERNS: list[re.Pattern] = [
    re.compile(r"\blot\s+de\b", re.IGNORECASE),
    re.compile(r"\bensemble\b", re.IGNORECASE),
    re.compile(r"\bpack\b", re.IGNORECASE),
    re.compile(r"\blots?\b", re.IGNORECASE),
    re.compile(r"\bbundle\b", re.IGNORECASE),
]

# Patina / wear keywords (valuable in leather, denim, ceramics)
PATINA_KEYWORDS: list[str] = [
    "patiné", "patine", "patina",
    "usé", "usée", "usure",
    "vécu",
    "délavé", "délavée", "delave",
    "washed", "distressed",
    "worn",
]

PATINA_CATEGORIES: set[str] = {
    "cuir", "leather", "denim", "jeans", "céramique", "ceramique",
    "ceramic", "maroquinerie", "chaussures", "boots", "sacs", "bags",
}

# Provenance keywords
PROVENANCE_KEYWORDS: list[str] = [
    "boîte d'origine", "boite d'origine", "original box",
    "certificat", "certificate",
    "facture", "invoice",
    "étiquette", "etiquette", "label", "tag",
    "made in",
    "tampon", "stamp",
    "authentique", "authentic",
    "numéro de série", "serial number",
    "carte de garantie", "warranty card",
    "dustbag", "dust bag",
]

# Vague-title generic words
VAGUE_WORDS: set[str] = {
    "lot", "divers", "à vendre", "a vendre", "occasion", "vends",
    "urgent", "affaire", "pas cher", "bon état", "bon etat",
    "truc", "chose", "machin", "objet", "article",
}


# ===================================================================
# Standard signals
# ===================================================================

def detect_price_gap(listing: dict) -> SignalResult:
    """Compare price to estimated market value."""
    price = listing.get("price")
    market_value = listing.get("market_value")

    if price is None:
        logger.info("price_gap: missing 'price' — signal skipped")
        return None
    if market_value is None:
        logger.info("price_gap: missing 'market_value' — signal skipped")
        return None

    mv = market_value
    # market_value can be a dict from estimate_market_value or a number
    if isinstance(mv, dict):
        value = mv.get("value")
        mv_confidence = mv.get("confidence", 0.5)
        if value is None:
            logger.info("price_gap: market_value dict has no 'value' — signal skipped")
            return None
    else:
        value = float(mv)
        mv_confidence = 0.5

    if value <= 0:
        return None

    gap_pct = (value - price) / value  # positive = undervalued

    if gap_pct <= 0.10:
        return None  # less than 10% gap — not interesting

    # Confidence scales with the gap and the market-value confidence
    confidence = min(1.0, gap_pct) * mv_confidence

    return {
        "name": "price_gap",
        "weight": 30,
        "confidence": round(confidence, 3),
        "detail": (
            f"Price {price} vs market value {value} "
            f"({gap_pct:.0%} below market, mv_confidence={mv_confidence:.2f})"
        ),
    }


def detect_individual_seller(listing: dict) -> SignalResult:
    """Seller is individual (not professional)."""
    seller_type = listing.get("seller_type")
    if seller_type is None:
        logger.info("individual_seller: missing 'seller_type' — signal skipped")
        return None

    if seller_type.lower() in ("individual", "particulier", "private"):
        return {
            "name": "individual_seller",
            "weight": 10,
            "confidence": 0.9,
            "detail": f"Seller type: {seller_type}",
        }
    return None


def detect_low_visibility(listing: dict) -> SignalResult:
    """Few views or bids on the listing."""
    views = listing.get("views")
    bids = listing.get("bids")

    if views is None and bids is None:
        logger.info("low_visibility: missing 'views' and 'bids' — signal skipped")
        return None

    reasons = []
    if views is not None and views < 50:
        reasons.append(f"views={views}")
    if bids is not None and bids < 3:
        reasons.append(f"bids={bids}")

    if not reasons:
        return None

    # Higher confidence when both indicators present
    confidence = 0.7 if len(reasons) == 2 else 0.5

    return {
        "name": "low_visibility",
        "weight": 10,
        "confidence": confidence,
        "detail": f"Low visibility: {', '.join(reasons)}",
    }


def detect_ending_soon_no_bids(listing: dict) -> SignalResult:
    """Auction ending within 2 hours with 0 bids."""
    end_time = listing.get("end_time")
    bids = listing.get("bids")
    listing_type = listing.get("type", "").lower()

    if listing_type not in ("auction", "enchère", "enchere"):
        return None

    if end_time is None:
        logger.info("ending_soon_no_bids: missing 'end_time' — signal skipped")
        return None
    if bids is None:
        logger.info("ending_soon_no_bids: missing 'bids' — signal skipped")
        return None

    if bids != 0:
        return None

    now = datetime.now(timezone.utc)
    if isinstance(end_time, str):
        try:
            end_time = datetime.fromisoformat(end_time)
        except ValueError:
            logger.warning("ending_soon_no_bids: cannot parse 'end_time' %s", end_time)
            return None

    if end_time.tzinfo is None:
        end_time = end_time.replace(tzinfo=timezone.utc)

    remaining = (end_time - now).total_seconds()
    if remaining <= 0 or remaining > 7200:  # 2 hours
        return None

    hours_left = remaining / 3600
    confidence = min(1.0, (2.0 - hours_left) / 2.0)  # closer to end → higher

    return {
        "name": "ending_soon_no_bids",
        "weight": 15,
        "confidence": round(confidence, 3),
        "detail": f"Auction ends in {hours_left:.1f}h with 0 bids",
    }


def detect_poor_photos(listing: dict) -> SignalResult:
    """Photo count <= 1 or low resolution indicators."""
    photo_count = listing.get("photo_count")
    photos = listing.get("photos")
    low_res = listing.get("low_resolution_photos", False)

    if photo_count is None and photos is not None:
        photo_count = len(photos)

    if photo_count is None and not low_res:
        logger.info("poor_photos: missing 'photo_count' — signal skipped")
        return None

    reasons = []
    if photo_count is not None and photo_count <= 1:
        reasons.append(f"photo_count={photo_count}")
    if low_res:
        reasons.append("low_resolution_photos=True")

    if not reasons:
        return None

    return {
        "name": "poor_photos",
        "weight": 5,
        "confidence": 0.6,
        "detail": f"Poor photos: {', '.join(reasons)}",
    }


# ===================================================================
# Hidden signals — the real alpha
# ===================================================================

def detect_misspelled_brand(listing: dict) -> SignalResult:
    """Detect common brand misspellings via dictionary + fuzzy matching."""
    title = listing.get("title", "")
    description = listing.get("description", "")

    if not title and not description:
        logger.info("misspelled_brand: missing 'title' and 'description' — signal skipped")
        return None

    text = f"{title} {description}".lower()
    tokens = re.findall(r"[\w'éèêëàâäùûüôöîïç-]+", text)

    # Phase 1: exact dictionary lookup on single tokens and bigrams
    bigrams = [f"{tokens[i]} {tokens[i+1]}" for i in range(len(tokens) - 1)]
    all_candidates = tokens + bigrams

    for candidate in all_candidates:
        correct = BRAND_MISSPELLINGS.get(candidate)
        if correct:
            return {
                "name": "misspelled_brand",
                "weight": 20,
                "confidence": 0.95,
                "detail": f"Misspelled brand '{candidate}' -> {correct}",
            }

    # Phase 2: fuzzy matching for tokens of length >= 4
    for token in tokens:
        if len(token) < 4:
            continue
        for brand in KNOWN_BRANDS:
            brand_lower = brand.lower()
            # Skip if it's an exact match (correctly spelled)
            if token == brand_lower:
                continue
            ratio = fuzz.ratio(token, brand_lower)
            if 75 <= ratio < 100:
                confidence = round((ratio - 75) / 25 * 0.8 + 0.1, 3)  # 0.1-0.9
                return {
                    "name": "misspelled_brand",
                    "weight": 20,
                    "confidence": confidence,
                    "detail": f"Possible misspelling '{token}' ~ {brand} (fuzzy={ratio}%)",
                }

    return None


def detect_vague_title(listing: dict) -> SignalResult:
    """Title is very short or contains generic words."""
    title = listing.get("title")
    if title is None:
        logger.info("vague_title: missing 'title' — signal skipped")
        return None

    reasons = []
    title_stripped = title.strip()

    if len(title_stripped) < 20:
        reasons.append(f"short title ({len(title_stripped)} chars)")

    title_lower = title_stripped.lower()
    found_vague = [w for w in VAGUE_WORDS if w in title_lower]
    if found_vague:
        reasons.append(f"generic words: {', '.join(found_vague)}")

    if not reasons:
        return None

    confidence = min(1.0, 0.4 + 0.15 * len(reasons) + 0.1 * len(found_vague))

    return {
        "name": "vague_title",
        "weight": 10,
        "confidence": round(confidence, 3),
        "detail": f"Vague title: {'; '.join(reasons)}",
    }


def detect_wrong_category(listing: dict) -> SignalResult:
    """Known valuable brand in a generic/wrong category."""
    title = listing.get("title", "")
    description = listing.get("description", "")
    category = listing.get("category", "")

    if not category:
        logger.info("wrong_category: missing 'category' — signal skipped")
        return None

    text_lower = f"{title} {description}".lower()
    category_lower = category.lower()

    if category_lower not in GENERIC_CATEGORIES:
        return None

    found_brands = [b for b in VALUABLE_BRANDS if b in text_lower]
    if not found_brands:
        return None

    return {
        "name": "wrong_category",
        "weight": 15,
        "confidence": 0.8,
        "detail": (
            f"Brand(s) {', '.join(found_brands)} found in "
            f"generic category '{category}'"
        ),
    }


def detect_hidden_edition(listing: dict) -> SignalResult:
    """Keywords in description suggesting limited/special edition not in title."""
    title = listing.get("title", "")
    description = listing.get("description", "")

    if not description:
        logger.info("hidden_edition: missing 'description' — signal skipped")
        return None

    # Only trigger if the edition info is in the description but NOT the title
    matches_in_desc = []
    for pattern in HIDDEN_EDITION_PATTERNS:
        if pattern.search(description):
            # Check it's absent from title
            if not pattern.search(title):
                matches_in_desc.append(pattern.pattern)

    if not matches_in_desc:
        return None

    confidence = min(1.0, 0.5 + 0.15 * len(matches_in_desc))

    return {
        "name": "hidden_edition",
        "weight": 20,
        "confidence": round(confidence, 3),
        "detail": f"Edition hints in description only: {', '.join(matches_in_desc)}",
    }


def detect_vintage_misdated(listing: dict) -> SignalResult:
    """Indicators of vintage item that the seller might not value correctly."""
    title = listing.get("title", "")
    description = listing.get("description", "")

    text_lower = f"{title} {description}".lower()
    if not text_lower.strip():
        logger.info("vintage_misdated: missing text fields — signal skipped")
        return None

    found = [kw for kw in VINTAGE_KEYWORDS if kw in text_lower]
    if not found:
        return None

    # Check that the listing is NOT already in a vintage/collector category
    category = listing.get("category", "").lower()
    if any(kw in category for kw in ("vintage", "collection", "antiquité", "antique")):
        return None  # seller already knows

    confidence = min(1.0, 0.3 + 0.15 * len(found))

    return {
        "name": "vintage_misdated",
        "weight": 10,
        "confidence": round(confidence, 3),
        "detail": f"Vintage indicators: {', '.join(found)}",
    }


def detect_undervalued_lot(listing: dict) -> SignalResult:
    """Title/description contains lot/bundle keywords."""
    title = listing.get("title", "")
    description = listing.get("description", "")

    text = f"{title} {description}"
    if not text.strip():
        logger.info("undervalued_lot: missing text fields — signal skipped")
        return None

    matches = []
    for pattern in LOT_PATTERNS:
        if pattern.search(text):
            matches.append(pattern.pattern)

    if not matches:
        return None

    confidence = min(1.0, 0.5 + 0.1 * len(matches))

    return {
        "name": "undervalued_lot",
        "weight": 15,
        "confidence": round(confidence, 3),
        "detail": f"Lot/bundle keywords detected: {', '.join(matches)}",
    }


def detect_valuable_patina(listing: dict) -> SignalResult:
    """Wear keywords that add value in specific categories (leather, denim, ceramics)."""
    title = listing.get("title", "")
    description = listing.get("description", "")
    category = listing.get("category", "")

    text_lower = f"{title} {description}".lower()
    category_lower = category.lower()

    if not text_lower.strip():
        logger.info("valuable_patina: missing text fields — signal skipped")
        return None

    # Category must match or be unknown (give benefit of the doubt if missing)
    if category and not any(pc in category_lower for pc in PATINA_CATEGORIES):
        return None

    found = [kw for kw in PATINA_KEYWORDS if kw in text_lower]
    if not found:
        return None

    # Lower confidence if category is missing (we're guessing)
    base_confidence = 0.6 if category else 0.3
    confidence = min(1.0, base_confidence + 0.1 * len(found))

    return {
        "name": "valuable_patina",
        "weight": 10,
        "confidence": round(confidence, 3),
        "detail": f"Patina keywords: {', '.join(found)} (category: {category or 'unknown'})",
    }


def detect_provenance_clue(listing: dict) -> SignalResult:
    """Keywords suggesting provenance / original packaging / documentation."""
    title = listing.get("title", "")
    description = listing.get("description", "")

    text_lower = f"{title} {description}".lower()
    if not text_lower.strip():
        logger.info("provenance_clue: missing text fields — signal skipped")
        return None

    found = [kw for kw in PROVENANCE_KEYWORDS if kw in text_lower]
    if not found:
        return None

    # More provenance markers → higher confidence
    confidence = min(1.0, 0.3 + 0.15 * len(found))

    return {
        "name": "provenance_clue",
        "weight": 10,
        "confidence": round(confidence, 3),
        "detail": f"Provenance hints: {', '.join(found)}",
    }


# ===================================================================
# Registry: all detectors in execution order
# ===================================================================

ALL_DETECTORS = [
    # Standard
    detect_price_gap,
    detect_individual_seller,
    detect_low_visibility,
    detect_ending_soon_no_bids,
    detect_poor_photos,
    # Hidden — the real alpha
    detect_misspelled_brand,
    detect_vague_title,
    detect_wrong_category,
    detect_hidden_edition,
    detect_vintage_misdated,
    detect_undervalued_lot,
    detect_valuable_patina,
    detect_provenance_clue,
]
