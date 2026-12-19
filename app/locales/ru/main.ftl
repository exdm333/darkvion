start-btn-app = Открыть Darkvion
-PROJECT_NAME = DARKVION

start-title = <b>ДОБРО ПОЖАЛОВАТЬ!</b>
start-description = <i>Бот, который поможет в самых неожиданных моментах.</i>
start-next = Жми кнопку ниже чтобы узнать, как подключить { -PROJECT_NAME } ➜
start-btn-profile = Профиль
start-btn-help = Помощь
start-btn-about = О нас


connect-title = <b>ПОДКЛЮЧЕНИЕ { -PROJECT_NAME }</b>
connect-table-head-step = <b>Шаг</b>
connect-table-head-action = <b>Действие</b>
connect-table-step-one = 
    <b>Скопируйте { $bot_username }</b>
    <br><br>
    <i>Нажмите кнопку «<b>{ connect-btn-copy-username }</b>», чтобы скопировать имя бота.</i>
connect-table-step-two = 
    <b>Откройте настройки</b>
    <br><br>
    <i>Нажмите кнопку «<b>{ connect-btn-to-settings }</b>», чтобы перейти к настройкам профиля Telegram.</i>
connect-table-step-three = 
    <b>Подключите { -PROJECT_NAME }</b>
    <br><br>
    <i>Найдите раздел «<b>Автоматизация чатов</b>», вставьте скопированное имя бота в соответствующее поле и нажмите «<b>Добавить</b>».</i>
connect-next = <b>Жми кнопку ниже чтобы продолжить ➜</b>
connect-btn-copy-username = Скопировать { $bot_username }
connect-btn-to-settings = Подключиться


profile-title = <b>ПРОФИЛЬ</b>
profile-id-text = <b>Telegram ID</b>
profile-name-text = <b>Имя</b>
profile-username-text = <b>Имя пользователя</b>
profile-created-at-text = <b>Дата регистрации</b>
profile-btn-settings = Настройки


settings-text = <b>Настройки</b>
settings-btn-language = Изменить →
settings-language-choice = <b>Выберите язык</b>
settings-language-rejected = Язык уже установлен!
settings-language-success = Язык успешно изменён!
settings-btn-notifications = Уведомления


notifications-text = <b>Уведомления</b>
notifications-btn-delete = Удаление
notifications-btn-edit = Редактирование

message-deleted-text = 
    <b>🗑 Сообщение удалено.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <blockquote>💬 { $message }</blockquote>

    📅 <b>{ $date }</b>


message-deleted-photo = 
    <b>🗑 Фото удалено.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <blockquote>💬 { $caption }</blockquote>

    📅 <b>{ $date }</b>


message-deleted-video = 
    <b>🗑 Видео удалено.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <blockquote>💬 { $caption }</blockquote>

    📅 <b>{ $date }</b>


message-deleted-video-note = 
    <b>🗑 Кружок удален.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-voice = 
    <b>🗑 Голосовое сообщение удалено.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-document = 
    <b>🗑 Документ удален.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-audio =
    <b>🗑 Аудио удалено.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-sticker =
    <b>🗑 Стикер удален.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-animation =
    <b>🗑 GIF-анимация удалена.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-location =
    <b>🗑 Локация удалена.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-venue =
    <b>🗑 Место удалено.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-contact =
    <b>🗑 Контакт удален.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-poll =
    <b>🗑 Опрос удален.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-unknown =
    <b>🗑 Сообщение удалено.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <i>⚠ Пользователь удалил сообщение, тип которого мы не смогли распознать.</i>

    📅 <b>{ $date }</b>


message-edit-title = <b>СООБЩЕНИЕ ОТРЕДАКТИРОВАНО</b>
message-edit-author-title = <b>АВТОР СООБЩЕНИЯ</b>
message-edit-id-text = <b>Telegram ID</b>
message-edit-fullname-text = <b>Имя</b>
message-edit-username-text = <b>Имя пользователя</b>
message-edit-old-text = <b>БЫЛО</b>
message-edit-new-text = <b>СТАЛО</b>

message-origin-user = 
    <blockquote><b>📖 Информация</b>
    ┣ ID: <code>{ $user_id }</code>
    ┣ Имя: <b>{ $user_fullname }</b>
    ┣ Username: <b>{ $user_username }</b>
    ┗ Дата отправки: <b>{ $date }</b></blockquote>


message-origin-hidden-user = 
    <blockquote><b>📖 Информация</b>
    ┣ ID: <code>{ $user_id }</code>
    ┣ Имя: <b>{ $user_fullname }</b>
    ┣ Username: <b>{ $user_username }</b>
    ┗ Дата отправки: <b>{ $date }</b></blockquote>


commands-help = 
    <b><a href="https://t.me/{ $bot_username }">{ $bot_name }</a> Help</b>

    <blockquote expandable>• help — помощь по командам
    • calc [выражение] — калькулятор</blockquote>


commands-info =
    <blockquote expandable><b>📖 Информация о пользователе</b>
    ┣ ID: <code>{ $user_id }</code>
    ┣ Имя: <b>{ $user_firstname }</b>
    ┣ Фамилия: <b>{ $user_lastname }</b>
    ┣ Username: <b>{ $user_username }</b>
    ┣ Бот: <b>{ $is_bot }</b>
    ┗ Telegram Premium: <b>{ $is_premium }</b></blockquote>


datetime-just-now = только что
datetime-seconds = { $value } сек.
datetime-minutes = { $value } мин.
datetime-hours = { $value } ч.
datetime-days = 
    { $value ->
        [one] { $value } день
        [few] { $value } дня
        [many] { $value } дней
        *[other] { $value } дня
    }


maintenance-text = Тех работы
maintenance-short-text = Тех работы


unknown-event-text = Неизвестная команда.


error-event-text = Произошла ошибка.


btn-next = Далее ›
btn-back = ‹ Назад
btn-start = ‹ В начало


cmd-help-title = КОМАНДЫ ({ $count })
cmd-help-global-flags = Общие флаги
cmd-help-desc = помощь по командам

flag-to-bot-desc = отправить ответ в лс бота

cmd-not-found = ❌ Команда <code>{ $prefix }{ $name }</code> не найдена. Список команд — <code>{ $prefix }help</code>
cmd-unknown-flag = Неизвестный флаг { $flag }.
cmd-args-required = Укажите параметры. Пример: { $usage }
cmd-calc-desc = вычислить выражение
cmd-calc-error = Проверьте выражение. Допустимы числа, скобки и операции + − * / // % ^.
cmd-rand-desc = случайное целое число в заданном диапазоне
cmd-rand-error = Укажите два целых числа от меньшего к большему в пределах ±1 000 000 000 000.
cmd-upper-desc = перевести текст в верхний регистр
flag-lower-desc = перевести в нижний регистр
cmd-edit-failed = Telegram не разрешил изменить сообщение. Проверьте права бота на управление сообщениями. Результат отправлен сюда.
cmd-result-too-long = Результат слишком длинный. Сократите текст.
prefix-label = Префикс команд
prefix-help = Укажите один символ, например <code>/prefix #</code>. Вернуть точку и восклицательный знак — <code>/prefix default</code>.
prefix-saved = Префикс команд: <code>{ $prefix }</code>


payment-unavailable = Счёт недоступен. Создайте новый в Darkvion.
payment-support = <a href="tg://user?id={ $owner }">Связаться с администратором по оплате. Укажите дату и тариф.</a>

cmd-fake-desc = показать действие в чате (по умолчанию typing, 10 с). Типы: typing, photo, video, record_video, voice, audio, file, sticker, location, round, video_note. stop прекращает продление.
cmd-fake-type = Неизвестный тип. Доступны typing, photo, video, record_video, voice, audio, file, sticker, location, round, video_note, stop.
cmd-fake-duration = Укажите целое число секунд от 1 до 300 после типа действия или вместо него.
cmd-fake-failed = Telegram не разрешил показать действие. Проверьте подключение и права бота в этом чате.
cmd-fake-started = Действие { $action } запущено на { $seconds } с.
cmd-fake-stopped = Продление статуса остановлено.

cmd-success = Команда { $command } успешно выполнена.
cmd-delete-failed = Не удалось удалить команду из диалога. Проверьте право бота удалять все сообщения.
cmd-mode-on = Режим { $mode } включён для следующих сообщений.
cmd-mode-off = Режим { $mode } выключен.
cmd-mode-args = Для переключения отправьте { $command } без параметров.
cmd-bold-desc = включить или выключить жирный текст
cmd-italic-desc = включить или выключить курсив
cmd-underline-desc = включить или выключить подчёркивание
cmd-monospace-desc = включить или выключить моноширинный шрифт
cmd-leet-desc = переключить режим L33T
cmd-kawaii-desc = переключить милые окончания и эмодзи
cmd-tsundere-desc = переключить режим цундере
cmd-yandere-desc = переключить режим яндере
cmd-switch-desc = исправить раскладку RU/EN в сообщении, на которое вы ответили
cmd-switch-reply = Ответьте командой на текстовое сообщение без дополнительных параметров.
cmd-switch-same = Не нашлось символов для смены раскладки.
cmd-type-desc = показать текст по буквам
cmd-kawaii-1 = ня~ 🐾
cmd-kawaii-2 = хи-хи 💗
cmd-kawaii-3 = мур-мур ✨
cmd-tsundere-1 = И не думай, что я специально для тебя стараюсь!
cmd-tsundere-2 = Хмпф… Просто у меня есть минутка.
cmd-tsundere-3 = Только не зазнавайся, ладно?
cmd-yandere-1 = Я ведь всё время думаю о тебе… ❤️
cmd-yandere-2 = Мне так хочется, чтобы сейчас были только мы вдвоём.
cmd-yandere-3 = Я уже скучаю и жду твоего ответа… 🖤
cmd-tsundere-hello = О, это ты… Привет. Я вообще-то никого не жду!
cmd-tsundere-how = Ну и как ты там? Я просто так спрашиваю, ясно?
cmd-tsundere-thanks = Ладно, признаю, ты мне помог. С-спасибо…
cmd-tsundere-bye = Ну, пока… Если что, можешь написать. Только не думай, что я буду ждать!
cmd-tsundere-intro-1 = Слушай, скажу только один раз…
cmd-tsundere-intro-2 = Ладно, так уж и быть…
cmd-tsundere-intro-3 = Вообще-то…
cmd-yandere-hello = Наконец-то ты здесь! Привет, я так ждала нашей встречи… 🖤
cmd-yandere-how = Как ты, моё счастье? Хочу знать всё о твоём дне…
cmd-yandere-thanks = Спасибо, моё сокровище. Никто не понимает меня так, как ты… ❤️
cmd-yandere-bye = До встречи… Буду считать минуты до твоего возвращения.
cmd-yandere-intro-1 = Только тебе скажу…
cmd-yandere-intro-2 = Знаешь, моё счастье…
cmd-yandere-intro-3 = Послушай, это между нами…
