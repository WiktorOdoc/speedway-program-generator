class AppError(Exception):
    """An error shown to the user. `key` is a text key in data/lang/*.json."""

    def __init__(self, key: str, **params):
        super().__init__(f"{key} {params}" if params else key)
        self.key = key
        self.params = params
