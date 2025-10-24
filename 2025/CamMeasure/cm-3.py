import cv2
import numpy as np
import json
import os
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
import math

class FurnitureMeasurementSystem:
    def __init__(self):
        self.reference_image = None
        self.current_image = None
        self.calibration_factor = None  # пікселі на мм
        self.measurement_corrections = {}
        self.results = []
        
        # Створення GUI
        self.setup_gui()
        
    def setup_gui(self):
        """Створення графічного інтерфейсу"""
        self.root = tk.Tk()
        self.root.title("Система вимірювання габаритів меблевих фасадів")
        self.root.geometry("1200x800")
        
        # Головне меню
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Файл", menu=file_menu)
        file_menu.add_command(label="Завантажити еталонне зображення", command=self.load_reference_image)
        file_menu.add_command(label="Зберегти налаштування", command=self.save_settings)
        file_menu.add_command(label="Завантажити налаштування", command=self.load_settings)
        
        # Фрейм для налаштувань
        settings_frame = ttk.LabelFrame(self.root, text="Налаштування")
        settings_frame.pack(fill="x", padx=10, pady=5)
        
        # Калібрування
        ttk.Label(settings_frame, text="Калібрування (пікселі/мм):").grid(row=0, column=0, padx=5, pady=5)
        self.calibration_var = tk.DoubleVar(value=1.0)
        ttk.Entry(settings_frame, textvariable=self.calibration_var, width=10).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(settings_frame, text="Створити еталон", command=self.calibrate).grid(row=0, column=2, padx=5, pady=5)
        
        # Корекція вимірювань
        ttk.Label(settings_frame, text="Корекція X (мм):").grid(row=1, column=0, padx=5, pady=5)
        self.correction_x_var = tk.DoubleVar(value=0.0)
        ttk.Entry(settings_frame, textvariable=self.correction_x_var, width=10).grid(row=1, column=1, padx=5, pady=5)
        
        ttk.Label(settings_frame, text="Корекція Y (мм):").grid(row=1, column=2, padx=5, pady=5)
        self.correction_y_var = tk.DoubleVar(value=0.0)
        ttk.Entry(settings_frame, textvariable=self.correction_y_var, width=10).grid(row=1, column=3, padx=5, pady=5)
        
        # Параметри обробки
        ttk.Label(settings_frame, text="Поріг бінаризації:").grid(row=2, column=0, padx=5, pady=5)
        self.threshold_var = tk.IntVar(value=127)
        ttk.Scale(settings_frame, from_=0, to=255, variable=self.threshold_var, orient="horizontal").grid(row=2, column=1, padx=5, pady=5)
        
        ttk.Label(settings_frame, text="Мін. площа контуру:").grid(row=2, column=2, padx=5, pady=5)
        self.min_area_var = tk.IntVar(value=500)
        ttk.Entry(settings_frame, textvariable=self.min_area_var, width=10).grid(row=2, column=3, padx=5, pady=5)
        
        # Фрейм для камери і обробки
        camera_frame = ttk.LabelFrame(self.root, text="Камера і обробка")
        camera_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Кнопки управління
        button_frame = ttk.Frame(camera_frame)
        button_frame.pack(fill="x", padx=5, pady=5)
        
        ttk.Button(button_frame, text="Підключити камеру", command=self.connect_camera).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Зробити знімок", command=self.capture_image).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Завантажити зображення", command=self.load_image).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Показати обробку", command=self.show_processing_steps).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Виміряти", command=self.measure_objects).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Очистити результати", command=self.clear_results).pack(side="left", padx=5)
        
        # Область для відображення зображень
        image_frame = ttk.Frame(camera_frame)
        image_frame.pack(fill="both", expand=True, padx=5, pady=5)
        
        self.image_label = ttk.Label(image_frame)
        self.image_label.pack(fill="both", expand=True)
        
        # Фрейм для результатів
        results_frame = ttk.LabelFrame(self.root, text="Результати вимірювань")
        results_frame.pack(fill="x", padx=10, pady=5)
        
        # Таблиця результатів
        columns = ("№", "Ширина (мм)", "Висота (мм)", "Площа (мм²)", "Час")
        self.results_tree = ttk.Treeview(results_frame, columns=columns, show="headings", height=6)
        
        for col in columns:
            self.results_tree.heading(col, text=col)
            self.results_tree.column(col, width=100)
        
        scrollbar = ttk.Scrollbar(results_frame, orient="vertical", command=self.results_tree.yview)
        self.results_tree.configure(yscrollcommand=scrollbar.set)
        
        self.results_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Кнопки експорту
        export_frame = ttk.Frame(results_frame)
        export_frame.pack(fill="x", padx=5, pady=5)
        
        ttk.Button(export_frame, text="Експорт CSV", command=self.export_csv).pack(side="left", padx=5)
        ttk.Button(export_frame, text="Експорт JSON", command=self.export_json).pack(side="left", padx=5)
        
        self.camera = None
        self.is_camera_connected = False
        
    def load_reference_image(self):
        """Завантаження еталонного зображення"""
        filename = filedialog.askopenfilename(
            title="Виберіть еталонне зображення",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.tiff")]
        )
        if filename:
            self.reference_image = cv2.imread(filename)
            if self.reference_image is not None:
                messagebox.showinfo("Успіх", "Еталонне зображення завантажено успішно!")
                self.display_image(self.reference_image, "Еталонне зображення")
            else:
                messagebox.showerror("Помилка", "Не вдалося завантажити зображення!")
    
    def connect_camera(self):
        """Підключення до камери"""
        try:
            self.camera = cv2.VideoCapture(0)
            if self.camera.isOpened():
                self.is_camera_connected = True
                messagebox.showinfo("Успіх", "Камера підключена успішно!")
                self.show_camera_preview()
            else:
                messagebox.showerror("Помилка", "Не вдалося підключитися до камери!")
        except Exception as e:
            messagebox.showerror("Помилка", f"Помилка підключення камери: {str(e)}")
    
    def show_camera_preview(self):
        """Показ попереднього перегляду з камери"""
        if self.is_camera_connected and self.camera.isOpened():
            ret, frame = self.camera.read()
            if ret:
                self.display_image(frame, "Попередній перегляд камери")
                # Повторити через 30 мс для плавного відео
                self.root.after(30, self.show_camera_preview)
    
    def capture_image(self):
        """Зробити знімок з камери"""
        if self.is_camera_connected and self.camera.isOpened():
            ret, frame = self.camera.read()
            if ret:
                self.current_image = frame.copy()
                self.display_image(self.current_image, "Поточне зображення")
                messagebox.showinfo("Успіх", "Знімок зроблено!")
            else:
                messagebox.showerror("Помилка", "Не вдалося зробити знімок!")
        else:
            messagebox.showerror("Помилка", "Камера не підключена!")
    
    def load_image(self):
        """Завантаження зображення з файлу"""
        filename = filedialog.askopenfilename(
            title="Виберіть зображення для вимірювання",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.tiff")]
        )
        if filename:
            self.current_image = cv2.imread(filename)
            if self.current_image is not None:
                self.display_image(self.current_image, "Завантажене зображення")
                messagebox.showinfo("Успіх", "Зображення завантажено успішно!")
            else:
                messagebox.showerror("Помилка", "Не вдалося завантажити зображення!")
    
    def calibrate(self):
        """Створення еталонного зображення з поточного зображення"""
        if self.current_image is None:
            messagebox.showerror("Помилка", "Спочатку зробіть знімок або завантажте зображення!")
            return
        
        # Діалог підтвердження
        result = messagebox.askyesno(
            "Підтвердження", 
            "Встановити поточне зображення як еталонне?\n\n"
            "Еталонне зображення використовується для порівняння "
            "та виділення нових об'єктів на робочій поверхні."
        )
        
        if result:
            # Створення копії поточного зображення як еталонного
            self.reference_image = self.current_image.copy()
            
            # Діалог для налаштування калібрувального фактора
            dialog = tk.Toplevel(self.root)
            dialog.title("Налаштування масштабу")
            dialog.geometry("400x200")
            dialog.transient(self.root)
            dialog.grab_set()
            
            ttk.Label(dialog, text="Еталонне зображення створено успішно!").pack(pady=10)
            
            ttk.Label(dialog, text="Для точних вимірювань вкажіть масштаб:").pack(pady=5)
            ttk.Label(dialog, text="Скільки міліметрів займає 100 пікселів на зображенні?").pack(pady=5)
            
            # За замовчуванням припускаємо 1 піксель = 1 мм
            scale_var = tk.DoubleVar(value=100.0)
            scale_frame = ttk.Frame(dialog)
            scale_frame.pack(pady=10)
            
            ttk.Label(scale_frame, text="100 пікселів =").pack(side="left")
            scale_entry = ttk.Entry(scale_frame, textvariable=scale_var, width=10)
            scale_entry.pack(side="left", padx=5)
            ttk.Label(scale_frame, text="мм").pack(side="left")
            
            # Встановлення фокусу на поле введення
            scale_entry.focus()
            scale_entry.select_range(0, tk.END)
            
            def apply_calibration():
                try:
                    mm_per_100_pixels = scale_var.get()
                    if mm_per_100_pixels <= 0:
                        raise ValueError("Значення має бути більше нуля")
                    
                    # Розрахунок калібрувального фактора (пікселі на мм)
                    self.calibration_factor = 100.0 / mm_per_100_pixels
                    self.calibration_var.set(self.calibration_factor)
                    
                    messagebox.showinfo(
                        "Успіх", 
                        f"Еталонне зображення створено!\n"
                        f"Масштаб: {self.calibration_factor:.4f} пікселів/мм\n"
                        f"(100 пікселів = {mm_per_100_pixels} мм)"
                    )
                    dialog.destroy()
                    
                    # Відображення еталонного зображення
                    self.display_image(self.reference_image, "Еталонне зображення створено")
                    
                except ValueError as e:
                    messagebox.showerror("Помилка", "Введіть коректне числове значення більше нуля!")
            
            def cancel_calibration():
                self.reference_image = None
                dialog.destroy()
            
            button_frame = ttk.Frame(dialog)
            button_frame.pack(pady=20)
            
            ttk.Button(button_frame, text="Застосувати", command=apply_calibration).pack(side="left", padx=10)
            ttk.Button(button_frame, text="Скасувати", command=cancel_calibration).pack(side="left", padx=10)
            
            # Обробка Enter для підтвердження
            def on_enter(event):
                apply_calibration()
            
            scale_entry.bind('<Return>', on_enter)
            dialog.bind('<Return>', on_enter)
    
    def find_contours(self, image):
        """Знаходження контурів об'єктів на зображенні"""
        # Якщо є еталонне зображення і це не саме еталонне зображення
        if self.reference_image is not None and image is not self.reference_image:
            # Приведення до однакового розміру
            ref_resized = cv2.resize(self.reference_image, (image.shape[1], image.shape[0]))
            
            # Конвертація в градації сірого
            gray_current = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            gray_ref = cv2.cvtColor(ref_resized, cv2.COLOR_BGR2GRAY)
            
            # Згладжування перед різницею
            gray_current = cv2.GaussianBlur(gray_current, (5, 5), 0)
            gray_ref = cv2.GaussianBlur(gray_ref, (5, 5), 0)
            
            # Обчислення різниці
            diff = cv2.absdiff(gray_current, gray_ref)
            
            # Посилення контрасту
            diff = cv2.equalizeHist(diff)
            
            gray = diff
        else:
            # Якщо немає еталонного зображення або це саме еталонне зображення
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Адаптивна бінаризація для кращих результатів
        if self.reference_image is not None and image is not self.reference_image:
            # Для різниці використовуємо звичайну бінаризацію
            _, thresh = cv2.threshold(gray, self.threshold_var.get(), 255, cv2.THRESH_BINARY)
        else:
            # Для звичайних зображень використовуємо адаптивну бінаризацію
            thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                         cv2.THRESH_BINARY_INV, 11, 2)
        
        # Морфологічні операції для очищення шуму
        kernel = np.ones((3, 3), np.uint8)
        
        # Видалення шуму
        opened = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=2)
        
        # Заповнення дірок
        kernel_close = np.ones((5, 5), np.uint8)
        closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel_close, iterations=1)
        
        # Розширення контурів для кращого з'єднання
        dilated = cv2.dilate(closed, kernel, iterations=1)
        
        # Знаходження контурів
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Фільтрація контурів за площею та формою
        min_area = self.min_area_var.get()
        filtered_contours = []
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > min_area:
                # Додаткова перевірка на розумну форму (не занадто витягнуту)
                x, y, w, h = cv2.boundingRect(contour)
                aspect_ratio = max(w, h) / min(w, h) if min(w, h) > 0 else float('inf')
                
                # Відфільтровуємо занадто витягнуті об'єкти (можливо артефакти)
                if aspect_ratio < 10:  # Максимальне співвідношення сторін
                    filtered_contours.append(contour)
        
        return filtered_contours
    
    def measure_objects(self):
        """Вимірювання об'єктів на поточному зображенні"""
        if self.current_image is None:
            messagebox.showerror("Помилка", "Немає зображення для вимірювання!")
            return
        
        if self.calibration_factor is None or self.calibration_factor == 0:
            self.calibration_factor = self.calibration_var.get()
            if self.calibration_factor == 0:
                messagebox.showerror("Помилка", "Спочатку проведіть калібрування!")
                return
        
        # Знаходження контурів
        contours = self.find_contours(self.current_image)
        
        if not contours:
            messagebox.showwarning("Попередження", "Не знайдено жодного об'єкта для вимірювання!")
            return
        
        # Створення копії зображення для візуалізації
        result_image = self.current_image.copy()
        
        # Вимірювання кожного об'єкта
        measurements = []
        for i, contour in enumerate(contours):
            # Отримання прямокутника, що обмежує контур
            x, y, w, h = cv2.boundingRect(contour)
            
            # Переведення в міліметри з корекціями
            width_mm = (w / self.calibration_factor) + self.correction_x_var.get()
            height_mm = (h / self.calibration_factor) + self.correction_y_var.get()
            area_mm2 = width_mm * height_mm
            
            # Збереження результату
            measurement = {
                'id': len(self.results) + i + 1,
                'width_mm': round(width_mm, 2),
                'height_mm': round(height_mm, 2),
                'area_mm2': round(area_mm2, 2),
                'timestamp': datetime.now().strftime("%H:%M:%S")
            }
            measurements.append(measurement)
            
            # Візуалізація на зображенні
            cv2.rectangle(result_image, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(result_image, f"{i+1}: {width_mm:.1f}x{height_mm:.1f}mm", 
                       (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        
        # Оновлення результатів
        self.results.extend(measurements)
        self.update_results_table()
        
        # Відображення зображення з результатами
        self.display_image(result_image, f"Результати вимірювання ({len(measurements)} об'єктів)")
        
        messagebox.showinfo("Успіх", f"Виміряно {len(measurements)} об'єктів!")
    
    def update_results_table(self):
        """Оновлення таблиці результатів"""
        # Очищення таблиці
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        
        # Додавання результатів
        for result in self.results:
            self.results_tree.insert('', 'end', values=(
                result['id'],
                result['width_mm'],
                result['height_mm'],
                result['area_mm2'],
                result['timestamp']
            ))
    
    def show_processing_steps(self):
        """Показ кроків обробки зображення для відладки"""
        if self.current_image is None:
            messagebox.showerror("Помилка", "Немає зображення для обробки!")
            return
        
        # Створення нового вікна для показу кроків
        debug_window = tk.Toplevel(self.root)
        debug_window.title("Кроки обробки зображення")
        debug_window.geometry("800x600")
        
        # Виконання всіх кроків обробки з візуалізацією
        image = self.current_image
        
        if self.reference_image is not None:
            # Приведення до однакового розміру
            ref_resized = cv2.resize(self.reference_image, (image.shape[1], image.shape[0]))
            
            # Конвертація в градації сірого
            gray_current = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            gray_ref = cv2.cvtColor(ref_resized, cv2.COLOR_BGR2GRAY)
            
            # Згладжування
            gray_current = cv2.GaussianBlur(gray_current, (5, 5), 0)
            gray_ref = cv2.GaussianBlur(gray_ref, (5, 5), 0)
            
            # Різниця
            diff = cv2.absdiff(gray_current, gray_ref)
            diff_enhanced = cv2.equalizeHist(diff)
            
            # Бінаризація
            _, thresh = cv2.threshold(diff_enhanced, self.threshold_var.get(), 255, cv2.THRESH_BINARY)
        else:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (5, 5), 0)
            thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                         cv2.THRESH_BINARY_INV, 11, 2)
        
        # Морфологічні операції
        kernel = np.ones((3, 3), np.uint8)
        opened = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=2)
        
        kernel_close = np.ones((5, 5), np.uint8)
        closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel_close, iterations=1)
        
        dilated = cv2.dilate(closed, kernel, iterations=1)
        
        # Знаходження контурів
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Створення зображення з контурами
        contour_image = image.copy()
        cv2.drawContours(contour_image, contours, -1, (0, 255, 0), 2)
        
        # Відображення результату
        if self.reference_image is not None:
            result_to_show = cv2.cvtColor(dilated, cv2.COLOR_GRAY2BGR)
            info_text = f"Знайдено {len(contours)} контурів\nРізниця з еталоном"
        else:
            result_to_show = cv2.cvtColor(dilated, cv2.COLOR_GRAY2BGR)
            info_text = f"Знайдено {len(contours)} контурів\nБез еталонного зображення"
        
        # Зміна розміру для відображення
        height, width = result_to_show.shape[:2]
        max_width, max_height = 700, 500
        
        if width > max_width or height > max_height:
            scale = min(max_width/width, max_height/height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            result_to_show = cv2.resize(result_to_show, (new_width, new_height))
        
        # Конвертація для відображення
        result_rgb = cv2.cvtColor(result_to_show, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(result_rgb)
        photo = ImageTk.PhotoImage(pil_image)
        
        # Відображення в новому вікні
        label = ttk.Label(debug_window, image=photo)
        label.image = photo
        label.pack(pady=10)
        
        # Інформаційний текст
        info_label = ttk.Label(debug_window, text=info_text, font=("Arial", 12))
        info_label.pack(pady=10)
        
        # Показ параметрів
        params_text = f"Поріг бінаризації: {self.threshold_var.get()}\nМін. площа: {self.min_area_var.get()}"
        params_label = ttk.Label(debug_window, text=params_text)
        params_label.pack(pady=5)
    
    def clear_results(self):
        """Очищення результатів"""
        self.results.clear()
        self.update_results_table()
        messagebox.showinfo("Успіх", "Результати очищено!")
    
    def display_image(self, image, title="Зображення"):
        """Відображення зображення в GUI"""
        # Зміна розміру для відображення
        height, width = image.shape[:2]
        max_width, max_height = 800, 600
        
        if width > max_width or height > max_height:
            scale = min(max_width/width, max_height/height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            image = cv2.resize(image, (new_width, new_height))
        
        # Конвертація з BGR в RGB
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Конвертація в PIL Image
        pil_image = Image.fromarray(image_rgb)
        photo = ImageTk.PhotoImage(pil_image)
        
        # Відображення
        self.image_label.configure(image=photo, text=title)
        self.image_label.image = photo  # Збереження посилання
    
    def save_settings(self):
        """Збереження налаштувань"""
        settings = {
            'calibration_factor': self.calibration_factor,
            'correction_x': self.correction_x_var.get(),
            'correction_y': self.correction_y_var.get(),
            'threshold': self.threshold_var.get(),
            'min_area': self.min_area_var.get()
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
                messagebox.showerror("Помилка", f"Не вдалося зберегти налаштування: {str(e)}")
    
    def load_settings(self):
        """Завантаження налаштувань"""
        filename = filedialog.askopenfilename(
            title="Завантажити налаштування",
            filetypes=[("JSON files", "*.json")]
        )
        
        if filename:
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                
                self.calibration_factor = settings.get('calibration_factor')
                if self.calibration_factor:
                    self.calibration_var.set(self.calibration_factor)
                
                self.correction_x_var.set(settings.get('correction_x', 0))
                self.correction_y_var.set(settings.get('correction_y', 0))
                self.threshold_var.set(settings.get('threshold', 127))
                self.min_area_var.set(settings.get('min_area', 1000))
                
                messagebox.showinfo("Успіх", "Налаштування завантажено!")
            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося завантажити налаштування: {str(e)}")
    
    def export_csv(self):
        """Експорт результатів у CSV"""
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
                            result['id'],
                            result['width_mm'],
                            result['height_mm'],
                            result['area_mm2'],
                            result['timestamp']
                        ])
                messagebox.showinfo("Успіх", "Дані експортовано в CSV!")
            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося експортувати дані: {str(e)}")
    
    def export_json(self):
        """Експорт результатів у JSON"""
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
                messagebox.showinfo("Успіх", "Дані експортовано в JSON!")
            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося експортувати дані: {str(e)}")
    
    def run(self):
        """Запуск додатку"""
        self.root.mainloop()
        
        # Закриття камери при виході
        if self.camera:
            self.camera.release()
    
    def __del__(self):
        """Деструктор"""
        if hasattr(self, 'camera') and self.camera:
            self.camera.release()

# Запуск додатку
if __name__ == "__main__":
    app = FurnitureMeasurementSystem()
    app.run()