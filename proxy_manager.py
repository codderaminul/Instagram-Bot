import os
import json
import errno

class ProxyManager:
    def __init__(self, proxy_file='proxies.json'):
        self.proxy_file = proxy_file
        self.proxies = self._load_proxies()

    def _load_proxies(self):
        if not os.path.exists(self.proxy_file):
            return {}
        # Check file permissions
        if not os.access(self.proxy_file, os.R_OK):
            raise PermissionError(f"Cannot read {self.proxy_file}: Permission denied.")
        try:
            with open(self.proxy_file, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            # Try to fix common trailing comma issue
            try:
                with open(self.proxy_file, 'r') as f:
                    content = f.read()
                import re
                content = re.sub(r',\s*([}\]])', r'\1', content)
                data = json.loads(content)
                with open(self.proxy_file, 'w') as f:
                    json.dump(data, f, indent=2)
                return data
            except Exception:
                with open(self.proxy_file, 'w') as f:
                    json.dump({}, f)
                return {}

    def get_proxy(self, username):
        self.proxies = self._load_proxies()
        return self.proxies.get(username, None)

    def set_proxy(self, username, proxy):
        self.proxies = self._load_proxies()
        self.proxies[username] = proxy
        self._save_proxies()

    def remove_proxy(self, username):
        self.proxies = self._load_proxies()
        if username in self.proxies:
            del self.proxies[username]
            self._save_proxies()

    def _save_proxies(self):
        # Check file permissions
        if os.path.exists(self.proxy_file) and not os.access(self.proxy_file, os.W_OK):
            raise PermissionError(f"Cannot write to {self.proxy_file}: Permission denied.")
        try:
            with open(self.proxy_file, 'w') as f:
                json.dump(self.proxies, f, indent=2)
        except OSError as e:
            if e.errno == errno.EACCES:
                raise PermissionError(f"Cannot write to {self.proxy_file}: Permission denied.")
            else:
                raise

    def get_all_proxies(self):
        self.proxies = self._load_proxies()
        return self.proxies
