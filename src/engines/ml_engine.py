import hashlib

import joblib
import numpy as np

from src.config import MODEL
from src.preprocessing.text_processor import model_text


class Classifier:
    def __init__(self, path=MODEL):
        self.artifact = joblib.load(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        self.version = f"{self.artifact['version']}+{digest}"

    def predict(self, messages):
        artifact = self.artifact
        if not messages:
            return []
        matrix = artifact["vectorizer"].transform([model_text(text) for text in messages])
        result = [[] for _ in messages]
        for policy, classifier in artifact["classifiers"].items():
            scores = classifier.predict_proba(matrix)[:, 1]
            if not np.all(np.isfinite(scores)):
                raise ValueError("Non-finite model output")
            for index in np.flatnonzero(scores >= artifact["thresholds"][policy]):
                result[index].append(policy)
        return result
