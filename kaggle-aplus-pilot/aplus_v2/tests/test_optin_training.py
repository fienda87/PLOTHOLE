"""Numerical fit checks. Never run during package-safety verification."""
import os
import pytest

if os.environ.get("APLUS_RUN_OPTIN_TRAINING") != "1":
    pytest.skip("explicit future opt-in required; involves fit and inference", allow_module_level=True)

import numpy as np

from aplus_v2.modeling import fit_logistic_irls, predict_proba
from aplus_v2.security import _issue_permit


def test_regularized_logistic_fit_on_synthetic_data():
    rng = np.random.default_rng(7)
    X = rng.normal(size=(120, 2))
    y = (X[:, 0] - .4 * X[:, 1] > 0).astype(np.uint8)
    permit = _issue_permit("one-fold", "pilot_diagnostic_session", "OPTIN_SYNTHETIC_ONLY")
    model = fit_logistic_irls(X, y, permit=permit)
    scores = predict_proba(X, model, permit=permit)
    assert scores.shape == (120,)
    assert np.isfinite(scores).all()
    assert np.all((scores >= 0) & (scores <= 1))
