import datetime
from typing import List, Optional

from databases.interfaces import Record

from app.database import database
from app.models import posts
from app.schemas import PostCreate, PostUpdate


def utc_now() -> datetime.datetime:
    """Наивное UTC-время, совместимое с колонкой SQLAlchemy DateTime."""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


async def create_post(post: PostCreate) -> int:
    query = posts.insert().values(
        title=post.title, text=post.text, created_at=utc_now()
    )
    return await database.execute(query)


async def get_all_posts() -> List[Record]:
    query = posts.select().order_by(posts.c.created_at.desc())
    return await database.fetch_all(query)


async def get_post(post_id: int) -> Optional[Record]:
    query = posts.select().where(posts.c.id == post_id)
    return await database.fetch_one(query)


async def update_post(post_id: int, post: PostUpdate) -> bool:
    # exclude_none защищает от записи NULL в обязательные поля при {"title": null}.
    update_data = post.model_dump(exclude_unset=True, exclude_none=True)
    if not update_data:
        return False

    query = posts.update().where(posts.c.id == post_id).values(**update_data)
    result = await database.execute(query)
    return result > 0


async def delete_post(post_id: int) -> bool:
    query = posts.delete().where(posts.c.id == post_id)
    result = await database.execute(query)
    return result > 0
