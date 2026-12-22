"""Errors meant for the person using the app. `code` lets the interface translate them."""


class AppError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def not_found(what: str) -> AppError:
    return AppError("not_found", f"{what} not found", 404)
