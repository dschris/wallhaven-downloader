import time
import threading
import schedule
from src.service.changer import WallpaperChanger
from src.config import DEFAULT_DOWNLOAD_PATH
import logging

class SchedulerService:
    def __init__(self):
        self.changer = WallpaperChanger()
        self.running = False
        self.thread = None

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        logging.info("Scheduler started.")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()
        logging.info("Scheduler stopped.")

    def _run_loop(self):
        while self.running:
            schedule.run_pending()
            time.sleep(1)

    def schedule_rotation(self, interval_minutes=15, collection_path=DEFAULT_DOWNLOAD_PATH):
        schedule.clear('rotation')
        schedule.every(interval_minutes).minutes.do(self.rotate_wallpaper, collection_path).tag('rotation')
        logging.info(f"Scheduled rotation every {interval_minutes} minutes.")

    def rotate_wallpaper(self, collection_path):
        logging.info("Rotating wallpaper...")
        image_path = self.changer.get_random_image(collection_path) # Simplified: pick random from default/configured path
        if image_path:
            success = self.changer.set_wallpaper(image_path)
            if success:
                logging.info(f"Wallpaper set to {image_path}")
            else:
                logging.error(f"Failed to set wallpaper {image_path}")
                raise Exception(f"Failed to set wallpaper to {image_path}")
        else:
            logging.warning("No images found to rotate.")
            raise FileNotFoundError(f"No images found in {collection_path}")
