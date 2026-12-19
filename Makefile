.DEFAULT_GOAL := help

# Keep host commands portable. Python and Alembic run inside the Linux image.
ifeq ($(OS),Windows_NT)
SHELL := cmd.exe
.SHELLFLAGS := /D /C
endif

COMPOSE ?= docker compose
RUN = $(COMPOSE) run --rm -T
ALEMBIC = $(RUN) bot python -m alembic
OFFLINE = $(RUN) --no-deps bot python -m alembic

define HELP
Darkvion | GNU Make + Docker Compose v2

  make env                 Создать .env из .env.example без перезаписи
  make check               Проверить Docker и конфигурацию Compose
  make build               Собрать образы
  make setup               Собрать, применить миграции и запустить
  make up                  Запустить сервисы
  make deploy              Пересобрать и обновить бота и панель
  make ps                  Показать все контейнеры проекта
  make stop / restart      Остановить / перезапустить сервисы
  make down                Удалить контейнеры, сохранить данные
  make destroy confirm=yes Удалить контейнеры, образы и ВСЕ данные проекта

  make logs n=100          Смотреть логи всех сервисов
  make logs-bot            Логи бота
  make logs-panel          Логи панели
  make logs-database       Логи PostgreSQL
  make logs-redis          Логи Redis

  make migration m="add users"  Создать миграцию
  make migrate                  Применить миграции
  make migration-current        Текущая ревизия
  make migration-history        История миграций
  make migration-heads          Последние ревизии
  make migration-check          Проверить изменения схемы
  make migration-sql            Вывести SQL миграций
  make rollback n=1             Откатить указанное число миграций
endef

.PHONY: help env check build setup up deploy ps stop restart down destroy
help:
	@$(info $(HELP))
	@echo Example: make logs-panel n=50

env:
ifneq ($(wildcard .env),)
	@echo .env already exists. File unchanged.
else ifeq ($(OS),Windows_NT)
	@copy /-Y .env.example .env
else
	@cp -n .env.example .env
endif

check:
	@docker version
	@$(COMPOSE) version
	@$(COMPOSE) config --quiet

build:
	@$(COMPOSE) build

setup: build
	@$(ALEMBIC) upgrade head
	@$(COMPOSE) up -d --wait

up:
	@$(COMPOSE) up -d

deploy:
	@$(COMPOSE) up -d --build bot panel

ps:
	@$(COMPOSE) ps --all

stop restart:
	@$(COMPOSE) $@

down:
	@$(COMPOSE) down --remove-orphans

destroy:
ifneq ($(confirm),yes)
	$(error Refusing to delete volumes and images. Use make destroy confirm=yes)
endif
	@$(COMPOSE) down --volumes --rmi all --remove-orphans

# Reject shell syntax, flags and multiple arguments in numeric parameters.
digits = $(if $(2),$(call digits,$(subst $(firstword $(2)),,$(1)),$(wordlist 2,10,$(2))),$(1))
number = $(if $(or $(filter-out 1,$(words $(1))),$(call digits,$(1),0 1 2 3 4 5 6 7 8 9)),$(error Expected an integer for n),$(1))

LOG_TARGETS := logs logs-bot logs-panel logs-database logs-redis
.PHONY: $(LOG_TARGETS)
$(LOG_TARGETS):
	@$(COMPOSE) logs --follow --tail=$(call number,$(or $(n),100)) $(patsubst logs-%,%,$(filter logs-%,$@))

.PHONY: migration migrate migration-current migration-history migration-heads migration-check migration-sql rollback

# Pass the description as data, outside both cmd.exe and shell command lines.
migration: export REVISION_MESSAGE := $(value m)
migration:
ifeq ($(strip $(value m)),)
	$(error Usage: make migration m="add users")
endif
	@$(RUN) -e REVISION_MESSAGE bot python -c "import os; from alembic.config import main; main(['revision','--autogenerate','-m',os.environ['REVISION_MESSAGE']])"

migrate:
	@$(ALEMBIC) upgrade head

migration-current:
	@$(ALEMBIC) current

migration-history:
	@$(OFFLINE) history --verbose

migration-heads:
	@$(OFFLINE) heads

migration-check:
	@$(ALEMBIC) check

migration-sql:
	@$(OFFLINE) upgrade head --sql

rollback:
	@$(ALEMBIC) downgrade -$(call number,$(or $(n),1))
