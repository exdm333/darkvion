start-welcome = <b>Добро пожаловать в Darkvion!</b>
    Я уведомлю вас, если в подключённом чате изменят или удалят сообщение. Нажмите «Начать», чтобы настроить автоматизацию.
start-open = Начать
start-commands = Команды
start-support = Поддержка
start-btn-app = Открыть Darkvion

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
payment-unavailable = Счёт недоступен. Создайте новый в Darkvion.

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

app-unavailable = Мини-приложение пока не настроено.
app-commands = Команды Darkvion
app-notifications = Уведомления
app-profile = Профиль
app-settings = Настройки
app-connect = Как подключить
app-pin = Как закрепить чат
app-premium = Darkvion Premium
app-view = Посмотреть
app-deleted = Сообщение удалено
app-edited = Сообщение изменено
app-saved = Исчезающее медиа сохранено
app-edit-count = Сообщение изменено · Правок: { $count }

automation-enabled = Darkvion подключён к «Автоматизации чатов». Бот работает в выбранных чатах в рамках выданных разрешений.
automation-disabled = Darkvion отключён от «Автоматизации чатов». Бот больше не получает новые сообщения из этих чатов.

support-answered = Поддержка Darkvion ответила на обращение №{ $ticket }.
support-read = Открыть чат
