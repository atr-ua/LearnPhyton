import cv2
import numpy as np
import json
import os
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
import threading
import time

class RealTimeMeasurementSystem:
    def __init__(self):
        self.camera = None
        self.is_camera_running = False
        self.calibration_factor = 1.0
        self.current_frame = None
        self.detected_objects = []
        self.results = []
        self.setup_gui()
        
    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("Система вимірювання габаритів у реальному часі")
        self.root.geometry("1400x900")
        
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Файл", menu=file_menu)
        file_menu.add_command(label="Зберегти налаштування", command=self.save_settings)
        file_menu.add_command(label="Завантажити налаштування", command=self.load_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Вихід", command=self.on_closing)
        
        settings_frame = ttk.LabelFrame(self.root, text="Налаштування")
        settings_frame.pack(fill="x", padx=10, pady=5)
        
        row1 = ttk.Frame(settings_frame)
        row1.pack(fill="x", padx=5, pady=5)
        
        ttk.Label(row1, text="Масштаб (пікселі/мм):").pack(side="left", padx=5)
        self.calibration_var = tk.DoubleVar(value=1.0)
        calibration_entry = ttk.Entry(row1, textvariable=self.calibration_var, width=8)
        calibration_entry.pack(side="left", padx=5)
        
        ttk.Label(row1, text="Поріг бінаризації:").pack(side="left", padx=(20,5))
        self.threshold_var = tk.IntVar(value=100)
        threshold_scale = ttk.Scale(row1, from_=50, to=200, variable=self.threshold_var, 
                                  orient="horizontal", length=150)
        threshold_scale.pack(side="left", padx=5)
        
        ttk.Label(row1, text="Мін. площа:").pack(side="left", padx=(20,5))
        self.min_area_var = tk.IntVar(value=1000)
        ttk.Entry(row1, textvariable=self.min_area_var, width=8).pack(side="left", padx=5)
        
        row2 = ttk.Frame(settings_frame)
        row2.pack(fill="x", padx=5, pady=5)
        
        ttk.Label(row2, text="Корекція X (мм):").pack(side="left", padx=5)
        self.correction_x_var = tk.DoubleVar(value=0.0)
        ttk.Entry(row2, textvariable=self.correction_x_var, width=8).pack(side="left", padx=5)
        
        ttk.Label(row2, text="Корекція Y (мм):").pack(side="left", padx=(20,5))
        self.correction_y_var = tk.DoubleVar(value=0.0)
        ttk.Entry(row2, textvariable=self.correction_y_var, width=8).pack(side="left", padx=5)
        
        self.show_measurements_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(row2, text="Показувати розміри", 
                       variable=self.show_measurements_var).pack(side="left", padx=(20,5))
        
        self.show_angles_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(row2, text="Показувати кути", 
                       variable=self.show_angles_var).pack(side="left", padx=5)
        
        self.auto_record_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row2, text="Автозапис (кожні 2с)", 
                       variable=self.auto_record_var).pack(side="left", padx=5)
        
        camera_frame = ttk.LabelFrame(self.root, text="Управління")
        camera_frame.pack(fill="x", padx=10, pady=5)
        
        button_row = ttk.Frame(camera_frame)
        button_row.pack(fill="x", padx=5, pady=5)
        
        self.start_button = ttk.Button(button_row, text="Запустити камеру", 
                                     command=self.start_camera)
        self.start_button.pack(side="left", padx=5)
        
        self.stop_button = ttk.Button(button_row, text="Зупинити камеру", 
                                    command=self.stop_camera, state="disabled")
        self.stop_button.pack(side="left", padx=5)
        
        self.record_button = ttk.Button(button_row, text="📝 Записати вимірювання", 
                                      command=self.record_measurement, state="disabled")
        self.record_button.pack(side="left", padx=5)
        
        ttk.Button(button_row, text="Калібрувати масштаб", 
                  command=self.calibrate_scale).pack(side="left", padx=5)
        
        ttk.Button(button_row, text="Очистити результати", 
                  command=self.clear_results).pack(side="left", padx=5)
        
        self.status_var = tk.StringVar(value="Готовий до роботи")
        status_label = ttk.Label(button_row, textvariable=self.status_var, 
                               foreground="blue", font=("Arial", 10, "bold"))
        status_label.pack(side="right", padx=10)
        
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        video_frame = ttk.LabelFrame(main_frame, text="Відео з камери")
        video_frame.pack(side="left", fill="both", expand=True, padx=(0,5))
        
        self.video_label = ttk.Label(video_frame, text="Камера не підключена", 
                                   font=("Arial", 16), anchor="center")
        self.video_label.pack(fill="both", expand=True, padx=10, pady=10)
        
        current_frame = ttk.LabelFrame(video_frame, text="Поточні об'єкти")
        current_frame.pack(fill="x", padx=10, pady=(0,10))
        
        self.current_measurements_var = tk.StringVar(value="Об'єкти не виявлено")
        current_label = ttk.Label(current_frame, textvariable=self.current_measurements_var, 
                                font=("Arial", 11), justify="left")
        current_label.pack(fill="x", padx=5, pady=5)
        
        results_frame = ttk.LabelFrame(main_frame, text="Записані вимірювання")
        results_frame.pack(side="right", fill="both", padx=(5,0))
        
        columns = ("№", "Ширина\n(мм)", "Висота\n(мм)", "Площа\n(мм²)", "Час")
        self.results_tree = ttk.Treeview(results_frame, columns=columns, show="headings", height=15)
        
        column_widths = [50, 80, 80, 90, 80]
        for i, col in enumerate(columns):
            self.results_tree.heading(col, text=col)
            self.results_tree.column(col, width=column_widths[i], minwidth=column_widths[i])
        
        tree_scroll = ttk.Scrollbar(results_frame, orient="vertical", command=self.results_tree.yview)
        self.results_tree.configure(yscrollcommand=tree_scroll.set)
        
        table_frame = ttk.Frame(results_frame)
        table_frame.pack(fill="both", expand=True, padx=5, pady=5)
        
        self.results_tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")
        
        export_frame = ttk.Frame(results_frame)
        export_frame.pack(fill="x", padx=5, pady=5)
        
        ttk.Button(export_frame, text="Експорт CSV", command=self.export_csv).pack(side="left", padx=5)
        ttk.Button(export_frame, text="Експорт JSON", command=self.export_json).pack(side="right", padx=5)
        
        self.results_count_var = tk.StringVar(value="Всього записів: 0")
        ttk.Label(export_frame, textvariable=self.results_count_var).pack(side="bottom", pady=5)
        
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.last_auto_record = time.time()
        
    def start_camera(self):
        try:
            self.camera = cv2.VideoCapture(0)
            if not self.camera.isOpened():
                raise Exception("Не вдалося відкрити камеру")
            
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            self.camera.set(cv2.CAP_PROP_FPS, 30)
            
            self.is_camera_running = True
            
            self.start_button.config(state="disabled")
            self.stop_button.config(state="normal")
            self.record_button.config(state="normal")
            
            self.status_var.set("Камера працює")
            
            self.video_thread = threading.Thread(target=self.video_loop, daemon=True)
            self.video_thread.start()
            
        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося запустити камеру: {str(e)}")
            self.status_var.set("Помилка камери")
    
    def stop_camera(self):
        self.is_camera_running = False
        
        if self.camera:
            self.camera.release()
            self.camera = None
        
        self.start_button.config(state="normal")
        self.stop_button.config(state="disabled")
        self.record_button.config(state="disabled")
        
        self.status_var.set("Камера зупинена")
        self.video_label.config(image="", text="Камера не підключена")
        self.current_measurements_var.set("Об'єкти не виявлено")
    
    def video_loop(self):
        while self.is_camera_running and self.camera:
            try:
                ret, frame = self.camera.read()
                if not ret:
                    continue
                
                self.current_frame = frame.copy()
                
                self.detected_objects = self.detect_rectangular_objects(frame)
                
                display_frame = self.draw_measurements(frame.copy())
                
                self.root.after(0, self.update_display, display_frame)
                
                if (self.auto_record_var.get() and 
                    len(self.detected_objects) > 0 and 
                    time.time() - self.last_auto_record > 2.0):
                    self.root.after(0, self.record_measurement)
                    self.last_auto_record = time.time()
                
                time.sleep(1/30)
                
            except Exception as e:
                print(f"Помилка в video_loop: {e}")
                break
    
    def detect_rectangular_objects(self, frame):
        objects = []
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)
        
        kernel = np.ones((3, 3), np.uint8)
        edges = cv2.dilate(edges, kernel, iterations=1)
        
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        min_area = self.min_area_var.get()
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < min_area:
                continue
            
            # Отримуємо повернутий прямокутник (rotated rectangle)
            rect = cv2.minAreaRect(contour)
            box = cv2.boxPoints(rect)
            box = np.int0(box)
            
            # Розміри повернутого прямокутника
            (center_x, center_y), (width, height), angle = rect
            
            # Переконуємося, що width завжди більша сторона
            if width < height:
                width, height = height, width
                angle = angle + 90
            
            # Фільтрація за розумними пропорціями
            if width > 0 and height > 0:
                aspect_ratio = width / height
                if aspect_ratio > 20:  # Занадто витягнутий об'єкт
                    continue
            else:
                continue
            
            # Перевірка щільності контуру
            rect_area = width * height
            density = area / rect_area if rect_area > 0 else 0
            
            if density > 0.3:  # Об'єкт достатньо щільний
                # Переведення в міліметри з корекціями
                width_mm = (width / self.calibration_var.get()) + self.correction_x_var.get()
                height_mm = (height / self.calibration_var.get()) + self.correction_y_var.get()
                area_mm2 = width_mm * height_mm
                
                # Обчислюємо звичайний bounding rect для сумісності
                x, y, w, h = cv2.boundingRect(contour)
                
                obj = {
                    'x': x, 'y': y, 'width': w, 'height': h,  # Звичайний bounding rect
                    'rotated_rect': rect,  # Повернутий прямокутник
                    'box': box,  # Точки повернутого прямокутника
                    'true_width': width,   # Справжня ширина
                    'true_height': height, # Справжня висота
                    'angle': angle,        # Кут повороту
                    'width_mm': round(width_mm, 1),
                    'height_mm': round(height_mm, 1),
                    'area_mm2': round(area_mm2, 1),
                    'contour': contour
                }
                objects.append(obj)
        
        return objects
    
    def draw_measurements(self, frame):
        if not self.show_measurements_var.get():
            return frame
        
        for i, obj in enumerate(self.detected_objects):
            # Малюємо повернутий прямокутник
            box = obj['box']
            cv2.drawContours(frame, [box], 0, (0, 255, 0), 2)
            
            # Знаходимо центр для підпису
            center = np.mean(box, axis=0).astype(int)
            
            # Номер об'єкта
            cv2.putText(frame, f"#{i+1}", (center[0] - 20, center[1] - 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # Розміри (справжні, з урахуванням повороту)
            size_text = f"{obj['width_mm']:.1f} x {obj['height_mm']:.1f} mm"
            
            # Кут повороту (якщо значний і якщо увімкнено показ кутів)
            if abs(obj['angle']) > 5 and self.show_angles_var.get():
                angle_text = f"∠{obj['angle']:.1f}°"
                cv2.putText(frame, angle_text, (center[0] - 30, center[1] + 50), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
            
            # Знаходимо найнижчу точку для розміщення тексту
            lowest_point = box[np.argmax(box[:, 1])]
            text_y = lowest_point[1] + 25
            
            # Розмір тексту для фону
            text_size = cv2.getTextSize(size_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
            
            # Фон для тексту
            cv2.rectangle(frame, (center[0] - text_size[0]//2 - 5, text_y - 15), 
                         (center[0] + text_size[0]//2 + 5, text_y + 5), 
                         (0, 255, 0), -1)
            
            cv2.putText(frame, size_text, (center[0] - text_size[0]//2, text_y), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
            
            # Площа в центрі об'єкта
            area_text = f"{obj['area_mm2']:.0f} mm²"
            area_size = cv2.getTextSize(area_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
            cv2.putText(frame, area_text, (center[0] - area_size[0]//2, center[1] + 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            
            # Додаємо стрілочки для показу орієнтації (якщо увімкнено і кут значний)
            if abs(obj['angle']) > 5 and self.show_angles_var.get():
                # Знаходимо дві найдовші сторони для показу напрямку
                rect = obj['rotated_rect']
                (cx, cy), (w, h), angle = rect
                
                # Обчислюємо напрямок більшої сторони
                angle_rad = np.radians(angle)
                arrow_length = min(w, h) * 0.3
                
                end_x = int(cx + arrow_length * np.cos(angle_rad))
                end_y = int(cy + arrow_length * np.sin(angle_rad))
                
                cv2.arrowedLine(frame, (int(cx), int(cy)), (end_x, end_y), 
                               (255, 255, 0), 2, tipLength=0.3)
        
        return frame
    
    def update_display(self, frame):
        height, width = frame.shape[:2]
        max_width, max_height = 800, 600
        
        if width > max_width or height > max_height:
            scale = min(max_width/width, max_height/height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            frame = cv2.resize(frame, (new_width, new_height))
        
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(frame_rgb)
        photo = ImageTk.PhotoImage(pil_image)
        
        self.video_label.configure(image=photo, text="")
        self.video_label.image = photo
        
        if self.detected_objects:
            info_lines = []
            for i, obj in enumerate(self.detected_objects):
                info_lines.append(
                    f"Об'єкт #{i+1}: {obj['width_mm']:.1f} × {obj['height_mm']:.1f} мм "
                    f"({obj['area_mm2']:.0f} мм²)"
                )
            self.current_measurements_var.set("\n".join(info_lines))
        else:
            self.current_measurements_var.set("Об'єкти не виявлено")
    
    def record_measurement(self):
        if not self.detected_objects:
            messagebox.showwarning("Попередження", "Немає об'єктів для записування!")
            return
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        for obj in self.detected_objects:
            measurement = {
                'id': len(self.results) + 1,
                'width_mm': obj['width_mm'],
                'height_mm': obj['height_mm'],
                'area_mm2': obj['area_mm2'],
                'timestamp': timestamp
            }
            self.results.append(measurement)
        
        self.update_results_table()
        self.status_var.set(f"Записано {len(self.detected_objects)} об'єктів")
        
        self.root.after(2000, lambda: self.status_var.set("Камера працює") 
                       if self.is_camera_running else None)
    
    def calibrate_scale(self):
        if not self.detected_objects:
            messagebox.showwarning("Попередження", "Помістіть об'єкт відомого розміру в кадр!")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Калібрування масштабу")
        dialog.geometry("400x250")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Калібрування масштабу", 
                 font=("Arial", 14, "bold")).pack(pady=10)
        ttk.Label(dialog, text="Помістіть об'єкт відомого розміру в кадр").pack(pady=5)
        
        ttk.Label(dialog, text="Виберіть об'єкт для калібрування:").pack(pady=(10,5))
        
        object_var = tk.StringVar()
        object_combo = ttk.Combobox(dialog, textvariable=object_var, state="readonly")
        
        object_options = []
        for i, obj in enumerate(self.detected_objects):
            angle_info = f" (∠{obj['angle']:.1f}°)" if abs(obj['angle']) > 5 else ""
            option = f"Об'єкт #{i+1}: {obj['true_width']:.0f}×{obj['true_height']:.0f} пікс{angle_info}"
            object_options.append(option)
        
        object_combo['values'] = object_options
        object_combo.current(0)
        object_combo.pack(pady=5)
        
        size_frame = ttk.Frame(dialog)
        size_frame.pack(pady=10)
        
        ttk.Label(size_frame, text="Реальна ширина (мм):").grid(row=0, column=0, padx=5, pady=5)
        real_width_var = tk.DoubleVar(value=100.0)
        width_entry = ttk.Entry(size_frame, textvariable=real_width_var, width=10)
        width_entry.grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(size_frame, text="Реальна висота (мм):").grid(row=1, column=0, padx=5, pady=5)
        real_height_var = tk.DoubleVar(value=100.0)
        height_entry = ttk.Entry(size_frame, textvariable=real_height_var, width=10)
        height_entry.grid(row=1, column=1, padx=5, pady=5)
        
        width_entry.focus()
        width_entry.select_range(0, tk.END)
        
        def apply_calibration():
            try:
                selected_idx = object_combo.current()
                if selected_idx < 0:
                    raise ValueError("Виберіть об'єкт")
                
                obj = self.detected_objects[selected_idx]
                real_width = real_width_var.get()
                real_height = real_height_var.get()
                
                if real_width <= 0 or real_height <= 0:
                    raise ValueError("Розміри мають бути більше нуля")
                
                # Використовуємо справжні розміри повернутого прямокутника
                scale_x = obj['true_width'] / real_width
                scale_y = obj['true_height'] / real_height
                new_scale = (scale_x + scale_y) / 2
                
                self.calibration_var.set(round(new_scale, 4))
                
                angle_info = f"\nКут об'єкта: {obj['angle']:.1f}°" if abs(obj['angle']) > 5 else ""
                
                messagebox.showinfo("Успіх", 
                    f"Калібрування завершено!{angle_info}\n"
                    f"Новий масштаб: {new_scale:.4f} пікселів/мм\n"
                    f"Масштаб X: {scale_x:.4f}\n"
                    f"Масштаб Y: {scale_y:.4f}")
                dialog.destroy()
                
            except ValueError as e:
                messagebox.showerror("Помилка", f"Помилка калібрування: {str(e)}")
        
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=20)
        
        ttk.Button(button_frame, text="Калібрувати", command=apply_calibration).pack(side="left", padx=10)
        ttk.Button(button_frame, text="Скасувати", command=dialog.destroy).pack(side="left", padx=10)
    
    def update_results_table(self):
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        
        for result in self.results:
            self.results_tree.insert('', 'end', values=(
                result['id'],
                result['width_mm'],
                result['height_mm'],
                result['area_mm2'],
                result['timestamp']
            ))
        
        self.results_count_var.set(f"Всього записів: {len(self.results)}")
        
        if self.results:
            last_item = self.results_tree.get_children()[-1]
            self.results_tree.see(last_item)
    
    def clear_results(self):
        result = messagebox.askyesno("Підтвердження", 
                                   "Видалити всі записані вимірювання?")
        if result:
            self.results.clear()
            self.update_results_table()
            self.status_var.set("Результати очищено")
    
    def export_csv(self):
        if not self.results:
            messagebox.showwarning("Попередження", "Немає результатів для експорту!")
            return
        
        filename = filedialog.asksaveasfilename(
            title="Експорт CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")]
        )
        
        if filename:
            try:
                import csv
                with open(filename, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(['№', 'Ширина (мм)', 'Висота (мм)', 'Площа (мм²)', 'Час'])
                    for result in self.results:
                        writer.writerow([
                            result['id'], result['width_mm'], 
                            result['height_mm'], result['area_mm2'], 
                            result['timestamp']
                        ])
                messagebox.showinfo("Успіх", f"Експортовано {len(self.results)} записів!")
            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося експортувати: {str(e)}")
    
    def export_json(self):
        if not self.results:
            messagebox.showwarning("Попередження", "Немає результатів для експорту!")
            return
        
        filename = filedialog.asksaveasfilename(
            title="Експорт JSON",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")]
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(self.results, f, indent=2, ensure_ascii=False)
                messagebox.showinfo("Успіх", f"Експортовано {len(self.results)} записів!")
            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося експортувати: {str(e)}")
    
    def save_settings(self):
        settings = {
            'calibration_factor': self.calibration_var.get(),
            'threshold': self.threshold_var.get(),
            'min_area': self.min_area_var.get(),
            'correction_x': self.correction_x_var.get(),
            'correction_y': self.correction_y_var.get(),
            'show_measurements': self.show_measurements_var.get(),
            'show_angles': self.show_angles_var.get(),
            'auto_record': self.auto_record_var.get()
        }
        
        filename = filedialog.asksaveasfilename(
            title="Зберегти налаштування",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")]
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(settings, f, indent=2, ensure_ascii=False)
                messagebox.showinfo("Успіх", "Налаштування збережено!")
            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося зберегти: {str(e)}")
    
    def load_settings(self):
        filename = filedialog.askopenfilename(
            title="Завантажити налаштування",
            filetypes=[("JSON files", "*.json")]
        )
        
        if filename:
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                
                self.calibration_var.set(settings.get('calibration_factor', 1.0))
                self.threshold_var.set(settings.get('threshold', 100))
                self.min_area_var.set(settings.get('min_area', 1000))
                self.correction_x_var.set(settings.get('correction_x', 0.0))
                self.correction_y_var.set(settings.get('correction_y', 0.0))
                self.show_measurements_var.set(settings.get('show_measurements', True))
                self.show_angles_var.set(settings.get('show_angles', True))
                self.auto_record_var.set(settings.get('auto_record', False))
                
                messagebox.showinfo("Успіх", "Налаштування завантажено!")
            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося завантажити: {str(e)}")
    
    def on_closing(self):
        if self.is_camera_running:
            self.stop_camera()
        self.root.destroy()
    
    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = RealTimeMeasurementSystem()
    app.run()