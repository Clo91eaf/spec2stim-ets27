"""Common reply accounting and native-coverage stopping rules."""

MESSAGE_LIMIT = 700
TOKEN_BUDGET = 64_000

STARTUP_TRANSACTION = {
    "sdram_controller": [0, 0, 0],
    "stride_detector": 0,
    "ibex_decoder": 0,
    "async_fifo": [0, 0, 0],
    "weight_bank": [1, 1],
    "fetch_tag": ["deallocate", 0, 0, 0],
}


DECODER_UNREACHABLE = frozenset(
    ["SUBI"] + [f"SUBI_x_{port}_reg_{i}" for port in ("read_A", "write") for i in range(32)]
)
DECODER_NATIVE_TOTAL = 2107
DECODER_REACHABLE_TOTAL = DECODER_NATIVE_TOTAL - len(DECODER_UNREACHABLE)


def reachable_bins(design, counts):
    bins = frozenset(counts)
    if design != "ibex_decoder":
        return bins
    if len(bins) != DECODER_NATIVE_TOTAL or not DECODER_UNREACHABLE <= bins:
        raise ValueError("Native Decoder schema differs from the certified SUBI coverage plan")
    return bins - DECODER_UNREACHABLE


def stop_reason(history, tokens, total, token_budget=TOKEN_BUDGET):
    """Evaluate once after processing a whole reply and its native replays."""
    if not history:
        return None
    if history[-1] == total:
        return "full_coverage"
    if len(history) >= 25 and history[-1] == history[-25]:
        return "no_gain_over_25_records"
    if len(history) >= 40 and history[-1] - history[-40] <= 2:
        return "at_most_two_over_40_records"
    if len(history) >= MESSAGE_LIMIT:
        return "message_limit"
    if token_budget is not None and tokens >= token_budget:
        return "token_budget"
    return None
