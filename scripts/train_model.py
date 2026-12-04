"""Train one binary classifier per policy and calibrate review thresholds."""
import csv
import hashlib
import json

import joblib
import numpy as np
from sklearn import __version__ as sklearn_version
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import fbeta_score

from src.config import MODEL, ROOT
from src.engines.rule_engine import Rules
from src.preprocessing.text_processor import model_text, normalize


def load(split):
    examples = set()
    with (ROOT / "data" / f"{split}.csv").open() as source:
        for row in csv.DictReader(source):
            for turn in json.loads(row["conversation"]):
                if turn["speaker"] == "agent":
                    examples.add((model_text(normalize(turn["text"])), row["policies"]))
    return sorted(examples)


def main():
    train = load("train")
    validation = load("validation")
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    training = vectorizer.fit_transform([text for text, _ in train])
    testing = vectorizer.transform([text for text, _ in validation])
    classifiers, thresholds = {}, {}
    for key in Rules().catalog:
        expected = np.array([key == label for _, label in validation])
        classifier = LogisticRegression(solver="liblinear", C=8, class_weight="balanced", random_state=437)
        classifier.fit(training, [key == label for _, label in train])
        probabilities = classifier.predict_proba(testing)[:, 1]
        options = [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75]
        thresholds[key] = max(options, key=lambda value: (
            fbeta_score(expected, probabilities >= value, beta=2, zero_division=0), value,
        ))
        classifiers[key] = classifier
    fingerprint = hashlib.sha256(repr((train, validation, sklearn_version, thresholds)).encode()).hexdigest()[:16]
    joblib.dump({"vectorizer": vectorizer, "classifiers": classifiers, "thresholds": thresholds,
                 "version": f"tfidf-lr-{fingerprint}"}, MODEL, compress=3)
    print(f"Trained {len(classifiers)} policy classifiers on {len(train)} unique agent utterances.")


if __name__ == "__main__":
    main()
