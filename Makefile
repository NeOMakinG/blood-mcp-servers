BLOOD ?= $(HOME)/.blood/bin/blood
OFFICIAL ?= $(shell command -v mcp-server-git)
.PHONY: all check test parity bench clean
all:
	mkdir -p build
	$(BLOOD) build bmcp.main --release -o build/bmcp
check:
	$(BLOOD) check
test: all
	$(BLOOD) test bmcp
	python3 tests/git_security.py build/bmcp
	python3 tests/protocol.py build/bmcp
	python3 tests/fetch_security.py build/bmcp
parity: all
	python3 tests/parity_git.py build/bmcp $(OFFICIAL)
bench: all
	@echo "see BENCHMARKS.md: python3 bench/harness.py --suite git --out bench/receipts.json --repo REPO <servers>"
clean:
	rm -r build
