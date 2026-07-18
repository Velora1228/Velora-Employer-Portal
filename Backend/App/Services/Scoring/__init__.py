"""Scoring providers (one per model kind) behind a common contract."""
from App.Services.Scoring.base import ScoreResult, ScoringProvider, clamp
from App.Services.Scoring.calibrated import CalibratedProvider
from App.Services.Scoring.heuristic import HeuristicProvider
from App.Services.Scoring.scorecard import ScorecardProvider

__all__ = ["ScoreResult", "ScoringProvider", "clamp", "HeuristicProvider",
           "ScorecardProvider", "CalibratedProvider"]
