.PHONY: setup dev backend frontend site test

setup:
	cd backend && uv sync --extra hands
	cd frontend && pnpm install
	cd site && pnpm install

# Platform on port 3000, public site on 3001. Ctrl+C stops everything.
dev:
	@$(MAKE) -j3 backend frontend site

backend:
	cd backend && uv run --extra hands datalab serve

frontend:
	cd frontend && pnpm dev --hostname 127.0.0.1 --port 3000

# Without a DATABASE_URL, requests go to the platform on this computer.
site:
	cd site && BACKEND_URL=http://127.0.0.1:8000 pnpm dev --hostname 127.0.0.1 --port 3001

test:
	cd backend && uv run --extra hands pytest -q
	cd frontend && pnpm exec next typegen && pnpm exec tsc --noEmit
	cd site && ALLOW_DRAFT=1 pnpm exec next typegen && pnpm exec tsc --noEmit
