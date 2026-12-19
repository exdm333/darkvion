start-btn-app = Open Darkvion
start-title = <b>WELCOME!</b>
start-description = <i>Your personal assistant, ready to help when you least expect it.</i>
start-next = Tap below to learn how to connect DARKVION.
start-text = 
    <b>👋 Welcome!</b>

    <b>{ $bot_name }</b> — <i>your personal assistant, ready to help when you least expect it.</i>

    <b>— What can it do?</b>
    <blockquote>• Notifies you when messages in private chats are deleted or edited.
    • Saves disappearing photos and videos.
    • Supports various animations.
    • Works without an internet connection.</blockquote>

    <b>Press the button below to learn how to connect { $bot_name }.</b>
start-btn-help = Help
start-btn-profile = Profile
start-btn-about = About


connect-text =
    <b>🤖 Connecting { $bot_name }</b>

    <b>— How to connect the bot?</b>
    <blockquote><b>1</b>. Open your Telegram profile
    <b>2</b>. Tap "Edit"
    <b>3</b>. Find the "Chat Automation" section
    <b>4</b>. Enter our bot's username — <code>{ $bot_username }</code></blockquote>

    <i>Next, select your chats and enable "Manage Messages". Telegram Premium users can also connect bots through "Telegram Business" → "Chatbots".</i>

    <b>Press the button below to continue.</b>
connect-btn-group = Support Group
connect-btn-to-settings = Connect
connect-btn-copy-username = Copy { $bot_username }


pin-text = 
    <b>📌 Keep { $bot_name } close</b>

    <i>We recommend pinning <b>{ $bot_name }</b> to your Telegram chat list.</i>

    <b>— This will help you:</b>
    <blockquote>• Keep the bot easily accessible.
    • Find <b>{ $bot_name }</b> among your other chats.
    • Quickly return to its settings and features.</blockquote>

    <i>A small step that makes using <b>{ $bot_name }</b> more convenient.</i>

    <b>Pin the bot and move on to the next step!</b>


premium-text =
    <b>⭐ Unlock more with { $bot_name } Premium!</b>

    <i><b>Premium subscription</b> gives you access to additional bot features and makes your experience even more convenient.</i>

    <b>— What does Premium offer?</b>
    <blockquote>• Access to exclusive features.
    • Additional customization options.
    • Priority access to new features.</blockquote>

    <b>{ $bot_name } Premium</b> — more control, more possibilities.


help-text = 
    <b>{ $bot_name } Help</b>


profile-text =
    <table>
        <tr>
            <td align="center">
                <b>PROFILE</b>
            </td>
        </tr>
    </table>

    <hr>

    <table bordered compact>
        <tr>
            <td align="center">
                <b>Telegram ID</b>
            </td>
            <td align="center"></td>
        </tr>
    </table>
profile-btn-settings = Settings


settings-text = <b>Settings</b>
settings-btn-language = Change →
settings-language-choice = <b>Select a language</b>
settings-language-rejected = This language is already selected!
settings-language-success = Language successfully changed!
settings-btn-notifications = Notifications


notifications-text = <b>Notifications</b>
notifications-btn-delete = Deletions
notifications-btn-edit = Edits


id-text = <b>🔑 Telegram ID:</b> <code>{ $telegram_id }</code>
id-btn-copy = Copy


message-deleted-text = 
    <b>🗑 Message deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <blockquote>💬 { $message }</blockquote>

    📅 <b>{ $date }</b>


message-deleted-photo = 
    <b>🗑 Photo deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <blockquote>💬 { $caption }</blockquote>

    📅 <b>{ $date }</b>


message-deleted-video = 
    <b>🗑 Video deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <blockquote>💬 { $caption }</blockquote>

    📅 <b>{ $date }</b>


message-deleted-video-note = 
    <b>🗑 Video note deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-voice = 
    <b>🗑 Voice message deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-document = 
    <b>🗑 Document deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-audio =
    <b>🗑 Audio deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-sticker =
    <b>🗑 Sticker deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-animation =
    <b>🗑 GIF animation deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-location =
    <b>🗑 Location deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-venue =
    <b>🗑 Venue deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-contact =
    <b>🗑 Contact deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-poll =
    <b>🗑 Poll deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    📅 <b>{ $date }</b>


message-deleted-unknown =
    <b>🗑 Message deleted.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <i>⚠ The user deleted a message whose type could not be identified.</i>

    📅 <b>{ $date }</b>


message-edit-text = 
    <b>✏ Message edited.</b>

    <blockquote>🆔 <code>{ $user_id }</code>
    👤 <b>{ $user_fullname }</b> (<b>{ $user_username }</b>)</blockquote>

    <blockquote>💬 { $old_text } → { $new_text }</blockquote>

    📅 <b>{ $date }</b>


message-origin-user = 
    <blockquote><b>📖 Information</b>
    ┣ ID: <code>{ $user_id }</code>
    ┣ Name: <b>{ $user_fullname }</b>
    ┣ Username: <b>{ $user_username }</b>
    ┗ Sent at: <b>{ $date }</b></blockquote>


message-origin-hidden-user = 
    <blockquote><b>📖 Information</b>
    ┣ ID: <code>{ $user_id }</code>
    ┣ Name: <b>{ $user_fullname }</b>
    ┣ Username: <b>{ $user_username }</b>
    ┗ Sent at: <b>{ $date }</b></blockquote>


commands-help = 
    <b><a href="https://t.me/{ $bot_username }">{ $bot_name }</a> Help</b>

    <blockquote expandable>• help — command guide
    • calc [expression] — calculator</blockquote>


commands-info =
    <blockquote expandable><b>📖 User Information</b>
    ┣ ID: <code>{ $user_id }</code>
    ┣ First name: <b>{ $user_firstname }</b>
    ┣ Last name: <b>{ $user_lastname }</b>
    ┣ Username: <b>{ $user_username }</b>
    ┣ Bot: <b>{ $is_bot }</b>
    ┗ Telegram Premium: <b>{ $is_premium }</b></blockquote>


datetime-just-now = just now
datetime-seconds = { $value } sec.
datetime-minutes = { $value } min.
datetime-hours = { $value } hr.
datetime-days = 
    { $value ->
        [one] { $value } day
        *[other] { $value } days
    }


maintenance-text = Under maintenance
maintenance-short-text = Maintenance


unknown-event-text = Unknown command.


error-event-text = An error occurred.


btn-next = Next ›
btn-back = ‹ Back
btn-start = ‹ Home

cmd-help-title = COMMANDS ({ $count })
cmd-help-global-flags = Global flags
cmd-help-desc = show available commands
flag-to-bot-desc = send the result to your private chat with the bot
cmd-unknown-flag = Unknown flag { $flag }.
cmd-args-required = Missing arguments. Example: { $usage }
cmd-calc-desc = calculate an expression
cmd-calc-error = Check the expression. Use numbers, parentheses and + - * / // % ^.
cmd-rand-desc = random integer in a range
cmd-rand-error = Enter two integers in ascending order between -1 trillion and 1 trillion.
cmd-upper-desc = convert text to uppercase
flag-lower-desc = convert text to lowercase
cmd-edit-failed = Telegram could not edit this message. Check the bot’s permissions. The result was sent here.
cmd-result-too-long = Result too long. Use shorter text.
prefix-label = Command prefix
prefix-help = Use one character, e.g. <code>/prefix #</code>. Restore both defaults with <code>/prefix default</code>.
prefix-saved = Command prefix: <code>{ $prefix }</code>


payment-unavailable = Invoice unavailable. Create another one in Darkvion.
payment-support = <a href="tg://user?id={ $owner }">Contact payment support. Include your payment date and plan.</a>

cmd-fake-desc = show a chat action (default typing, 10 s). Types: typing, photo, video, record_video, voice, audio, file, sticker, location, round, video_note. Use stop to end updates.
cmd-fake-type = Unknown type. Use typing, photo, video, record_video, voice, audio, file, sticker, location, round, video_note or stop.
cmd-fake-duration = Enter an integer from 1 to 300 seconds after the action type or on its own.
cmd-fake-failed = Telegram could not show the action. Check the connection and the bot's permissions in this chat.
cmd-fake-started = Started { $action } for { $seconds } s.
cmd-fake-stopped = Stopped refreshing the chat action.

cmd-success = Command { $command } completed successfully.
cmd-delete-failed = Could not delete the command. Check the bot's permission to delete all messages.
cmd-mode-on = Enabled { $mode } for future messages.
cmd-mode-off = Disabled { $mode }.
cmd-mode-args = Send { $command } without arguments to toggle it.
cmd-bold-desc = toggle bold text
cmd-italic-desc = toggle italic text
cmd-underline-desc = toggle underlined text
cmd-monospace-desc = toggle monospace text
cmd-leet-desc = toggle L33T mode
cmd-kawaii-desc = toggle cute endings and emoji
cmd-tsundere-desc = toggle tsundere mode
cmd-yandere-desc = toggle yandere mode
cmd-switch-desc = fix the Russian or English keyboard layout of the replied-to message
cmd-switch-reply = Reply to a text message with the command and no arguments.
cmd-switch-same = No characters to switch.
cmd-type-desc = animate text one letter at a time
cmd-kawaii-1 = nya~ 🐾
cmd-kawaii-2 = hehe 💗
cmd-kawaii-3 = meow-meow ✨
cmd-tsundere-1 = Don't think I did this just for you!
cmd-tsundere-2 = Hmph… I just had a minute to spare.
cmd-tsundere-3 = Don't let it go to your head, okay?
cmd-yandere-1 = You're all I ever think about… ❤️
cmd-yandere-2 = I wish it could be just the two of us right now.
cmd-yandere-3 = I miss you already. I'll wait for your reply… 🖤
cmd-tsundere-hello = Oh, it's you… Hi. It's not like I was waiting or anything!
cmd-tsundere-how = So, how are you? Just asking, okay?
cmd-tsundere-thanks = Okay, fine, you helped me. T-thanks…
cmd-tsundere-bye = Bye… You can text me later. Not that I'll be waiting!
cmd-tsundere-intro-1 = Listen, I'll only say this once…
cmd-tsundere-intro-2 = Okay, fine…
cmd-tsundere-intro-3 = Actually…
cmd-yandere-hello = You're finally here! Hi, I've been waiting for you… 🖤
cmd-yandere-how = How are you, my love? Tell me every little thing about your day…
cmd-yandere-thanks = Thank you, darling. Nobody understands me the way you do… ❤️
cmd-yandere-bye = See you soon… I'll count the minutes until you're back.
cmd-yandere-intro-1 = Only you get to hear this…
cmd-yandere-intro-2 = You know, my darling…
cmd-yandere-intro-3 = Listen, just between us…
