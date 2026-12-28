"""Rehearse a single authorized acquisition using fabricated market data."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

import pandas as pd

import evaluation_runner as evaluation

WORKFLOW = "synthetic acquisition rehearsal"
START = "2016-11-01"
END_EXCLUSIVE = "2026-01-01"
SYMBOLS = (*evaluation.ASSETS, "^IRX")
REQUEST = {"start": START, "end_exclusive": END_EXCLUSIVE, "symbols": list(SYMBOLS),
           "prices": "adjusted close", "treasury": "13-week discount quote"}
APPROVAL_KEYS = {"authorized", "scope", "third_benchmark", "request", "operator",
                 "release", "reviewer", "evidence", "candidate", "max_sector_weight",
                 "first_holding", "last_holding", "base_fee_bp", "stress_fee_bp", "reserve",
                 "exit_cost_legs", "crisis_start", "crisis_end"}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def canonical_json(record):
    return (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def sha256(payload):
    return hashlib.sha256(payload).hexdigest()


def approval_bytes(*, exit_cost_legs=1):
    if type(exit_cost_legs) is not int or exit_cost_legs not in (1, 2):
        raise ValueError("Invalid exit legs.")
    release = {
        name: sha256(path.read_bytes())
        for name, path in (
            ("workflow", Path(__file__)),
            ("archive", Path(__file__).with_name("archive_rehearsal.py")),
            ("exhibits", Path(__file__).with_name("synthetic_exhibits.py")),
            ("renderer", Path(__file__).parent / "paper" / "render.py"),
            ("evaluator", Path(evaluation.__file__)),
            ("reference", evaluation.ROOT / "training_reference.json"),
        )
    }
    return canonical_json({
        "authorized": True, "scope": WORKFLOW, "third_benchmark": evaluation.BASELINES[2],
        "request": REQUEST, "operator": "local synthetic operator",
        "release": release,
        "reviewer": "synthetic rehearsal fixture", "evidence": "fabricated approval for guard tests",
        "candidate": evaluation.CANDIDATE, "max_sector_weight": evaluation.MAX_SECTOR_WEIGHT,
        "first_holding": str(evaluation.HOLDINGS[0]),
        "last_holding": str(evaluation.HOLDINGS[-1]), "base_fee_bp": 10, "stress_fee_bp": 20,
        "reserve": "fabricated Treasury proxy", "exit_cost_legs": exit_cost_legs,
        "crisis_start": "2022-01", "crisis_end": "2022-10",
    })


def validate_approval(raw, approved_digest):
    if raw is None or not approved_digest or sha256(raw) != approved_digest:
        raise PermissionError("Approval and matching reviewed digest are required.")
    record = json.loads(raw)
    if not isinstance(record, dict) or record.keys() != APPROVAL_KEYS:
        raise PermissionError("Incomplete or unexpected approval fields.")
    if type(record["exit_cost_legs"]) is not int or record["exit_cost_legs"] not in (1, 2):
        raise PermissionError("Invalid exit legs.")
    expected = json.loads(approval_bytes(exit_cost_legs=record["exit_cost_legs"]))
    for key in APPROVAL_KEYS - {"operator", "reviewer", "evidence"}:
        if type(record[key]) is not type(expected[key]) or record[key] != expected[key]:
            raise PermissionError(f"Approval mismatch: {key}.")
    for key in ("operator", "reviewer", "evidence"):
        if not isinstance(record[key], str) or not record[key].strip():
            raise PermissionError(f"Approval field is empty: {key}.")
    return record


def write_record(path, data):
    temporary = path.with_suffix(".tmp")
    stream = temporary.open("xb")
    try:
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    except BaseException as exc:
        try:
            temporary.unlink(missing_ok=True)
        except OSError as cleanup:
            exc.add_note(f"Could not remove incomplete record: {cleanup}")
        raise


def write_frame(path, frame):
    raw = frame.to_csv(index_label="date").encode("utf-8")
    write_record(path, raw)
    return sha256(raw)


def check_bounds(frame):
    dates = frame.index
    if (not isinstance(dates, pd.DatetimeIndex) or dates.empty or dates.hasnans
            or dates.tz is not None or not dates.is_monotonic_increasing or not dates.is_unique
            or dates.min() < pd.Timestamp(START) or dates.max() >= pd.Timestamp(END_EXCLUSIVE)):
        raise ValueError("Acquisition dates outside the approved window or malformed.")


def attempt(ledger, approval, approved_digest, provider, *, archive_only=False):
    """Claim the single slot before calling the injected synthetic provider."""
    record = validate_approval(approval, approved_digest)
    # The fixed directory is the claim. Changing approval details never creates another slot.
    try:
        ledger.mkdir()
    except FileExistsError as exc:
        raise PermissionError("An attempt already exists. The provider will not be called.") from exc
    claim = {"attempt_id": str(uuid4()), "started_utc": utc_now(), "scope": WORKFLOW,
             "approval_sha256": approved_digest, "approval": record,
             "real_evaluation_authorized": False}
    claim_bytes = canonical_json(claim)
    write_record(ledger / "attempt.json", claim_bytes)
    write_record(ledger / "approval.json", approval)
    phase = "provider call"
    try:
        frozen, prices, quotes = provider(json.loads(canonical_json(record["request"])))
        phase = "archive response"
        quotes = quotes.rename("^IRX")
        frames = {
            name: frame for name, frame in (
            ("fabricated-training.csv", frozen), ("fabricated-prices.csv", prices),
            ("fabricated-quotes.csv", quotes),
            )
        }
        hashes = {name: write_frame(ledger / name, frame) for name, frame in frames.items()}
        received = {
            "scope": WORKFLOW, "received_utc": utc_now(), "provider": "fabricated fixture",
            "request": record["request"], "timezone": "timezone-naive session date",
            "versions": {"python": sys.version.split()[0], "pandas": pd.__version__},
            "sha256": hashes,
            "observations": {
                name: {"rows": len(frame), "first": str(frame.index.min()),
                       "last": str(frame.index.max())}
                for name, frame in frames.items()
            },
        }
        write_record(ledger / "receipt.json", canonical_json(received))
        phase = "validate and evaluate"
        for frame in (frozen, prices, quotes):
            check_bounds(frame)
        # The evaluator checks exact sessions, symbols, overlap and pre-trade Treasury quotes.
        if archive_only:
            evaluation.returns_and_cash(frozen, prices, quotes, evaluation.session_closes())
            outcome = {"status": "validated fixture", "attempt_id": claim["attempt_id"],
                       "finished_utc": utc_now(), "claim_sha256": sha256(claim_bytes),
                       "receipt_sha256": sha256(canonical_json(received))}
            write_record(ledger / "outcome.json", canonical_json(outcome))
            return ledger
        tables, status = evaluation.evaluate(frozen, prices, quotes, exit_cost_legs=record["exit_cost_legs"])
        phase = "archive results"
        results = {}
        for name, table in tables.items():
            filename = f"result-{name}.csv"
            results[filename] = write_frame(ledger / filename, table.assign(Data=evaluation.LABEL))
        result = {"status": "complete", "report": status, "results_sha256": results}
    except BaseException as exc:
        result = {"status": "failed", "phase": phase, "error_type": type(exc).__name__}
        write_record(ledger / "outcome.json", canonical_json(
            {**result, "attempt_id": claim["attempt_id"], "finished_utc": utc_now()}))
        raise
    write_record(ledger / "outcome.json", canonical_json(
        {**result, "attempt_id": claim["attempt_id"], "finished_utc": utc_now()}))
    return ledger


def synthetic_provider(request):
    if request != REQUEST:
        raise ValueError("Unexpected synthetic request.")
    return evaluation.fixture(evaluation.session_closes())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--live", action="store_true", help="Check the locked provider release.")
    modes.add_argument("--synthetic", action="store_true", help="Run one fabricated acquisition.")
    args = parser.parse_args(argv)
    if args.live:
        import live_provider
        try:
            print(live_provider.acquire())
        except PermissionError as exc:
            parser.exit(2, f"{exc}\n")
        return
    if not args.synthetic:
        parser.exit(2, "Real holdout sealed. Only synthetic acquisition is available.\n")
    root = evaluation.ROOT / "build" / "synthetic-acquisition"
    root.mkdir(parents=True, exist_ok=True)
    approval = approval_bytes()
    try:
        output = attempt(root / "attempt", approval, sha256(approval), synthetic_provider)
    except PermissionError as exc:
        parser.exit(2, f"{exc}\n")
    print(output)


if __name__ == "__main__":
    main()

