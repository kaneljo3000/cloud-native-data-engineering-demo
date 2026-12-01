# Local development for ClassicApp. Cloud deployment: see docs/aws.md and docs/gcp.md.

.PHONY: help run test logs stop

help:
	@echo "make run | test | logs | stop   (needs MySQL on localhost, see README.md)"

run:
	docker compose up --build -d
	@echo "Open http://localhost:8000 (demo / classic-demo)"

test:
	@chmod +x scripts/*.sh
	@./scripts/test-api.sh http://localhost:8000

logs:
	docker compose logs -f

stop:
	docker compose down
