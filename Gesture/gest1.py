import cv2
import mediapipe as mp

# Ініціалізація модуля рук для Mediapipe
mp_hands = mp.solutions.hands
hands = mp_hands.Hands()

# Ініціалізація методу для малювання кісток та пальців руки
mp_drawing = mp.solutions.drawing_utils

# Відкриття веб-камери
cap = cv2.VideoCapture(0)

while cap.isOpened():
    # Зчитування кадру з веб-камери
    ret, frame = cap.read()
    if not ret:
        continue

    # Перетворення кольорової моделі з BGR на RGB
    image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    # Обробка зображення та пошук рук
    results = hands.process(image)

    # Повернення до кольорової моделі BGR для відображення
    image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

    if results.multi_hand_landmarks:
        for hand_landmarks in results.multi_hand_landmarks:
            # Малювання кісток та пальців руки на зображенні
            mp_drawing.draw_landmarks(
                image,
                hand_landmarks,
                mp_hands.HAND_CONNECTIONS,
                mp_drawing.DrawingSpec(color=(255, 0, 0), thickness=2, circle_radius=4),
                mp_drawing.DrawingSpec(color=(0, 255, 0), thickness=2)
            )

    # Відображення кадру з розпізнаною рукою
    cv2.imshow('Hand Gesture Recognition', image)

    # Завершення роботи за натисканням клавіші 'q'
    if cv2.waitKey(10) & 0xFF == ord('q'):
        break

# Звільнення ресурсів
cap.release()
cv2.destroyAllWindows()
