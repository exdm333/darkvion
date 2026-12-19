def service_text(kind, value):
    if kind in ("passport_data", "paid_media", "web_app_data"):
        return ""
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, list):
        return "\n".join(filter(None, (service_text(kind, part) for part in value)))
    if not isinstance(value, dict):
        return ""
    if kind == "rich_message":
        return "".join(service_text(kind, value[k]) for k in ("blocks", "text", "texts", "content", "children") if k in value)
    lines = []
    for key in ("name", "title", "description", "text", "first_name", "last_name", "username",
                "address", "button_text", "currency", "total_amount", "message_auto_delete_time",
                "winner_count", "duration", "message_id"):
        if isinstance(value.get(key), (int, str)):
            lines.append(str(value[key]))
    for task in value.get("tasks") or []:
        lines.append(("[x] " if task.get("completion_date") else "[ ] ") + task.get("text", ""))
    return "\n".join(lines)[:16000]
