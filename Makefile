.PHONY: setup dev backend frontend test

setup:
	cd backend && uv sync --extra hands
	cd frontend && pnpm install

# Starts both; Ctrl+C stops both.
dev:
	@$(MAKE) -j2 backend frontend

backend:
	cd backend && uv run --extra hands datalab serve

frontend:
	cd frontend && pnpm dev --hostname 127.0.0.1 --port 3000

test:
	cd backend && uv run --extra hands pytest -q
	cd frontend && pnpm exec next typegen && pnpm exec tsc --noEmit
