"""Offline scoring of one independently approved, verified provider archive."""
import argparse
import json
from uuid import UUID

import pandas as pd

import archive_rehearsal
import evaluation_acquisition as gate
import evaluation_runner as ev
import live_provider as provider
import synthetic_exhibits
from evaluation_release import SCORING_DIGEST

LABEL = "Private evaluation | verified provider archive"


def template():
    files = ("production_scoring.py", "archive_rehearsal.py", "synthetic_exhibits.py",
             "paper/render.py", *provider.template()["release"])
    return {
        "scope": "one private scoring pass", "authorized": False,
        "commit": "", "attempt_id": "", "outcome_sha256": "",
        "acquisition_approval_sha256": "", "operator": "", "reviewer": "",
        "signed_utc": "", "signature_evidence": "",
        "third_benchmark": provider.BENCHMARK or "pending",
        "candidate": ev.CANDIDATE, "max_sector_weight": ev.MAX_SECTOR_WEIGHT,
        "reserve": "^IRX", "exit_cost_legs": 1,
        "diagnostic_fees_bp": list(ev.DIAGNOSTIC_FEES_BP),
        "release": {name: gate.sha256((provider.ROOT / name).read_bytes()) for name in files},
    }


def validate(raw):
    if gate.sha256(raw) != SCORING_DIGEST:
        raise PermissionError("Unreviewed scoring approval.")
    try:
        record = json.loads(raw, parse_constant=provider.reject_json_constant)
    except ValueError as exc:
        raise PermissionError("Malformed scoring approval.") from exc
    if not isinstance(record, dict):
        raise PermissionError("Expected a scoring approval object.")
    expected = template()
    expected.update(authorized=True, commit=provider.COMMIT,
                    acquisition_approval_sha256=provider.APPROVED_DIGEST)
    for key in ("operator", "reviewer", "signature_evidence", "signed_utc",
                "attempt_id", "outcome_sha256"):
        value = record.get(key)
        if not isinstance(value, str) or value.strip().lower() in ("", "pending", "tbd"):
            raise PermissionError("Incomplete scoring approval.")
        expected[key] = value
    if gate.canonical_json(record) != gate.canonical_json(expected):
        raise PermissionError("Changed scoring scope or release.")
    if record["operator"].strip().casefold() == record["reviewer"].strip().casefold():
        raise PermissionError("Independent reviewer required.")
    try:
        UUID(record["attempt_id"])
        stamp = pd.Timestamp(record["signed_utc"])
    except (ValueError, OverflowError) as exc:
        raise PermissionError("Invalid attempt ID or signing date.") from exc
    if pd.isna(stamp) or stamp.tz is None or stamp.utcoffset() != pd.Timedelta(0) or stamp > pd.Timestamp.now("UTC"):
        raise PermissionError("Invalid scoring approval date.")
    return record


def score():
    provider.require_release()
    if not SCORING_DIGEST or SCORING_DIGEST == provider.APPROVED_DIGEST:
        raise PermissionError("Separate scoring approval required.")
    if (ev.BASELINES != ("EW", "60/40", provider.BENCHMARK)
            or provider.BENCHMARK in ("EW", "60/40", "C3", "C3 stopped")
            or len(ev.IMPLEMENTED_THIRD_BENCHMARKS[provider.BENCHMARK]) != 1):
        raise PermissionError("Unsupported benchmark scope.")
    private = provider.ROOT / "private-evaluation"
    try:
        raw = (private / "scoring-approval.json").read_bytes()
    except FileNotFoundError as exc:
        raise PermissionError("Missing scoring approval.") from exc
    record = validate(raw)
    digest = record["outcome_sha256"]
    attempt, finished, inputs, acquisition = provider.verified_inputs(digest)
    for key in ("candidate", "max_sector_weight", "third_benchmark", "reserve", "exit_cost_legs"):
        if record[key] != acquisition[key]:
            raise PermissionError(f"Acquisition and scoring differ on {key}.")
    if record["diagnostic_fees_bp"] != acquisition["fees_bp"]:
        raise PermissionError("Acquisition and scoring fee schedules differ.")
    if attempt != record["attempt_id"] or pd.Timestamp(record["signed_utc"]) < pd.Timestamp(finished):
        raise PermissionError("Scoring approval must follow and identify this acquisition.")

    def report(output, tables, status):
        if status["decision"] == "pending third benchmark":
            raise ValueError("Incomplete comparison.")
        status.update(data=LABEL, evaluation_authorized=True, third_benchmark=provider.BENCHMARK,
                      reserve="^IRX USD cash reserve proxy", attempt_id=attempt,
                      commit=record["commit"], acquisition_approval_sha256=provider.APPROVED_DIGEST,
                      diagnostic_fees_bp=record["diagnostic_fees_bp"],
                      acquisition_outcome_sha256=digest, scoring_approval_sha256=SCORING_DIGEST)
        return synthetic_exhibits._render(output, tables, status, figure_label=None)

    return archive_rehearsal.publish(private / "attempt", provider.APPROVED_DIGEST, digest,
                                     attempt, inputs, record["exit_cost_legs"], LABEL, report, raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score-approved-archive", action="store_true", required=True)
    parser.parse_args(argv)
    try:
        print(score())
    except PermissionError as error:
        parser.exit(2, str(error) + chr(10))


if __name__ == "__main__":
    main()
