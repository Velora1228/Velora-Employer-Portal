"""Offline model training over the frozen feature store.

Kept out of the request path entirely: this is batch tooling that reads the
``recommendation_features`` snapshots and produces a registrable scorecard. It is
dependency-free (a pure-Python logistic fit) so it needs no ML runtime, and it is
deterministic so a given dataset yields the same model every time.

Until M6's real repayment labels mature, the only available target is the
heuristic's own output, so training here is **distillation** — fitting a linear
scorecard that reproduces the heuristic through the real trained-serving path.
That is scaffolding to exercise train -> register -> shadow -> promote, not a
predictive improvement; the same pipeline retrains on real outcomes in M6.
"""
from App.Services.Training.pipeline import (
    TrainingResult,
    fit_scorecard,
    train_distilled,
)

__all__ = ["TrainingResult", "fit_scorecard", "train_distilled"]
