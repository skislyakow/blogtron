import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import List

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm

from app.auth import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    Token,
    User,
    authenticate_user,
    create_access_token,
    get_current_active_user,
)
from app.crud import create_post, delete_post, get_all_posts, get_post, update_post
from app.database import create_db_tables, database
from app.schemas import PostCreate, PostResponse, PostUpdate

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

load_dotenv()

TAGS_METADATA = [
    {
        "name": "posts",
        "description": "Создание, чтение, обновление и удаление постов блога.",
    },
    {
        "name": "auth",
        "description": "Получение JWT-токена для защиты изменяющих операций.",
    },
    {
        "name": "system",
        "description": "Служебные эндпоинты для проверки работы сервиса.",
    },
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up...")
    create_db_tables()
    await database.connect()
    yield
    logger.info("Shutting down...")
    await database.disconnect()


app = FastAPI(
    title="Telegram Blog Bot API",
    description="API для управления постами блога для Telegram бота.",
    version="1.0.0",
    openapi_tags=TAGS_METADATA,
    lifespan=lifespan,
)


# --- Глобальные обработчики ошибок ---


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Возвращает 422 с деталями невалидных входных данных."""
    logger.error("Validation error: %s for URL: %s", exc.errors(), request.url)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": jsonable_encoder(exc.errors()),
            "message": "Некорректные входные данные",
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Возвращает заданный статус, детали и заголовки (например, WWW-Authenticate)."""
    logger.warning(
        "HTTP exception: %s - %s for URL: %s", exc.status_code, exc.detail, request.url
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": exc.detail},
        headers=exc.headers,
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Возвращает 500 для непредвиденных исключений, логируя трассировку."""
    logger.exception("Unhandled exception at URL: %s", request.url)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "message": "Произошла непредвиденная ошибка на сервере. Пожалуйста, попробуйте позже."
        },
    )


@app.get("/", include_in_schema=False)
async def read_root():
    return {"message": "Welcome to the Telegram Blog Bot API!"}


@app.get("/health", tags=["system"], summary="Проверка работоспособности")
async def health_check():
    """Простой эндпоинт для мониторинга и healthcheck'ов."""
    return {"status": "ok"}


@app.post("/token", response_model=Token, tags=["auth"], summary="Получить JWT токен")
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    """Аутентифицирует пользователя и выдаёт access token."""
    user = await authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверное имя пользователя или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@app.post(
    "/posts/",
    response_model=PostResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["posts"],
    summary="Создать новый пост (требуется аутентификация)",
)
async def create_new_post(
    post: PostCreate, current_user: User = Depends(get_current_active_user)
):
    """Создаёт пост с заголовком `title` и текстом `text`."""
    post_id = await create_post(post)
    created_post = await get_post(post_id)
    if not created_post:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve created post.",
        )
    return created_post


@app.get(
    "/posts/",
    response_model=List[PostResponse],
    tags=["posts"],
    summary="Получить все посты",
)
async def read_all_posts():
    """Возвращает все посты, отсортированные по дате создания (сначала новые)."""
    return await get_all_posts()


@app.get(
    "/posts/{post_id}",
    response_model=PostResponse,
    tags=["posts"],
    summary="Получить пост по ID",
)
async def read_post_by_id(post_id: int):
    """Возвращает пост по уникальному идентификатору."""
    post = await get_post(post_id)
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    return post


@app.put(
    "/posts/{post_id}",
    response_model=PostResponse,
    tags=["posts"],
    summary="Обновить существующий пост (требуется аутентификация)",
)
async def update_existing_post(
    post_id: int,
    post: PostUpdate,
    current_user: User = Depends(get_current_active_user),
):
    """Обновляет заголовок и/или текст поста; не переданные поля остаются прежними."""
    existing_post = await get_post(post_id)
    if not existing_post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )

    if not await update_post(post_id, post):
        return existing_post

    updated_post = await get_post(post_id)
    if not updated_post:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve updated post after update.",
        )
    return updated_post


@app.delete(
    "/posts/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["posts"],
    summary="Удалить пост (требуется аутентификация)",
)
async def delete_existing_post(
    post_id: int, current_user: User = Depends(get_current_active_user)
):
    """Удаляет пост по уникальному идентификатору."""
    if not await delete_post(post_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
