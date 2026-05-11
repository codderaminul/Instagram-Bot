
import json
import os

class AuthManager:
    def __init__(self, users_file='users.json', settings_dir='user_settings'):
        self.users_file = users_file
        self.settings_dir = settings_dir
        self.users = self._load_users()
        if not os.path.exists(self.settings_dir):
            os.makedirs(self.settings_dir)

    def _load_users(self):
        with open(self.users_file, 'r') as f:
            data = json.load(f)
        return {u['username']: u['password'] for u in data['users']}

    def authenticate(self, username, password):
        if username not in self.users:
            return False
        return password == self.users[username]

    def get_user_settings(self, username):
        path = os.path.join(self.settings_dir, f"{username}_settings.json")
        if os.path.exists(path):
            with open(path, 'r') as f:
                return json.load(f)
        return {}

    def save_user_settings(self, username, settings):
        path = os.path.join(self.settings_dir, f"{username}_settings.json")
        with open(path, 'w') as f:
            json.dump(settings, f, indent=2)