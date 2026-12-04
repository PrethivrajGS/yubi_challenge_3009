def test_inference_is_multilabel_shape_and_repeatable(auditor):
    model = auditor.classifier
    samples = ["please provide your banking otp", "i will harm you", "official payment portal"]
    predicted = model.predict(samples)
    assert len(predicted) == len(samples)
    assert "P001" in predicted[0]
    assert "P003" in predicted[1]
    assert predicted == [model.predict([text])[0] for text in samples]
