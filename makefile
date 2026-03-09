DATA=data-viewbnb-db.sql

.PHONY: $(DATA)

all:$(DATA)

$(DATA):
	python3 parser.py database-projet/*/extracted/ -m 1> $@

clean:
	@rm -f $(DATA) data-*.sql
	@rm -fr {,utils/}__pycache__
	@find . -name '*~' -exec rm "{}" \;

