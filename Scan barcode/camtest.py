import cv2

print("Тестування камер...")
for i in range(5):
    print(f"\nСпроба камери {i}:")
    cap = cv2.VideoCapture(i, cv2.CAP_ANY)
    if cap.isOpened():
        ret, frame = cap.read()
        if ret:
            print(f"  ✓ Камера {i} працює! Розмір: {frame.shape}")
        else:
            print(f"  ✗ Камера {i} відкрита, але не дає кадр")
        cap.release()
    else:
        print(f"  ✗ Камера {i} не відкривається")