import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.database import get_session
from app.models import Deal, Listing, Platform, ScrapeRun, ScrapeStatus

router = APIRouter()


@router.get("/deals")
async def list_deals(
    min_score: int = Query(0, ge=0, le=100),
    platform: Platform | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    query = (
        select(Deal)
        .options(joinedload(Deal.listing))
        .where(Deal.score >= min_score)
        .order_by(Deal.score.desc(), Deal.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if platform:
        query = query.join(Listing).where(Listing.platform == platform)

    result = await session.execute(query)
    deals = result.unique().scalars().all()

    return [
        {
            "id": str(d.id),
            "score": d.score,
            "estimated_market_value": float(d.estimated_market_value) if d.estimated_market_value else None,
            "price_gap_percent": float(d.price_gap_percent) if d.price_gap_percent else None,
            "signals": d.signals,
            "alerted": d.alerted,
            "alerted_at": d.alerted_at.isoformat() if d.alerted_at else None,
            "created_at": d.created_at.isoformat(),
            "listing": {
                "id": str(d.listing.id),
                "platform": d.listing.platform,
                "title": d.listing.title,
                "price": float(d.listing.price),
                "currency": d.listing.currency,
                "url": d.listing.url,
                "images": d.listing.images,
                "location": d.listing.location,
            },
        }
        for d in deals
    ]


@router.get("/deals/{deal_id}")
async def get_deal(
    deal_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
):
    query = (
        select(Deal)
        .options(joinedload(Deal.listing))
        .where(Deal.id == deal_id)
    )
    result = await session.execute(query)
    d = result.unique().scalar_one_or_none()

    if not d:
        raise HTTPException(status_code=404, detail="Deal not found")

    return {
        "id": str(d.id),
        "score": d.score,
        "estimated_market_value": float(d.estimated_market_value) if d.estimated_market_value else None,
        "price_gap_percent": float(d.price_gap_percent) if d.price_gap_percent else None,
        "signals": d.signals,
        "alerted": d.alerted,
        "alerted_at": d.alerted_at.isoformat() if d.alerted_at else None,
        "created_at": d.created_at.isoformat(),
        "listing": {
            "id": str(d.listing.id),
            "platform": d.listing.platform,
            "external_id": d.listing.external_id,
            "title": d.listing.title,
            "description": d.listing.description,
            "price": float(d.listing.price),
            "currency": d.listing.currency,
            "seller_type": d.listing.seller_type,
            "category": d.listing.category,
            "images": d.listing.images,
            "location": d.listing.location,
            "url": d.listing.url,
            "listing_date": d.listing.listing_date.isoformat() if d.listing.listing_date else None,
            "end_date": d.listing.end_date.isoformat() if d.listing.end_date else None,
            "view_count": d.listing.view_count,
            "bid_count": d.listing.bid_count,
        },
    }


@router.get("/stats")
async def get_stats(session: AsyncSession = Depends(get_session)):
    # Total deals count
    total_deals = await session.scalar(select(func.count(Deal.id)))

    # Deals by platform
    platform_query = (
        select(Listing.platform, func.count(Deal.id))
        .join(Deal, Deal.listing_id == Listing.id)
        .group_by(Listing.platform)
    )
    platform_result = await session.execute(platform_query)
    deals_by_platform = {row[0]: row[1] for row in platform_result.all()}

    # Average score
    avg_score = await session.scalar(select(func.avg(Deal.score)))

    # Total listings
    total_listings = await session.scalar(select(func.count(Listing.id)))

    # Alerts sent
    alerts_sent = await session.scalar(
        select(func.count(Deal.id)).where(Deal.alerted.is_(True))
    )

    # Recent scrape runs
    recent_runs_query = (
        select(ScrapeRun)
        .order_by(ScrapeRun.started_at.desc())
        .limit(10)
    )
    recent_runs_result = await session.execute(recent_runs_query)
    recent_runs = recent_runs_result.scalars().all()

    return {
        "total_deals": total_deals or 0,
        "total_listings": total_listings or 0,
        "average_score": round(float(avg_score), 1) if avg_score else 0,
        "alerts_sent": alerts_sent or 0,
        "deals_by_platform": deals_by_platform,
        "recent_scrape_runs": [
            {
                "id": str(r.id),
                "platform": r.platform,
                "status": r.status,
                "started_at": r.started_at.isoformat(),
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                "listings_found": r.listings_found,
                "deals_found": r.deals_found,
            }
            for r in recent_runs
        ],
    }


@router.get("/listings")
async def list_listings(
    platform: Platform | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    query = select(Listing).order_by(Listing.created_at.desc()).limit(limit).offset(offset)
    if platform:
        query = query.where(Listing.platform == platform)

    result = await session.execute(query)
    listings = result.scalars().all()

    return [
        {
            "id": str(l.id),
            "platform": l.platform,
            "external_id": l.external_id,
            "title": l.title,
            "price": float(l.price),
            "currency": l.currency,
            "url": l.url,
            "location": l.location,
            "listing_date": l.listing_date.isoformat() if l.listing_date else None,
            "created_at": l.created_at.isoformat(),
        }
        for l in listings
    ]


@router.post("/scrape/{platform}")
async def trigger_scrape(
    platform: Platform,
    session: AsyncSession = Depends(get_session),
):
    scrape_run = ScrapeRun(
        platform=platform.value,
        status=ScrapeStatus.running,
    )
    session.add(scrape_run)
    await session.commit()
    await session.refresh(scrape_run)

    # TODO: dispatch actual scrape task via Celery / background worker

    return {
        "id": str(scrape_run.id),
        "platform": platform.value,
        "status": "running",
        "message": f"Scrape triggered for {platform.value}",
    }
