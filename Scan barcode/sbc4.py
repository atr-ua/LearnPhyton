import cv2
from pyzbar import pyzbar
import webbrowser
import time
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from PIL import Image, ImageTk
import threading
import platform

# Словник для зберігання прив'язки штрих-кодів до URL
barcode_urls = {
    "1234567890123": "https://example.com/product/1234567890123",
    "9876543210987": "https://example.com/specs/9876543210987",
    # Додайте свої штрих-коди та URL тут
}

def get_available_cameras():
    """Отримує список доступних камер"""
    cameras = []
    
    # Пробуємо різні backend'и
    backends_to_try = [
        cv2.CAP_ANY,  # Автоматичний вибір
    ]
    
    if platform.system() == 'Windows':
        backends_to_try.extend([cv2.CAP_MSMF, cv2.CAP_DSHOW])
    elif platform.system() == 'Linux':
        backends_to_try.append(cv2.CAP_V4L2)
    
    # Перевіряємо перші 10 індексів
    for i in range(10):
        cap = None
        success = False
        
        for backend in backends_to_try:
            try:
                cap = cv2.VideoCapture(i, backend)
                if cap.isOpened():
                    # Налаштування для кращої стабільності
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    
                    # Невелика затримка для ініціалізації камери
                    time.sleep(0.2)
                    ret, frame = cap.read()
                    
                    if ret and frame is not None:
                        # Отримуємо інформацію про камеру
                        backend_name = cap.getBackendName()
                        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        
                        camera_info = {
                            'index': i,
                            'name': f"Камера {i}",
                            'backend': backend_name,
                            'backend_id': backend,
                            'resolution': f"{width}x{height}"
                        }
                        
                        cameras.append(camera_info)
                        success = True
                        print(f"✓ Знайдено камеру {i} з backend {backend_name}")
                        break
                
                cap.release()
                time.sleep(0.1)
                
            except Exception as e:
                print(f"Помилка перевірки камери {i} з backend {backend}: {e}")
                if cap is not None:
                    try:
                        cap.release()
                    except:
                        pass
                time.sleep(0.1)
        
        if not success and cap is not None:
            try:
                cap.release()
            except:
                pass
    
    return cameras

class BarcodeScanner:
    def __init__(self, cooldown_seconds=3, confirmation_frames=2):
        self.cooldown_seconds = cooldown_seconds
        self.confirmation_frames = confirmation_frames
        self.scanned_codes = {}
        self.current_detections = {}
        self.detection_history = {}  # Історія виявлень для стабільності
        
    def can_scan(self, barcode_data):
        current_time = time.time()
        if barcode_data not in self.scanned_codes:
            return True
        return (current_time - self.scanned_codes[barcode_data]) > self.cooldown_seconds
    
    def add_detection(self, barcode_data):
        if barcode_data not in self.current_detections:
            self.current_detections[barcode_data] = 1
            self.detection_history[barcode_data] = [time.time()]
        else:
            self.current_detections[barcode_data] += 1
            self.detection_history[barcode_data].append(time.time())
            
            # Видаляємо старі виявлення (старші за 2 секунди)
            current_time = time.time()
            self.detection_history[barcode_data] = [
                t for t in self.detection_history[barcode_data] 
                if current_time - t < 2.0
            ]
            
            # Оновлюємо лічильник на основі актуальних виявлень
            self.current_detections[barcode_data] = len(self.detection_history[barcode_data])
        
        return self.current_detections[barcode_data] >= self.confirmation_frames
    
    def mark_scanned(self, barcode_data):
        self.scanned_codes[barcode_data] = time.time()
        self.current_detections[barcode_data] = 0
    
    def cleanup_detections(self, visible_codes):
        codes_to_remove = [code for code in self.current_detections.keys() 
                          if code not in visible_codes]
        for code in codes_to_remove:
            self.current_detections[code] = 0

class BarcodeScannerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Автоматичний сканер штрих-кодів")
        self.root.geometry("1100x750")
        self.root.configure(bg='#2b2b2b')
        
        self.scanner = BarcodeScanner(cooldown_seconds=3, confirmation_frames=2)
        self.cap = None
        self.is_running = False
        self.camera_thread = None
        self.available_cameras = []
        self.selected_camera_index = 0
        self.selected_backend = cv2.CAP_ANY
        self.scanned_codes_list = []  # Список відсканованих кодів
        
        self.setup_ui()
        self.detect_cameras()
        
    def detect_cameras(self):
        """Виявлення доступних камер"""
        self.log_message("🔍 Пошук доступних камер...")
        self.available_cameras = get_available_cameras()
        
        if not self.available_cameras:
            self.log_message("⚠ Камери не знайдено!")
            messagebox.showwarning("Увага", "Не знайдено жодної камери!")
            return
        
        self.log_message(f"✓ Знайдено камер: {len(self.available_cameras)}")
        
        # Оновлення списку камер
        self.camera_combo['values'] = [
            f"{cam['name']} - {cam['resolution']} ({cam['backend']})" 
            for cam in self.available_cameras
        ]
        
        if self.available_cameras:
            # Автоматично обираємо першу працюючу камеру
            self.camera_combo.current(0)
            first_camera = self.available_cameras[0]
            self.selected_camera_index = first_camera['index']
            self.selected_backend = first_camera['backend_id']
            self.camera_info_label.config(text=f"Індекс: {first_camera['index']} | {first_camera['resolution']} | {first_camera['backend']}")
            
            for cam in self.available_cameras:
                self.log_message(f"  • Індекс {cam['index']}: {cam['name']} - {cam['resolution']}")
            
            self.log_message(f"✓ Автоматично обрано: Камера {first_camera['index']}")
        
    def setup_ui(self):
        # Заголовок
        header_frame = tk.Frame(self.root, bg='#1e1e1e', height=60)
        header_frame.pack(fill=tk.X, padx=0, pady=0)
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(header_frame, text="🔍 Сканер штрих-кодів", 
                              font=('Arial', 18, 'bold'), 
                              bg='#1e1e1e', fg='#ffffff')
        title_label.pack(pady=15)
        
        # Панель вибору камери
        camera_panel = tk.Frame(self.root, bg='#1e1e1e', relief=tk.RAISED, bd=2)
        camera_panel.pack(fill=tk.X, padx=10, pady=(10, 5))
        
        camera_label = tk.Label(camera_panel, text="Камера:", 
                               font=('Arial', 10, 'bold'),
                               bg='#1e1e1e', fg='#ffffff')
        camera_label.pack(side=tk.LEFT, padx=(10, 5), pady=8)
        
        self.camera_combo = ttk.Combobox(camera_panel, 
                                         state='readonly',
                                         font=('Arial', 10),
                                         width=50)
        self.camera_combo.pack(side=tk.LEFT, padx=5, pady=8)
        self.camera_combo.bind('<<ComboboxSelected>>', self.on_camera_change)
        
        refresh_btn = tk.Button(camera_panel, 
                               text="🔄 Оновити",
                               command=self.detect_cameras,
                               bg='#3a3a3a', fg='#ffffff',
                               font=('Arial', 9),
                               relief=tk.RAISED, bd=2,
                               padx=10, pady=2,
                               cursor='hand2')
        refresh_btn.pack(side=tk.LEFT, padx=5, pady=8)
        
        # Основний контейнер
        main_container = tk.Frame(self.root, bg='#2b2b2b')
        main_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Ліва панель - відео
        left_frame = tk.Frame(main_container, bg='#1e1e1e', relief=tk.RAISED, bd=2)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        video_label = tk.Label(left_frame, text="ВІДЕО", 
                              font=('Arial', 10, 'bold'), 
                              bg='#1e1e1e', fg='#888888')
        video_label.pack(pady=5)
        
        self.video_frame = tk.Label(left_frame, bg='#000000')
        self.video_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        
        # Права панель - інформація
        right_frame = tk.Frame(main_container, bg='#2b2b2b', width=320)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(5, 0))
        right_frame.pack_propagate(False)
        
        # Статус
        status_container = tk.Frame(right_frame, bg='#1e1e1e', relief=tk.RAISED, bd=2)
        status_container.pack(fill=tk.X, pady=(0, 10))
        
        status_title = tk.Label(status_container, text="СТАТУС", 
                               font=('Arial', 10, 'bold'), 
                               bg='#1e1e1e', fg='#888888')
        status_title.pack(pady=5)
        
        self.status_label = tk.Label(status_container, 
                                     text="● Зупинено", 
                                     font=('Arial', 12, 'bold'),
                                     bg='#1e1e1e', fg='#ff5555')
        self.status_label.pack(pady=10)
        
        # Інфо про камеру
        self.camera_info_label = tk.Label(status_container, 
                                          text="Камера не обрана", 
                                          font=('Arial', 9),
                                          bg='#1e1e1e', fg='#888888')
        self.camera_info_label.pack(pady=(0, 10))
        
        # Список відсканованих штрих-кодів
        codes_container = tk.Frame(right_frame, bg='#1e1e1e', relief=tk.RAISED, bd=2)
        codes_container.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        codes_title_frame = tk.Frame(codes_container, bg='#1e1e1e')
        codes_title_frame.pack(fill=tk.X, pady=5)
        
        codes_title = tk.Label(codes_title_frame, text="ВІДСКАНОВАНІ КОДИ", 
                              font=('Arial', 10, 'bold'), 
                              bg='#1e1e1e', fg='#888888')
        codes_title.pack(side=tk.LEFT, padx=10)
        
        self.codes_count_label = tk.Label(codes_title_frame, text="(0)", 
                                         font=('Arial', 9), 
                                         bg='#1e1e1e', fg='#888888')
        self.codes_count_label.pack(side=tk.LEFT)
        
        clear_codes_btn = tk.Button(codes_title_frame, 
                                    text="✕ Очистити",
                                    command=self.clear_codes_list,
                                    bg='#3a3a3a', fg='#ffffff',
                                    font=('Arial', 8),
                                    relief=tk.RAISED, bd=1,
                                    padx=8, pady=2,
                                    cursor='hand2')
        clear_codes_btn.pack(side=tk.RIGHT, padx=10)
        
        self.codes_text = scrolledtext.ScrolledText(codes_container, 
                                                   height=10,
                                                   bg='#1a1a1a', 
                                                   fg='#ffffff',
                                                   font=('Courier', 10),
                                                   relief=tk.FLAT)
        self.codes_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        
        # Лог подій
        log_container = tk.Frame(right_frame, bg='#1e1e1e', relief=tk.RAISED, bd=2)
        log_container.pack(fill=tk.BOTH, expand=True)
        
        log_title = tk.Label(log_container, text="ІСТОРІЯ СКАНУВАНЬ", 
                            font=('Arial', 10, 'bold'), 
                            bg='#1e1e1e', fg='#888888')
        log_title.pack(pady=5)
        
        self.log_text = scrolledtext.ScrolledText(log_container, 
                                                  height=12,
                                                  bg='#1a1a1a', 
                                                  fg='#00ff00',
                                                  font=('Courier', 9),
                                                  relief=tk.FLAT)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        
        # Кнопки керування
        control_frame = tk.Frame(self.root, bg='#2b2b2b')
        control_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        self.start_button = tk.Button(control_frame, 
                                      text="▶ Старт", 
                                      command=self.start_scanning,
                                      bg='#00aa00', fg='#ffffff',
                                      font=('Arial', 12, 'bold'),
                                      relief=tk.RAISED, bd=3,
                                      padx=30, pady=10,
                                      cursor='hand2')
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = tk.Button(control_frame, 
                                     text="■ Стоп", 
                                     command=self.stop_scanning,
                                     bg='#aa0000', fg='#ffffff',
                                     font=('Arial', 12, 'bold'),
                                     relief=tk.RAISED, bd=3,
                                     padx=30, pady=10,
                                     cursor='hand2',
                                     state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        # Додаткова інформація
        info_label = tk.Label(control_frame, 
                             text="Наведіть камеру на штрих-код для автоматичного сканування",
                             bg='#2b2b2b', fg='#888888',
                             font=('Arial', 9))
        info_label.pack(side=tk.RIGHT, padx=10)
        
        self.log_message("Програму запущено. Виберіть камеру та натисніть 'Старт'.")
        
    def on_camera_change(self, event):
        """Обробник зміни камери"""
        if self.is_running:
            messagebox.showwarning("Увага", "Спочатку зупиніть сканування!")
            return
        
        selected_index = self.camera_combo.current()
        if selected_index >= 0 and selected_index < len(self.available_cameras):
            camera = self.available_cameras[selected_index]
            self.selected_camera_index = camera['index']
            self.selected_backend = camera['backend_id']
            self.camera_info_label.config(text=f"Індекс: {camera['index']} | {camera['resolution']} | {camera['backend']}")
            self.log_message(f"✓ Обрано: {camera['name']} (backend: {camera['backend']})")
    
    def clear_codes_list(self):
        """Очищення списку кодів"""
        self.scanned_codes_list.clear()
        self.codes_text.delete(1.0, tk.END)
        self.codes_count_label.config(text="(0)")
        self.log_message("🗑 Список кодів очищено")
    
    def add_code_to_list(self, barcode_data, barcode_type):
        """Додавання коду до списку"""
        timestamp = time.strftime("%H:%M:%S")
        
        if barcode_data not in self.scanned_codes_list:
            self.scanned_codes_list.append(barcode_data)
            self.codes_text.insert(tk.END, f"[{timestamp}] {barcode_data} ({barcode_type})\n")
            self.codes_text.see(tk.END)
            self.codes_count_label.config(text=f"({len(self.scanned_codes_list)})")
    
    def log_message(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        
    def start_scanning(self):
        if not self.available_cameras:
            messagebox.showerror("Помилка", "Камери не знайдено!")
            return
        
        if not self.is_running:
            try:
                # Відкриваємо камеру з обраним backend
                self.log_message(f"Спроба відкрити камеру {self.selected_camera_index} з backend ID {self.selected_backend}...")
                
                self.cap = cv2.VideoCapture(self.selected_camera_index, self.selected_backend)
                
                # Перевірка відкриття камери
                if not self.cap.isOpened():
                    raise Exception(f"Не вдалося відкрити камеру {self.selected_camera_index}")
                
                # Налаштування камери
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Мінімальний буфер
                
                # Тестове зчитування (декілька спроб)
                time.sleep(0.3)
                test_success = False
                for attempt in range(5):
                    ret, test_frame = self.cap.read()
                    if ret and test_frame is not None:
                        test_success = True
                        break
                    time.sleep(0.1)
                
                if not test_success:
                    raise Exception(f"Камера {self.selected_camera_index} не повертає відео після 5 спроб")
                
                self.is_running = True
                self.start_button.config(state=tk.DISABLED)
                self.stop_button.config(state=tk.NORMAL)
                self.camera_combo.config(state=tk.DISABLED)
                self.status_label.config(text="● Активно", fg='#00ff00')
                
                self.camera_thread = threading.Thread(target=self.camera_loop, daemon=True)
                self.camera_thread.start()
                
                self.log_message(f"✓ Сканування розпочато (Камера {self.selected_camera_index})")
                
            except Exception as e:
                self.log_message(f"❌ ПОМИЛКА: {str(e)}")
                messagebox.showerror("Помилка", f"Не вдалося запустити камеру:\n{str(e)}\n\nСпробуйте:\n1. Закрити інші програми з камерою\n2. Обрати іншу камеру\n3. Перезапустити програму")
                if self.cap:
                    try:
                        self.cap.release()
                    except:
                        pass
                    self.cap = None
    
    def stop_scanning(self):
        if self.is_running:
            self.is_running = False
            
            # Чекаємо завершення потоку
            if self.camera_thread and self.camera_thread.is_alive():
                self.camera_thread.join(timeout=1.0)
            
            self.start_button.config(state=tk.NORMAL)
            self.stop_button.config(state=tk.DISABLED)
            self.camera_combo.config(state='readonly')
            self.status_label.config(text="● Зупинено", fg='#ff5555')
            
            if self.cap:
                try:
                    self.cap.release()
                    time.sleep(0.2)  # Затримка для повного звільнення камери
                except:
                    pass
                self.cap = None
            
            self.log_message("■ Сканування зупинено")
    
    def camera_loop(self):
        while self.is_running:
            ret, frame = self.cap.read()
            
            if not ret:
                self.log_message("❌ Помилка зчитування кадру")
                break
            
            # Пробуємо розпізнавання і на кольоровому, і на чорно-білому
            barcodes = pyzbar.decode(frame)
            
            # Якщо не знайшли на кольоровому, пробуємо на обробленому
            if not barcodes:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                barcodes = pyzbar.decode(gray)
            
            visible_codes = []
            
            for barcode in barcodes:
                barcode_data = barcode.data.decode('utf-8')
                barcode_type = barcode.type
                visible_codes.append(barcode_data)
                
                (x, y, w, h) = barcode.rect
                
                if self.scanner.can_scan(barcode_data):
                    detections = self.scanner.current_detections.get(barcode_data, 0)
                    
                    if self.scanner.add_detection(barcode_data):
                        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 3)
                        
                        # Додавання коду до списку
                        self.root.after(0, self.add_code_to_list, barcode_data, barcode_type)
                        
                        self.log_message(f"✓ Відскановано: {barcode_data} ({barcode_type})")
                        
                        self.scanner.mark_scanned(barcode_data)
                    else:
                        # Виявлено, але потрібно більше підтверджень
                        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 255), 2)
                        # Показуємо прогрес розпізнавання
                        progress_text = f"{detections+1}/{self.scanner.confirmation_frames}"
                        cv2.putText(frame, progress_text, (x + w + 5, y + 15), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
                else:
                    # Код у cooldown періоді
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (128, 128, 128), 2)
                
                cv2.putText(frame, barcode_data, (x, y - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            self.scanner.cleanup_detections(visible_codes)
            
            # Конвертація для Tkinter
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame_rgb)
            img = img.resize((640, 480), Image.Resampling.LANCZOS)
            imgtk = ImageTk.PhotoImage(image=img)
            
            self.root.after(0, self.update_video_frame, imgtk)
            
            time.sleep(0.03)
    
    def update_video_frame(self, imgtk):
        self.video_frame.imgtk = imgtk
        self.video_frame.configure(image=imgtk)
    
    def on_closing(self):
        self.stop_scanning()
        time.sleep(0.3)  # Додаткова затримка перед закриттям
        try:
            cv2.destroyAllWindows()
        except:
            pass
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = BarcodeScannerGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()