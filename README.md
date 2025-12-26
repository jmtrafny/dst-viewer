# DST Viewer

A standalone DST embroidery file viewer. Completely independent from DADE - no shared dependencies.

## Quick Start

```bash
cd dst_viewer

# Open with file dialog
python dst_viewer.py

# Open specific file
python dst_viewer.py path/to/design.dst
```

## Features

- **View any DST file** - Parses standard DST format (Tajima)
- **Interactive zoom** - Mouse wheel, toolbar buttons, or View menu
- **Toggle visibility** - Show/hide jump stitches, color changes, start/end markers
- **Metadata display** - Design name, stitch count, dimensions (mm), color count
- **No external dependencies** - Uses only Python standard library (tkinter)

## Files

| File | Description |
|------|-------------|
| `dst_viewer.py` | Main GUI application |
| `dst_reader.py` | DST file parser |
| `renderer.py` | Stitch visualization on tkinter Canvas |

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `Ctrl+O` | Open file |
| `Ctrl+Q` | Quit |
| `+` / Mouse wheel up | Zoom in |
| `-` / Mouse wheel down | Zoom out |

## DST Format Reference

The DST (Tajima) format consists of:

### Header (512 bytes, ASCII)

```
LA:design_name    - Design label (up to 16 chars)
ST:nnnnn          - Stitch count
CO:nnn            - Color changes
+X:nnnnn          - Extent in +X direction (0.1mm units)
-X:nnnnn          - Extent in -X direction
+Y:nnnnn          - Extent in +Y direction
-Y:nnnnn          - Extent in -Y direction
AX:+/-nnnnn       - End X relative to start
AY:+/-nnnnn       - End Y relative to start
```

### Stitch Data (3 bytes per command)

Each stitch command encodes X/Y deltas using **balanced ternary** (powers of 3):

```
Magnitudes: 1, 3, 9, 27, 81

X bits:
  ±1:  byte0 bits 0,1
  ±3:  byte1 bits 0,1
  ±9:  byte0 bits 2,3
  ±27: byte1 bits 2,3
  ±81: byte2 bits 2,3

Y bits:
  ±1:  byte0 bits 7,6
  ±3:  byte1 bits 7,6
  ±9:  byte0 bits 5,4
  ±27: byte1 bits 5,4
  ±81: byte2 bits 5,4

Control bits (byte2 bits 6-7):
  00 = Normal stitch
  10 = Jump (move without stitching)
  11 = Color change / Stop
```

### Special Commands

- **END marker**: `0x00 0x00 0xF3`
- Maximum delta per command: ±121 units (0.1mm each)

## Color Coding

| Color | Meaning |
|-------|---------|
| Blue | Normal stitches |
| Red (dashed) | Jump stitches |
| Yellow circle | Color change |
| Green circle | Start point |
| Red circle | End point |

## Running Module Tests

```bash
# Test DST reader
python dst_reader.py

# Test renderer (opens test window)
python renderer.py
```

## Example Output

```
$ python dst_reader.py

DST Reader Test
========================================

Reading: ../output/star.dst
  Name: test_star
  Total stitches: 802
  Normal: 729, Jumps: 72
  Color changes: 0
  Size: 45.2mm x 43.9mm

Reading: ../output/sloth.dst
  Name: sloth_with_trans
  Total stitches: 8376
  Normal: 5915, Jumps: 2457
  Color changes: 3
  Size: 72.9mm x 94.7mm
```

## Requirements

- Python 3.x
- tkinter (included with standard Python installation)

No pip install required.
