"""
DST File Reader - Standalone DST file parser.

Reads DST embroidery files and extracts stitch data.
Completely independent from DADE - no dependencies on src/ modules.
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Tuple, Optional
import re


class StitchType(Enum):
    """Type of stitch command."""
    NORMAL = 0       # Regular stitch
    JUMP = 1         # Move without stitching
    SEQUIN = 2       # Sequin placement (JMP=0, STOP=1)
    COLOR_CHANGE = 3 # Stop for thread change
    END = 4          # End of pattern


@dataclass
class Stitch:
    """A single stitch with absolute position."""
    x: int           # X position in DST units (0.1mm)
    y: int           # Y position in DST units (0.1mm)
    stitch_type: StitchType
    thread_index: int = 0  # Which thread segment (0-based)


@dataclass
class DSTHeader:
    """Parsed DST file header."""
    name: str
    stitch_count: int
    color_changes: int
    plus_x: int      # Max X extent
    minus_x: int     # Min X extent (as positive value)
    plus_y: int      # Max Y extent
    minus_y: int     # Min Y extent (as positive value)
    ax: int          # End X relative to start
    ay: int          # End Y relative to start


@dataclass
class DSTFile:
    """Parsed DST file contents."""
    header: DSTHeader
    stitches: List[Stitch]
    filepath: str


# DST encoding constants
HEADER_SIZE = 512

# X-axis bit positions (byte_index, positive_bit, negative_bit)
X_BITS = {
    1:  (0, 0, 1),   # x±1 in byte 0
    3:  (1, 0, 1),   # x±3 in byte 1
    9:  (0, 2, 3),   # x±9 in byte 0
    27: (1, 2, 3),   # x±27 in byte 1
    81: (2, 2, 3),   # x±81 in byte 2
}

# Y-axis bit positions (byte_index, positive_bit, negative_bit)
Y_BITS = {
    1:  (0, 7, 6),   # y±1 in byte 0
    3:  (1, 7, 6),   # y±3 in byte 1
    9:  (0, 5, 4),   # y±9 in byte 0
    27: (1, 5, 4),   # y±27 in byte 1
    81: (2, 5, 4),   # y±81 in byte 2
}


def parse_header(data: bytes) -> DSTHeader:
    """
    Parse a DST file header.

    Args:
        data: First 512 bytes of the DST file

    Returns:
        DSTHeader with parsed fields
    """
    if len(data) < HEADER_SIZE:
        raise ValueError(f"Header too short: {len(data)} bytes (expected {HEADER_SIZE})")

    # Convert to string for parsing (DST headers are ASCII)
    header_str = data[:HEADER_SIZE].decode('ascii', errors='replace')

    # Parse fields using regex
    def extract_field(pattern: str, default: str = "0") -> str:
        match = re.search(pattern, header_str)
        return match.group(1) if match else default

    name = extract_field(r'LA:([^\r]*)')
    stitch_count = int(extract_field(r'ST:(\d+)', "0"))
    color_changes = int(extract_field(r'CO:(\d+)', "0"))
    plus_x = int(extract_field(r'\+X:(\d+)', "0"))
    minus_x = int(extract_field(r'-X:(\d+)', "0"))
    plus_y = int(extract_field(r'\+Y:(\d+)', "0"))
    minus_y = int(extract_field(r'-Y:(\d+)', "0"))
    ax = int(extract_field(r'AX:([+-]?\d+)', "0"))
    ay = int(extract_field(r'AY:([+-]?\d+)', "0"))

    return DSTHeader(
        name=name.strip(),
        stitch_count=stitch_count,
        color_changes=color_changes,
        plus_x=plus_x,
        minus_x=minus_x,
        plus_y=plus_y,
        minus_y=minus_y,
        ax=ax,
        ay=ay
    )


def decode_stitch_bytes(byte0: int, byte1: int, byte2: int) -> Tuple[int, int, StitchType]:
    """
    Decode a 3-byte stitch command.

    Args:
        byte0, byte1, byte2: The three bytes of the stitch command

    Returns:
        Tuple of (dx, dy, stitch_type) where dx/dy are in DST units
    """
    # Check for END marker
    if byte0 == 0x00 and byte1 == 0x00 and byte2 == 0xF3:
        return (0, 0, StitchType.END)

    # Decode X delta using balanced ternary
    dx = 0
    for magnitude, (byte_idx, pos_bit, neg_bit) in X_BITS.items():
        byte_val = [byte0, byte1, byte2][byte_idx]
        if byte_val & (1 << pos_bit):
            dx += magnitude
        if byte_val & (1 << neg_bit):
            dx -= magnitude

    # Decode Y delta (remember: Y is inverted in DST format)
    dy = 0
    for magnitude, (byte_idx, pos_bit, neg_bit) in Y_BITS.items():
        byte_val = [byte0, byte1, byte2][byte_idx]
        if byte_val & (1 << pos_bit):
            dy += magnitude
        if byte_val & (1 << neg_bit):
            dy -= magnitude

    # Invert Y back to standard coordinate system (positive Y up)
    dy = -dy

    # Decode stitch type from control bits (bits 6-7 of byte 2)
    # Bit 7 = JMP, Bit 6 = STOP
    control = byte2 & 0b11000000
    if control == 0b11000000:      # JMP=1, STOP=1
        stitch_type = StitchType.COLOR_CHANGE
    elif control == 0b10000000:    # JMP=1, STOP=0
        stitch_type = StitchType.JUMP
    elif control == 0b01000000:    # JMP=0, STOP=1
        stitch_type = StitchType.SEQUIN
    else:                          # JMP=0, STOP=0
        stitch_type = StitchType.NORMAL

    return (dx, dy, stitch_type)


def read_dst(filepath: str) -> DSTFile:
    """
    Read and parse a DST file.

    Args:
        filepath: Path to the DST file

    Returns:
        DSTFile with header and stitches

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file format is invalid
    """
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < HEADER_SIZE + 3:
        raise ValueError(f"File too small: {len(data)} bytes")

    # Parse header
    header = parse_header(data[:HEADER_SIZE])

    # Parse stitch data
    stitches = []
    pos = HEADER_SIZE

    # Track absolute position (start at origin)
    abs_x, abs_y = 0, 0
    thread_index = 0  # Track current thread segment

    while pos + 3 <= len(data):
        byte0 = data[pos]
        byte1 = data[pos + 1]
        byte2 = data[pos + 2]

        dx, dy, stitch_type = decode_stitch_bytes(byte0, byte1, byte2)

        # Update absolute position
        abs_x += dx
        abs_y += dy

        stitches.append(Stitch(abs_x, abs_y, stitch_type, thread_index))

        # Increment thread on COLOR_CHANGE
        if stitch_type == StitchType.COLOR_CHANGE:
            thread_index += 1

        pos += 3

        # Stop at END marker
        if stitch_type == StitchType.END:
            break

    return DSTFile(
        header=header,
        stitches=stitches,
        filepath=filepath
    )


def get_bounds(stitches: List[Stitch]) -> Tuple[int, int, int, int]:
    """
    Calculate bounding box of stitches.

    Returns:
        Tuple of (min_x, min_y, max_x, max_y)
    """
    if not stitches:
        return (0, 0, 0, 0)

    xs = [s.x for s in stitches]
    ys = [s.y for s in stitches]

    return (min(xs), min(ys), max(xs), max(ys))


def get_statistics(dst: DSTFile) -> dict:
    """
    Get statistics about a DST file.

    Returns:
        Dictionary with statistics
    """
    normal_count = sum(1 for s in dst.stitches if s.stitch_type == StitchType.NORMAL)
    jump_count = sum(1 for s in dst.stitches if s.stitch_type == StitchType.JUMP)
    sequin_count = sum(1 for s in dst.stitches if s.stitch_type == StitchType.SEQUIN)
    color_changes = sum(1 for s in dst.stitches if s.stitch_type == StitchType.COLOR_CHANGE)
    thread_count = max((s.thread_index for s in dst.stitches), default=-1) + 1

    bounds = get_bounds(dst.stitches)
    width_mm = (bounds[2] - bounds[0]) / 10.0
    height_mm = (bounds[3] - bounds[1]) / 10.0

    return {
        'name': dst.header.name,
        'total_stitches': len(dst.stitches),
        'normal_stitches': normal_count,
        'jump_stitches': jump_count,
        'sequin_stitches': sequin_count,
        'color_changes': color_changes,
        'thread_count': thread_count,
        'bounds': bounds,
        'width_mm': width_mm,
        'height_mm': height_mm,
        'header_stitch_count': dst.header.stitch_count,
        'header_color_changes': dst.header.color_changes,
    }


# Self-test when run directly
if __name__ == "__main__":
    import sys
    import os

    print("DST Reader Test")
    print("=" * 40)

    # Try to read a test file
    test_files = [
        "../output/star.dst",
        "../output/circle.dst",
        "../output/sloth.dst",
    ]

    for test_file in test_files:
        if os.path.exists(test_file):
            print(f"\nReading: {test_file}")
            try:
                dst = read_dst(test_file)
                stats = get_statistics(dst)

                print(f"  Name: {stats['name']}")
                print(f"  Total stitches: {stats['total_stitches']}")
                print(f"  Normal: {stats['normal_stitches']}, Jumps: {stats['jump_stitches']}")
                print(f"  Color changes: {stats['color_changes']}")
                print(f"  Size: {stats['width_mm']:.1f}mm x {stats['height_mm']:.1f}mm")
                print(f"  Bounds: {stats['bounds']}")
            except Exception as e:
                print(f"  Error: {e}")
        else:
            print(f"\nSkipping (not found): {test_file}")

    # If a file is provided as argument, read it
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
        print(f"\nReading: {filepath}")
        try:
            dst = read_dst(filepath)
            stats = get_statistics(dst)

            print(f"  Name: {stats['name']}")
            print(f"  Total stitches: {stats['total_stitches']}")
            print(f"  Normal: {stats['normal_stitches']}, Jumps: {stats['jump_stitches']}")
            print(f"  Color changes: {stats['color_changes']}")
            print(f"  Size: {stats['width_mm']:.1f}mm x {stats['height_mm']:.1f}mm")
        except Exception as e:
            print(f"  Error: {e}")
