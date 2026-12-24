"""Reject retired historical material in research requests, including relabeled copies."""
import json

from briefgen.contracts import digest
from briefgen.educational_quality import RETIRED_BUNDLES, RETIRED_MESSAGES, RETIRED_QUESTION, active_ref


def check_active_key(key):
    """Reject mixed archival cohorts before inspecting results or assigning follow-ups."""
    if not all(active_ref(ref) for ref in key.values()):
        raise ValueError("retired historical benchmark in evaluation key")
    check_active_packet(key)


def check_active_packet(packet):
    """Also cover wrapped briefs, abbreviated legacy probes and batches."""
    if isinstance(packet, dict):
        if packet.get("bundle_sha256") in RETIRED_BUNDLES:
            raise ValueError("retired historical benchmark bundle")
        for key, value in packet.items():
            if key in {"question", "teaching_question"} and digest(value) == RETIRED_QUESTION:
                raise ValueError("retired historical benchmark question")
            if key == "original_skill_and_input":
                check_active_request(value)
            elif isinstance(value, (dict, list)):
                check_active_packet(value)
    elif isinstance(packet, list):
        for item in packet:
            check_active_packet(item)


def check_active_request(messages):
    """Also guard archived request playback that bypasses normal packet construction."""
    for message in messages:
        if message.get("role") != "user":
            continue
        if digest(message) in RETIRED_MESSAGES:
            raise ValueError("retired historical benchmark message")
        value = message.get("content")
        if not isinstance(value, str):
            continue
        try:
            packet = json.loads(value)
        except ValueError:
            # Some early scoped probes put the question on a separate line.
            if any(digest(line.strip()) == RETIRED_QUESTION for line in value.splitlines()):
                raise ValueError("retired historical benchmark probe") from None
        else:
            check_active_packet(packet)
