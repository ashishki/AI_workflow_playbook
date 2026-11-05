# Необязательные hooks

Сначала проверьте обычный sync. Hooks не включаются автоматически, так как
изменяют настройки Codex/Claude и требуют доверия. Замените /ABS/ на
абсолютный путь к своему checkout; объединяйте JSON с существующими настройками,
НЕ перезаписывайте их. Используйте Python с доступом к приватной SQLite.

Пример для ~/.codex/hooks.json:

    {
      "hooks": {
        "Stop": [{
          "hooks": [{
            "type": "command",
            "command": "python3 /ABS/AI_workflow_playbook/engineering/conversation-index/conversation_index.py hook --provider codex",
            "async": true,
            "timeout": 90
          }]
        }]
      }
    }

Пример секции для ~/.claude/settings.json:

    {
      "hooks": {
        "Stop": [{
          "hooks": [{
            "type": "command",
            "command": "python3 /ABS/AI_workflow_playbook/engineering/conversation-index/conversation_index.py hook --provider claude",
            "async": true,
            "timeout": 90
          }]
        }]
      }
    }

В Codex может понадобиться явный trust approval нового hook. Stop асинхронен;
SessionEnd может запускаться поздно, поэтому sync остаётся обязательным
способом восстановления пропущенного. Хук принимает только transcript_path,
проверяет разрешённые source roots и читает только persisted JSONL; prompt и
last_assistant_message из hook JSON не копируются в базу. Если файл вне root,
запрос отклоняется, а не получает дополнительные права.

После подключения проверьте синтетическую сессию и пустой ответ, stop и
повторный sync, отсутствие tools/reasoning/subagents и дублей. Не запускайте
hooks с расширенными правами и не обходите host protection.

Ссылки: https://learn.chatgpt.com/docs/hooks и
https://code.claude.com/docs/en/hooks (4 ноября 2026).
