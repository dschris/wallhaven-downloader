import platform
import os
import subprocess
import ctypes
import random
from pathlib import Path

class WallpaperChanger:
    def __init__(self):
        self.os_name = platform.system()

    def set_wallpaper(self, image_path):
        if not os.path.exists(image_path):
            return False

        image_path = os.path.abspath(image_path)

        try:
            if self.os_name == "Darwin":
                self._set_mac_wallpaper(image_path)
            elif self.os_name == "Windows":
                self._set_windows_wallpaper(image_path)
            else:
                return False
            return True
        except Exception as e:
            print(f"Error setting wallpaper: {e}")
            return False

    def _set_mac_wallpaper(self, image_path):
        script = f"""
        tell application "System Events"
            tell every desktop
                set picture to "{image_path}"
            end tell
        end tell
        """
        subprocess.run(["osascript", "-e", script])

    def _set_windows_wallpaper(self, image_path):
        SPI_SETDESKWALLPAPER = 20
        ctypes.windll.user32.SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, image_path, 3)

    def get_random_image(self, directory):
        if not os.path.exists(directory):
            return None
        
        valid_extensions = ('.jpg', '.jpeg', '.png', '.bmp')
        images = [
            os.path.join(directory, f) 
            for f in os.listdir(directory) 
            if f.lower().endswith(valid_extensions)
        ]
        
        if not images:
            return None
            
        return random.choice(images)
