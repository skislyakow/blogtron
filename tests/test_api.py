async def test_root_and_health(client):
    assert (await client.get("/")).json() == {
        "message": "Welcome to the Telegram Blog Bot API!"
    }
    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}


async def test_protected_endpoints_require_token(client):
    for method, url in (
        ("post", "/posts/"),
        ("put", "/posts/1"),
        ("delete", "/posts/1"),
    ):
        response = await client.request(method, url, json={"title": "t", "text": "x"})
        assert response.status_code == 401
        assert response.headers.get("www-authenticate") == "Bearer"


async def test_invalid_token(client):
    response = await client.post(
        "/posts/",
        json={"title": "t", "text": "x"},
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert response.status_code == 401


async def test_full_crud_flow(client, auth_headers):
    created = await client.post(
        "/posts/",
        json={"title": "Первый пост", "text": "Текст поста"},
        headers=auth_headers,
    )
    assert created.status_code == 201
    post = created.json()
    assert post["id"] > 0
    assert post["title"] == "Первый пост"
    assert "created_at" in post

    listing = await client.get("/posts/")
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()] == [post["id"]]

    detail = await client.get(f"/posts/{post['id']}")
    assert detail.status_code == 200
    assert detail.json()["text"] == "Текст поста"

    updated = await client.put(
        f"/posts/{post['id']}",
        json={"title": "Новый заголовок"},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Новый заголовок"
    assert updated.json()["text"] == "Текст поста"

    deleted = await client.delete(f"/posts/{post['id']}", headers=auth_headers)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert (await client.get(f"/posts/{post['id']}")).status_code == 404


async def test_null_fields_do_not_overwrite_post(client, auth_headers):
    created = await client.post(
        "/posts/", json={"title": "Оригинал", "text": "Текст"}, headers=auth_headers
    )
    post_id = created.json()["id"]

    response = await client.put(
        f"/posts/{post_id}",
        json={"title": None, "text": None},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Оригинал"
    assert response.json()["text"] == "Текст"


async def test_validation_errors(client, auth_headers):
    response = await client.post(
        "/posts/", json={"title": "", "text": ""}, headers=auth_headers
    )
    assert response.status_code == 422
    body = response.json()
    assert isinstance(body["detail"], list)
    assert body["message"] == "Некорректные входные данные"


async def test_not_found_and_empty_update(client, auth_headers):
    assert (await client.get("/posts/999")).status_code == 404
    assert (
        await client.put("/posts/999", json={}, headers=auth_headers)
    ).status_code == 404
    assert (await client.delete("/posts/999", headers=auth_headers)).status_code == 404

    created = await client.post(
        "/posts/",
        json={"title": "Без изменений", "text": "Текст"},
        headers=auth_headers,
    )
    post_id = created.json()["id"]
    noop = await client.put(f"/posts/{post_id}", json={}, headers=auth_headers)
    assert noop.status_code == 200
    assert noop.json() == created.json()
