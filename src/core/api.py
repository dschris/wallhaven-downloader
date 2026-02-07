import requests
import time
import logging

class WallhavenAPI:
    def __init__(self, api_key=None):
        self.api_key = api_key
        self.base_url = "https://wallhaven.cc/api/v1"
        self.session = requests.Session()
        # Simple rate limiting: 45 requests per 45 seconds
        self.last_request_time = 0
        self.request_interval = 1.0  # Safe default (1 req/sec)

    def _wait_for_rate_limit(self):
        elapsed = time.time() - self.last_request_time
        if elapsed < self.request_interval:
            time.sleep(self.request_interval - elapsed)
        self.last_request_time = time.time()

    def _get(self, endpoint, params=None):
        self._wait_for_rate_limit()
        if params is None:
            params = {}
        if self.api_key:
            params['apikey'] = self.api_key
        
        url = f"{self.base_url}/{endpoint}"
        response = self.session.get(url, params=params)
        
        if response.status_code == 429:
            logging.warning("Rate limit hit. Waiting 5 seconds...")
            time.sleep(5)
            return self._get(endpoint, params)
            
        response.raise_for_status()
        return response.json()

    def get_collection(self, username, collection_id, page=1):
        """Fetches a page of a user's collection."""
        return self._get(f"collections/{username}/{collection_id}", params={"page": page, "sorting": "date_added", "order": "desc"})

    def get_image_info(self, image_id):
        return self._get(f"w/{image_id}")
