"""Sealed acquisition only. No scoring, discovery, redirects, retries or cache fallback."""
from http.client import HTTPSConnection
from io import BytesIO
import json
from urllib.parse import quote, urlencode

import pandas as pd

import evaluation_acquisition as gate
import evaluation_runner as ev
from evaluation_release import APPROVED_DIGEST, COMMIT

ROOT = ev.ROOT
HOST = "query1.finance.yahoo.com"
ZONE = "America/New_York"
LIMIT = 8 * 1024 * 1024
REQUEST_HEADERS = {"Accept": "application/json", "User-Agent": "QuantCU-Allocation/1.0"}
# No CLI, environment or approval-file override. Requires a separately reviewed release.
BENCHMARK = "SPY"
EVIDENCE = ("solo", "ai_and_authorship", "candidate_and_cap", "benchmark",
            "reserve", "diagnostics_and_replay", "provider_permission", "student_consent")


def template():
    files = ("live_provider.py", "evaluation_runner.py", "evaluation_acquisition.py", "training_reference.json",
             "METHODOLOGY.md", "METHODOLOGY_AMENDMENT_V2.md", "OVERLAP.md",
             "EVALUATION_PROTOCOL.md", "requirements.txt", "requirements-win312.lock")
    return {
        "scope": "one private acquisition only", "authorized": False,
        "operator": "", "reviewer": "", "signed_utc": "", "commit": "",
        "evidence": dict.fromkeys(EVIDENCE, ""), "third_benchmark": BENCHMARK or "pending",
        "release": {name: gate.sha256((ROOT / name).read_bytes()) for name in files},
        "request": {**gate.REQUEST, "host": HOST, "endpoint": "/v8/finance/chart/",
                    "interval": "1d", "timezone": ZONE, "retries": 0, "headers": dict(REQUEST_HEADERS)},
        "candidate": ev.CANDIDATE, "max_sector_weight": ev.MAX_SECTOR_WEIGHT,
        "lookback": 60, "fees_bp": list(ev.DIAGNOSTIC_FEES_BP),
        "first_holding": "2022-01", "last_holding": "2025-12",
        "crisis": ["2022-01", "2022-10"], "reserve": "^IRX", "exit_cost_legs": 1,
    }


def require_release():
    required_assets = ev.IMPLEMENTED_THIRD_BENCHMARKS.get(BENCHMARK)
    if (not required_assets or not set(required_assets).issubset(set(gate.SYMBOLS) & set(ev.ASSETS))
            or not BENCHMARK or BENCHMARK == "pending" or not COMMIT or not APPROVED_DIGEST
            or len(ev.BASELINES) != 3 or ev.BASELINES[-1] != BENCHMARK):
        raise PermissionError("Sealed. Benchmark configuration or independent release approval missing.")


def validate(raw):
    require_release()
    if gate.sha256(raw) != APPROVED_DIGEST:
        raise PermissionError("Unreviewed approval bytes.")
    try:
        record = json.loads(raw, parse_constant=reject_json_constant)
    except ValueError as exc:
        raise PermissionError("Malformed acquisition approval.") from exc
    if not isinstance(record, dict) or record.keys() != template().keys():
        raise PermissionError("Invalid approval fields.")
    if not isinstance(record["evidence"], dict) or record["evidence"].keys() != set(EVIDENCE):
        raise PermissionError("Invalid evidence fields.")
    expected = template()
    expected["authorized"] = True
    for field in ("operator", "reviewer", "signed_utc", "commit"):
        expected[field] = record[field]
    expected["evidence"] = {key: record["evidence"][key] for key in EVIDENCE}
    fields = [record[k] for k in ("operator", "reviewer", "signed_utc", "commit")]
    if (record["commit"] != COMMIT or gate.canonical_json(record) != gate.canonical_json(expected)
            or any(not isinstance(v, str) or v.strip().lower() in ("", "pending", "tbd")
                   for v in fields + list(expected["evidence"].values()))
            or record["operator"].strip().casefold() == record["reviewer"].strip().casefold()):
        raise PermissionError("Incomplete approval or changed scope.")
    try:
        stamp = pd.Timestamp(record["signed_utc"])
    except (ValueError, OverflowError) as exc:
        raise PermissionError("Invalid acquisition signing date.") from exc
    if pd.isna(stamp) or stamp.tz is None or stamp.utcoffset() != pd.Timedelta(0) or stamp > pd.Timestamp.now("UTC"):
        raise PermissionError("Invalid signature date.")
    return record


def frozen_history():
    try:
        return _frozen_history()
    except PermissionError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError) as exc:
        raise PermissionError("Invalid frozen training inputs. " + str(exc)) from exc


def _frozen_history():
    sources = json.loads((ROOT / "training_reference.json").read_bytes())["sources"]
    panels = []
    for name, columns in (("daily_200411_202112.csv", ev.SECTORS),
                          ("spy_agg_200912_202112.csv", ("SPY", "AGG"))):
        path = "data/training/" + name
        raw = (ROOT / path).read_bytes()
        if not any(s["file"] == path and s["sha256"] == gate.sha256(raw) for s in sources):
            raise ValueError("Frozen training hash mismatch.")
        frame = pd.read_csv(BytesIO(raw), index_col="Date", parse_dates=True,
                            float_precision="round_trip")
        if not frame.index.is_unique or frame.index.max() >= pd.Timestamp("2022-01-01"):
            raise ValueError("Invalid frozen dates.")
        panels.append(frame.loc[ev.session_closes().loc[ev.HISTORY].values, list(columns)])
    return pd.concat(panels, axis=1)


def route(symbol):
    if symbol not in gate.SYMBOLS:
        raise ValueError("Unknown symbol.")
    query = urlencode(dict(period1=int(pd.Timestamp(gate.START, tz=ZONE).timestamp()),
                           period2=int(pd.Timestamp(gate.END_EXCLUSIVE, tz=ZONE).timestamp()),
                           interval="1d", includeAdjustedClose="true", includePrePost="false"))
    return "/v8/finance/chart/" + quote(symbol, safe="") + "?" + query


def reject_json_constant(token):
    raise ValueError(f"Invalid JSON constant: {token}.")


def decode(symbol, body):
    chart = json.loads(body, parse_constant=reject_json_constant)["chart"]
    if chart["error"] is not None:
        raise ValueError("Provider error.")
    result, = chart["result"]
    meta = result["meta"]
    if (meta["symbol"] != symbol or meta["exchangeTimezoneName"] != ZONE
            or meta["dataGranularity"] != "1d" or meta["currency"] != "USD"):
        raise ValueError("Unexpected instrument or calendar.")
    stamps = result["timestamp"]
    if not all(type(t) is int for t in stamps):
        raise ValueError("Invalid timestamp.")
    dates = pd.to_datetime(stamps, unit="s", utc=True).tz_convert(ZONE).tz_localize(None).normalize()
    group, key = ("quote", "close") if symbol == "^IRX" else ("adjclose", "adjclose")
    block, = result["indicators"][group]
    values = block[key]
    if not isinstance(values, list) or any(v is not None and type(v) not in (float, int) for v in values):
        raise ValueError("Invalid numeric response.")
    series = pd.Series(values, index=dates, name=symbol, dtype=float)
    gate.check_bounds(series)
    if series.isin([float("inf"), -float("inf")]).any():
        raise ValueError("Nonfinite observation.")
    if symbol == "^IRX":
        return series.dropna()
    closes = ev.session_closes().values
    monthly = series.reindex(closes)
    if monthly.isna().any() or (monthly <= 0).any():
        raise ValueError(f"{symbol} has missing or nonpositive month-end prices.")
    return monthly


def verify_archive(outcome_digest):
    """Check the acquisition record against a separately retained digest, without scoring."""
    return verified_inputs(outcome_digest)[0]


def verified_inputs(outcome_digest):
    try:
        return _verified_inputs(outcome_digest)
    except PermissionError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError) as exc:
        raise PermissionError("Invalid acquisition archive. " + str(exc)) from exc


def _verified_inputs(outcome_digest):
    require_release()
    slot = ROOT / "private-evaluation" / "attempt"
    raw = (slot / "outcome.json").read_bytes()
    if not outcome_digest or gate.sha256(raw) != outcome_digest:
        raise PermissionError("Unverified acquisition outcome.")
    outcome = json.loads(raw, parse_constant=reject_json_constant)
    if outcome["status"] != "validated inputs only":
        raise PermissionError("Incomplete acquisition.")

    def checked(name):
        content = (slot / name).read_bytes()
        if gate.sha256(content) != outcome["archive_sha256"][name]:
            raise PermissionError(f"Changed archive member: {name}")
        return content

    approval = checked("approval.json")
    record = validate(approval)
    claim = json.loads(checked("attempt.json"))
    if (claim["attempt_id"] != outcome["attempt_id"] or claim["approval"] != record
            or claim["approval_sha256"] != gate.sha256(approval)
            or claim["provider_sha256"] != record["release"]["live_provider.py"]
            or claim["evaluation_authorized"] is not False):
        raise PermissionError("Inconsistent acquisition claim.")
    series = {}
    for symbol in gate.SYMBOLS:
        request = json.loads(checked(symbol + ".request.json"))
        receipt = json.loads(checked(symbol + ".receipt.json"))
        body = checked(symbol + ".raw")
        if (request["host"] != HOST or request["path"] != route(symbol)
                or request.get("headers") != REQUEST_HEADERS
                or receipt["status"] != 200 or receipt["over_limit"] is not False
                or receipt["bytes_archived"] != len(body) or len(body) > LIMIT
                or receipt["sha256"] != gate.sha256(body)):
            raise PermissionError(f"Invalid acquisition receipt: {symbol}")
        series[symbol] = decode(symbol, body)
    quotes = series.pop("^IRX")
    prices = pd.DataFrame(series)
    for name, frame in (("prices.csv", prices), ("quotes.csv", quotes)):
        payload = checked(name)
        if (gate.sha256(payload) != outcome["sha256"][name]
                or payload != frame.to_csv(index_label="date").encode("utf-8")):
            raise PermissionError(f"Raw observations disagree with {name}.")
    history = frozen_history()
    overlap_record = {}
    ev.returns_and_cash(history, prices, quotes, ev.session_closes(), overlap_record=overlap_record)
    if outcome.get("training_overlap") != overlap_record:
        raise PermissionError("Training overlap diagnostic does not match the archive.")
    return outcome["attempt_id"], outcome["finished_utc"], (history, prices, quotes), record


def acquire():
    require_release()
    private = ROOT / "private-evaluation"
    try:
        raw = (private / "approval.json").read_bytes()
    except FileNotFoundError as exc:
        raise PermissionError("Missing acquisition approval.") from exc
    record = validate(raw)
    slot = private / "attempt"
    if slot.exists():
        raise PermissionError("Attempt already claimed.")
    history = frozen_history()
    try:
        slot.mkdir()
    except FileExistsError as exc:
        raise PermissionError("Attempt already claimed.") from exc
    claim = {"attempt_id": str(gate.uuid4()), "started_utc": gate.utc_now(),
             "approval_sha256": gate.sha256(raw), "approval": record,
             "provider_sha256": gate.sha256((ROOT / "live_provider.py").read_bytes()),
             "evaluation_authorized": False}
    def finish(outcome):
        gate.write_record(slot / "outcome.json", gate.canonical_json(
            {**outcome, "attempt_id": claim["attempt_id"], "finished_utc": gate.utc_now()}))

    series = {}
    phase = "claim"
    try:
        gate.write_record(slot / "attempt.json", gate.canonical_json(claim))
        gate.write_record(slot / "approval.json", raw)
        for symbol in gate.SYMBOLS:
            path = route(symbol)
            phase = symbol + " request"
            gate.write_record(slot / (symbol + ".request.json"), gate.canonical_json(
                {"host": HOST, "path": path, "headers": REQUEST_HEADERS, "start_utc": gate.utc_now()}))
            require_release()
            conn = HTTPSConnection(HOST, timeout=30)
            try:
                conn.request("GET", path, headers=REQUEST_HEADERS)
                response = conn.getresponse()
                body = response.read(LIMIT + 1)
            finally:
                conn.close()
            phase = symbol + " response"
            gate.write_record(slot / (symbol + ".raw"), body)
            gate.write_record(slot / (symbol + ".receipt.json"), gate.canonical_json({
                "status": response.status, "received_utc": gate.utc_now(), "sha256": gate.sha256(body),
                "over_limit": len(body) > LIMIT, "bytes_archived": len(body)}))
            if response.status != 200 or len(body) > LIMIT:
                raise ValueError("Bad HTTP status or oversized response.")
            series[symbol] = decode(symbol, body)
        phase = "join"
        overlap_record = {}
        quotes = series.pop("^IRX")
        prices = pd.DataFrame(series)
        ev.returns_and_cash(history, prices, quotes, ev.session_closes(), overlap_record=overlap_record)
        files = {name: gate.write_frame(slot / name, data) for name, data in
                 (("prices.csv", prices), ("quotes.csv", quotes))}
        names = ["attempt.json", "approval.json", *files]
        for symbol in gate.SYMBOLS:
            names.extend(symbol + suffix for suffix in (".request.json", ".receipt.json", ".raw"))
        archive_hashes = {name: gate.sha256((slot / name).read_bytes()) for name in names}
        outcome = {"status": "validated inputs only", "sha256": files,
                   "archive_sha256": archive_hashes, "training_overlap": overlap_record}
    except BaseException as exc:
        outcome = {"status": "failed", "phase": phase, "error_type": type(exc).__name__}
        if isinstance(exc, ev.OverlapMismatch):
            outcome["training_overlap"] = exc.diagnostic
        try:
            finish(outcome)
        except OSError as storage:
            exc.add_note(f"Could not persist acquisition outcome: {storage}")
        raise
    try:
        finish(outcome)
    except OSError as exc:
        exc.add_note("Acquisition claim consumed. Preserve the archive for independent review.")
        raise
    return slot
