import asyncio
import logging
from datetime import timedelta

from sqlalchemy import delete, or_, select

from app.database import async_session
from app.models import ShortLink, ShortLinkClick
from app.security import now_utc

logger = logging.getLogger("rantchit.purge_links")
logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")


async def purge() -> None:
    now = now_utc()
    link_cutoff = now - timedelta(days=90)
    click_cutoff = now - timedelta(days=30)
    async with async_session() as db:
        result = await db.execute(
            select(ShortLink.id).where(
                or_(ShortLink.created_at < link_cutoff, ShortLink.expires_at < link_cutoff)
            )
        )
        link_ids = [row[0] for row in result]
        if link_ids:
            await db.execute(delete(ShortLinkClick).where(ShortLinkClick.link_id.in_(link_ids)))
            await db.execute(delete(ShortLink).where(ShortLink.id.in_(link_ids)))
        click_result = await db.execute(
            delete(ShortLinkClick).where(ShortLinkClick.created_at < click_cutoff)
        )
        await db.commit()
        logger.info(
            "Purged expired links=%d recent click rows=%d",
            len(link_ids),
            click_result.rowcount or 0,
        )


if __name__ == "__main__":
    asyncio.run(purge())
