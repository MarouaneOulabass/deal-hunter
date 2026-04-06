"""Tests for all 13 signal detectors in app.scoring.signals."""

from datetime import datetime, timedelta, timezone

import pytest

from app.scoring.signals import (
    detect_ending_soon_no_bids,
    detect_hidden_edition,
    detect_individual_seller,
    detect_low_visibility,
    detect_misspelled_brand,
    detect_poor_photos,
    detect_price_gap,
    detect_provenance_clue,
    detect_undervalued_lot,
    detect_vague_title,
    detect_valuable_patina,
    detect_vintage_misdated,
    detect_wrong_category,
)


# ===================================================================
# 1. detect_price_gap
# ===================================================================

class TestDetectPriceGap:
    def test_fires_when_gap_above_15_percent(self):
        listing = {"price": 100, "market_value": 200}
        result = detect_price_gap(listing)
        assert result is not None
        assert result["name"] == "price_gap"
        assert result["weight"] == 30
        assert result["confidence"] > 0

    def test_fires_with_market_value_dict(self):
        listing = {"price": 100, "market_value": {"value": 250, "confidence": 0.9}}
        result = detect_price_gap(listing)
        assert result is not None
        assert result["name"] == "price_gap"

    def test_does_not_fire_when_gap_small(self):
        listing = {"price": 95, "market_value": 100}
        result = detect_price_gap(listing)
        assert result is None

    def test_returns_none_when_price_missing(self):
        listing = {"market_value": 200}
        result = detect_price_gap(listing)
        assert result is None

    def test_returns_none_when_market_value_missing(self):
        listing = {"price": 100}
        result = detect_price_gap(listing)
        assert result is None

    def test_returns_none_when_market_value_zero(self):
        listing = {"price": 100, "market_value": 0}
        result = detect_price_gap(listing)
        assert result is None

    def test_confidence_scales_with_gap(self):
        small_gap = {"price": 80, "market_value": 100}
        large_gap = {"price": 20, "market_value": 100}
        result_small = detect_price_gap(small_gap)
        result_large = detect_price_gap(large_gap)
        assert result_small is not None
        assert result_large is not None
        assert result_large["confidence"] > result_small["confidence"]


# ===================================================================
# 2. detect_individual_seller
# ===================================================================

class TestDetectIndividualSeller:
    def test_fires_for_individual(self):
        listing = {"seller_type": "individual"}
        result = detect_individual_seller(listing)
        assert result is not None
        assert result["name"] == "individual_seller"
        assert result["weight"] == 10

    def test_fires_for_particulier(self):
        listing = {"seller_type": "particulier"}
        result = detect_individual_seller(listing)
        assert result is not None

    def test_fires_for_private(self):
        listing = {"seller_type": "private"}
        result = detect_individual_seller(listing)
        assert result is not None

    def test_does_not_fire_for_professional(self):
        listing = {"seller_type": "professional"}
        result = detect_individual_seller(listing)
        assert result is None

    def test_returns_none_when_missing(self):
        listing = {}
        result = detect_individual_seller(listing)
        assert result is None


# ===================================================================
# 3. detect_low_visibility
# ===================================================================

class TestDetectLowVisibility:
    def test_fires_when_views_below_50(self):
        listing = {"views": 10}
        result = detect_low_visibility(listing)
        assert result is not None
        assert result["name"] == "low_visibility"
        assert result["weight"] == 10

    def test_fires_when_bids_below_3(self):
        listing = {"bids": 1}
        result = detect_low_visibility(listing)
        assert result is not None

    def test_higher_confidence_when_both_low(self):
        listing = {"views": 5, "bids": 0}
        result = detect_low_visibility(listing)
        assert result is not None
        assert result["confidence"] == 0.7

    def test_does_not_fire_when_views_high(self):
        listing = {"views": 200, "bids": 10}
        result = detect_low_visibility(listing)
        assert result is None

    def test_returns_none_when_both_missing(self):
        listing = {}
        result = detect_low_visibility(listing)
        assert result is None


# ===================================================================
# 4. detect_ending_soon_no_bids
# ===================================================================

class TestDetectEndingSoonNoBids:
    def test_fires_when_ending_within_2h_zero_bids(self):
        end_time = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
        listing = {"type": "auction", "end_time": end_time, "bids": 0}
        result = detect_ending_soon_no_bids(listing)
        assert result is not None
        assert result["name"] == "ending_soon_no_bids"
        assert result["weight"] == 15

    def test_does_not_fire_with_bids(self):
        end_time = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
        listing = {"type": "auction", "end_time": end_time, "bids": 3}
        result = detect_ending_soon_no_bids(listing)
        assert result is None

    def test_does_not_fire_when_ending_far_away(self):
        end_time = (datetime.now(timezone.utc) + timedelta(hours=5)).isoformat()
        listing = {"type": "auction", "end_time": end_time, "bids": 0}
        result = detect_ending_soon_no_bids(listing)
        assert result is None

    def test_does_not_fire_for_fixed_price(self):
        end_time = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
        listing = {"type": "fixed", "end_time": end_time, "bids": 0}
        result = detect_ending_soon_no_bids(listing)
        assert result is None

    def test_returns_none_when_end_time_missing(self):
        listing = {"type": "auction", "bids": 0}
        result = detect_ending_soon_no_bids(listing)
        assert result is None

    def test_works_with_enchere_type(self):
        end_time = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
        listing = {"type": "enchère", "end_time": end_time, "bids": 0}
        result = detect_ending_soon_no_bids(listing)
        assert result is not None

    def test_confidence_higher_closer_to_end(self):
        soon = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
        later = (datetime.now(timezone.utc) + timedelta(minutes=90)).isoformat()
        result_soon = detect_ending_soon_no_bids(
            {"type": "auction", "end_time": soon, "bids": 0}
        )
        result_later = detect_ending_soon_no_bids(
            {"type": "auction", "end_time": later, "bids": 0}
        )
        assert result_soon is not None
        assert result_later is not None
        assert result_soon["confidence"] > result_later["confidence"]


# ===================================================================
# 5. detect_poor_photos
# ===================================================================

class TestDetectPoorPhotos:
    def test_fires_when_zero_photos(self):
        listing = {"photo_count": 0}
        result = detect_poor_photos(listing)
        assert result is not None
        assert result["name"] == "poor_photos"
        assert result["weight"] == 5

    def test_fires_when_one_photo(self):
        listing = {"photo_count": 1}
        result = detect_poor_photos(listing)
        assert result is not None

    def test_fires_with_low_resolution(self):
        listing = {"low_resolution_photos": True}
        result = detect_poor_photos(listing)
        assert result is not None

    def test_does_not_fire_when_many_photos(self):
        listing = {"photo_count": 5}
        result = detect_poor_photos(listing)
        assert result is None

    def test_infers_count_from_photos_list(self):
        listing = {"photos": ["img1.jpg"]}
        result = detect_poor_photos(listing)
        assert result is not None

    def test_does_not_fire_with_multiple_photos_in_list(self):
        listing = {"photos": ["img1.jpg", "img2.jpg", "img3.jpg"]}
        result = detect_poor_photos(listing)
        assert result is None

    def test_returns_none_when_no_photo_data(self):
        listing = {}
        result = detect_poor_photos(listing)
        assert result is None


# ===================================================================
# 6. detect_misspelled_brand
# ===================================================================

class TestDetectMisspelledBrand:
    def test_fires_for_rollex(self):
        listing = {"title": "Montre Rollex homme", "description": ""}
        result = detect_misspelled_brand(listing)
        assert result is not None
        assert result["name"] == "misspelled_brand"
        assert result["weight"] == 20
        assert result["confidence"] == 0.95
        assert "Rolex" in result["detail"]

    def test_fires_for_guchi(self):
        listing = {"title": "Sac Guchi cuir", "description": ""}
        result = detect_misspelled_brand(listing)
        assert result is not None
        assert "Gucci" in result["detail"]

    def test_fires_for_adiddas(self):
        listing = {"title": "Chaussures Adiddas neuves", "description": ""}
        result = detect_misspelled_brand(listing)
        assert result is not None
        assert "Adidas" in result["detail"]

    def test_fires_for_luis_vuitton_bigram(self):
        listing = {"title": "Sac luis vuitton", "description": ""}
        result = detect_misspelled_brand(listing)
        assert result is not None
        assert "Louis Vuitton" in result["detail"]

    def test_does_not_fire_for_correct_spelling(self):
        # "Rolex" is not in the misspelling dictionary as a key
        # and exact match is skipped in fuzzy matching
        listing = {"title": "Montre Rolex Submariner", "description": ""}
        result = detect_misspelled_brand(listing)
        assert result is None

    def test_fires_in_description(self):
        listing = {"title": "Belle montre", "description": "Marque: Rollex"}
        result = detect_misspelled_brand(listing)
        assert result is not None

    def test_returns_none_when_no_text(self):
        listing = {"title": "", "description": ""}
        result = detect_misspelled_brand(listing)
        assert result is None

    def test_fuzzy_matching_for_close_misspelling(self):
        # "nikee" is in the dictionary, should match via exact lookup
        listing = {"title": "Chaussures nikee running", "description": ""}
        result = detect_misspelled_brand(listing)
        assert result is not None


# ===================================================================
# 7. detect_vague_title
# ===================================================================

class TestDetectVagueTitle:
    def test_fires_for_short_title(self):
        listing = {"title": "A vendre"}
        result = detect_vague_title(listing)
        assert result is not None
        assert result["name"] == "vague_title"
        assert result["weight"] == 10

    def test_fires_for_generic_words(self):
        listing = {"title": "Lot divers occasion urgent pas cher"}
        result = detect_vague_title(listing)
        assert result is not None
        assert result["confidence"] > 0.5

    def test_does_not_fire_for_descriptive_title(self):
        listing = {
            "title": "Montre Omega Seamaster Professional 300M automatique bracelet acier"
        }
        result = detect_vague_title(listing)
        assert result is None

    def test_returns_none_when_title_missing(self):
        listing = {}
        result = detect_vague_title(listing)
        assert result is None

    def test_confidence_increases_with_more_vague_words(self):
        few = {"title": "Vends objet pas cher truc machin divers"}
        one = {"title": "Objet en bon état à récupérer rapidement maintenant"}
        result_few = detect_vague_title(few)
        result_one = detect_vague_title(one)
        assert result_few is not None
        assert result_one is not None
        assert result_few["confidence"] > result_one["confidence"]


# ===================================================================
# 8. detect_wrong_category
# ===================================================================

class TestDetectWrongCategory:
    def test_fires_for_brand_in_generic_category(self):
        listing = {
            "title": "Montre Rolex homme",
            "description": "",
            "category": "divers",
        }
        result = detect_wrong_category(listing)
        assert result is not None
        assert result["name"] == "wrong_category"
        assert result["weight"] == 15
        assert result["confidence"] == 0.8

    def test_does_not_fire_for_correct_category(self):
        listing = {
            "title": "Montre Rolex homme",
            "description": "",
            "category": "montres de luxe",
        }
        result = detect_wrong_category(listing)
        assert result is None

    def test_does_not_fire_without_brand(self):
        listing = {
            "title": "Vieux truc",
            "description": "",
            "category": "divers",
        }
        result = detect_wrong_category(listing)
        assert result is None

    def test_returns_none_when_category_missing(self):
        listing = {"title": "Montre Rolex homme", "description": ""}
        result = detect_wrong_category(listing)
        assert result is None

    def test_fires_for_multiple_generic_categories(self):
        for cat in ("autres", "brocante", "vide-grenier", "miscellaneous"):
            listing = {
                "title": "Sac Louis Vuitton",
                "description": "",
                "category": cat,
            }
            result = detect_wrong_category(listing)
            assert result is not None, f"Should fire for category '{cat}'"


# ===================================================================
# 9. detect_hidden_edition
# ===================================================================

class TestDetectHiddenEdition:
    def test_fires_when_edition_in_description_not_title(self):
        listing = {
            "title": "Montre homme automatique",
            "description": "Modèle édition limitée numéro 42/500",
        }
        result = detect_hidden_edition(listing)
        assert result is not None
        assert result["name"] == "hidden_edition"
        assert result["weight"] == 20

    def test_does_not_fire_when_edition_in_title(self):
        listing = {
            "title": "Montre édition limitée",
            "description": "Modèle édition limitée très rare",
        }
        result = detect_hidden_edition(listing)
        assert result is None

    def test_fires_for_collector_keyword(self):
        listing = {
            "title": "Figurine dragon ball",
            "description": "Version collector exclusive",
        }
        result = detect_hidden_edition(listing)
        assert result is not None

    def test_fires_for_numbered_edition_pattern(self):
        listing = {
            "title": "Lithographie signée",
            "description": "Numérotée 12/300",
        }
        result = detect_hidden_edition(listing)
        assert result is not None

    def test_returns_none_when_description_missing(self):
        listing = {"title": "Montre homme", "description": ""}
        result = detect_hidden_edition(listing)
        assert result is None

    def test_fires_for_hors_serie(self):
        listing = {
            "title": "Magazine ancien",
            "description": "Numéro hors-série spécial été",
        }
        result = detect_hidden_edition(listing)
        assert result is not None


# ===================================================================
# 10. detect_vintage_misdated
# ===================================================================

class TestDetectVintageMisdated:
    def test_fires_for_vintage_keywords(self):
        listing = {
            "title": "Fauteuil vintage rétro",
            "description": "Style ancien des années 60",
            "category": "mobilier",
        }
        result = detect_vintage_misdated(listing)
        assert result is not None
        assert result["name"] == "vintage_misdated"
        assert result["weight"] == 10

    def test_does_not_fire_for_vintage_category(self):
        listing = {
            "title": "Fauteuil vintage",
            "description": "Ancien design",
            "category": "vintage et collection",
        }
        result = detect_vintage_misdated(listing)
        assert result is None

    def test_does_not_fire_without_keywords(self):
        listing = {
            "title": "Fauteuil moderne neuf",
            "description": "Design contemporain",
            "category": "mobilier",
        }
        result = detect_vintage_misdated(listing)
        assert result is None

    def test_returns_none_when_text_empty(self):
        listing = {"title": "", "description": "", "category": ""}
        result = detect_vintage_misdated(listing)
        assert result is None

    def test_confidence_increases_with_more_keywords(self):
        few = {
            "title": "Objet vintage",
            "description": "",
            "category": "mobilier",
        }
        many = {
            "title": "Objet vintage ancien rétro antique",
            "description": "Des années 50",
            "category": "mobilier",
        }
        result_few = detect_vintage_misdated(few)
        result_many = detect_vintage_misdated(many)
        assert result_few is not None
        assert result_many is not None
        assert result_many["confidence"] > result_few["confidence"]


# ===================================================================
# 11. detect_undervalued_lot
# ===================================================================

class TestDetectUndervaluedLot:
    def test_fires_for_lot_de_pattern(self):
        listing = {
            "title": "Lot de 5 montres",
            "description": "Différentes marques",
        }
        result = detect_undervalued_lot(listing)
        assert result is not None
        assert result["name"] == "undervalued_lot"
        assert result["weight"] == 15

    def test_fires_for_bundle(self):
        listing = {"title": "Bundle sneakers Nike", "description": ""}
        result = detect_undervalued_lot(listing)
        assert result is not None

    def test_fires_for_ensemble(self):
        listing = {"title": "Ensemble complet vaisselle", "description": ""}
        result = detect_undervalued_lot(listing)
        assert result is not None

    def test_fires_for_pack(self):
        listing = {"title": "Pack de jeux vidéo", "description": ""}
        result = detect_undervalued_lot(listing)
        assert result is not None

    def test_does_not_fire_without_lot_keywords(self):
        listing = {
            "title": "Montre automatique homme",
            "description": "Très bon état",
        }
        result = detect_undervalued_lot(listing)
        assert result is None

    def test_returns_none_when_text_empty(self):
        listing = {"title": "", "description": ""}
        result = detect_undervalued_lot(listing)
        assert result is None


# ===================================================================
# 12. detect_valuable_patina
# ===================================================================

class TestDetectValuablePatina:
    def test_fires_for_patina_in_leather_category(self):
        listing = {
            "title": "Sac cuir patiné",
            "description": "Belle patine naturelle",
            "category": "maroquinerie",
        }
        result = detect_valuable_patina(listing)
        assert result is not None
        assert result["name"] == "valuable_patina"
        assert result["weight"] == 10

    def test_fires_for_distressed_denim(self):
        listing = {
            "title": "Jean délavé vintage",
            "description": "Usure naturelle",
            "category": "denim",
        }
        result = detect_valuable_patina(listing)
        assert result is not None

    def test_does_not_fire_in_wrong_category(self):
        listing = {
            "title": "Ordinateur usé",
            "description": "Usure visible",
            "category": "informatique",
        }
        result = detect_valuable_patina(listing)
        assert result is None

    def test_fires_when_category_missing(self):
        # When category is empty, detector gives benefit of the doubt
        listing = {
            "title": "Sac patiné ancien",
            "description": "",
            "category": "",
        }
        result = detect_valuable_patina(listing)
        assert result is not None

    def test_lower_confidence_without_category(self):
        with_cat = {
            "title": "Sac patiné",
            "description": "",
            "category": "cuir",
        }
        without_cat = {
            "title": "Sac patiné",
            "description": "",
            "category": "",
        }
        result_with = detect_valuable_patina(with_cat)
        result_without = detect_valuable_patina(without_cat)
        assert result_with is not None
        assert result_without is not None
        assert result_with["confidence"] > result_without["confidence"]

    def test_returns_none_when_no_keywords(self):
        listing = {
            "title": "Sac cuir neuf",
            "description": "État neuf",
            "category": "maroquinerie",
        }
        result = detect_valuable_patina(listing)
        assert result is None


# ===================================================================
# 13. detect_provenance_clue
# ===================================================================

class TestDetectProvenanceClue:
    def test_fires_for_boite_dorigine(self):
        listing = {
            "title": "Montre avec boîte d'origine",
            "description": "",
        }
        result = detect_provenance_clue(listing)
        assert result is not None
        assert result["name"] == "provenance_clue"
        assert result["weight"] == 10

    def test_fires_for_certificat(self):
        listing = {
            "title": "Bijou",
            "description": "Avec certificat d'authenticité",
        }
        result = detect_provenance_clue(listing)
        assert result is not None

    def test_fires_for_warranty_card(self):
        listing = {
            "title": "Watch",
            "description": "Includes warranty card and dustbag",
        }
        result = detect_provenance_clue(listing)
        assert result is not None

    def test_fires_for_serial_number(self):
        listing = {
            "title": "Camera",
            "description": "Numéro de série visible sur le boîtier",
        }
        result = detect_provenance_clue(listing)
        assert result is not None

    def test_confidence_increases_with_more_markers(self):
        few = {
            "title": "Montre",
            "description": "Avec certificat",
        }
        many = {
            "title": "Montre",
            "description": (
                "Avec certificat, boîte d'origine, facture, "
                "carte de garantie et dustbag"
            ),
        }
        result_few = detect_provenance_clue(few)
        result_many = detect_provenance_clue(many)
        assert result_few is not None
        assert result_many is not None
        assert result_many["confidence"] > result_few["confidence"]

    def test_does_not_fire_without_keywords(self):
        listing = {
            "title": "Montre homme",
            "description": "Très bon état général",
        }
        result = detect_provenance_clue(listing)
        assert result is None

    def test_returns_none_when_text_empty(self):
        listing = {"title": "", "description": ""}
        result = detect_provenance_clue(listing)
        assert result is None
