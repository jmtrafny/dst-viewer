"""
DST Viewer - Standalone DST file viewer application.

A simple GUI application for viewing DST embroidery files.
Completely independent from DADE - run with: python dst_viewer.py
"""

import tkinter as tk
from tkinter import filedialog, messagebox, Menu
from tkinter import ttk
import os
import sys

from dst_reader import read_dst, get_statistics, DSTFile, StitchType
from renderer import StitchRenderer


class DSTViewer:
    """Main application window."""

    def __init__(self, root: tk.Tk):
        """Initialize the viewer application."""
        self.root = root
        self.root.title("DST Viewer")
        self.root.geometry("900x700")

        # Current file
        self.dst: DSTFile = None
        self.filepath: str = None

        # Setup UI
        self._create_menu()
        self._create_toolbar()
        self._create_canvas()
        self._create_statusbar()

        # Create renderer
        self.renderer = StitchRenderer(self.canvas)

        # Bind events
        self.canvas.bind('<Configure>', self._on_resize)
        self.root.bind('<Control-o>', lambda e: self._open_file())
        self.root.bind('<Control-q>', lambda e: self.root.quit())

        # Handle drag and drop (if file passed as argument)
        if len(sys.argv) > 1:
            self.root.after(100, lambda: self._load_file(sys.argv[1]))

    def _create_menu(self) -> None:
        """Create the menu bar."""
        menubar = Menu(self.root)
        self.root.config(menu=menubar)

        # File menu
        file_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Open...", command=self._open_file, accelerator="Ctrl+O")
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit, accelerator="Ctrl+Q")

        # View menu
        view_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="View", menu=view_menu)

        # Stitch type toggles
        self.show_normal_var = tk.BooleanVar(value=True)
        self.show_jumps_var = tk.BooleanVar(value=True)
        self.show_sequins_var = tk.BooleanVar(value=True)
        self.show_color_changes_var = tk.BooleanVar(value=True)
        self.show_markers_var = tk.BooleanVar(value=True)

        # Thread toggles (dynamic, populated on file load)
        self.thread_vars = []
        self.thread_checkbuttons = []

        view_menu.add_checkbutton(
            label="Show Normal Stitches",
            variable=self.show_normal_var,
            command=self._update_view
        )
        view_menu.add_checkbutton(
            label="Show Jump Stitches",
            variable=self.show_jumps_var,
            command=self._update_view
        )
        view_menu.add_checkbutton(
            label="Show Sequin Markers",
            variable=self.show_sequins_var,
            command=self._update_view
        )
        view_menu.add_checkbutton(
            label="Show Color Change Locations",
            variable=self.show_color_changes_var,
            command=self._update_view
        )
        view_menu.add_checkbutton(
            label="Show Start/End Markers",
            variable=self.show_markers_var,
            command=self._update_view
        )
        view_menu.add_separator()
        view_menu.add_command(label="Zoom In", command=self._zoom_in, accelerator="+")
        view_menu.add_command(label="Zoom Out", command=self._zoom_out, accelerator="-")
        view_menu.add_command(label="Fit to Window", command=self._fit_to_window)

        # Help menu
        help_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self._show_about)

    def _create_toolbar(self) -> None:
        """Create the toolbar."""
        toolbar = ttk.Frame(self.root)
        toolbar.pack(side=tk.TOP, fill=tk.X, padx=5, pady=2)

        # Open button
        ttk.Button(toolbar, text="Open", command=self._open_file).pack(side=tk.LEFT, padx=2)

        # Separator
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)

        # Zoom buttons
        ttk.Button(toolbar, text="Zoom +", command=self._zoom_in).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Zoom -", command=self._zoom_out).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Fit", command=self._fit_to_window).pack(side=tk.LEFT, padx=2)

        # Separator
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)

        # Stitch type toggle checkboxes
        ttk.Checkbutton(
            toolbar, text="Normal",
            variable=self.show_normal_var,
            command=self._update_view
        ).pack(side=tk.LEFT, padx=2)

        ttk.Checkbutton(
            toolbar, text="Jumps",
            variable=self.show_jumps_var,
            command=self._update_view
        ).pack(side=tk.LEFT, padx=2)

        ttk.Checkbutton(
            toolbar, text="Sequins",
            variable=self.show_sequins_var,
            command=self._update_view
        ).pack(side=tk.LEFT, padx=2)

        ttk.Checkbutton(
            toolbar, text="Color Changes",
            variable=self.show_color_changes_var,
            command=self._update_view
        ).pack(side=tk.LEFT, padx=2)

        # Separator before thread toggles
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)

        # Thread toggle container (populated on file load)
        self.thread_toggle_frame = ttk.Frame(toolbar)
        self.thread_toggle_frame.pack(side=tk.LEFT)

    def _create_canvas(self) -> None:
        """Create the main canvas."""
        # Create frame for canvas with scrollbars (optional)
        canvas_frame = ttk.Frame(self.root)
        canvas_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Canvas
        self.canvas = tk.Canvas(canvas_frame, bg='white', highlightthickness=1, highlightbackground='gray')
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Bind mouse wheel for zoom
        self.canvas.bind('<MouseWheel>', self._on_mousewheel)
        self.canvas.bind('<Button-4>', lambda e: self._zoom_in())  # Linux scroll up
        self.canvas.bind('<Button-5>', lambda e: self._zoom_out())  # Linux scroll down

    def _create_statusbar(self) -> None:
        """Create the status bar."""
        statusbar = ttk.Frame(self.root)
        statusbar.pack(side=tk.BOTTOM, fill=tk.X)

        # Info labels
        self.status_name = ttk.Label(statusbar, text="No file loaded", width=25, anchor=tk.W)
        self.status_name.pack(side=tk.LEFT, padx=5)

        ttk.Separator(statusbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, pady=2)

        self.status_stitches = ttk.Label(statusbar, text="", width=20, anchor=tk.W)
        self.status_stitches.pack(side=tk.LEFT, padx=5)

        ttk.Separator(statusbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, pady=2)

        self.status_size = ttk.Label(statusbar, text="", width=25, anchor=tk.W)
        self.status_size.pack(side=tk.LEFT, padx=5)

        ttk.Separator(statusbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, pady=2)

        self.status_colors = ttk.Label(statusbar, text="", width=15, anchor=tk.W)
        self.status_colors.pack(side=tk.LEFT, padx=5)

    def _open_file(self) -> None:
        """Open a DST file."""
        filepath = filedialog.askopenfilename(
            title="Open DST File",
            filetypes=[
                ("DST Files", "*.dst"),
                ("All Files", "*.*")
            ]
        )

        if filepath:
            self._load_file(filepath)

    def _load_file(self, filepath: str) -> None:
        """Load and display a DST file."""
        try:
            self.dst = read_dst(filepath)
            self.filepath = filepath

            # Get thread count and create toggles
            stats = get_statistics(self.dst)
            thread_count = stats.get('thread_count', 1)
            self._create_thread_toggles(thread_count)

            self._update_statusbar()
            self._render()
            self.root.title(f"DST Viewer - {os.path.basename(filepath)}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load file:\n{e}")

    def _create_thread_toggles(self, thread_count: int) -> None:
        """Create checkboxes for each thread in the file."""
        # Clear existing thread toggles
        for widget in self.thread_checkbuttons:
            widget.destroy()
        self.thread_checkbuttons.clear()
        self.thread_vars.clear()

        # Create new toggles
        for i in range(thread_count):
            var = tk.BooleanVar(value=True)
            self.thread_vars.append(var)

            cb = ttk.Checkbutton(
                self.thread_toggle_frame,
                text=f"T{i + 1}",
                variable=var,
                command=self._update_view
            )
            cb.pack(side=tk.LEFT, padx=1)
            self.thread_checkbuttons.append(cb)

        # Tell renderer about thread count
        self.renderer.set_thread_count(thread_count)

    def _render(self) -> None:
        """Render the current DST file."""
        if self.dst:
            # Stitch type toggles
            self.renderer.set_show_normal(self.show_normal_var.get())
            self.renderer.set_show_jumps(self.show_jumps_var.get())
            self.renderer.set_show_sequins(self.show_sequins_var.get())
            self.renderer.set_show_color_changes(self.show_color_changes_var.get())
            self.renderer.set_show_markers(self.show_markers_var.get())

            # Thread toggles
            for i, var in enumerate(self.thread_vars):
                self.renderer.set_thread_visibility(i, var.get())

            self.renderer.render(self.dst.stitches)

    def _update_view(self) -> None:
        """Update view when toggle settings change."""
        self._render()

    def _update_statusbar(self) -> None:
        """Update status bar with file info."""
        if self.dst:
            stats = get_statistics(self.dst)
            self.status_name.config(text=f"Name: {stats['name']}")
            self.status_stitches.config(text=f"Stitches: {stats['total_stitches']}")
            self.status_size.config(text=f"Size: {stats['width_mm']:.1f} x {stats['height_mm']:.1f} mm")
            self.status_colors.config(text=f"Colors: {stats['color_changes'] + 1}")
        else:
            self.status_name.config(text="No file loaded")
            self.status_stitches.config(text="")
            self.status_size.config(text="")
            self.status_colors.config(text="")

    def _zoom_in(self) -> None:
        """Zoom in."""
        if self.dst:
            self.renderer.zoom(1.2)
            self.renderer.render(self.dst.stitches)

    def _zoom_out(self) -> None:
        """Zoom out."""
        if self.dst:
            self.renderer.zoom(0.8)
            self.renderer.render(self.dst.stitches)

    def _fit_to_window(self) -> None:
        """Reset zoom and pan to fit window."""
        if self.dst:
            self.renderer.reset_view()
            self.renderer.render(self.dst.stitches)

    def _on_resize(self, event) -> None:
        """Handle window resize."""
        # Only re-render if we have a file loaded
        if self.dst:
            # Debounce resize events
            if hasattr(self, '_resize_after_id'):
                self.root.after_cancel(self._resize_after_id)
            self._resize_after_id = self.root.after(100, self._render)

    def _on_mousewheel(self, event) -> None:
        """Handle mouse wheel for zoom."""
        if event.delta > 0:
            self._zoom_in()
        else:
            self._zoom_out()

    def _show_about(self) -> None:
        """Show about dialog."""
        messagebox.showinfo(
            "About DST Viewer",
            "DST Viewer v1.0\n\n"
            "A simple viewer for DST embroidery files.\n\n"
            "Part of the DADE project.\n"
            "https://github.com/your-repo/dade"
        )


def main():
    """Main entry point."""
    root = tk.Tk()

    # Set icon if available
    try:
        # You could add an icon here
        pass
    except:
        pass

    app = DSTViewer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
