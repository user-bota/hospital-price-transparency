"""
Shared code classification: device (parts) vs procedure vs other.

A single generic HCPCS device/implant code (anchors, screws, IOLs,
prosthetics - C-codes, L-codes, V-codes, E-codes) covers many distinct
physical chargemaster SKUs, and each SKU generates its own full payer
cross-product of rows. That inflates row counts and, because device costs
are usually reimbursed as a percent of billed charges rather than a flat
rate, inflates allowed-amount coverage numbers in a way that has nothing
to do with how a hospital reports on actual clinical services.

Every script that counts codes or rows must classify through here and
report device/procedure/other separately - never blend "parts" back into
a combined number with "procedures".
"""

BUCKETS = ["device", "procedure", "other"]

DEVICE_HCPCS_PREFIXES = ("C", "L", "V", "E")


def classify_codes(code_type_pairs):
    """code_type_pairs: iterable of (code, type) for one service record.
    A record carrying several code types (e.g. RC + HCPCS) is classified by
    whichever code is most informative about what's actually being billed:
    a device-type HCPCS code wins over a procedure code, since it's the
    device angle that drives the percent-of-charge reimbursement pattern.
    """
    types_seen = set()
    for code, ctype in code_type_pairs:
        ctype = (ctype or "").strip().upper()
        code = (code or "").strip().upper()
        if ctype == "HCPCS" and code[:1] in DEVICE_HCPCS_PREFIXES:
            return "device"
        types_seen.add(ctype)
    if "CPT" in types_seen or "MS-DRG" in types_seen:
        return "procedure"
    return "other"
