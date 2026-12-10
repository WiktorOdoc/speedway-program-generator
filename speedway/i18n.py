"""UI texts. Each data/lang/<code>.json file is one language."""
import json

from . import DATA_DIR


class Translator:
    def __init__(self, language: str = "pl"):
        self.texts = {
            path.stem: json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((DATA_DIR / "lang").glob("*.json"))
        }
        self.language = language

    @property
    def languages(self) -> dict[str, str]:
        """Language code -> name to display."""
        return {code: texts["language_name"] for code, texts in self.texts.items()}

    def __call__(self, key: str, **params) -> str:
        return self.texts[self.language][key].format(**params)
