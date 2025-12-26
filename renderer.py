"""
Stitch Renderer - Renders DST stitches to tkinter Canvas.

Completely standalone - no dependencies on DADE.
"""

from typing import List, Tuple, Optional
from dst_reader import Stitch, StitchType, get_bounds


# Thread color palette (12 distinct colors, cycles if >12 threads)
THREAD_COLORS = [
    '#E6194B',  # Red
    '#3CB44B',  # Green
    '#4363D8',  # Blue
    '#F58231',  # Orange
    '#911EB4',  # Purple
    '#42D4F4',  # Cyan
    '#F032E6',  # Magenta
    '#BFEF45',  # Lime
    '#FABED4',  # Pink
    '#469990',  # Teal
    '#DCBEFF',  # Lavender
    '#9A6324',  # Brown
]

# Special marker colors (not per-thread)
MARKER_COLORS = {
    StitchType.COLOR_CHANGE: '#FFFF00',  # Yellow circle
    StitchType.SEQUIN: '#FF00FF',         # Magenta diamond
}

# Start/end marker colors
START_COLOR = '#00FF00'  # Green
END_COLOR = '#FF0000'    # Red


class StitchRenderer:
    """Renders stitches to a tkinter Canvas."""

    def __init__(
        self,
        canvas,
        padding: int = 40,
        line_width: int = 1,
        show_normal: bool = True,
        show_jumps: bool = True,
        show_sequins: bool = True,
        show_color_changes: bool = True,
        show_markers: bool = True
    ):
        """
        Initialize the renderer.

        Args:
            canvas: tkinter Canvas widget
            padding: Padding around the design in pixels
            line_width: Width of stitch lines
            show_normal: Whether to show normal stitches
            show_jumps: Whether to show jump stitches
            show_sequins: Whether to show sequin markers
            show_color_changes: Whether to show color change markers
            show_markers: Whether to show start/end markers
        """
        self.canvas = canvas
        self.padding = padding
        self.line_width = line_width
        self.show_normal = show_normal
        self.show_jumps = show_jumps
        self.show_sequins = show_sequins
        self.show_color_changes = show_color_changes
        self.show_markers = show_markers

        # Thread visibility (dynamic list, set per-file)
        self.show_threads = []

        # Transform state
        self.base_scale = 1.0  # Scale to fit window
        self.zoom_factor = 1.0  # User zoom multiplier
        self.scale = 1.0  # Combined scale (base * zoom)
        self.offset_x = 0
        self.offset_y = 0
        self.min_x = 0
        self.max_y = 0

        # Pan state
        self.pan_x = 0  # User pan offset in canvas pixels
        self.pan_y = 0
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.is_dragging = False

        # Bind mouse events for panning
        self.canvas.bind('<ButtonPress-1>', self._on_drag_start)
        self.canvas.bind('<B1-Motion>', self._on_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_drag_end)

    def _on_drag_start(self, event):
        """Start panning."""
        self.drag_start_x = event.x
        self.drag_start_y = event.y
        self.is_dragging = True
        self.canvas.config(cursor='fleur')  # Move cursor

    def _on_drag(self, event):
        """Handle drag motion for panning."""
        if self.is_dragging:
            dx = event.x - self.drag_start_x
            dy = event.y - self.drag_start_y
            self.pan_x += dx
            self.pan_y += dy
            self.drag_start_x = event.x
            self.drag_start_y = event.y
            # Re-render with new pan offset
            if hasattr(self, '_last_stitches') and self._last_stitches:
                self.render(self._last_stitches)

    def _on_drag_end(self, event):
        """End panning."""
        self.is_dragging = False
        self.canvas.config(cursor='')

    def calculate_transform(
        self,
        stitches: List[Stitch],
        canvas_width: int,
        canvas_height: int
    ) -> None:
        """
        Calculate transform to fit stitches in canvas.

        Args:
            stitches: List of stitches to render
            canvas_width: Canvas width in pixels
            canvas_height: Canvas height in pixels
        """
        if not stitches:
            self.base_scale = 1.0
            self.scale = self.zoom_factor
            self.offset_x = self.padding
            self.offset_y = self.padding
            return

        min_x, min_y, max_x, max_y = get_bounds(stitches)

        # Calculate base scale to fit design in canvas
        design_width = max_x - min_x
        design_height = max_y - min_y

        if design_width == 0:
            design_width = 1
        if design_height == 0:
            design_height = 1

        available_width = canvas_width - 2 * self.padding
        available_height = canvas_height - 2 * self.padding

        scale_x = available_width / design_width
        scale_y = available_height / design_height

        self.base_scale = min(scale_x, scale_y)
        self.scale = self.base_scale * self.zoom_factor  # Apply zoom
        self.min_x = min_x
        self.max_y = max_y

        # Center the design (at current zoom level)
        scaled_width = design_width * self.scale
        scaled_height = design_height * self.scale

        self.offset_x = self.padding + (available_width - scaled_width) / 2 + self.pan_x
        self.offset_y = self.padding + (available_height - scaled_height) / 2 + self.pan_y

    def transform(self, x: int, y: int) -> Tuple[float, float]:
        """
        Transform DST coordinates to canvas coordinates.

        Args:
            x, y: DST coordinates

        Returns:
            Canvas coordinates (px, py)
        """
        # Apply scale and offset
        # Y is flipped (DST Y increases up, canvas Y increases down)
        px = (x - self.min_x) * self.scale + self.offset_x
        py = (self.max_y - y) * self.scale + self.offset_y
        return (px, py)

    def render(self, stitches: List[Stitch]) -> None:
        """
        Render stitches to the canvas.

        Args:
            stitches: List of stitches to render
        """
        # Store for pan/zoom re-render
        self._last_stitches = stitches

        # Clear canvas
        self.canvas.delete('all')

        if not stitches:
            return

        # Get canvas dimensions
        self.canvas.update_idletasks()
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        if canvas_width < 10 or canvas_height < 10:
            canvas_width = 800
            canvas_height = 600

        # Calculate transform
        self.calculate_transform(stitches, canvas_width, canvas_height)

        # Draw background
        self.canvas.create_rectangle(
            0, 0, canvas_width, canvas_height,
            fill='white', outline=''
        )

        # Draw stitches
        prev_x, prev_y = None, None

        for i, stitch in enumerate(stitches):
            px, py = self.transform(stitch.x, stitch.y)
            stype = stitch.stitch_type
            thread_idx = stitch.thread_index

            # Get thread color
            thread_color = THREAD_COLORS[thread_idx % len(THREAD_COLORS)]

            # Check thread visibility
            thread_visible = (thread_idx < len(self.show_threads) and
                              self.show_threads[thread_idx])

            if prev_x is not None:
                # Skip END stitches
                if stype == StitchType.END:
                    prev_x, prev_y = px, py
                    continue

                # Skip if thread is hidden
                if not thread_visible:
                    prev_x, prev_y = px, py
                    continue

                # Handle each stitch type
                if stype == StitchType.NORMAL:
                    if self.show_normal:
                        self.canvas.create_line(
                            prev_x, prev_y, px, py,
                            fill=thread_color, width=self.line_width
                        )
                elif stype == StitchType.JUMP:
                    if self.show_jumps:
                        self.canvas.create_line(
                            prev_x, prev_y, px, py,
                            fill=thread_color, width=self.line_width,
                            dash=(4, 4)
                        )
                elif stype == StitchType.COLOR_CHANGE:
                    if self.show_color_changes:
                        self.canvas.create_oval(
                            px - 5, py - 5, px + 5, py + 5,
                            fill=MARKER_COLORS[StitchType.COLOR_CHANGE],
                            outline='black'
                        )
                elif stype == StitchType.SEQUIN:
                    if self.show_sequins:
                        self.canvas.create_polygon(
                            px, py - 5,      # top
                            px + 5, py,      # right
                            px, py + 5,      # bottom
                            px - 5, py,      # left
                            fill=MARKER_COLORS[StitchType.SEQUIN],
                            outline='black'
                        )

            prev_x, prev_y = px, py

        # Draw start/end markers
        if self.show_markers and stitches:
            # Start marker (first stitch)
            sx, sy = self.transform(stitches[0].x, stitches[0].y)
            self.canvas.create_oval(
                sx - 6, sy - 6, sx + 6, sy + 6,
                fill=START_COLOR, outline='black', width=2
            )

            # End marker (last stitch)
            # Find last non-END stitch
            for stitch in reversed(stitches):
                if stitch.stitch_type != StitchType.END:
                    ex, ey = self.transform(stitch.x, stitch.y)
                    self.canvas.create_oval(
                        ex - 6, ey - 6, ex + 6, ey + 6,
                        fill=END_COLOR, outline='black', width=2
                    )
                    break

    def zoom(self, factor: float) -> None:
        """
        Adjust zoom level.

        Args:
            factor: Zoom multiplier (>1 to zoom in, <1 to zoom out)
        """
        self.zoom_factor *= factor
        # Clamp zoom to reasonable range
        self.zoom_factor = max(0.1, min(50.0, self.zoom_factor))

    def reset_view(self) -> None:
        """Reset zoom and pan to default (fit to window)."""
        self.zoom_factor = 1.0
        self.pan_x = 0
        self.pan_y = 0

    def set_show_normal(self, show: bool) -> None:
        """Toggle normal stitch visibility."""
        self.show_normal = show

    def set_show_jumps(self, show: bool) -> None:
        """Toggle jump stitch visibility."""
        self.show_jumps = show

    def set_show_sequins(self, show: bool) -> None:
        """Toggle sequin marker visibility."""
        self.show_sequins = show

    def set_show_color_changes(self, show: bool) -> None:
        """Toggle color change marker visibility."""
        self.show_color_changes = show

    def set_show_markers(self, show: bool) -> None:
        """Toggle start/end marker visibility."""
        self.show_markers = show

    def set_thread_visibility(self, thread_index: int, show: bool) -> None:
        """Toggle visibility for a specific thread."""
        if thread_index < len(self.show_threads):
            self.show_threads[thread_index] = show

    def set_thread_count(self, count: int) -> None:
        """Initialize thread visibility list for new file."""
        self.show_threads = [True] * count


# Self-test when run directly
if __name__ == "__main__":
    import tkinter as tk
    from dst_reader import read_dst
    import os

    # Find a test file
    test_files = [
        "../output/star.dst",
        "../output/circle.dst",
    ]

    test_file = None
    for f in test_files:
        if os.path.exists(f):
            test_file = f
            break

    if not test_file:
        print("No test DST file found in ../output/")
        exit(1)

    print(f"Testing renderer with: {test_file}")

    # Read DST file
    dst = read_dst(test_file)

    # Create window
    root = tk.Tk()
    root.title(f"Renderer Test - {dst.header.name}")
    root.geometry("800x600")

    # Create canvas
    canvas = tk.Canvas(root, bg='white')
    canvas.pack(fill=tk.BOTH, expand=True)

    # Create renderer
    renderer = StitchRenderer(canvas)

    # Render after window is shown
    def do_render():
        renderer.render(dst.stitches)

    root.after(100, do_render)

    # Handle resize
    def on_resize(event):
        renderer.render(dst.stitches)

    canvas.bind('<Configure>', on_resize)

    root.mainloop()
