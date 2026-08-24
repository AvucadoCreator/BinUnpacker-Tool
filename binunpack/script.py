import os
import sys
import struct
import hashlib
from pathlib import Path


# ============================================================
# AYARLAR
# ============================================================

SUPPORTED = {
    "bmp": b"BM",
    "png": b"\x89PNG\r\n\x1a\n",
    "jpg": b"\xFF\xD8\xFF",
    "gif87": b"GIF87a",
    "gif89": b"GIF89a",
    "ogg": b"OggS",
    "wav": b"RIFF",
    "flac": b"fLaC",
    "mp3_id3": b"ID3",
    "zip": b"PK\x03\x04",
    "gzip": b"\x1F\x8B\x08",
    "pdf": b"%PDF-",
    "xml": b"<?xml",
}


# ============================================================
# DOSYA OKUMA
# ============================================================

def read_file(path):
    with open(path, "rb") as f:
        return f.read()


# ============================================================
# İMZA BUL
# ============================================================

def find_all(data, signature):

    pos = 0

    while True:

        pos = data.find(signature, pos)

        if pos == -1:
            break

        yield pos

        pos += max(1, len(signature))


# ============================================================
# DOSYA KAYDET
# ============================================================

def save_carved(output, source, offset, extension, data):

    digest = hashlib.md5(data).hexdigest()[:8]

    filename = (
        f"{Path(source).stem}_"
        f"0x{offset:08X}_"
        f"{digest}"
        f"{extension}"
    )

    path = output / filename

    with open(path, "wb") as f:
        f.write(data)

    print(
        f"  [+] {filename} "
        f"({len(data):,} bytes)"
    )


# ============================================================
# BMP
# ============================================================

def carve_bmp(data, output, source):

    count = 0

    for off in find_all(data, b"BM"):

        if off + 54 > len(data):
            continue

        try:

            size = struct.unpack_from(
                "<I", data, off + 2
            )[0]

            pixel_offset = struct.unpack_from(
                "<I", data, off + 10
            )[0]

            dib = struct.unpack_from(
                "<I", data, off + 14
            )[0]

            width = struct.unpack_from(
                "<i", data, off + 18
            )[0]

            height = struct.unpack_from(
                "<i", data, off + 22
            )[0]

            planes = struct.unpack_from(
                "<H", data, off + 26
            )[0]

            bpp = struct.unpack_from(
                "<H", data, off + 28
            )[0]

        except struct.error:
            continue

        if dib not in (12, 40, 52, 56, 108, 124):
            continue

        if size < 54:
            continue

        if off + size > len(data):
            continue

        if not (0 < abs(width) <= 10000):
            continue

        if not (0 < abs(height) <= 10000):
            continue

        if planes != 1:
            continue

        if bpp not in (1, 2, 4, 8, 16, 24, 32):
            continue

        if pixel_offset >= size:
            continue

        blob = data[off:off + size]

        save_carved(
            output,
            source,
            off,
            ".bmp",
            blob
        )

        count += 1

    return count


# ============================================================
# PNG
# ============================================================

def carve_png(data, output, source):

    count = 0

    signature = b"\x89PNG\r\n\x1a\n"
    end_signature = b"\x00\x00\x00\x00IEND\xAE\x42\x60\x82"

    for off in find_all(data, signature):

        if off + 33 > len(data):
            continue

        if data[off + 12:off + 16] != b"IHDR":
            continue

        end = data.find(
            end_signature,
            off + 8
        )

        if end == -1:
            continue

        end += len(end_signature)

        blob = data[off:end]

        save_carved(
            output,
            source,
            off,
            ".png",
            blob
        )

        count += 1

    return count


# ============================================================
# JPEG
# ============================================================

def carve_jpg(data, output, source):

    count = 0

    for off in find_all(
        data,
        b"\xFF\xD8\xFF"
    ):

        end = data.find(
            b"\xFF\xD9",
            off + 3
        )

        if end == -1:
            continue

        end += 2

        blob = data[off:end]

        if len(blob) < 100:
            continue

        save_carved(
            output,
            source,
            off,
            ".jpg",
            blob
        )

        count += 1

    return count


# ============================================================
# GIF
# ============================================================

def carve_gif(data, output, source):

    count = 0

    for signature in (
        b"GIF87a",
        b"GIF89a"
    ):

        for off in find_all(data, signature):

            end = data.find(
                b"\x3B",
                off + 10
            )

            if end == -1:
                continue

            end += 1

            blob = data[off:end]

            save_carved(
                output,
                source,
                off,
                ".gif",
                blob
            )

            count += 1

    return count


# ============================================================
# RIFF / WAV
# ============================================================

def carve_wav(data, output, source):

    count = 0

    for off in find_all(data, b"RIFF"):

        if off + 12 > len(data):
            continue

        if data[
            off + 8:
            off + 12
        ] != b"WAVE":
            continue

        try:

            size = struct.unpack_from(
                "<I",
                data,
                off + 4
            )[0]

        except struct.error:
            continue

        total = size + 8

        if total < 44:
            continue

        if off + total > len(data):
            continue

        blob = data[
            off:
            off + total
        ]

        save_carved(
            output,
            source,
            off,
            ".wav",
            blob
        )

        count += 1

    return count


# ============================================================
# OGG
# ============================================================

def carve_ogg(data, output, source):

    count = 0

    positions = list(
        find_all(data, b"OggS")
    )

    for i, off in enumerate(positions):

        if off + 27 > len(data):
            continue

        if data[off + 4] != 0:
            continue

        if i + 1 < len(positions):

            end = positions[i + 1]

        else:

            end = len(data)

        blob = data[off:end]

        if len(blob) < 100:
            continue

        save_carved(
            output,
            source,
            off,
            ".ogg",
            blob
        )

        count += 1

    return count


# ============================================================
# FLAC
# ============================================================

def carve_flac(data, output, source):

    count = 0

    positions = list(
        find_all(data, b"fLaC")
    )

    for i, off in enumerate(positions):

        if i + 1 < len(positions):

            end = positions[i + 1]

        else:

            end = len(data)

        blob = data[off:end]

        if len(blob) < 100:
            continue

        save_carved(
            output,
            source,
            off,
            ".flac",
            blob
        )

        count += 1

    return count


# ============================================================
# MP3
# ============================================================

def carve_mp3(data, output, source):

    signatures = (
        b"ID3",
        b"\xFF\xFB",
        b"\xFF\xF3",
        b"\xFF\xF2",
    )

    positions = []

    for sig in signatures:

        positions.extend(
            find_all(data, sig)
        )

    positions = sorted(
        set(positions)
    )

    count = 0

    for i, off in enumerate(positions):

        if i + 1 < len(positions):

            end = positions[i + 1]

        else:

            end = len(data)

        blob = data[off:end]

        if len(blob) < 256:
            continue

        save_carved(
            output,
            source,
            off,
            ".mp3",
            blob
        )

        count += 1

    return count


# ============================================================
# ZIP
# ============================================================

def carve_zip(data, output, source):

    count = 0

    for off in find_all(
        data,
        b"PK\x03\x04"
    ):

        end = data.find(
            b"PK\x05\x06",
            off + 4
        )

        if end == -1:
            continue

        end += 22

        if end > len(data):
            continue

        blob = data[off:end]

        save_carved(
            output,
            source,
            off,
            ".zip",
            blob
        )

        count += 1

    return count


# ============================================================
# GZIP
# ============================================================

def carve_gzip(data, output, source):

    count = 0

    positions = list(
        find_all(
            data,
            b"\x1F\x8B\x08"
        )
    )

    for i, off in enumerate(positions):

        if i + 1 < len(positions):

            end = positions[i + 1]

        else:

            end = len(data)

        blob = data[off:end]

        if len(blob) < 20:
            continue

        save_carved(
            output,
            source,
            off,
            ".gz",
            blob
        )

        count += 1

    return count


# ============================================================
# PDF
# ============================================================

def carve_pdf(data, output, source):

    count = 0

    for off in find_all(
        data,
        b"%PDF-"
    ):

        end = data.find(
            b"%%EOF",
            off + 5
        )

        if end == -1:
            continue

        end += 5

        blob = data[off:end]

        save_carved(
            output,
            source,
            off,
            ".pdf",
            blob
        )

        count += 1

    return count


# ============================================================
# XML
# ============================================================

def carve_xml(data, output, source):

    count = 0

    signatures = (
        b"<?xml",
        b"<mmi",
        b"<resource",
        b"<config",
    )

    for signature in signatures:

        for off in find_all(
            data,
            signature
        ):

            # XML kapanışını yaklaşık 1 MB içinde ara
            limit = min(
                len(data),
                off + 1024 * 1024
            )

            end = data.find(
                b">",
                off,
                limit
            )

            if end == -1:
                continue

            # İlk kapanış etiketi
            close = data.find(
                b"</",
                end,
                limit
            )

            if close == -1:
                continue

            close = data.find(
                b">",
                close,
                limit
            )

            if close == -1:
                continue

            close += 1

            blob = data[off:close]

            printable = sum(
                (
                    b == 9 or
                    b == 10 or
                    b == 13 or
                    32 <= b <= 126
                )
                for b in blob
            )

            if len(blob) == 0:
                continue

            if printable / len(blob) < 0.70:
                continue

            save_carved(
                output,
                source,
                off,
                ".xml",
                blob
            )

            count += 1

    return count


# ============================================================
# TEK BIN İŞLE
# ============================================================

def process_bin(path):

    print()
    print("=" * 70)
    print("FILE:", path)
    print("=" * 70)

    try:
        data = read_file(path)
    except Exception as e:
        print("[!] Okuma hatası:", e)
        return

    print(
        f"Size: {len(data):,} bytes"
    )

    output = Path(
        "carved"
    ) / Path(path).stem

    output.mkdir(
        parents=True,
        exist_ok=True
    )

    functions = [
        ("BMP", carve_bmp),
        ("PNG", carve_png),
        ("JPEG", carve_jpg),
        ("GIF", carve_gif),
        ("WAV", carve_wav),
        ("OGG", carve_ogg),
        ("FLAC", carve_flac),
        ("MP3", carve_mp3),
        ("ZIP", carve_zip),
        ("GZIP", carve_gzip),
        ("PDF", carve_pdf),
        ("XML", carve_xml),
    ]

    results = {}

    for name, func in functions:

        try:
            results[name] = func(
                data,
                output,
                path
            )

        except Exception as e:

            print(
                f"[!] {name}: {e}"
            )

            results[name] = 0

    print()
    print("RESULT:")

    for name, count in results.items():

        print(
            f"  {name:6} : {count}"
        )


# ============================================================
# PROGRAM
# ============================================================

def main():

    print()
    print("=" * 70)
    print("              BIN UNPACKER TOOL")
    print("=" * 70)
    print()

    # Komut satırından dosya verilmişse
    if len(sys.argv) > 1:

        target = sys.argv[1]

        if os.path.isfile(target):

            process_bin(target)
            return

        print(
            "[!] File not found:",
            target
        )

        return

    # Bulunduğu klasördeki tüm BIN'ler
    current = Path(".")

    bins = [
        p for p in current.iterdir()
        if p.is_file()
        and p.suffix.lower() == ".bin"
    ]

    if not bins:

        print(
            ".bin file not found. drag a .bin file"
        )

        print()
        print(
            "Use:"
        )

        print(
            "  python carver.py"
        )

        print(
            "or:"
        )

        print(
            "  python carver.py file.bin"
        )

        return

    print(
        f"{len(bins)} bin file found!:"
    )

    for i, p in enumerate(
        bins,
        1
    ):

        print(
            f"  [{i}] {p.name}"
        )

    print()
    print(
        "1 = Select a file"
    )

    print(
        "2 = Scan all .bin files"
    )

    choice = input(
        "\nSelect: "
    ).strip()

    if choice == "2":

        for p in bins:

            process_bin(
                str(p)
            )

    else:

        try:

            number = int(choice)

            if not (
                1 <= number <= len(bins)
            ):
                raise ValueError

            process_bin(
                str(bins[number - 1])
            )

        except:

            print(
                "[!] Invalid option."
            )


if __name__ == "__main__":
    main()