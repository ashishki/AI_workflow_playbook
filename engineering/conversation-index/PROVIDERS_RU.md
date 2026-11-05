# Внешние embeddings для Conversation Index — Engineering

Локальная модель остаётся режимом по умолчанию. Если FastEmbed не установлен
или не подходит, можно отдельно выбрать OpenAI, Voyage или Google Gemini.
Внешний провайдер получит текст выбранных сообщений при индексации и
**каждый семантический поисковый запрос**. Ничего не отправляется
автоматически при отсутствии локальной модели. Условие обработки данных и
оплату оценивает владелец до первого вызова.

| Провайдер | Модель по умолчанию | Размерность | Ключ окружения |
|---|---|---|---|
| local | paraphrase-multilingual-MiniLM-L12-v2 | 384 | нет |
| openai | text-embedding-3-small | 384 | OPENAI_API_KEY |
| voyage | voyage-4-lite | 512 | VOYAGE_API_KEY |
| gemini | gemini-embedding-001 | 768 | GEMINI_API_KEY |

## Команды

Увидеть поддерживаемые модели, без API и авторизации:

    python3 engineering/conversation-index/conversation_index.py providers

Предварительный план **без сети и без ключа** (название проекта — фрагмент cwd):

    python3 engineering/conversation-index/conversation_index.py embed \
      --embedding-provider openai --project my-project --plan --max-messages 200

После решения владельца разрешить отправку ограниченного объёма:

    python3 engineering/conversation-index/conversation_index.py embed \
      --embedding-provider openai --project my-project \
      --allow-remote --max-remote-requests 40 \
      --max-remote-characters 50000 --max-messages 200

Для семантического поиска тем же провайдером:

    python3 engineering/conversation-index/conversation_index.py search \
      "почему выбрали SQLite" --mode hybrid \
      --embedding-provider openai --allow-remote --project my-project

Voyage и Gemini: замените значение embedding-provider на voyage или gemini
и настройте переменную окружения VOYAGE_API_KEY или GEMINI_API_KEY. Не
передавайте ключ через аргумент командной строки или разговор с агентом.

Можно выбрать разрешённые модель и размерность через embedding-model и
embedding-dimensions. Например для OpenAI: text-embedding-3-large и 768.
Список сочетаний показывает команда providers.

## Приватность, стоимость, надёжность

- Первое облачное embedding действие требует --allow-remote, двух
  положительных лимитов requests/characters и --project либо
  --allow-all-projects. Для второго варианта используйте
  --exclude-project, чтобы не отправлять уже импортированные
  конфиденциальные проекты. Сам фильтр по cwd не является DLP.
- Лимиты ограничивают число HTTP-вызовов и символов в рамках одной
  команды; они **не являются твёрдым лимитом токенов или долларов**.
  Plan показывает примерный объём текста, не стоимость. При ошибках
  часть запросов может уже тарифицироваться. Проверяйте биллинг API.
- Для поиска требуется отдельный --allow-remote; даже поисковая фраза
  не должна уходить без разрешения. Если совместимых векторов в базе
  нет, запрос к провайдеру не отправляется. Нет автопереключения
  на другую внешнюю модель и нет скрытого fallback после HTTP-ошибки.
- Ключ API читается из окружения, не пишется в SQLite. Ошибки HTTP
  не раскрывают ответ сервера. Но произвольные частные сведения
  в тексте могут уйти вместе с запросом. Редактор известных форматов
  секретов НЕ гарантирует удаление PII и токенов.
- При смене провайдера/модели/размерности прежний вектор для сообщения
  заменяется при успешной переиндексации. Текст, FTS, архив и отметки
  удаления сохраняются. До окончания перехода часть сообщений будет
  доступна лишь по FTS. Текущая модель индексируется по отдельному ключу,
  векторы разных моделей никогда не сравниваются напрямую.
- Для Voyage используется input_type document/query, для Gemini 001
  task_type RETRIEVAL_DOCUMENT/RETRIEVAL_QUERY. Для Gemini 2
  используются опубликованные текстовые инструкции для retrieval.
- Это локальная SQLite с внешним вычислением embeddings, НЕ облачная
  векторная база и НЕ хранение исходного архива у Playbook.

Весь цикл оцениваем на синтетических историях прежде использования личных
сессий. Offline-тесты проверяют структуру запросов через fake HTTP transport.
Реальную API-авторизацию, цену и качество поиска пока не подтверждают.

Первоисточники (проверено 4 ноября 2026):
https://developers.openai.com/api/docs/guides/embeddings
https://docs.voyageai.com/reference/embeddings-api
https://ai.google.dev/gemini-api/docs/embeddings
