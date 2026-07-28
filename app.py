import cv2
import time
import numpy as np
from cvzone.HandTrackingModule import HandDetector

# --- Calculator Button Class ---
class Button:
    def __init__(self, pos, width, height, value):
        self.pos = pos
        self.width = width
        self.height = height
        self.value = value

    def draw(self, img, is_hovered=False, progress=0.0):
        x, y = self.pos
        w, h = self.width, self.height

        # Colors
        bg_color = (230, 230, 230)
        border_color = (60, 60, 60)

        if is_hovered:
            bg_color = (200, 220, 255)  # Soft Blue Highlight

        # Base Button
        cv2.rectangle(img, (x, y), (x + w, y + h), bg_color, cv2.FILLED)
        
        # Dwell Progress Bar (Fills up bottom-to-top or left-to-right)
        if progress > 0:
            fill_width = int(w * progress)
            cv2.rectangle(img, (x, y + h - 10), (x + fill_width, y + h), (0, 180, 0), cv2.FILLED)

        # Border
        cv2.rectangle(img, (x, y), (x + w, y + h), border_color, 2)

        # Text Label
        text_size = cv2.getTextSize(self.value, cv2.FONT_HERSHEY_SIMPLEX, 1.2, 3)[0]
        text_x = x + (w - text_size[0]) // 2
        text_y = y + (h + text_size[1]) // 2
        cv2.putText(img, self.value, (text_x, text_y), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (30, 30, 30), 3)


# --- Initialize Camera & Detector ---
cap = cv2.VideoCapture(0)
cap.set(3, 1280)
cap.set(4, 720)

detector = HandDetector(detectionCon=0.8, maxHands=1)

# --- Button Layout Configuration ---
buttons_values = [
    ['7', '8', '9', '/'],
    ['4', '5', '6', '*'],
    ['1', '2', '3', '-'],
    ['0', '.', '=', '+']
]

button_list = []
start_x, start_y = 750, 180
btn_w, btn_h = 100, 90
gap = 15

for r_idx, row in enumerate(buttons_values):
    for c_idx, val in enumerate(row):
        x = start_x + c_idx * (btn_w + gap)
        y = start_y + r_idx * (btn_h + gap)
        button_list.append(Button((x, y), btn_w, btn_h, val))

# Clear Button
clear_button = Button((start_x, start_y + 4 * (btn_h + gap)), 4 * btn_w + 3 * gap, 70, 'CLEAR')
all_buttons = button_list + [clear_button]

# --- State Variables ---
equation = ""
smooth_x, smooth_y = 0, 0
smoothing_factor = 0.35

# Dwell & Lock Variables
hover_button = None
hover_start_time = 0
DWELL_TIME = 0.7  # Time to trigger a click
locked_button = None  # Stores the button that was just clicked until you leave it

# --- Main Processing Loop ---
while True:
    success, img = cap.read()
    if not success:
        break

    img = cv2.flip(img, 1)  # Mirror frame
    hands, img = detector.findHands(img, flipType=False, draw=True)

    # --- Draw Display Screen ---
    cv2.rectangle(img, (start_x, 60), (start_x + 4 * btn_w + 3 * gap, 150), (255, 255, 255), cv2.FILLED)
    cv2.rectangle(img, (start_x, 60), (start_x + 4 * btn_w + 3 * gap, 150), (50, 50, 50), 3)
    
    display_text = equation[-15:] if len(equation) > 15 else equation
    cv2.putText(img, display_text, (start_x + 20, 125), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (30, 30, 30), 3)

    current_hovered_button = None

    # --- Hand Tracking & Smooth Cursor ---
    if hands:
        lmList = hands[0]['lmList']
        raw_x, raw_y = lmList[8][0], lmList[8][1]  # Index tip

        # Exponential Moving Average Smoothing
        if smooth_x == 0 and smooth_y == 0:
            smooth_x, smooth_y = raw_x, raw_y
        else:
            smooth_x = int(smooth_x + smoothing_factor * (raw_x - smooth_x))
            smooth_y = int(smooth_y + smoothing_factor * (raw_y - smooth_y))

        # Cursor
        cv2.circle(img, (smooth_x, smooth_y), 12, (0, 0, 255), cv2.FILLED)
        cv2.circle(img, (smooth_x, smooth_y), 16, (255, 255, 255), 2)

        # Find which button the finger is over right now
        for btn in all_buttons:
            bx, by = btn.pos
            if bx < smooth_x < bx + btn.width and by < smooth_y < by + btn.height:
                current_hovered_button = btn
                break

    # --- Single-Click & Lock Logic ---
    current_time = time.time()

    # 1. Unlock mechanism: If finger moved away from the clicked button, unlock it
    if locked_button and current_hovered_button != locked_button:
        locked_button = None

    # 2. Process active hovering
    if current_hovered_button and (current_hovered_button != locked_button):
        if current_hovered_button != hover_button:
            # Started hovering over a new, unlocked button
            hover_button = current_hovered_button
            hover_start_time = current_time
        else:
            # Holding position over the button
            elapsed = current_time - hover_start_time
            if elapsed >= DWELL_TIME:
                # TRIGGER CLICK!
                val = hover_button.value
                if val == '=':
                    try:
                        equation = str(eval(equation))
                    except Exception:
                        equation = "Error"
                elif val == 'CLEAR':
                    equation = ""
                else:
                    if equation == "Error":
                        equation = ""
                    equation += val

                # Lock this button until the user moves off of it
                locked_button = hover_button
                hover_button = None
                hover_start_time = 0
    else:
        # Hovering over empty space or a locked button
        hover_button = None

    # --- Render Buttons ---
    for btn in all_buttons:
        is_hover = (btn == hover_button)
        prog = 0.0
        if is_hover and hover_start_time > 0:
            prog = min(1.0, (current_time - hover_start_time) / DWELL_TIME)
        btn.draw(img, is_hovered=is_hover, progress=prog)

    cv2.imshow("Smooth Gesture Calculator", img)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()