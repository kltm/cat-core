# Regenerate the classes and the JSON Schema from the LinkML source.
# Needs linkml on PATH (`uv sync` at the repository root installs it).
SCHEMA := schema/cat_core.yaml
GEN    := src/catcore/contracts/generated

.PHONY: gen
gen:
	gen-pydantic $(SCHEMA) > $(GEN)/model.py
	gen-json-schema $(SCHEMA) > $(GEN)/cat_core.schema.json
