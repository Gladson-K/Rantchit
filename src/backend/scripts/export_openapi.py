"""Export the live FastAPI OpenAPI schema to docs/api/{openapi.json,openapi.yaml}.

Usage:  python -m scripts.export_openapi
"""

import json
import pathlib

import yaml

from app.main import app

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT_DIR = REPO_ROOT / "docs" / "api"


def main() -> None:
    spec = app.openapi()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "openapi.json").write_text(
        json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (OUT_DIR / "openapi.yaml").write_text(
        yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    print(f"Wrote {OUT_DIR / 'openapi.json'} and {OUT_DIR / 'openapi.yaml'}")


if __name__ == "__main__":
    main()
