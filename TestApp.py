import os
import random
import time
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox

import cv2
import vlc
from PIL import Image, ImageTk


VIDEO_EXTENSIONS = (
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv",
    ".m4v", ".ts", ".flv", ".mpeg", ".mpg"
)


class VideoTile(tk.Frame):
    def __init__(self, parent, app, file_path):
        super().__init__(parent, bg="white", padx=6, pady=6)

        self.app = app
        self.file_path = file_path
        self.hovering = False
        self.cap = None
        self.preview_start_time = 0
        self.preview_seconds = 10
        self.hover_start_ms = 0

        self.thumb_label = tk.Label(self, bg="black", width=160, height=90)
        self.thumb_label.pack()

        filename = os.path.basename(file_path)
        self.name_label = tk.Label(
            self,
            text=filename,
            bg="white",
            wraplength=160,
            justify="center",
            font=("Segoe UI", 9)
        )
        self.name_label.pack()

        self.after(100, self.load_still_thumbnail)

        for widget in (self, self.thumb_label, self.name_label):
            widget.bind("<Enter>", self.start_hover_preview)
            widget.bind("<Leave>", self.stop_hover_preview)
            widget.bind("<Button-1>", self.single_click)
            widget.bind("<Double-Button-1>", self.double_click)
            widget.bind("<Button-3>", self.rename_video)
            widget.bind("<F2>", self.rename_video)

    def rename_video(self, event=None):
        self.stop_hover_preview()

        old_name = os.path.basename(self.file_path)
        folder = os.path.dirname(self.file_path)
        ext = os.path.splitext(old_name)[1]

        new_name = simpledialog.askstring(
            "Rename Video",
            "Enter new video name:",
            initialvalue=os.path.splitext(old_name)[0]
        )

        if not new_name:
            return

        new_name = new_name.strip()

        invalid_chars = '<>:"/\\|?*'
        if any(char in new_name for char in invalid_chars):
            messagebox.showerror("Error", "File name contains invalid characters.")
            return

        if not new_name.lower().endswith(ext.lower()):
            new_name += ext

        new_path = os.path.join(folder, new_name)

        if os.path.exists(new_path):
            messagebox.showerror("Error", "A file with that name already exists.")
            return

        try:
            self.app.player.stop()

            if self.cap:
                self.cap.release()
                self.cap = None

            os.rename(self.file_path, new_path)

            self.file_path = new_path
            self.name_label.config(text=new_name)

        except Exception as e:
            messagebox.showerror("Rename Failed", str(e))

    def get_random_start_ms(self):
        cap = cv2.VideoCapture(self.file_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        cap.release()

        if fps <= 0 or frames <= 0:
            return 0

        duration = frames / fps
        first_half = max(duration / 2, 1)

        return int(random.uniform(0, first_half) * 1000)

    def load_still_thumbnail(self):
        try:
            cap = cv2.VideoCapture(self.file_path)
            cap.set(cv2.CAP_PROP_POS_MSEC, 3000)

            ret, frame = cap.read()
            cap.release()

            if ret:
                self.show_frame(frame)
            else:
                self.thumb_label.config(text="VIDEO", fg="white")

        except Exception:
            self.thumb_label.config(text="VIDEO", fg="white")

    def show_frame(self, frame):
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(frame)

        # Force thumbnail to normal size
        image = image.resize((160, 90))

        photo = ImageTk.PhotoImage(image)
        self.thumb_label.config(image=photo, text="", width=160, height=90)
        self.thumb_label.image = photo

    def start_hover_preview(self, event=None):
        if self.hovering:
            return

        self.hovering = True
        self.preview_start_time = time.time()
        self.hover_start_ms = self.get_random_start_ms()

        self.cap = cv2.VideoCapture(self.file_path)
        self.cap.set(cv2.CAP_PROP_POS_MSEC, self.hover_start_ms)

        self.play_hover_frames()

    def play_hover_frames(self):
        if not self.hovering or not self.cap:
            return

        if time.time() - self.preview_start_time >= self.preview_seconds:
            self.preview_start_time = time.time()
            self.cap.set(cv2.CAP_PROP_POS_MSEC, self.hover_start_ms)

        ret, frame = self.cap.read()

        # Speed up hover preview
        self.cap.grab()
        self.cap.grab()
        self.cap.grab()

        if ret:
            self.show_frame(frame)
        else:
            self.cap.set(cv2.CAP_PROP_POS_MSEC, self.hover_start_ms)

        self.after(50, self.play_hover_frames)

    def stop_hover_preview(self, event=None):
        self.hovering = False

        if self.cap:
            self.cap.release()
            self.cap = None

    def single_click(self, event=None):
        self.focus_set()
        self.app.play_right_preview(self.file_path)

    def double_click(self, event=None):
        os.startfile(self.file_path)


class VideoPreviewApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Video Preview Explorer")
        self.root.geometry("1200x700")
        self.root.configure(bg="#f3f3f3")

        self.vlc_instance = vlc.Instance("--quiet")
        self.player = self.vlc_instance.media_player_new()
        self.player.audio_set_mute(True)

        self.build_ui()

    def build_ui(self):
        top = tk.Frame(self.root, bg="#f8f8f8", height=45)
        top.pack(fill="x")

        open_btn = tk.Button(
            top,
            text="Open Folder",
            command=self.open_folder,
            relief="flat",
            bg="white",
            padx=15,
            pady=6
        )
        open_btn.pack(side="left", padx=10, pady=7)

        self.path_label = tk.Label(
            top,
            text="No folder selected",
            bg="#f8f8f8",
            anchor="w"
        )
        self.path_label.pack(side="left", fill="x", expand=True)

        main = tk.PanedWindow(self.root, orient="horizontal", sashwidth=4)
        main.pack(fill="both", expand=True)

        self.left_area = tk.Frame(main, bg="white")
        self.right_area = tk.Frame(main, bg="#eeeeee", width=420)

        main.add(self.left_area)
        main.add(self.right_area)

        self.canvas = tk.Canvas(self.left_area, bg="white", highlightthickness=0)
        self.scrollbar = tk.Scrollbar(
            self.left_area,
            orient="vertical",
            command=self.canvas.yview
        )

        self.grid_frame = tk.Frame(self.canvas, bg="white")

        self.grid_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.canvas.bind("<Enter>", self.bind_mousewheel)
        self.canvas.bind("<Leave>", self.unbind_mousewheel)

        tk.Label(
            self.right_area,
            text="Preview",
            bg="#eeeeee",
            font=("Segoe UI", 13, "bold")
        ).pack(anchor="w", padx=12, pady=10)

        self.preview_frame = tk.Frame(
            self.right_area,
            bg="black",
            width=400,
            height=240
        )
        self.preview_frame.pack(padx=12, pady=10)
        self.preview_frame.pack_propagate(False)

        self.preview_name = tk.Label(
            self.right_area,
            text="Single click a video to preview",
            bg="#eeeeee",
            wraplength=380,
            justify="left"
        )
        self.preview_name.pack(fill="x", padx=12, pady=10)

    def bind_mousewheel(self, event):
        self.canvas.bind_all("<MouseWheel>", self.on_mousewheel)

    def unbind_mousewheel(self, event):
        self.canvas.unbind_all("<MouseWheel>")

    def on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def open_folder(self):
        folder = filedialog.askdirectory()

        if not folder:
            return

        self.path_label.config(text=folder)

        for widget in self.grid_frame.winfo_children():
            widget.destroy()

        videos = [
            os.path.join(folder, file)
            for file in os.listdir(folder)
            if file.lower().endswith(VIDEO_EXTENSIONS)
        ]

        columns = 2

        for index, file_path in enumerate(videos):
            tile = VideoTile(self.grid_frame, self, file_path)

            row = index // columns
            col = index % columns

            tile.grid(row=row, column=col, padx=8, pady=8)

        self.path_label.config(text=f"{folder}  |  {len(videos)} videos")

    def play_right_preview(self, file_path):
        self.preview_name.config(text=os.path.basename(file_path))

        media = self.vlc_instance.media_new(file_path)
        self.player.set_media(media)
        self.player.set_hwnd(self.preview_frame.winfo_id())
        self.player.audio_set_mute(True)
        self.player.play()


if __name__ == "__main__":
    root = tk.Tk()
    app = VideoPreviewApp(root)
    root.mainloop()