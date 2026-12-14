import os
import threading
from tkinter import colorchooser, filedialog
import customtkinter as ctk
from make_ascii import COLOR_THEMES, convert_media

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class ArtsciiApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Artscii Pro — CRT ASCII Studio")
        self.geometry("540x560")
        self.selected_file = None
        self.custom_rgb = None

        ctk.CTkLabel(self, text="ARTSCII PRO", font=("Consolas", 26, "bold")).pack(pady=(20, 5))
        ctk.CTkLabel(self, text="Images • GIFs • 40 FPS Audio Videos • 9:16 Spotify Canvas", text_color="gray").pack(pady=(0, 15))

        self.file_btn = ctk.CTkButton(self, text="Select Image, GIF, or Video", command=self.pick_file, height=38)
        self.file_btn.pack(pady=8, padx=40, fill="x")

        self.file_label = ctk.CTkLabel(self, text="No file selected", text_color="#00e6ff")
        self.file_label.pack(pady=(0, 10))

        # Theme & Custom Color Picker Row
        opts_frame = ctk.CTkFrame(self)
        opts_frame.pack(pady=8, padx=40, fill="x")

        ctk.CTkLabel(opts_frame, text="Color Theme:").grid(row=0, column=0, padx=12, pady=10, sticky="w")
        theme_options = list(COLOR_THEMES.keys()) + ["Custom Color..."]
        self.theme_menu = ctk.CTkOptionMenu(opts_frame, values=theme_options, command=self.on_theme_change)
        self.theme_menu.grid(row=0, column=1, padx=12, pady=10, sticky="e")

        self.color_btn = ctk.CTkButton(
            opts_frame,
            text="Pick Custom Color Swatch",
            command=self.pick_custom_color,
            fg_color="#2b2b3d",
            hover_color="#3c3c54",
            height=30
        )
        self.color_btn.grid(row=1, column=0, columnspan=2, padx=12, pady=(0, 10), sticky="ew")

        self.vertical_var = ctk.BooleanVar(value=False)
        self.vertical_chk = ctk.CTkCheckBox(opts_frame, text="9:16 Vertical (Spotify Canvas / TikTok)", variable=self.vertical_var)
        self.vertical_chk.grid(row=2, column=0, columnspan=2, padx=12, pady=(0, 10), sticky="w")

        # Sliders
        self.width_slider = self._add_slider("Detail Width (Characters)", 100, 380, 260)
        self.glow_slider = self._add_slider("Phosphor Glow Intensity", 0.0, 1.0, 1.0)
        self.scan_slider = self._add_slider("CRT Scanline Strength", 0.0, 0.45, 0.18)

        self.render_btn = ctk.CTkButton(self, text="Render Glowing ASCII", command=self.start_render, height=44, fg_color="#00b862", hover_color="#008f4c")
        self.render_btn.pack(pady=18, padx=40, fill="x")

        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.pack()

    def _add_slider(self, label, min_v, max_v, default_v):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(padx=40, pady=4, fill="x")
        ctk.CTkLabel(frame, text=label).pack(anchor="w")
        slider = ctk.CTkSlider(frame, from_=min_v, to=max_v)
        slider.set(default_v)
        slider.pack(fill="x")
        return slider

    def on_theme_change(self, choice):
        if choice == "Custom Color...":
            self.pick_custom_color()
        else:
            self.custom_rgb = None
            self.color_btn.configure(text="Pick Custom Color Swatch", fg_color="#2b2b3d")

    def pick_custom_color(self):
        rgb_tuple, hex_code = colorchooser.askcolor(title="Choose Custom CRT Phosphor Color")
        if rgb_tuple and hex_code:
            self.custom_rgb = tuple(int(c) for c in rgb_tuple)
            self.theme_menu.set("Custom Color...")
            self.color_btn.configure(text=f"Custom Color: {hex_code.upper()}", fg_color=hex_code)

    def pick_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("Media Files", "*.jpg *.jpeg *.png *.webp *.gif *.mp4 *.mov *.mkv")]
        )
        if path:
            self.selected_file = path
            self.file_label.configure(text=os.path.basename(path))

    def start_render(self):
        if not self.selected_file:
            self.status_label.configure(text="Please select a file first!", text_color="#ff5555")
            return
        self.render_btn.configure(state="disabled")
        self.status_label.configure(text="Rendering across CPU cores... please wait", text_color="#ffaa00")
        threading.Thread(target=self._run_job, daemon=True).start()

    def _run_job(self):
        try:
            out_path = convert_media(
                self.selected_file,
                width=int(self.width_slider.get()),
                glow_intensity=float(self.glow_slider.get()),
                scanline_strength=float(self.scan_slider.get()),
                theme=self.theme_menu.get(),
                custom_rgb=self.custom_rgb,
                vertical_9_16=self.vertical_var.get(),
            )
            self.status_label.configure(text=f"Saved -> {os.path.basename(out_path)}", text_color="#00ff88")
        except Exception as e:
            self.status_label.configure(text=f"Error: {e}", text_color="#ff5555")
        finally:
            self.render_btn.configure(state="normal")

if __name__ == "__main__":
    from multiprocessing import freeze_support
    freeze_support()
    app = ArtsciiApp()
    app.mainloop()
