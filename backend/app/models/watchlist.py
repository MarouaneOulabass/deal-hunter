"""
Watchlist model — Sniper strategy.
Specific items to hunt. When a match is found, alert IMMEDIATELY with highest priority.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID

from app.database import Base


class WatchlistItem(Base):
    __tablename__ = "watchlist_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # What to find
    name = Column(String(255), nullable=False)  # Human label: "Seiko 6139-6002 Pogue"
    keywords = Column(ARRAY(String), nullable=False)  # ["seiko", "6139", "pogue"]
    negative_keywords = Column(ARRAY(String), default=[])  # Exclude: ["quartz", "replica"]
    brand = Column(String(100), nullable=True)
    reference = Column(String(100), nullable=True)  # Exact ref: "6139-6002"

    # Price boundaries
    max_price = Column(Float, nullable=False)  # Max price to pay (EUR)
    target_price = Column(Float, nullable=True)  # Dream price — instant buy
    market_value = Column(Float, nullable=True)  # Known market value for margin calc

    # Where to look
    platforms = Column(ARRAY(String), default=["ebay", "leboncoin", "vinted", "interencheres", "catawiki"])

    # Matching config
    match_all_keywords = Column(Boolean, default=False)  # True = ALL keywords must match, False = ANY
    min_keyword_matches = Column(Integer, default=2)  # Minimum keywords to match (when match_all=False)

    # Status
    active = Column(Boolean, default=True)
    found = Column(Boolean, default=False)  # Set to True when a match is bought
    found_at = Column(DateTime, nullable=True)
    found_listing_url = Column(String(500), nullable=True)

    # Priority: 1 = highest (alert with sound/call), 2 = high (instant message), 3 = normal
    priority = Column(Integer, default=2)

    # Notes
    notes = Column(Text, nullable=True)  # "Cadran bleu preferred, pas le noir"

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<WatchlistItem {self.name} (max: {self.max_price}€)>"
