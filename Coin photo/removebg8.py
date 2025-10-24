import tkinter as tk
from tkinter import filedialog, colorchooser, messagebox
from PIL import Image, ImageTk, ImageFilter
from rembg import remove
import io
import json
import os
import cv2

class CoinBackgroundRemoverApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Видалення фону монети")
        self.root.geometry("900x700")

        self.original_img = None
        self.processed_img = None
        self.bg_color = None
        self.settings_file = "coin_app_settings.json"

        # 🔧 Значення за замовчуванням
        self.padding = tk.IntVar(value=20)
        self.shadow_offset_x = tk.IntVar(value=5)
        self.shadow_offset_y = tk.IntVar(value=5)
        self.shadow_blur = tk.IntVar(value=6)
        self.shadow_opacity = tk.DoubleVar(value=0.5)
        
        # Налаштування кольору
        self.brightness = tk.DoubleVar(value=1.0)  # 0.5 - 2.0
        self.contrast = tk.DoubleVar(value=1.0)    # 0.5 - 2.0
        self.gamma = tk.DoubleVar(value=1.0)       # 0.5 - 2.0
        self.sharpness = tk.DoubleVar(value=1.0)   # 0.0 - 3.0
        self.clarity = tk.DoubleVar(value=0.0)     # 0.0 - 2.0
        
        # Завантажити збережені налаштування
        self.load_settings()

        # Кнопки керування
        control_frame = tk.Frame(root)
        control_frame.pack(pady=10)

        tk.Button(control_frame, text="Вибрати файл", command=self.load_image).grid(row=0, column=0, padx=5)
        tk.Button(control_frame, text="Камера", command=self.open_camera).grid(row=0, column=1, padx=5)
        tk.Button(control_frame, text="Видалити фон", command=self.remove_bg).grid(row=0, column=2, padx=5)
        tk.Button(control_frame, text="Застосувати ефекти", command=self.update_preview).grid(row=0, column=3, padx=5)
        tk.Button(control_frame, text="Зберегти результат", command=self.save_image).grid(row=0, column=4, padx=5)
        tk.Button(control_frame, text="Колір фону", command=self.choose_bg_color).grid(row=0, column=5, padx=5)
        tk.Button(control_frame, text="Прозорий фон", command=self.clear_bg_color).grid(row=0, column=6, padx=5)

        # Налаштування ефектів
        settings_frame = tk.LabelFrame(root, text="Параметри ефектів", padx=10, pady=5)
        settings_frame.pack(pady=5)

        tk.Label(settings_frame, text="Відступ:").grid(row=0, column=0, sticky="e")
        tk.Entry(settings_frame, textvariable=self.padding, width=5).grid(row=0, column=1)

        tk.Label(settings_frame, text="Зсув X:").grid(row=0, column=2, sticky="e")
        tk.Entry(settings_frame, textvariable=self.shadow_offset_x, width=5).grid(row=0, column=3)

        tk.Label(settings_frame, text="Зсув Y:").grid(row=0, column=4, sticky="e")
        tk.Entry(settings_frame, textvariable=self.shadow_offset_y, width=5).grid(row=0, column=5)

        tk.Label(settings_frame, text="Розмиття тіні:").grid(row=1, column=0, sticky="e")
        tk.Entry(settings_frame, textvariable=self.shadow_blur, width=5).grid(row=1, column=1)

        tk.Label(settings_frame, text="Прозорість тіні:").grid(row=1, column=2, sticky="e")
        tk.Entry(settings_frame, textvariable=self.shadow_opacity, width=5).grid(row=1, column=3)

        # Налаштування кольору зображення
        tk.Label(settings_frame, text="Яскравість:").grid(row=2, column=0, sticky="e")
        tk.Scale(settings_frame, from_=0.5, to=2.0, resolution=0.01, orient=tk.HORIZONTAL, 
                 variable=self.brightness, length=150, command=lambda x: self.on_slider_change()).grid(row=2, column=1, columnspan=2, padx=5)
        
        tk.Label(settings_frame, text="Контраст:").grid(row=3, column=0, sticky="e")
        tk.Scale(settings_frame, from_=0.5, to=2.0, resolution=0.01, orient=tk.HORIZONTAL,
                 variable=self.contrast, length=150, command=lambda x: self.on_slider_change()).grid(row=3, column=1, columnspan=2, padx=5)
        
        tk.Label(settings_frame, text="Гамма:").grid(row=4, column=0, sticky="e")
        tk.Scale(settings_frame, from_=0.0, to=2.0, resolution=0.01, orient=tk.HORIZONTAL,
                 variable=self.gamma, length=200, command=lambda x: self.on_slider_change()).grid(row=4, column=1, columnspan=2, padx=5)
        
        tk.Label(settings_frame, text="Чіткість:").grid(row=2, column=3, sticky="e")
        tk.Scale(settings_frame, from_=0.0, to=3.0, resolution=0.01, orient=tk.HORIZONTAL,
                 variable=self.sharpness, length=150, command=lambda x: self.on_slider_change()).grid(row=2, column=4, columnspan=2, padx=5)
        
        tk.Label(settings_frame, text="Clarity:").grid(row=3, column=3, sticky="e")
        tk.Scale(settings_frame, from_=0.0, to=2.0, resolution=0.01, orient=tk.HORIZONTAL,
                 variable=self.clarity, length=150, command=lambda x: self.on_slider_change()).grid(row=3, column=4, columnspan=2, padx=5)

        # Поле для зображень
        self.image_label = tk.Label(root)
        self.image_label.pack(pady=10, expand=True)

    def load_image(self):
        path = filedialog.askopenfilename(filetypes=[("Зображення", "*.png;*.jpg;*.jpeg")])
        if not path:
            return
        self.original_img = Image.open(path).convert("RGBA")
        self.show_image(self.original_img)

    def open_camera(self):
        """Відкрити вікно вибору камери та зйомки"""
        # Знайти доступні камери
        available_cameras = []
        for i in range(10):  # Перевіряємо до 10 камер
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)  # Використовуємо DirectShow явно
            if cap.isOpened():
                available_cameras.append(i)
                cap.release()
        
        if not available_cameras:
            messagebox.showerror("Помилка", "Не знайдено жодної камери")
            return
        
        # Вікно вибору камери
        camera_window = tk.Toplevel(self.root)
        camera_window.title("Вибір камери")
        camera_window.geometry("400x150")
        camera_window.transient(self.root)
        camera_window.grab_set()
        
        tk.Label(camera_window, text="Оберіть камеру:", font=("Arial", 12)).pack(pady=10)
        
        camera_var = tk.IntVar(value=available_cameras[0])
        
        for cam_id in available_cameras:
            tk.Radiobutton(camera_window, text=f"Камера {cam_id}", 
                          variable=camera_var, value=cam_id).pack(anchor="w", padx=30)
        
        def start_capture():
            camera_window.destroy()
            self.capture_from_camera(camera_var.get())
        
        tk.Button(camera_window, text="Відкрити камеру", 
                 command=start_capture, bg="green", fg="white").pack(pady=10)

    def capture_from_camera(self, camera_id):
        """Захоплення зображення з камери"""
        cap = cv2.VideoCapture(camera_id, cv2.CAP_DSHOW)  # Використовуємо DirectShow
        
        if not cap.isOpened():
            messagebox.showerror("Помилка", f"Не вдалося відкрити камеру {camera_id}")
            return
        
        # Вікно перегляду камери
        preview_window = tk.Toplevel(self.root)
        preview_window.title(f"Камера {camera_id}")
        preview_window.geometry("1200x800")
        preview_window.transient(self.root)
        
        video_label = tk.Label(preview_window)
        video_label.pack(pady=10)
        
        instruction = tk.Label(preview_window, 
                              text="Натисніть 'Зробити фото' або ПРОБІЛ для зйомки", 
                              font=("Arial", 11))
        instruction.pack()
        
        button_frame = tk.Frame(preview_window)
        button_frame.pack(pady=10)
        
        def update_frame():
            ret, frame = cap.read()
            if ret:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(frame_rgb)
                img.thumbnail((800, 600))
                imgtk = ImageTk.PhotoImage(image=img)
                video_label.imgtk = imgtk
                video_label.configure(image=imgtk)
            if cap.isOpened():
                video_label.after(10, update_frame)
        
        def take_photo():
            ret, frame = cap.read()
            if ret:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                captured = Image.fromarray(frame_rgb).convert("RGBA")
                cap.release()
                preview_window.destroy()
                self.original_img = captured
                self.show_image(self.original_img)
                
        
        def on_key(event):
            if event.keysym == "space":
                take_photo()
        
        def on_close():
            if cap.isOpened():
                cap.release()
            preview_window.destroy()
        
        tk.Button(button_frame, text="Зробити фото", command=take_photo, 
                 bg="blue", fg="white", font=("Arial", 12)).pack(side="left", padx=10)
        tk.Button(button_frame, text="Закрити", command=on_close, 
                 font=("Arial", 12)).pack(side="left", padx=10)
        
        preview_window.bind("<Key>", on_key)
        preview_window.protocol("WM_DELETE_WINDOW", on_close)
        
        update_frame()

    def remove_bg(self):
        if not self.original_img:
            messagebox.showerror("Помилка", "Спочатку виберіть зображення")
            return

        # Створюємо вікно прогресу
        progress_window = tk.Toplevel(self.root)
        progress_window.title("Обробка...")
        progress_window.geometry("400x120")
        progress_window.transient(self.root)
        progress_window.grab_set()
        
        tk.Label(progress_window, text="Видалення фону...", font=("Arial", 12)).pack(pady=10)
        tk.Label(progress_window, text="(При першому запуску завантажується AI модель ~176 MB)", 
                 font=("Arial", 9), fg="gray").pack()
        
        from tkinter import ttk
        progress_bar = ttk.Progressbar(progress_window, mode='indeterminate', length=300)
        progress_bar.pack(pady=15)
        progress_bar.start(10)
        
        def process():
            try:
                buf = io.BytesIO()
                self.original_img.save(buf, format='PNG')
                result_bytes = remove(buf.getvalue())
                self.processed_img = Image.open(io.BytesIO(result_bytes)).convert("RGBA")
                progress_window.destroy()
                self.update_preview()
            except Exception as e:
                progress_window.destroy()
                messagebox.showerror("Помилка", f"Не вдалося обробити зображення:\n{e}")
        
        # Запускаємо обробку в окремому потоці
        import threading
        thread = threading.Thread(target=process)
        thread.start()

    def apply_effects(self, img):
        pad = self.padding.get()
        blur = self.shadow_blur.get()
        shift_x = self.shadow_offset_x.get()
        shift_y = self.shadow_offset_y.get()
        opacity = max(0, min(1, self.shadow_opacity.get()))

        # Застосувати налаштування кольору до монети
        img = self.adjust_image_color(img)

        shadow_color = (0, 0, 0, int(255 * opacity))

        alpha = img.getchannel("A")
        bbox = alpha.getbbox()
        cropped = img.crop(bbox)
        cropped_alpha = alpha.crop(bbox)

        w, h = cropped.size
        
        # 🔧 FIX: Calculate padding that accounts for shadow in ALL directions
        # Gaussian blur can extend up to 4x the blur radius
        blur_margin = blur * 4
        
        # Calculate how much space we need on each side
        # We need: base padding + blur spread + shadow offset (if it goes that direction)
        left_space = pad + blur_margin + abs(min(0, shift_x))
        right_space = pad + blur_margin + abs(max(0, shift_x))
        top_space = pad + blur_margin + abs(min(0, shift_y))
        bottom_space = pad + blur_margin + abs(max(0, shift_y))

        new_w = w + left_space + right_space
        new_h = h + top_space + bottom_space
        result = Image.new("RGBA", (new_w, new_h), (0, 0, 0, 0))

        # --- Тінь ---
        # Create shadow on a larger canvas so blur doesn't get clipped
        shadow_canvas = Image.new("RGBA", result.size, (0, 0, 0, 0))
        shadow = Image.new("RGBA", cropped.size, shadow_color)
        # Paste the solid shadow shape first (unblurred)
        shadow_canvas.paste(shadow, (left_space + shift_x, top_space + shift_y), cropped_alpha)
        # NOW blur the entire canvas - this way blur has room to spread
        shadow_blurred = shadow_canvas.filter(ImageFilter.GaussianBlur(blur))
        result.alpha_composite(shadow_blurred)

        # --- Монета ---
        result.paste(cropped, (left_space, top_space), cropped)

        # --- Фон ---
        if self.bg_color:
            bg = Image.new("RGBA", result.size, self.bg_color + (255,))
            bg.alpha_composite(result)
            return bg.convert("RGB")

        return result

    def adjust_image_color(self, img):
        """Застосувати яскравість, контраст і гамму до зображення"""
        from PIL import ImageEnhance
        
        # Зберегти альфа-канал
        alpha = img.getchannel("A")
        rgb_img = img.convert("RGB")
        
        # Яскравість
        brightness_val = self.brightness.get()
        if brightness_val != 1.0:
            enhancer = ImageEnhance.Brightness(rgb_img)
            rgb_img = enhancer.enhance(brightness_val)
        
        # Контраст
        contrast_val = self.contrast.get()
        if contrast_val != 1.0:
            enhancer = ImageEnhance.Contrast(rgb_img)
            rgb_img = enhancer.enhance(contrast_val)
        
        # Гамма
        gamma_val = self.gamma.get()
        if gamma_val != 1.0:
            # Гамма-корекція
            import numpy as np
            img_array = np.array(rgb_img, dtype=np.float32) / 255.0
            img_array = np.power(img_array, 1.0 / gamma_val)
            img_array = (img_array * 255).astype(np.uint8)
            rgb_img = Image.fromarray(img_array, mode="RGB")
        
        # Чіткість (Sharpness)
        sharpness_val = self.sharpness.get()
        if sharpness_val != 1.0:
            enhancer = ImageEnhance.Sharpness(rgb_img)
            rgb_img = enhancer.enhance(sharpness_val)
        
        # Clarity (unsharp mask для локального контрасту)
        clarity_val = self.clarity.get()
        if clarity_val > 0:
            from PIL import ImageFilter
            blurred = rgb_img.filter(ImageFilter.GaussianBlur(radius=5))
            import numpy as np
            
            img_array = np.array(rgb_img, dtype=np.float32)
            blur_array = np.array(blurred, dtype=np.float32)
            
            # Unsharp mask
            sharpened = img_array + clarity_val * (img_array - blur_array)
            sharpened = np.clip(sharpened, 0, 255).astype(np.uint8)
            rgb_img = Image.fromarray(sharpened, mode="RGB")
        
        # Повернути альфа-канал
        rgb_img = rgb_img.convert("RGBA")
        rgb_img.putalpha(alpha)
        
        return rgb_img

    def on_slider_change(self):
        """Викликається при зміні будь-якого слайдера"""
        if self.processed_img:
            self.update_preview()
        # Зберігаємо налаштування при кожній зміні
        self.save_settings()

    def save_settings(self):
        """Зберегти поточні налаштування у файл"""
        settings = {
            'padding': self.padding.get(),
            'shadow_offset_x': self.shadow_offset_x.get(),
            'shadow_offset_y': self.shadow_offset_y.get(),
            'shadow_blur': self.shadow_blur.get(),
            'shadow_opacity': self.shadow_opacity.get(),
            'brightness': self.brightness.get(),
            'contrast': self.contrast.get(),
            'gamma': self.gamma.get(),
            'sharpness': self.sharpness.get(),
            'clarity': self.clarity.get(),
            'bg_color': self.bg_color
        }
        try:
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(settings, f, indent=2)
        except Exception as e:
            print(f"Не вдалося зберегти налаштування: {e}")

    def load_settings(self):
        """Завантажити налаштування з файлу"""
        if not os.path.exists(self.settings_file):
            return
        try:
            with open(self.settings_file, 'r', encoding='utf-8') as f:
                settings = json.load(f)
            
            self.padding.set(settings.get('padding', 20))
            self.shadow_offset_x.set(settings.get('shadow_offset_x', 5))
            self.shadow_offset_y.set(settings.get('shadow_offset_y', 5))
            self.shadow_blur.set(settings.get('shadow_blur', 6))
            self.shadow_opacity.set(settings.get('shadow_opacity', 0.5))
            self.brightness.set(settings.get('brightness', 1.0))
            self.contrast.set(settings.get('contrast', 1.0))
            self.gamma.set(settings.get('gamma', 1.0))
            self.sharpness.set(settings.get('sharpness', 1.0))
            self.clarity.set(settings.get('clarity', 0.0))
            self.bg_color = settings.get('bg_color', None)
        except Exception as e:
            print(f"Не вдалося завантажити налаштування: {e}")

    def update_preview(self):
        if not self.processed_img:
            messagebox.showerror("Помилка", "Немає обробленого зображення")
            return
        img = self.apply_effects(self.processed_img)
        self.show_image(img)
        self.preview_img = img

    def show_image(self, img):
        display = img.copy()
        display.thumbnail((800, 600))
        tk_img = ImageTk.PhotoImage(display)
        self.image_label.configure(image=tk_img)
        self.image_label.image = tk_img

    def choose_bg_color(self):
        if not self.processed_img:
            messagebox.showwarning("Увага", "Спочатку видаліть фон зображення")
            return
        color = colorchooser.askcolor(title="Оберіть колір фону")
        if color[0]:
            rgb = tuple(map(int, color[0]))
            self.bg_color = rgb
            self.save_settings()  # Зберегти колір фону
            self.update_preview()

    def clear_bg_color(self):
        """Скинути колір фону (зробити прозорим)"""
        if not self.processed_img:
            messagebox.showwarning("Увага", "Спочатку видаліть фон зображення")
            return
        self.bg_color = None
        self.save_settings()
        self.update_preview()

    def save_image(self):
        if not hasattr(self, "preview_img") or self.preview_img is None:
            messagebox.showerror("Помилка", "Немає зображення для збереження")
            return
        path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png")])
        if path:
            self.preview_img.save(path)
            messagebox.showinfo("Успіх", f"Файл збережено:\n{path}")

if __name__ == "__main__":
    root = tk.Tk()
    app = CoinBackgroundRemoverApp(root)
    root.mainloop()