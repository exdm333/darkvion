start-welcome = <b>Welcome to Darkvion!</b>
    I’ll let you know when someone edits or deletes a message in a connected chat. Tap Start to set up chat automation.
start-open = Start
start-commands = Commands
start-support = Support
start-btn-app = Open Darkvion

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
payment-unavailable = Invoice unavailable. Create another one in Darkvion.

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

app-unavailable = The mini app is not configured yet.
app-commands = Darkvion commands
app-notifications = Notifications
app-profile = Profile
app-settings = Settings
app-connect = How to connect
app-pin = How to pin the chat
app-premium = Darkvion Premium
app-view = View
app-deleted = Message deleted
app-edited = Message edited
app-saved = Disappearing media saved
app-edit-count = Message edited · Edits: { $count }

automation-enabled = Darkvion is connected to Chat Automation. The bot works in your selected chats with the permissions you granted.
automation-disabled = Darkvion is disconnected from Chat Automation. The bot no longer receives new messages from those chats.

support-answered = Darkvion support replied to request #{ $ticket }.
support-read = Open chat
