"""
Shared file-reading helpers for CMS price-transparency files.

Hospitals export these from all kinds of tooling, and not all of it writes
valid UTF-8 - Windows/Excel-originated exports routinely leave single-byte
Windows-1252 characters (curly quotes, soft hyphens) inside free-text notes
fields. A hospital being off-spec on encoding has nothing to do with the
data itself, so fall back rather than crash the whole pipeline on one file.
"""


def open_json_binary(path):
    """Open a JSON file for streaming (ijson) with a leading UTF-8 BOM
    stripped. A BOM before '{' is invalid per strict JSON and makes ijson's
    parser raise IncompleteJSONError on the very first byte - some hospital
    export tools write one anyway, so strip it rather than let every
    downstream ijson.items() call crash on an otherwise-valid file.
    """
    f = open(path, "rb")
    if f.read(3) != b"\xef\xbb\xbf":
        f.seek(0)
    return f


def detect_csv_encoding(path):
    """Scans the whole file, streaming in fixed-size chunks so a 1GB+ file
    is never held in memory at once. A bad byte can land anywhere in a
    500MB+ file - sampling only the first megabyte or so missed real cases
    (one turned up 94MB in), so this has to check everything, not a sample.
    """
    import codecs

    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        with open(path, "rb") as f:
            while True:
                chunk = f.read(1_000_000)
                if not chunk:
                    decoder.decode(b"", final=True)
                    break
                decoder.decode(chunk)
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "cp1252"
