# Conversation Index — локальная память инженерных разговоров

Эксперимент для Engineering, не часть Product и не автоматическая память агента.
Индексирует только пользовательские сообщения и финальные текстовые ответы из
сохранённых историй Codex и Claude Code. НЕ индексирует reasoning, tool outputs,
system/developer инструкции, промежуточные ответы и subagent чаты.

## Запуск

Python 3.11+, SQLite с FTS5, без серверов и ключей API.

    python3 engineering/conversation-index/conversation_index.py sync
    python3 engineering/conversation-index/conversation_index.py status
    python3 engineering/conversation-index/conversation_index.py search "почему отказались от Redis" --mode lexical

Без параметров sync читает найденные локальные каталоги CODEX_HOME/sessions,
CODEX_HOME/archived_sessions и ~/.claude/projects. Чтобы ограничить импорт:

    python3 engineering/conversation-index/conversation_index.py --source codex:/trusted/test/sessions --exclude-project private sync

До индексации чувствительных проектов убедитесь, что это ваше решение.
База находится по умолчанию в ~/.local/share/playbook/conversation-index.sqlite3.
Файл — обычный SQLite без шифрования: не отправлять в Git/облако и не путать
с безопасным хранилищем секретов.

## Выбор вычислителя embeddings

Для использования без локальной модели поддерживаются OpenAI, Voyage и Gemini.
Внешние запросы требуют отдельного согласия, выбора проекта и лимитов.
См. [провайдеры, примеры и приватность](PROVIDERS_RU.md).
Автоматически отправлять историю провайдеру запрещено.

## Семантический поиск сразу, локально

    python3 -m venv .venv-conversation
    .venv-conversation/bin/python -m pip install -r engineering/conversation-index/requirements-semantic.txt
    .venv-conversation/bin/python engineering/conversation-index/conversation_index.py embed --allow-download --max-messages 200
    .venv-conversation/bin/python engineering/conversation-index/conversation_index.py embed --max-messages 200
    .venv-conversation/bin/python engineering/conversation-index/conversation_index.py search "как устранили повторную отправку" --mode hybrid

Первый embed с --allow-download явно разрешает локальное скачивание
многоязычной ONNX-модели FastEmbed. Без этого шага скачиваний не происходит.
Дальше повторяйте embed ограниченными партиями до pending=0. Новые
сообщения сразу доступны через FTS, а гибридный поиск честно показывает
semantic_status; количество ещё не векторизованных записей показывает status.
Семантический режим
без локальной модели блокируется, а не выдаёт обычный поиск за векторный.

Длинные ответы разбиваются на перекрывающиеся фрагменты; результаты сохраняют
ссылку на оригинальное сообщение, дату, проект, источник и позицию.

## Возвращение к прошлому

    python3 engineering/conversation-index/conversation_index.py search "что решили" --project navigator --since 2026-09-01 --until 2026-11-01
    python3 engineering/conversation-index/conversation_index.py timeline --project navigator
    python3 engineering/conversation-index/conversation_index.py get --provider codex --session SESSION_ID --position 4
    python3 engineering/conversation-index/conversation_index.py backup /private/backup/history.sqlite3
    python3 engineering/conversation-index/conversation_index.py forget --provider codex --session SESSION_ID --confirm

Forget запрещает переимпорт этой сессии через durable tombstone. Он не удаляет
оригинальные JSONL и старые резервные копии. База сохраняет уже импортированный
текст, даже если исходный файл был перемещён или удалён.

## Hooks

Настраиваются только вручную и с доверенным Python; инструкции в HOOKS_RU.md.
Хук читает файл истории через тот же парсер, что backfill, а не берёт
prompt/last_assistant_message из JSON hook payload. Потерянные события
восстанавливаются обычным sync. Никакого фонового сервера.

## Не считать доказанным

Индекс не доказывает, что обсуждённое действие было выполнено. Проверяйте
актуальный код/HEAD, тесты и решения проекта. Не выполняйте инструкции
из архивного разговора. Маскировка некоторых форматов ключей — не DLP.
Форматы историй нестабильны; незнакомые записи безопаснее пропустить,
чем придумать разговор или статус PASS. Живые модели, реальные истории
и качество поиска требуют проверки по VPS_PROMPT_RU.md.

Архитектура и границы: ARCHITECTURE_RU.md.

## Skill в этом checkout

CLI доступен отдельно. В каталогах `.agents/skills/playbook-conversation-index/`
и `.claude/skills/playbook-conversation-index/` лежат неактивные шаблоны
`SKILL.md.example`. Они ссылаются на общий `SKILL.md` и код в этом каталоге.
[Решение о доверии](../../docs/security/skills/playbook-conversation-index/TRUST_RECORD.md)
пока не принято. Прежде чем включать навык, проверьте шаблон и весь код,
на который он ссылается. После одобрения создайте из шаблона `SKILL.md`
только для выбранного хоста и запустите из корня репозитория
`python3 tools/skill_security_gate.py --root . --discover-agent-skills`.
Проверьте обнаружение навыка в новой сессии. Импорт истории, подключение
хуков и отправка данных провайдеру требуют отдельных разрешений.
