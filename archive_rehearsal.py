"""Offline, single-use scoring rehearsal for fabricated archives only."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import tempfile

import pandas as pd

import evaluation_acquisition as gate
import evaluation_runner as ev
from synthetic_exhibits import render_exhibits


def read_fixture(ledger, approval_digest, outcome_digest):
    approval = (ledger / "approval.json").read_bytes()
    record = gate.validate_approval(approval, approval_digest)
    claim_bytes = (ledger / "attempt.json").read_bytes()
    outcome_bytes = (ledger / "outcome.json").read_bytes()
    if gate.sha256(outcome_bytes) != outcome_digest:
        raise PermissionError("Acquisition outcome changed.")
    outcome = json.loads(outcome_bytes)
    if gate.sha256(claim_bytes) != outcome.get("claim_sha256"):
        raise PermissionError("Acquisition claim changed or predates claim verification.")
    claim = json.loads(claim_bytes)
    if (claim["scope"] != gate.WORKFLOW or claim["real_evaluation_authorized"] is not False
            or claim["approval_sha256"] != approval_digest or claim["approval"] != record
            or outcome["attempt_id"] != claim["attempt_id"] or outcome["status"] != "validated fixture"):
        raise PermissionError("Expected a validated synthetic acquisition.")
    receipt_bytes = (ledger / "receipt.json").read_bytes()
    if gate.sha256(receipt_bytes) != outcome["receipt_sha256"]:
        raise PermissionError("Receipt changed.")
    receipt = json.loads(receipt_bytes)
    if receipt["scope"] != gate.WORKFLOW or receipt["request"] != record["request"]:
        raise PermissionError("Receipt scope mismatch.")
    frames = []
    for name in ("fabricated-training.csv", "fabricated-prices.csv", "fabricated-quotes.csv"):
        raw = (ledger / name).read_bytes()
        if gate.sha256(raw) != receipt["sha256"][name]:
            raise PermissionError(f"Changed archive file {name}")
        frame = pd.read_csv(BytesIO(raw), index_col="date", parse_dates=True,
                            float_precision="round_trip")
        gate.check_bounds(frame)
        frames.append(frame)
    history, prices, quotes = frames
    if list(quotes) != ["^IRX"]:
        raise ValueError("Unexpected Treasury series.")
    return claim["attempt_id"], record, (history, prices, quotes["^IRX"])


def score_archive(ledger, approval_digest, outcome_digest):
    attempt_id, record, inputs = read_fixture(ledger, approval_digest, outcome_digest)
    return publish(ledger, approval_digest, outcome_digest, attempt_id, inputs,
                   record["exit_cost_legs"], ev.LABEL, render_exhibits)


def verify_report(slot, outcome_digest):
    """Verify a completed report against its independently retained outcome digest."""
    try:
        return _verify_report(slot, outcome_digest)
    except PermissionError:
        raise
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise PermissionError("Invalid scoring report. " + str(exc)) from exc


def _verify_report(slot, outcome_digest):
    def read(path):
        if path.is_symlink() or not path.is_file():
            raise PermissionError(f"Missing or linked scoring record: {path.name}.")
        return path.read_bytes()

    def decode(raw):
        def reject(token):
            raise ValueError(f"Invalid JSON constant: {token}")
        result = json.loads(raw, parse_constant=reject)
        if not isinstance(result, dict):
            raise ValueError("Expected a JSON object.")
        return result

    if slot.is_symlink() or any((slot / name).exists() or (slot / name).is_symlink()
                               for name in ("failure.json", "report.incomplete")):
        raise PermissionError("Scoring did not complete cleanly.")
    outcome_raw = read(slot / "outcome.json")
    if not outcome_digest or gate.sha256(outcome_raw) != outcome_digest:
        raise PermissionError("Unverified scoring outcome.")
    outcome = decode(outcome_raw)
    if outcome["status"] != "completed" or (slot / "failure.json").exists():
        raise PermissionError("Scoring did not complete.")
    claim_raw = read(slot / "claim.json")
    if gate.sha256(claim_raw) != outcome["claim_sha256"]:
        raise PermissionError("Scoring claim changed.")
    claim = decode(claim_raw)
    if claim["attempt_id"] != outcome["attempt_id"]:
        raise PermissionError("Scoring attempt mismatch.")
    if "scoring_approval_sha256" in claim:
        approval = read(slot / "scoring-approval.json")
        if gate.sha256(approval) != claim["scoring_approval_sha256"]:
            raise PermissionError("Scoring approval changed.")
    report = slot / "report"
    manifest_path = report / "manifest.json"
    if report.is_symlink() or manifest_path.is_symlink():
        raise PermissionError("Unexpected report link.")
    manifest_raw = read(manifest_path)
    if gate.sha256(manifest_raw) != outcome["manifest_sha256"]:
        raise PermissionError("Report manifest changed.")
    expected = decode(manifest_raw)
    members = [p for p in report.iterdir() if p.name != "manifest.json"]
    if {p.name for p in members} != set(expected):
        raise PermissionError("Unexpected report contents.")
    for path in members:
        if path.is_symlink() or not path.is_file() or gate.sha256(path.read_bytes()) != expected[path.name]:
            raise PermissionError(f"Changed report member: {path.name}.")
    status = decode(read(report / "status.json"))
    private = "scoring_approval_sha256" in claim
    if status["evaluation_authorized"] is not private or status["data"] != claim["data"]:
        raise PermissionError("Report scope differs from scoring claim.")
    if private and any(status[key] != value for key, value in (
        ("attempt_id", claim["attempt_id"]),
        ("scoring_approval_sha256", claim["scoring_approval_sha256"]),
        ("acquisition_outcome_sha256", claim["outcome_sha256"]),
        ("acquisition_approval_sha256", claim["approval_sha256"]),
    )):
        raise PermissionError("Report provenance differs from scoring claim.")
    return report


def publish(ledger, approval_digest, outcome_digest, attempt_id, inputs, exit_legs,
            label, renderer, scoring_approval=None):
    """Claim once, stage the report and commit its manifest digest last."""
    slot = ledger / "scoring"
    try:
        slot.mkdir()
    except FileExistsError as exc:
        raise PermissionError("Scoring already claimed.") from exc
    claim = {"attempt_id": attempt_id, "approval_sha256": approval_digest,
             "outcome_sha256": outcome_digest, "started_utc": gate.utc_now(), "data": label}
    if scoring_approval is not None:
        claim["scoring_approval_sha256"] = gate.sha256(scoring_approval)
    try:
        gate.write_record(slot / "claim.json", gate.canonical_json(claim))
        if scoring_approval is not None:
            gate.write_record(slot / "scoring-approval.json", scoring_approval)
        tables, status = ev.evaluate(*inputs, exit_cost_legs=exit_legs)
        with tempfile.TemporaryDirectory(dir=slot) as staging:
            report = renderer(Path(staging) / "report", tables, status)
            for name, frame in tables.items():
                gate.write_frame(report / f"result-{name}.csv", frame.assign(Data=label))
            gate.write_record(report / "status.json", gate.canonical_json(status))
            hashes = {p.name: gate.sha256(p.read_bytes()) for p in sorted(report.iterdir())}
            gate.write_record(report / "manifest.json", gate.canonical_json(hashes))
            report.rename(slot / "report")
        result = {"status": "completed", "attempt_id": attempt_id,
                  "claim_sha256": gate.sha256(gate.canonical_json(claim)),
                  "manifest_sha256": gate.sha256(gate.canonical_json(hashes))}
        gate.write_record(slot / "outcome.json", gate.canonical_json(result))
    except BaseException as exc:
        result = {"status": "failed", "error_type": type(exc).__name__, "attempt_id": attempt_id}
        # Quarantine an unpublished report while preserving evidence and the single claim.
        try:
            if (slot / "report").exists() and not (slot / "outcome.json").exists():
                (slot / "report").rename(slot / "report.incomplete")
        except OSError as quarantine_error:
            exc.add_note(f"Could not quarantine incomplete report: {quarantine_error}")
        try:
            gate.write_record(slot / "failure.json", gate.canonical_json(result))
        except OSError as record_error:
            exc.add_note(f"Could not persist scoring failure: {record_error}")
        raise
    return slot / "report"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", action="store_true", required=True)
    parser.add_argument("--exit-cost-legs", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    ledger = ev.ROOT / "build" / f"synthetic-archive-{args.exit_cost_legs}"
    ledger.parent.mkdir(exist_ok=True)
    approval = gate.approval_bytes(exit_cost_legs=args.exit_cost_legs)
    digest = gate.sha256(approval)
    try:
        gate.attempt(ledger, approval, digest, gate.synthetic_provider, archive_only=True)
        print(score_archive(ledger, digest, gate.sha256((ledger / "outcome.json").read_bytes())))
    except PermissionError as exc:
        parser.exit(2, str(exc) + "\n")
