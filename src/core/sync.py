import logging
import os
import requests
from pathlib import Path
from src.core.api import WallhavenAPI
from src.core.db import DB
from src.config import DEFAULT_DOWNLOAD_PATH
from concurrent.futures import ThreadPoolExecutor

class SyncManager:
    def __init__(self, api_key):
        self.api = WallhavenAPI(api_key)
        self.db = DB()
    
    def download_image(self, url, path):
        if os.path.exists(path):
            return True
        
        try:
            response = requests.get(url, stream=True)
            response.raise_for_status()
            with open(path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        except Exception as e:
            logging.error(f"Failed to download {url}: {e}")
            if os.path.exists(path):
                os.remove(path)
            return False

    def sync_collection(self, username, collection_id, collection_label, sync_path=None, progress_callback=None, full_sync=False):
        if sync_path is None:
            sync_path = DEFAULT_DOWNLOAD_PATH / collection_label
        
        # Ensure subdirectory exists
        sync_path = Path(sync_path)
        # If the path looks like a root folder (user's setting), append collection label
        # But we can't easily know if it's a root or full path.
        # Strategy: The UI should provide the full path including the subdirectory.
        # Here we just ensure it exists.
        sync_path.mkdir(parents=True, exist_ok=True)
        
        logging.info(f"Syncing collection {collection_label} ({collection_id}) to {sync_path}...")
        
        page = 1
        new_images_count = 0
        total_images_in_collection = 0
        stop_sync = False
        consecutive_existing = 0
        STOP_THRESHOLD = 20 # Stop after N existing images in a row
        
        while not stop_sync:
            logging.info(f"Fetching page {page}...")
            if progress_callback:
                if total_images_in_collection > 0:
                     progress_callback(f"Fetching page {page}... (Total: {total_images_in_collection})")
                else:
                     progress_callback(f"Fetching page {page}...")
            
            data = self.api.get_collection(username, collection_id, page=page)
            images = data.get('data', [])
            meta = data.get('meta', {})
            total_images_in_collection = meta.get('total', 0)
            
            if not images:
                break
                
            for img in images:
                image_id = img['id']
                url = img['path']
                filename = url.split('/')[-1]
                save_path = sync_path / filename

                if self.db.image_exists(image_id):
                    # Check if file actually exists on disk
                    existing_path = self.db.get_image_path(image_id)
                    if existing_path and os.path.exists(existing_path):
                        # Check if it's in the same location (Robustness check)
                        # If the user changed sync folders, we should re-download/move
                        if Path(existing_path).resolve() == save_path.resolve():
                            logging.info(f"Image {image_id} exists at correct path. Skipping.")
                            consecutive_existing += 1
                            if not full_sync and consecutive_existing >= STOP_THRESHOLD:
                                logging.info(f"Hit {STOP_THRESHOLD} existing images in a row. Stopping sync.")
                                if progress_callback:
                                    progress_callback(f"Reached {STOP_THRESHOLD} existing images. Stopping.")
                                stop_sync = True
                                break
                            continue # Skip this image
                        else:
                            logging.info(f"Image {image_id} exists at OLD path {existing_path}. Re-downloading to {save_path}...")
                    else:
                        logging.info(f"Image {image_id} in DB but missing from disk. Re-downloading...")
                
                if self.download_image(url, save_path):
                    self.db.add_download(image_id, save_path, collection_id)
                    new_images_count += 1
                    consecutive_existing = 0 # Reset counter on new download
                    logging.info(f"Downloaded {filename}")
                    if progress_callback:
                        progress_callback(f"Downloaded {filename}")
            
            if page >= meta.get('last_page', 1):
                break
                
            page += 1
            
        logging.info(f"Sync complete. Downloaded {new_images_count} new images.")
        return new_images_count
