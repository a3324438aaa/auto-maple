"""A module for tracking useful in-game information."""

import time
import cv2
import threading
import ctypes
import mss
import mss.windows
import numpy as np
from src.common import config, utils
from ctypes import wintypes
user32 = ctypes.windll.user32
user32.SetProcessDPIAware()
SetForegroundWindow = ctypes.windll.user32.SetForegroundWindow

# The distance between the top of the minimap and the top of the screen
MINIMAP_TOP_BORDER = 5

# The thickness of the other three borders of the minimap
MINIMAP_BOTTOM_BORDER = 9

# Offset in pixels to adjust for windowed mode
WINDOWED_OFFSET_TOP = 36
WINDOWED_OFFSET_LEFT = 10

# ------------------------------------------------------------
# (可選) 手動限制「尋找小地圖角落」的搜尋區域
#  - 以「完整視窗截圖」左上角為 (0,0)
#  - 若想關閉限制，把變數設成 None
# ------------------------------------------------------------
MM_DETECT_BOUND_TL = (0, 90)   # ← 直接換成你量好的左上角 (x, y)
MM_DETECT_BOUND_BR = (300, 250)   # ← 直接換成你量好的右下角 (x, y)

# The top-left and bottom-right corners of the minimap
MM_TL_TEMPLATE = cv2.imread('assets/minimap_tl_template.png', 0)
MM_BR_TEMPLATE = cv2.imread('assets/minimap_br_template.png', 0)

MMT_HEIGHT = max(MM_TL_TEMPLATE.shape[0], MM_BR_TEMPLATE.shape[0])
MMT_WIDTH = max(MM_TL_TEMPLATE.shape[1], MM_BR_TEMPLATE.shape[1])

# The player's symbol on the minimap
PLAYER_TEMPLATE = cv2.imread('assets/player_template.png', 0)
PT_HEIGHT, PT_WIDTH = PLAYER_TEMPLATE.shape

EnumWindows = user32.EnumWindows
EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, ctypes.POINTER(ctypes.c_int))
GetWindowText = user32.GetWindowTextW
GetWindowTextLength = user32.GetWindowTextLengthW
GetParent = user32.GetParent

class Capture:
    """
    A class that tracks player position and various in-game events. It constantly updates
    the config module with information regarding these events. It also annotates and
    displays the minimap in a pop-up window.
    """

    def __init__(self):
        """Initializes this Capture object's main thread."""

        config.capture = self

        self.frame = None
        self.minimap = {}
        self.minimap_ratio = 1
        self.minimap_sample = None
        self.sct = None
        self.window = {
            'left': 0,
            'top': 0,
            'width': 1366,
            'height': 768
        }

        self.ready = False
        self.calibrated = False
        self.thread = threading.Thread(target=self._main)
        self.thread.daemon = True

    def start(self):
        """Starts this Capture's thread."""

        print('\n[~] Started video capture')
        self.thread.start()

    def get_hwnd(self):
        top_level_hwnd = None

        def check_window(hwnd, lParam):
            nonlocal top_level_hwnd
            try:
                length = GetWindowTextLength(hwnd)
                buff = ctypes.create_unicode_buffer(length + 1)
                GetWindowText(hwnd, buff, length + 1)
                if 'MapleStory' == buff.value:
                    print(buff.value)
                    parent_hwnd = GetParent(hwnd)
                    if parent_hwnd == 0 or parent_hwnd is None:
                        print(f"Found top-level window: {buff.value} with HWND: {hwnd}")
                        top_level_hwnd = hwnd
                    else:
                        print(f"Found window: {buff.value} with HWND: {hwnd}, Parent HWND: {parent_hwnd}")
            except OverflowError as e:
                print(f"OverflowError: {e} with HWND: {hwnd}")
            except ValueError as e:
                print(f"ValueError: {e} with HWND: {hwnd}")
            except Exception as e:
                print(f"Unexpected error: {e} with HWND: {hwnd}")
            return True  # Allow enumeration to continue
        EnumWindows(EnumWindowsProc(check_window), 0)
        return top_level_hwnd
    
    def _main(self):
        """Constantly monitors the player's position and in-game events."""

        mss.windows.CAPTUREBLT = 0
        while True:
            # Calibrate screen capture
            handle = self.get_hwnd()
            SetForegroundWindow(handle)
            rect = wintypes.RECT()
            user32.GetWindowRect(handle, ctypes.pointer(rect))
            rect = (rect.left, rect.top, rect.right, rect.bottom)
            rect = tuple(max(0, x) for x in rect)

            self.window['left'] = rect[0]
            self.window['top'] = rect[1]
            self.window['width'] = max(rect[2] - rect[0], MMT_WIDTH)
            self.window['height'] = max(rect[3] - rect[1], MMT_HEIGHT)

            # Calibrate by finding the top-left and bottom-right corners of the minimap
            with mss.mss() as self.sct:
                self.frame = self.screenshot()
            if self.frame is None:
                continue
            # --- 先決定要拿哪一塊 frame 去比對 ----------------------
            crop_frame = self.frame
            offset_x = offset_y = 0
            if MM_DETECT_BOUND_TL and MM_DETECT_BOUND_BR:
                x1, y1 = MM_DETECT_BOUND_TL
                x2, y2 = MM_DETECT_BOUND_BR
                crop_frame = self.frame[y1:y2, x1:x2]
                offset_x, offset_y = x1, y1     # 待會兒把座標加回來
            # ----------------------------------------------------------

            # 左上／右下角範本比對（在裁切後的 frame 上找）
            tl, _ = utils.single_match(crop_frame, MM_TL_TEMPLATE)
            _,  br = utils.single_match(crop_frame, MM_BR_TEMPLATE)

            # 把「在裁切區域內」的座標，轉回「整張視窗」座標
            tl = (tl[0] + offset_x, tl[1] + offset_y)
            br = (br[0] + offset_x, br[1] + offset_y)

            # tl, _ = utils.single_match(self.frame, MM_TL_TEMPLATE)
            # _, br = utils.single_match(self.frame, MM_BR_TEMPLATE)
            mm_tl = (
                tl[0] + MINIMAP_BOTTOM_BORDER,
                tl[1] + MINIMAP_TOP_BORDER
            )
            mm_br = (
                max(mm_tl[0] + PT_WIDTH, br[0] - MINIMAP_BOTTOM_BORDER),
                max(mm_tl[1] + PT_HEIGHT, br[1] - MINIMAP_BOTTOM_BORDER)
            )
            self.minimap_ratio = (mm_br[0] - mm_tl[0]) / (mm_br[1] - mm_tl[1])
            self.minimap_sample = self.frame[mm_tl[1]:mm_br[1], mm_tl[0]:mm_br[0]]
            self.calibrated = True

            with mss.mss() as self.sct:
                while True:
                    if not self.calibrated:
                        break

                    # Take screenshot
                    self.frame = self.screenshot()
                    if self.frame is None:
                        continue

                    # Crop the frame to only show the minimap
                    minimap = self.frame[mm_tl[1]:mm_br[1], mm_tl[0]:mm_br[0]]

                    # Determine the player's position
                    player = utils.multi_match(minimap, PLAYER_TEMPLATE, threshold=0.8)
                    if player:
                        config.player_pos = utils.convert_to_relative(player[0], minimap)

                    # Package display information to be polled by GUI
                    self.minimap = {
                        'minimap': minimap,
                        'rune_active': config.bot.rune_active,
                        'rune_pos': config.bot.rune_pos,
                        'path': config.path,
                        'player_pos': config.player_pos
                    }

                    if not self.ready:
                        self.ready = True
                    time.sleep(0.001)

    def screenshot(self, delay=1):
        try:
            return np.array(self.sct.grab(self.window))
        except mss.exception.ScreenShotError:
            print(f'\n[!] Error while taking screenshot, retrying in {delay} second'
                  + ('s' if delay != 1 else ''))
            time.sleep(delay)
