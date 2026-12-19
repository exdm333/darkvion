SHELL          := /bin/bash
.SHELLFLAGS    := -eu -o pipefail -c
.DEFAULT_GOAL  := help

PROJECT        := DARKVION
BOT            := bot
DATABASE       := database
REDIS          := redis

ENV_FILE       := .env
ENV_EXAMPLE    := .env.example
COMPOSE_FILE   := docker-compose.yml

PROJECT_NAME ?= $(shell basename "$(CURDIR)" | tr '[:upper:]' '[:lower:]' | tr -cd '[:alnum:]_-')

COMPOSE_BIN := $(shell docker compose version >/dev/null 2>&1 && echo "docker compose" || echo "docker-compose")
COMPOSE     := docker compose
POETRY      := poetry
RUN         := $(POETRY) run
DC_EXEC     := $(COMPOSE) exec
BOT_EXEC := $(DC_EXEC) $(BOT)

ESC := $(shell printf '\033')
RST := $(ESC)[0m
BLD := $(ESC)[1m
DIM := $(ESC)[2m
BLACK   := $(ESC)[30m
RED     := $(ESC)[31m
GREEN   := $(ESC)[32m
YELLOW  := $(ESC)[33m
BLUE    := $(ESC)[34m
MAGENTA := $(ESC)[35m
CYAN    := $(ESC)[36m
WHITE   := $(ESC)[37m
DRK      := $(ESC)[38;5;236m
GRY      := $(ESC)[38;5;245m
GRR      := $(ESC)[38;5;240m

INFO    = @printf "$(CYAN)➜$(RST) $(BLD)%s$(RST)\n" "$(1)"
SUCCESS = @printf "$(GREEN)✔$(RST) %s\n" "$(1)"
WARNING = @printf "$(YELLOW)⚠$(RST) %s\n" "$(1)"
ERROR   = @printf "$(RED)✘$(RST) %s\n" "$(1)"

##@ Справка

.PHONY: help
help: ## Помощь
	@awk ' \
		BEGIN { \
			printf "\n"; \
			printf "  %s| $(CYAN)$(PROJECT_NAME)$(RST)%s %s— $(BLUE)make$(RST)-команды%s\n", "$(BLD)", "$(RST)", "$(GRY)", "$(RST)"; \
			printf "  %sИспользование: %s$(BLUE)make$(RST)%s %s<команда>%s %s[переменная=значение]%s\n\n", "$(GRY)", "$(RST)", "$(BLD)", "$(GRY)", "$(RST)", "$(GRY)", "$(RST)"; \
		} \
		/^##@/ { \
			title = $$0; \
			sub(/^##@[[:space:]]*/, "", title); \
			pad = ""; \
			for (i = length(title) + 9; i <= 64; i++) pad = pad "─"; \
			printf "  %s──%s %s%s%s %s%s\n", "$(DRK)", "$(RST)", "$(BLD)", title, "$(RST)", "$(GRR)", pad; \
			next; \
		} \
		/^[a-zA-Z0-9_-]+:.*##/ { \
			line = $$0; \
			split(line, parts, "##"); \
			command = parts[1]; \
			description = parts[2]; \
			sub(/:.*/, "", command); \
			sub(/^[[:space:]]+/, "", description); \
			printf "    %s%-24s%s %s│%s %s%s\n", "$(BLUE)", command, "$(RST)", "$(DIM)", "$(RST)", "$(GRY)", description; \
		} \
		END { \
			printf "\n  %sПримеры: make up · make logs n=500 · make migration m=\"add users\" · make restore f=backups/x.sql.gz%s\n\n", "$(DIM)", "$(RST)"; \
		} \
	' $(MAKEFILE_LIST)

##@ Быстрый старт

.PHONY: build
build: ## Собрать образы
	$(call INFO,Building Docker images...)
	$(COMPOSE) build
	$(call SUCCESS,Build completed)

.PHONY: up
up: ## Создать контейнеры, если их нет и запустить
	$(call INFO,Starting containers...)
	$(COMPOSE) up -d
	$(call SUCCESS,Containers started)

.PHONY: down
down: ## Остановить и удалить контейнеры
	$(call WARNING,Removing $(PROJECT_NAME) containers...)
	@$(COMPOSE) down --remove-orphans
	$(call SUCCESS,Containers removed)

.PHONY: stop
stop: ## Остановить контейнеры
	$(call INFO,Stopping containers...)
	@$(COMPOSE) stop
	$(call SUCCESS,Containers stopped)

.PHONY: restart
restart: ## Перезапустить контейнеры
	$(call INFO,Restarting containers...)
	@$(COMPOSE) restart
	$(call SUCCESS,Containers restarted)

.PHONY: deploy
deploy: ## Обновить бота после изменения кода
	$(call INFO,Deploying $(PROJECT_NAME)...)
	$(COMPOSE) up -d --build $(BOT)
	$(call SUCCESS,Deployment completed)

.PHONY: ps
ps: ## Статус контейнеров
	@$(COMPOSE) ps

.PHONY: destroy
destroy: ## Полностью удалить проект вместе с данными и образами
	$(call WARNING,Destroying $(PROJECT_NAME)...)
	@$(COMPOSE) down --volumes --rmi all --remove-orphans
	$(call SUCCESS,$(PROJECT_NAME) completely removed)

##@ Миграции

migration: ## Создать миграцию (m="description")
	@if [ -z "$(m)" ]; then \
		printf "$(RED)✘ Укажи описание миграции: make migration m=\"add users\"$(RST)\n"; \
		exit 1; \
	fi
	$(call INFO,Creating migration...)
	@$(BOT_EXEC) alembic revision --autogenerate -m "$(m)"
	$(call SUCCESS,Migration created)

migrate: ## Применить все миграции
	$(call INFO,Applying migrations...)
	@$(BOT_EXEC) alembic upgrade head
	$(call SUCCESS,Migrations applied)

migration-current: ## Текущая ревизия базы данных
	@$(BOT_EXEC) alembic current

migration-history: ## История миграций
	@$(BOT_EXEC) alembic history --verbose

migration-heads: ## Последние ревизии миграций
	@$(BOT_EXEC) alembic heads

migration-check: ## Проверить неприменённые миграции
	@$(BOT_EXEC) alembic check

migration-sql: ## Сгенерировать SQL миграций
	@$(BOT_EXEC) alembic upgrade head --sql

rollback: ## Откатить миграции (n=1)
	$(call WARNING,Rolling back migrations...)
	@$(BOT_EXEC) alembic downgrade -$(or $(n),1)
	$(call SUCCESS,Migration rollback completed)

##@ Логи

.PHONY: logs
logs: ## Просмотров логов всех сервисов (n=100)
	@$(COMPOSE) logs -f --tail=$(or $(n),100)

.PHONY: logs-bot
logs-bot: ## Просмотр логов Telegram-бота (n=100)
	@$(COMPOSE) logs -f --tail=$(or $(n),100) $(BOT)

.PHONY: logs-database
logs-database: ## Просмотр логов PostgreSQL (n=100)
	@$(COMPOSE) logs -f --tail=$(or $(n),100) $(DATABASE)

.PHONY: logs-redis
logs-redis: ## Просмотр логов Redis (n=100)
	@$(COMPOSE) logs -f --tail=$(or $(n),100) $(REDIS)