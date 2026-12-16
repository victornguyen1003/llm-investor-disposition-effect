# Run in paper/:  make          build and export ../report.pdf (repository root)
#                 make assets   regenerate tables, figures and numbers from results/final/
#                 make check    body page count (limit 8–12) and remaining TODOs
#                 make watch    rebuild on every save
#                 make clean    delete LaTeX build files
EXPORT := ../report.pdf

.PHONY: all pdf assets check watch clean
all: pdf check

assets:
	python3 build_assets.py

pdf:
	latexmk -interaction=nonstopmode -halt-on-error main.tex
	cp build/main.pdf $(EXPORT)
	@echo "exported $(EXPORT)"

check:
	@grep -o 'CJK font: .*' build/main.log | head -1
	@last=$$(grep -o 'BODY-LAST-PAGE=[0-9]*' build/main.log | tail -1 | cut -d= -f2); \
	  echo "body (摘要 to 4. 結論): $$last pages, limit 8-12"; \
	  [ $$last -le 12 ] || echo "!! over 12 pages"
	@n=$$(grep -o '\\todo{' sections/*.tex | wc -l | tr -d ' '); echo "TODOs left: $$n"

watch:
	latexmk -pvc -interaction=nonstopmode main.tex

clean:
	latexmk -C
