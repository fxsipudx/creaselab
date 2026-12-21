"""File utilities shared by research runs, independent of forecasting code."""

import hashlib


def sha256(path):
    with open(path, "rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()
