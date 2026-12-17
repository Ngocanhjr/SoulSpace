"""Vietnamese word segmentation matching training preprocessing."""
from underthesea import word_tokenize


def preprocess(text: str) -> str:
    return word_tokenize(text, format="text")
