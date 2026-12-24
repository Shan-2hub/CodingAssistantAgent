from collections import Sequence

def normalize_names(values):
    if not isinstance(values, Sequence):
        raise TypeError("values must be a sequence")
    return [str(value).strip().lower() for value in values]
