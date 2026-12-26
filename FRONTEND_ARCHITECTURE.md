# Sonary · Интерфейс

## Страница

Страницы наследуют `templates/layouts/app.html`. Внешний `layouts/player_shell.html` сохраняет плеер при навигации. Высота iframe учитывает закреплённые панели. Используйте обычные ссылки и `SonaryNavigation.go`. Подключайте файлы через `url_for('static', filename=...)`. Flask добавляет версию по времени изменения. После изменения Jinja перезапустите Flask и обновите внешнюю страницу.

## Переиспользование компонентов

- Макрос `editor` из `components/editor.html` объединяет создание и редактирование трека с редактором плейлиста. Передайте идентификаторы, action, заголовок и текст кнопки, в блоке call разместите CSRF и поля. Примеры есть в `modals/track_creation.html` и `modals/playlist_creation.html`. Кнопки отмены имеют type="button". Для подтверждения удаления используйте `confirmation` из `modals/delete_dialogs.html`.
- `SonaryModal.bindEditor` обрабатывает отмену, крестик, фон и Escape. На reset отменяйте запросы и освобождайте ресурсы. На sonary:discard обновляйте зависимые поля после сброса. aria-busy защищает отправленную форму. Выбор аудио только читает теги, сохранение запускает submit. Временными URL и data-media-preview управляет media-crop.js.
- В `components/otp_input.html` берите auth_challenge для входа и регистрации, challenge для вложенной формы Security. Параметр method задаёт префикс атрибутов login, registration или flow. Описание способа, получателя, альтернативы и доступность отправки обновляйте по ответу сервера в landing-flow.js или security-settings.js. Для TOTP скрывайте отправку. Используйте SonaryInputs.sync, cooldown и resendLabel. Переключатель видимости пароля добавляется автоматически.
- `components/cards/track_card.html` предоставляет track_card, track_actions и progress. Calendar клонирует карточку из template. Для коротких строк используйте profile_track_card с контекстом profile, playlist, picker или queue. Удаление из очереди работает свайпом, ручка отвечает за сортировку.
- SonaryUI.notify показывает одно сообщение на 3 секунды или на 5 для error. notifyNext передаёт результат следующей странице. SonaryUI.popover позиционирует меню очереди и плейлистов.

## Стили и перевод

База находится в style.css, общие формы и панели в app-unified.css, адаптивная компоновка в mobile.css. Используйте переменные --theme-*, --radius-control, --field-size и --field-gap. Палитры задают theme-dark.css и theme-light.css. Поля OTP оформляет auth-inputs.css, настройки — security.css.

music-layout.css подключается последним. Размеры задаёт контейнер карточки. Описание прокручивается по вертикали. Заголовки регистрирует music-marquee.js через MutationObserver и ResizeObserver. Новый текстовый вариант добавляйте в общий список селекторов и ограничивайте его ширину. Сохраняйте статичное многоточие для reduced motion.

Подписи добавляйте парой в static/localaise-ru.json и static/localaise-en.json. Пользовательские тексты помечайте data-no-i18n. Проверяйте смену языка без повторной инициализации формы и таймеров.
