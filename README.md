# Лабораторная работа №2: Docker

**Выполнил:** Морозов Андрей  
**Группа:** M8О-103БВ-26

---

## 1. Цель работы
Освоить базовый рабочий цикл Docker для приложения: сборку многоэтапного образа, проброс портов, передачу конфигурации через переменные окружения, сохранение данных между перезапусками контейнеров с помощью Docker volume и работу с монтированием в режиме «только для чтения» (`read-only`).

---

## 2. Структура проекта

```text
docker_lab2/
├── app.py              # HTTP-сервис на Flask со счётчиком обращений и обработкой ошибок записи
├── requirements.txt    # Зафиксированные зависимости проекта с точными версиями
├── Dockerfile          # Многоэтапная (multi-stage) инструкция сборки облегчённого образа
├── .dockerignore       # Список файлов и директорий, исключаемых из контекста сборки
└── .env                # Файл с переменными окружения (порт и путь к файлу счётчика)
```

---

## 3. Описание ключевых решений

* **Порядок слоёв при сборке образа:** В `Dockerfile` использована многоэтапная сборка (`multi-stage build`) на базе облегчённого образа `python:3.12-slim`. На первом этапе (`builder`) создаётся виртуальное окружение `/opt/venv`, куда копируется `requirements.txt` и устанавливаются зависимости, а код приложения (`app.py`) копируется на финальном этапе в самом конце. Поскольку библиотеки меняются значительно реже исходного кода, Docker кэширует слой с зависимостями и при изменении `app.py` пересобирает только последний слой.
* **Контекст сборки (`.dockerignore`):** Из контекста сборки исключены локальное виртуальное окружение (`venv`), кэш Python (`__pycache__`, `*.pyc`), служебные файлы ОС (`.DS_Store`), история Git (`.git`) и локальный файл `.env`. Это уменьшает размер отправляемого контекста, предотвращает попадание платформозависимых библиотек macOS внутрь Linux-контейнера и не зашивает конфигурацию внутрь образа.
* **Возможность записи в Docker volume:** Внутри образа заранее создана директория `/data` (`RUN mkdir -p /data`), которая используется как точка монтирования тома `myvol` (`-v myvol:/data`). При запуске контейнера от имени `root` (по умолчанию в `python:3.12-slim`) приложение имеет полные права на создание и перезапись файла `/data/counter.txt` внутри подключённого тома.
* **Обработка ошибки записи при `read-only` монтировании:** Операция открытия и перезаписи файла в эндпоинте `/inc` обёрнута в блок `try ... except OSError as e`. При монтировании тома с флагом `:ro` ядро ОС запрещает модификацию файловой системы и выбрасывает исключение `PermissionError` / `OSError` (`[Errno 30] Read-only file system`). Сервис перехватывает исключение без аварийного завершения процесса и возвращает HTTP-статус `500` вместе с JSON-объектом, содержащим описание ошибки, системные детали, путь к файлу и идентификатор контейнера.
* **Чтение переменных окружения (`dotenv`):** В начале `app.py` вызывается функция `load_dotenv()` из библиотеки `python-dotenv`, после чего значения порта (`PORT`) и пути к файлу (`DATA_FILE`) считываются через `os.getenv()`. При запуске контейнера переменные передаются снаружи с помощью флага `--env-file .env`.

---

## 4. Инструкция по запуску

### Сборка образа
```bash
docker build --no-cache -t counter-app .
```

### Создание Docker volume
```bash
docker volume create myvol
```

### Сценарий `rw` (чтение и запись)
Запуск контейнера с пробросом порта `8000`, передачей `.env` и монтированием тома с правами на запись:
```bash
docker run -d --name app_rw -p 8000:8000 --env-file .env -v myvol:/data counter-app
```
Проверка эндпоинтов:
```bash
curl -i http://localhost:8000/inc
curl -i http://localhost:8000/view
```
Остановка и удаление контейнера:
```bash
docker rm -f app_rw
```

### Сценарий `ro` (только чтение)
Запуск контейнера с тем же томом, смонтированным в режиме `read-only` (`:ro`):
```bash
docker run -d --name app_ro -p 8000:8000 --env-file .env -v myvol:/data:ro counter-app
```
Проверка чтения и попытка записи:
```bash
curl -i http://localhost:8000/view
curl -i http://localhost:8000/inc
```
Остановка и удаление контейнера:
```bash
docker rm -f app_ro
```

### Сценарий `volume` (сохранение данных между перезапусками)
Повторный запуск нового контейнера с ранее созданным томом `myvol`:
```bash
docker run -d --name app_vol -p 8000:8000 --env-file .env -v myvol:/data counter-app
curl -i http://localhost:8000/inc
docker volume inspect myvol
```

---

## 5. Лог успешного прогона сценариев

### Сценарий `rw` (чтение и запись)

**Выполненные команды:**
```bash
docker volume create myvol
docker run -d --name app_rw -p 8000:8000 --env-file .env -v myvol:/data counter-app
curl -i http://localhost:8000/inc
curl -i http://localhost:8000/inc
curl -i http://localhost:8000/view
```

**Фактический вывод:**
```text
myvol
0cb2cd5fac945c0f87ef1d44a2a349af306bfbfbd36f628f3a6916dc82dd562c

HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.12.16
Date: Sun, 15 Nov 2026 20:09:49 GMT
Content-Type: application/json
Content-Length: 73
Connection: close

{"container":"0cb2cd5fac94","counter":1,"data_file":"/data/counter.txt"}

HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.12.16
Date: Sun, 15 Nov 2026 20:09:49 GMT
Content-Type: application/json
Content-Length: 73
Connection: close

{"container":"0cb2cd5fac94","counter":2,"data_file":"/data/counter.txt"}

HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.12.16
Date: Sun, 15 Nov 2026 20:09:49 GMT
Content-Type: application/json
Content-Length: 73
Connection: close

{"container":"0cb2cd5fac94","counter":2,"data_file":"/data/counter.txt"}
```

### Сценарий `ro` (только чтение)

**Выполненные команды:**
```bash
docker rm -f app_rw
docker run -d --name app_ro -p 8000:8000 --env-file .env -v myvol:/data:ro counter-app
curl -i http://localhost:8000/view
curl -i http://localhost:8000/inc
docker ps
```

**Фактический вывод:**
```text
app_rw
a2ba26aa45fa422846e6c536d6849f327134a550d8ba8b765e18471ad6537cd9

HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.12.16
Date: Sun, 15 Nov 2026 20:10:25 GMT
Content-Type: application/json
Content-Length: 73
Connection: close

{"container":"a2ba26aa45fa","counter":2,"data_file":"/data/counter.txt"}

HTTP/1.1 500 INTERNAL SERVER ERROR
Server: Werkzeug/3.1.9 Python/3.12.16
Date: Sun, 15 Nov 2026 20:10:25 GMT
Content-Type: application/json
Content-Length: 498
Connection: close

{"container":"a2ba26aa45fa","data_file":"/data/counter.txt","details":"[Errno 30] Read-only file system: '/data/counter.txt'","error":"\u0417\u0430\u043f\u0438\u0441\u044c \u0432 \u0444\u0430\u0439\u043b \u043d\u0435\u0432\u043e\u0437\u043c\u043e\u0436\u043d\u0430 (\u0432\u0435\u0440\u043e\u044f\u0442\u043d\u043e, \u0442\u043e\u043c \u0441\u043c\u043e\u043d\u0442\u0438\u0440\u043e\u0432\u0430\u043d \u0442\u043e\u043b\u044c\u043a\u043e \u0434\u043b\u044f \u0447\u0442\u0435\u043d\u0438\u044f)"}

CONTAINER ID   IMAGE         COMMAND           CREATED         STATUS         PORTS                                         NAMES
a2ba26aa45fa   counter-app   "python app.py"   2 seconds ago   Up 2 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp   app_ro
```

### Сценарий `volume` (сохранение данных и физический путь)

**Выполненные команды:**
```bash
docker rm -f app_ro
docker run -d --name app_vol -p 8000:8000 --env-file .env -v myvol:/data counter-app
curl -i http://localhost:8000/inc
docker volume inspect myvol
```

**Фактический вывод:**
```text
app_ro
e675004d92d271f5aee46f8f47560a6c1a6e2b2f33c65d23bc6eac25c4575a84

HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.12.16
Date: Sun, 15 Nov 2026 20:11:30 GMT
Content-Type: application/json
Content-Length: 73
Connection: close

{"container":"e675004d92d2","counter":3,"data_file":"/data/counter.txt"}

[
    {
        "CreatedAt": "2026-11-15T20:09:47Z",
        "Driver": "local",
        "Labels": null,
        "Mountpoint": "/var/lib/docker/volumes/myvol/_data",
        "Name": "myvol",
        "Options": null,
        "Scope": "local"
    }
]
```

**Физический путь расположения тома:** `/var/lib/docker/volumes/myvol/_data` (внутри виртуальной машины Linux, используемой Docker Desktop).

---

## 6. Ответы на контрольные вопросы

1. **Почему код приложения не может обойти запрет на запись при `read-only` монтировании?**
   Ограничение `read-only` (`:ro`) устанавливается на уровне ядра операционной системы (VFS / bind-mount пространства имён контейнера), а не внутри самого приложения. Любой системный вызов записи (`open` с флагом `O_WRONLY` / `O_CREAT`, `write`) проверяется ядром до обращения к диску и принудительно блокируется с кодом ошибки `EROFS` (`Errno 30: Read-only file system`), независимо от прав пользователя внутри контейнера.

2. **Почему без проброса порта сервис недоступен с хоста?**
   Каждый контейнер по умолчанию запускается в изолированном сетевом пространстве имён (`bridge` network) со своим собственным виртуальным сетевым интерфейсом и внутренним IP-адресом. Без явного проброса портов (флаг `-p 8000:8000`, настраивающий правила NAT/iptables на хосте) сетевой трафик, приходящий на порт `8000` хостовой машины, не перенаправляется внутрь изолированной сети контейнера.

3. **Чем удаление контейнера отличается от удаления образа?**
   * **Образ (`image`)** — это неизменяемый (read-only) шаблон, содержащий файловую систему, зависимости, код приложения и метаданные запуска. Удаление образа (`docker rmi`) стирает сам шаблон с диска, после чего создавать новые контейнеры на его основе без повторной сборки или скачивания невозможно.
   * **Контейнер (`container`)** — это запущенный (или остановленный) экземпляр образа, поверх которого добавлен тонкий записываемый слой (`read-write layer`). Удаление контейнера (`docker rm`) уничтожает только этот экземпляр и его временный слой, но **не затрагивает** ни исходный образ (из которого можно сразу запустить новый контейнер), ни подключённые внешние тома (`Docker volumes`).

---

## 7. Вывод
В ходе лабораторной работы был разработан HTTP-сервис на Python (Flask), упакован в оптимизированный multi-stage Docker-образ и протестирован в трёх режимах работы с хранилищем данных. На практике подтверждено, что Docker volumes позволяют сохранять состояние приложения при полном удалении и пересоздании контейнеров, а монтирование в режиме `read-only` на уровне ОС надёжно защищает данные от изменения, позволяя приложению корректно обрабатывать ошибки записи без падения.

