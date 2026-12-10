from bot.main import back_to_list_keyboard, build_posts_keyboard, format_post


def test_posts_keyboard_pagination():
    posts = [{"id": i, "title": f"Пост {i}"} for i in range(1, 13)]

    markup, page, total_pages = build_posts_keyboard(posts)
    assert (page, total_pages) == (0, 2)
    buttons = [b for row in markup.inline_keyboard for b in row]
    assert len(buttons) == 9  # 8 постов + кнопка «Вперёд»
    assert buttons[0].callback_data == "post_1"
    assert buttons[-1].callback_data == "posts_page_1"

    markup, page, total_pages = build_posts_keyboard(posts, 1)
    assert (page, total_pages) == (1, 2)
    buttons = [b for row in markup.inline_keyboard for b in row]
    assert len(buttons) == 5  # 4 поста + кнопка «Назад»
    assert buttons[0].callback_data == "post_9"
    assert buttons[-1].callback_data == "posts_page_0"

    # Запрошенная страница за пределами диапазона ограничивается последней.
    _, page, _ = build_posts_keyboard(posts, 99)
    assert page == 1


def test_format_post_escapes_html():
    post = {
        "title": "<script>Внимание & importance</script>",
        "text": "Текст <b>жирный</b> & ещё",
        "created_at": "2026-01-02T03:04:05.123456",
    }
    result = format_post(post)
    assert "&lt;script&gt;" in result
    assert "&lt;b&gt;жирный&lt;/b&gt;" in result
    assert "&amp;" in result
    assert "<script>" not in result
    assert "02.01.2026 03:04 UTC" in result


def test_back_button():
    markup = back_to_list_keyboard()
    assert markup.inline_keyboard[0][0].callback_data == "posts_page_0"
