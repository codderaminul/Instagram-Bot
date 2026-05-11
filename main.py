import sys
import os,stat
import time
import threading
import csv,tempfile,zipfile
import shutil
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QFileDialog, QTextEdit, QMessageBox, QComboBox, QTabWidget, QListWidget, QListWidgetItem, QDialog,QScrollArea
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import ffmpeg
# from moviepy.editor import VideoFileClip, ImageClip, CompositeVideoClip
import schedule
from datetime import datetime
import json
import glob
from PyQt5.QtWidgets import QCheckBox, QSpinBox, QRadioButton, QButtonGroup
from auth_manager import AuthManager
from proxy_manager import ProxyManager
import subprocess
from pathlib import Path
import imageio_ffmpeg as ffmpeg
import random
import string

def random_string(length=8):
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))

# def convert_to_vertical(infile: Path):
#     import subprocess, random, string, imageio_ffmpeg as ffmpeg

#     FFMPEG_PATH = ffmpeg.get_ffmpeg_exe()
#     TARGET_W, TARGET_H = 45, 80
#     outfile = infile.with_name(infile.stem + "_" + random_string(10) + ".mp4")
#     vf_filter = f"scale={TARGET_W}:{TARGET_H},setsar=1"
#     cmd = [
#         FFMPEG_PATH, "-y",
#         "-i", str(infile),
#         "-vf", vf_filter,
#         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
#         "-c:a", "aac", "-b:a", "128k",
#         str(outfile)
#     ]
#     print(f"🔄 Converting: {infile}")
#     subprocess.run(cmd, check=True)
#     print(f"✅ Saved: {outfile}")
#     return outfile

def convert_to_vertical(infile: Path):
    FFMPEG_PATH = ffmpeg.get_ffmpeg_exe()
    TARGET_W, TARGET_H = 450, 800
    HEIGHT_SCALE = 0.8  # 👈 শুধু height ছোট করব (৮০%)

    outfile = infile.with_name(infile.stem + "_" + random_string(8) + ".mp4")

    # Width অপরিবর্তিত, height কেবলমাত্র scale হবে
    vf_filter = (
        f"[0:v]scale=iw:ih*{HEIGHT_SCALE},setsar=1,scale={TARGET_W}:{TARGET_H}"
    )
    cmd = [
        FFMPEG_PATH, "-y",
        "-i", str(infile),
        "-filter_complex", vf_filter,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "128k",
        str(outfile)
    ]
    print(f"🔄 Converting height only: {infile}")
    subprocess.run(cmd, check=True)
    print(f"✅ Saved: {outfile}")
    return outfile





class LoginDialog(QDialog):
    def __init__(self, auth_manager):
        super().__init__()
        self.auth_manager = auth_manager
        self.setWindowTitle("Login")
        self.setModal(True)
        self.setFixedSize(300, 180)
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Username:"))
        self.username_input = QLineEdit()
        layout.addWidget(self.username_input)
        layout.addWidget(QLabel("Password:"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.password_input)
        self.login_btn = QPushButton("Login")
        self.login_btn.clicked.connect(self.try_login)
        layout.addWidget(self.login_btn)
        self.error_label = QLabel()
        self.error_label.setStyleSheet("color: red;")
        layout.addWidget(self.error_label)
        self.setLayout(layout)
        self.username = None

    def try_login(self):
        username = self.username_input.text().strip()
        password = self.password_input.text()
        if self.auth_manager.authenticate(username, password):
            self.username = username
            self.accept()
        else:
            self.error_label.setText("Invalid username or password.")

SESSION_DIR = "sessions"
VIDEO_PATH = r"C:\Users\progr\OneDrive\Desktop\New folder\testingvideo.mp4"
CAPTION_TEXT = "Your caption here!"
BANNED_FILE = "banned.csv"
SCHEDULE_FILE = "scheduled_posts.json"
VIDEOS_FOLDER = "videos"  # Default videos folder
HOST = "142.111.48.253"
PORT = 7030
USER = "xkrfkgqh"
PWD = "9mvwm77aoqty"

class WorkerSignals(QObject):
    log = pyqtSignal(str)
    finished = pyqtSignal(bool)

def add_to_banned(username):
    with open(BANNED_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([username])

def get_banned_accounts():
    if not os.path.exists(BANNED_FILE):
        return []
    with open(BANNED_FILE, "r", encoding="utf-8") as f:
        return [row[0] for row in csv.reader(f) if row]

# def remove_account_dir(username):
#     user_folder = os.path.join(SESSION_DIR, username)
#     if os.path.exists(user_folder):
#         shutil.rmtree(user_folder)

def remove_account_dir(username):
    user_folder = os.path.join(SESSION_DIR, username)
    if os.path.exists(user_folder):
        time.sleep(1)
        def remove_readonly(func, path, _):
            os.chmod(path, stat.S_IWRITE)
            func(path)
        try:
            shutil.rmtree(user_folder, onerror=remove_readonly)
            print(f"✅ Deleted folder: {user_folder}")
        except Exception as e:
            print(f"⚠️ Error deleting {user_folder}: {e}")

def save_scheduled_posts(posts):
    with open(SCHEDULE_FILE, "w", encoding="utf-8") as f:
        json.dump(posts, f, indent=2)

def load_scheduled_posts():
    if not os.path.exists(SCHEDULE_FILE):
        return []
    with open(SCHEDULE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def remove_scheduled_post(post_id):
    posts = load_scheduled_posts()
    posts = [p for p in posts if p.get("id") != post_id]
    save_scheduled_posts(posts)


def _build_proxy_extension(proxy_host, proxy_port, proxy_user=None, proxy_pass=None):
    """
    Create a temporary Chrome extension (zip) that sets a fixed proxy and handles basic auth.
    Returns path to the generated zip file.
    """
    manifest_json = {
        "version": "1.0.0",
        "manifest_version": 2,
        "name": "proxy_auth_plugin",
        "permissions": [
            "proxy",
            "tabs",
            "unlimitedStorage",
            "storage",
            "<all_urls>",
            "webRequest",
            "webRequestBlocking"
        ],
        "background": {
            "scripts": ["background.js"]
        }
    }

    if proxy_user and proxy_pass:
        background_js = f"""
            var config = {{
                mode: "fixed_servers",
                rules: {{
                singleProxy: {{
                    scheme: "http",
                    host: "{proxy_host}",
                    port: parseInt({proxy_port})
                }},
                bypassList: ["localhost"]
                }}
            }};

            chrome.proxy.settings.set({{value: config, scope: "regular"}}, function() {{}});

            function callbackFn(details) {{
                return {{
                    authCredentials: {{
                        username: "{proxy_user}",
                        password: "{proxy_pass}"
                    }}
                }};
            }}

            chrome.webRequest.onAuthRequired.addListener(
                callbackFn,
                {{urls: ["<all_urls>"]}},
                ['blocking']
            );
            """
    else:
        background_js = f"""
            var config = {{
                mode: "fixed_servers",
                rules: {{
                singleProxy: {{
                    scheme: "http",
                    host: "{proxy_host}",
                    port: parseInt({proxy_port})
                }},
                bypassList: ["localhost"]
                }}
            }};
            chrome.proxy.settings.set({{value: config, scope: "regular"}}, function() {{}});
            // no auth handler
            """

    tmpdir = tempfile.mkdtemp(prefix="proxy_ext_")
    plugin_file = os.path.join(tmpdir, "proxy_auth_plugin.zip")
    with zipfile.ZipFile(plugin_file, 'w') as zp:
        zp.writestr("manifest.json", json.dumps(manifest_json))
        zp.writestr("background.js", background_js)
    return plugin_file

class InstaBotWorker(threading.Thread):
    def __init__(self, usernames, signals, video_path, caption):
        super().__init__()
        self.usernames = usernames
        self.signals = signals
        self.video_path = video_path
        self.caption = caption

    def run(self):
        proxy_manager = ProxyManager()
        for username in self.usernames:
            try:
                user_folder = os.path.join(SESSION_DIR, username)
                profile_path = os.path.abspath(user_folder)
                options = uc.ChromeOptions()

                mobile_ua = (
                    "Mozilla/5.0 (Linux; Android 10; SM-G973F) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/119.0.0.0 Mobile Safari/537.36"
                )
                options.add_argument(f"user-agent={mobile_ua}")
                options.add_argument("--window-size=800,812")

                options.add_argument('--disable-blink-features=AutomationControlled')
                options.add_argument(f'--user-data-dir={profile_path}')
                proxy = proxy_manager.get_proxy(username)
                print("this is proxy",proxy)
                if True:
                    plugin_path = _build_proxy_extension(HOST, PORT, USER, PWD)
                    options.add_extension(plugin_path)
                    # options.add_argument(f'--proxy-server=http://p.webshare.io:80')
                else:
                    options.add_argument('--proxy-server=')
                if not os.path.exists(user_folder):
                    self.signals.log.emit(f"Profile for {username} not found, skipping.")
                    continue
                driver = uc.Chrome(options=options,headless=False, version_main=141)



                driver.delete_all_cookies()
                mobile_js = """
                    Object.defineProperty(navigator, 'platform', {get: () => 'Android'});
                    Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 5});
                    Object.defineProperty(navigator, 'userAgent', {
                        get: () => 'Mozilla/5.0 (Linux; Android 10; SM-G973F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Mobile Safari/537.36'
                    });
                """
                driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": mobile_js})
                driver.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {
                    "width": 600,
                    "height": 812,
                    "deviceScaleFactor": 3.0,
                    "mobile": True
                })
                # driver.execute_cdp_cmd('Emulation.setUserAgentOverride', {
                #     "userAgent": mobile_ua
                # })
              


                wait = WebDriverWait(driver, 15)
                driver.get("https://www.instagram.com/")
                self.signals.log.emit(f"[{username}] Browser started with saved profile.")

                # --- POSTING REEL ---
                post_btn_found = False
                start_time = time.time()
                while time.time() - start_time < 300:
                    try:
                        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'svg[aria-label="New post"]')))
                        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div[aria-selected="false"] svg[aria-label="New post"]')))
                        driver.execute_async_script("""
                        const callback = arguments[arguments.length - 1];
                        const newPostButton = Array.from(document.querySelectorAll('div[aria-selected="false"] svg[aria-label="New post"]'))
                            .map(svg => svg.closest('div'))
                            .find(div => div !== null);

                        if (newPostButton) {
                            newPostButton.click();
                            setTimeout(() => {
                                const postButton = Array.from(document.querySelectorAll('svg[aria-label="Post"]'))
                                    .map(svg => svg.closest('div'))
                                    .find(div => div !== null);
                                if (postButton) {
                                    postButton.click();
                                    callback("✅ Post button clicked.");
                                } else {
                                    callback("❌ Post button not found.");
                                }
                            }, 1500);
                        } else {
                            callback("❌ New Post button not found.");
                        }
                        """)
                        post_btn_found = True
                        break
                    except Exception:
                        time.sleep(2)
                # if not post_btn_found:
                #     self.signals.log.emit(f"[{username}] ❌ Could not find post button for 300 seconds. Marking as banned.")
                #     add_to_banned(username)
                #     continue

                self.signals.log.emit(f"[{username}] Clicked New Post and Post button via JS.")

                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'input[type="file"]')))
                file_input = driver.find_element(By.CSS_SELECTOR, 'input[type="file"]')
                file_input.send_keys(self.video_path)
                self.signals.log.emit(f"[{username}] Video selected.")

                time.sleep(2)
                self.click_button_by_text_and_role_py(driver, "Next")
                time.sleep(2)
                self.click_button_by_text_and_role_py(driver, "Next")
                time.sleep(2)

                caption_box = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div[aria-label="Write a caption..."][role="textbox"]')))
                caption_box.click()
                caption_box.send_keys(self.caption)
                self.signals.log.emit(f"[{username}] Caption entered.")

                self.click_button_by_text_and_role_py(driver, "Share")
                self.signals.log.emit(f"[{username}] Clicked Share. Waiting for upload...")

                if self.is_reel_shared(driver):
                    self.signals.log.emit(f"[{username}] ✅ Video uploaded successfully!")
                else:
                    self.signals.log.emit(f"[{username}] ❌ Upload may have failed or timed out.")

                time.sleep(5)
                driver.quit()
            except Exception as e:
                self.signals.log.emit(f"[{username}] Error: {str(e)}")
        self.signals.finished.emit(True)

    def click_button_by_text_and_role_py(self, driver, text, role="button", timeout=15):
        end_time = time.time() + timeout
        while time.time() < end_time:
            buttons = driver.find_elements(By.CSS_SELECTOR, f'div[role="{role}"]')
            for btn in buttons:
                if text.lower() in btn.text.strip().lower():
                    btn.location_once_scrolled_into_view
                    btn.click()
                    return
            time.sleep(0.5)
        raise Exception(f'Button with text "{text}" and role="{role}" not found within {timeout} seconds.')

    def is_reel_shared(self, driver, timeout=200):
        end_time = time.time() + timeout
        while time.time() < end_time:
            if "Your reel has been shared." in driver.page_source:
                return True
            time.sleep(1)
        return False

class AddAccountWorker(threading.Thread):
    def __init__(self, username, signals):
        super().__init__()
        self.username = username
        self.signals = signals

    def run(self):
        proxy_manager = ProxyManager()
        try:
            user_folder = os.path.join(SESSION_DIR, self.username)
            profile_path = os.path.abspath(user_folder)
            options = uc.ChromeOptions()
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_argument(f'--user-data-dir={profile_path}')
            proxy = proxy_manager.get_proxy(self.username)
            if True:
                plugin_path = _build_proxy_extension(HOST, PORT, USER, PWD)
                options.add_extension(plugin_path)
                # options.add_argument(f'--proxy-server=http://p.webshare.io:80')
            else:
                options.add_argument('--proxy-server=')
            if not os.path.exists(user_folder):
                os.makedirs(user_folder, exist_ok=True)
            driver = uc.Chrome(options=options,headless=False, version_main=141)
            driver.get("https://www.instagram.com/accounts/login/")
            self.signals.log.emit("Browser started. Please login manually in the opened browser window.")
            while "login" in driver.current_url:
                time.sleep(1)
            self.signals.log.emit("Login detected. You can close the browser now.")

            existing = set()
            if os.path.exists("banned.csv"):
                with open("banned.csv", newline="", encoding="utf-8") as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if not row:
                            continue
                        u = row[0].strip()
                        u = u.lower()
                        existing.add(u)

            if self.username.lower() in existing:
                self.signals.finished.emit(True)
                return False

            with open("banned.csv", "a", newline="", encoding="utf-8") as f: 
                writer = csv.writer(f)
                writer.writerow([self.username, profile_path])
            time.sleep(3)
            driver.quit()
            self.signals.finished.emit(True)
        except Exception as e:
            try:
                driver.quit()
                time.sleep(1)
            except:
                pass 
            if os.path.exists(profile_path):
                shutil.rmtree(profile_path)

            # with open("banned.csv", "w", newline="", encoding="utf-8") as f:
            #     writer = csv.writer(f)
            #     writer.writerows(self.username)

            self.signals.log.emit(f"Error: {str(e)}")
            self.signals.finished.emit(False)

class ScheduleWorker(threading.Thread):
    def __init__(self, signals):
        super().__init__()
        self.signals = signals
        self.daemon = True
        self.running = True

    def run(self):
        self.signals.log.emit("Schedule worker started...")
        while self.running:
            try:
                schedule.run_pending()
                time.sleep(30)  # Check every 30 seconds
            except Exception as e:
                self.signals.log.emit(f"Schedule error: {str(e)}")

    def stop(self):
        self.running = False

def execute_scheduled_post(post_data, signals):
    """Execute a scheduled post with video distribution"""
    try:
        signals.log.emit(f"Executing scheduled post: {post_data['title']}")
        
        # Get distribution data
        video_distribution = post_data.get('video_distribution', {})
        logo_path = post_data.get('logo_path', '')
        logo_position = post_data.get('logo_position', 'center')
        caption = post_data.get('caption', '')
        
        if video_distribution:
            # Use DistributedInstaBotWorker for multiple videos
            worker = DistributedInstaBotWorker(
                video_distribution, 
                signals, 
                logo_path, 
                logo_position, 
                caption
            )
            worker.start()
            worker.join()  # Wait for completion
        else:
            # Fallback to old method if no distribution
            usernames = post_data.get('usernames', [])
            video_path = post_data.get('video_path', '')
            worker = InstaBotWorker(usernames, signals, video_path, caption)
            worker.start()
            worker.join()
        
        # Remove from scheduled posts after execution
        remove_scheduled_post(post_data['id'])
        signals.log.emit(f"Scheduled post '{post_data['title']}' completed and removed from schedule.")
        
    except Exception as e:
        signals.log.emit(f"Error executing scheduled post: {str(e)}")
        
from PyQt5.QtWidgets import QWidget, QScrollArea, QVBoxLayout
class InstaBotGUI(QWidget):
    def __init__(self, username, auth_manager):
        super().__init__()
        self.username = username
        self.auth_manager = auth_manager
        self.proxy_manager = ProxyManager()
        self.setWindowTitle("Instagram Reel Uploader")
        self.setGeometry(600, 200, 800, 700)
        self.setStyleSheet("""
            QWidget {
                background-color: #f7faff;
                color: #1a237e;
                font-size: 15px;
            }
            QLabel#titleLabel {
                color: #1565c0;
                font-size: 24px;
                font-weight: bold;
            }
            QLineEdit, QTextEdit {
                background: #fff;
                border: 2px solid #90caf9;
                border-radius: 8px;
                padding: 8px;
                color: #1a237e;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 2px solid #1976d2;
            }
            QComboBox {
                background: #fff;
                border: 2px solid #90caf9;
                border-radius: 8px;
                padding: 4px;
                color: #1a237e;
            }
            QPushButton {
                background-color: #1976d2;
                color: #fff;
                font-weight: bold;
                padding: 10px;
                border-radius: 8px;
            }
            QPushButton:disabled {
                background-color: #90caf9;
                color: #e3e3e3;
            }
            QTextEdit#logBox {
                background: #e3f2fd;
                color: #1a237e;
                border: 2px solid #90caf9;
                border-radius: 8px;
            }
                           
        """)
        self.schedule_worker = None
        self.schedule_signals = WorkerSignals()
        self.user_settings = self.auth_manager.get_user_settings(self.username)
        self.init_ui()

    def closeEvent(self, event):
        # Save user settings on close
        self.auth_manager.save_user_settings(self.username, self.user_settings)
        event.accept()

    def init_ui(self):
        self.tabs = QTabWidget()
        self.tab_upload = QWidget()
        self.tab_add_account = QWidget()
        self.tab_banned = QWidget()
        self.tab_schedule = QWidget()
        self.tab_edit_account = QWidget()  # New tab
        self.tab_proxy = QWidget()
        
        # --- Upload Tab ---
        upload_layout = QVBoxLayout()   
        title = QLabel("Instagram Reel Uploader")
        title.setObjectName("titleLabel")
        title.setAlignment(Qt.AlignCenter)
        upload_layout.addWidget(title)

        # Videos folder selection
        folder_layout = QHBoxLayout()
        self.videos_folder_input = QLineEdit(VIDEOS_FOLDER)
        self.videos_folder_input.setPlaceholderText("Videos folder path")
        browse_folder_btn = QPushButton("Browse Folder")
        browse_folder_btn.clicked.connect(self.browse_videos_folder)
        folder_layout.addWidget(self.videos_folder_input)
        folder_layout.addWidget(browse_folder_btn)
        upload_layout.addLayout(folder_layout)

        # Load videos button
        load_videos_btn = QPushButton("Load Videos from Folder")
        load_videos_btn.clicked.connect(self.load_videos_from_folder)
        upload_layout.addWidget(load_videos_btn)

        # Video selection controls
        video_controls_layout = QHBoxLayout()
        select_all_btn = QPushButton("Select All")
        select_all_btn.clicked.connect(self.select_all_videos)
        deselect_all_btn = QPushButton("Deselect All")
        deselect_all_btn.clicked.connect(self.deselect_all_videos)
        
        self.first_n_spinbox = QSpinBox()
        self.first_n_spinbox.setMinimum(1)
        self.first_n_spinbox.setMaximum(999)
        self.first_n_spinbox.setValue(20)
        select_first_n_btn = QPushButton("Select First N")
        select_first_n_btn.clicked.connect(self.select_first_n_videos)
        
        video_controls_layout.addWidget(select_all_btn)
        video_controls_layout.addWidget(deselect_all_btn)
        video_controls_layout.addWidget(QLabel("First:"))
        video_controls_layout.addWidget(self.first_n_spinbox)
        video_controls_layout.addWidget(select_first_n_btn)
        upload_layout.addLayout(video_controls_layout)

        # Videos list
        upload_layout.addWidget(QLabel("Select Videos:"))
        self.videos_list = QListWidget()
        self.videos_list.setMaximumHeight(150)
        upload_layout.addWidget(self.videos_list)

        # Distribution strategy
        upload_layout.addWidget(QLabel("Video Distribution Strategy:"))
        self.distribution_group = QButtonGroup()
        self.same_video_radio = QRadioButton("Same video for all accounts")
        self.different_videos_radio = QRadioButton("Different videos per account (distribute evenly)")
        self.custom_per_account_radio = QRadioButton("Custom videos per account")
        
        self.distribution_group.addButton(self.same_video_radio, 0)
        self.distribution_group.addButton(self.different_videos_radio, 1)
        self.distribution_group.addButton(self.custom_per_account_radio, 2)
        self.same_video_radio.setChecked(True)
        
        upload_layout.addWidget(self.same_video_radio)
        upload_layout.addWidget(self.different_videos_radio)
        upload_layout.addWidget(self.custom_per_account_radio)

        # Videos per account (for custom strategy)
        custom_layout = QHBoxLayout()
        self.videos_per_account_spinbox = QSpinBox()
        self.videos_per_account_spinbox.setMinimum(1)
        self.videos_per_account_spinbox.setMaximum(10)
        self.videos_per_account_spinbox.setValue(3)
        custom_layout.addWidget(QLabel("Videos per account:"))
        custom_layout.addWidget(self.videos_per_account_spinbox)
        upload_layout.addLayout(custom_layout)

        # Logo selection
        self.logo_path_input = QLineEdit()
        self.logo_path_input.setPlaceholderText("Logo image path (PNG with alpha recommended)")
        upload_layout.addWidget(self.logo_path_input)

        browse_logo_btn = QPushButton("Browse Logo")
        browse_logo_btn.clicked.connect(self.browse_logo)
        upload_layout.addWidget(browse_logo_btn)

        # Logo position selection
        self.logo_position_combo = QComboBox()
        self.logo_position_combo.addItems(["top-left", "top-right", "bottom-left", "bottom-right", "center"])
        upload_layout.addWidget(QLabel("Logo Position:"))
        upload_layout.addWidget(self.logo_position_combo)

        self.caption_input = QTextEdit(CAPTION_TEXT)
        self.caption_input.setPlaceholderText("Enter your caption here...")
        upload_layout.addWidget(self.caption_input)

        upload_layout.addWidget(QLabel("Accounts to use:"))
        self.account_list = QListWidget()
        self.refresh_account_list()
        upload_layout.addWidget(self.account_list)

        self.start_btn = QPushButton("Start Upload to All Accounts")
        self.start_btn.clicked.connect(self.start_upload)
        upload_layout.addWidget(self.start_btn)

        self.log_box = QTextEdit()
        self.log_box.setObjectName("logBox")
        self.log_box.setReadOnly(True)
        upload_layout.addWidget(self.log_box)
        self.tab_upload.setLayout(upload_layout)

        # --- Add Account Tab ---
        add_layout = QVBoxLayout()
        add_title = QLabel("Add Instagram Account")
        add_title.setObjectName("titleLabel")
        add_title.setAlignment(Qt.AlignCenter)
        add_layout.addWidget(add_title)

        self.add_username_input = QLineEdit()
        self.add_username_input.setPlaceholderText("Enter new Instagram username")
        add_layout.addWidget(self.add_username_input)

        self.add_btn = QPushButton("Add Account (Login & Save Profile)")
        self.add_btn.clicked.connect(self.add_account)
        add_layout.addWidget(self.add_btn)

        self.add_log_box = QTextEdit()
        self.add_log_box.setObjectName("logBox")
        self.add_log_box.setReadOnly(True)
        add_layout.addWidget(self.add_log_box)
        self.tab_add_account.setLayout(add_layout)

        # --- Banned Accounts Tab ---
        banned_layout = QVBoxLayout()
        banned_title = QLabel("Banned Instagram Accounts")
        banned_title.setObjectName("titleLabel")
        banned_title.setAlignment(Qt.AlignCenter)
        banned_layout.addWidget(banned_title)
        self.banned_list = QListWidget()
        self.refresh_banned_list()
        banned_layout.addWidget(self.banned_list)
        self.del_banned_btn = QPushButton("Delete Selected Account(s)")
        self.del_banned_btn.clicked.connect(self.delete_selected_banned)
        banned_layout.addWidget(self.del_banned_btn)
        self.tab_banned.setLayout(banned_layout)


        # --- Schedule Tab ---
        schedule_layout = QVBoxLayout()
        schedule_title = QLabel("Schedule Instagram Posts")
        schedule_title.setObjectName("titleLabel")
        schedule_title.setAlignment(Qt.AlignCenter)
        schedule_layout.addWidget(schedule_title)

        # Post title
        self.schedule_title_input = QLineEdit()
        self.schedule_title_input.setPlaceholderText("Post title (for identification)")
        schedule_layout.addWidget(self.schedule_title_input)

        # === VIDEO SELECTION SECTION ===
        # Videos folder selection
        schedule_folder_layout = QHBoxLayout()
        self.schedule_videos_folder_input = QLineEdit(VIDEOS_FOLDER)
        self.schedule_videos_folder_input.setPlaceholderText("Videos folder path")
        schedule_browse_folder_btn = QPushButton("Browse Folder")
        schedule_browse_folder_btn.clicked.connect(self.schedule_browse_videos_folder)
        schedule_folder_layout.addWidget(self.schedule_videos_folder_input)
        schedule_folder_layout.addWidget(schedule_browse_folder_btn)
        schedule_layout.addLayout(schedule_folder_layout)

        # Load videos button
        schedule_load_videos_btn = QPushButton("Load Videos from Folder")
        schedule_load_videos_btn.clicked.connect(self.schedule_load_videos_from_folder)
        schedule_layout.addWidget(schedule_load_videos_btn)

        # Video selection controls
        schedule_video_controls_layout = QHBoxLayout()
        schedule_select_all_btn = QPushButton("Select All")
        schedule_select_all_btn.clicked.connect(self.schedule_select_all_videos)
        schedule_deselect_all_btn = QPushButton("Deselect All")
        schedule_deselect_all_btn.clicked.connect(self.schedule_deselect_all_videos)

        self.schedule_first_n_spinbox = QSpinBox()
        self.schedule_first_n_spinbox.setMinimum(1)
        self.schedule_first_n_spinbox.setMaximum(999)
        self.schedule_first_n_spinbox.setValue(20)
        schedule_select_first_n_btn = QPushButton("Select First N")
        schedule_select_first_n_btn.clicked.connect(self.schedule_select_first_n_videos)

        schedule_video_controls_layout.addWidget(schedule_select_all_btn)
        schedule_video_controls_layout.addWidget(schedule_deselect_all_btn)
        schedule_video_controls_layout.addWidget(QLabel("First:"))
        schedule_video_controls_layout.addWidget(self.schedule_first_n_spinbox)
        schedule_video_controls_layout.addWidget(schedule_select_first_n_btn)
        schedule_layout.addLayout(schedule_video_controls_layout)

        # Videos list
        schedule_layout.addWidget(QLabel("Select Videos:"))
        self.schedule_videos_list = QListWidget()
        self.schedule_videos_list.setMaximumHeight(120)
        schedule_layout.addWidget(self.schedule_videos_list)

        # === DISTRIBUTION STRATEGY SECTION ===
        schedule_layout.addWidget(QLabel("Video Distribution Strategy:"))
        self.schedule_distribution_group = QButtonGroup()
        self.schedule_same_video_radio = QRadioButton("Same video for all accounts")
        self.schedule_different_videos_radio = QRadioButton("Different videos per account")
        self.schedule_custom_per_account_radio = QRadioButton("Custom videos per account")

        self.schedule_distribution_group.addButton(self.schedule_same_video_radio, 0)
        self.schedule_distribution_group.addButton(self.schedule_different_videos_radio, 1)
        self.schedule_distribution_group.addButton(self.schedule_custom_per_account_radio, 2)
        self.schedule_same_video_radio.setChecked(True)

        schedule_layout.addWidget(self.schedule_same_video_radio)
        schedule_layout.addWidget(self.schedule_different_videos_radio)
        schedule_layout.addWidget(self.schedule_custom_per_account_radio)

        # Videos per account (for custom strategy)
        schedule_custom_layout = QHBoxLayout()
        self.schedule_videos_per_account_spinbox = QSpinBox()
        self.schedule_videos_per_account_spinbox.setMinimum(1)
        self.schedule_videos_per_account_spinbox.setMaximum(10)
        self.schedule_videos_per_account_spinbox.setValue(3)
        schedule_custom_layout.addWidget(QLabel("Videos per account:"))
        schedule_custom_layout.addWidget(self.schedule_videos_per_account_spinbox)
        schedule_layout.addLayout(schedule_custom_layout)

        # === LOGO SECTION ===
        schedule_layout.addWidget(QLabel("Logo Settings:"))
        self.schedule_logo_path_input = QLineEdit()
        self.schedule_logo_path_input.setPlaceholderText("Logo image path (PNG with alpha recommended)")
        schedule_layout.addWidget(self.schedule_logo_path_input)

        schedule_browse_logo_btn = QPushButton("Browse Logo")
        schedule_browse_logo_btn.clicked.connect(self.schedule_browse_logo)
        schedule_layout.addWidget(schedule_browse_logo_btn)

        # Logo position selection
        self.schedule_logo_position_combo = QComboBox()
        self.schedule_logo_position_combo.addItems(["top-left", "top-right", "bottom-left", "bottom-right", "center"])
        schedule_layout.addWidget(QLabel("Logo Position:"))
        schedule_layout.addWidget(self.schedule_logo_position_combo)

        # Caption
        self.schedule_caption_input = QTextEdit()
        self.schedule_caption_input.setPlaceholderText("Enter caption for scheduled post...")
        self.schedule_caption_input.setMaximumHeight(80)
        schedule_layout.addWidget(self.schedule_caption_input)

        # Date and time selection
        datetime_layout = QHBoxLayout()
        from PyQt5.QtWidgets import QDateTimeEdit
        from PyQt5.QtCore import QDateTime

        self.schedule_datetime = QDateTimeEdit()
        self.schedule_datetime.setDateTime(QDateTime.currentDateTime().addSecs(3600))  # Default to 1 hour from now
        self.schedule_datetime.setDisplayFormat("yyyy-MM-dd hh:mm")
        datetime_layout.addWidget(QLabel("Schedule for:"))
        datetime_layout.addWidget(self.schedule_datetime)
        schedule_layout.addLayout(datetime_layout)

        # Account selection for scheduling
        schedule_layout.addWidget(QLabel("Select accounts for scheduled post:"))
        self.schedule_account_list = QListWidget()
        self.schedule_account_list.setMaximumHeight(100)
        self.refresh_schedule_account_list()
        schedule_layout.addWidget(self.schedule_account_list)

        # Add to schedule button
        self.add_schedule_btn = QPushButton("Add to Schedule")
        self.add_schedule_btn.clicked.connect(self.add_to_schedule)
        schedule_layout.addWidget(self.add_schedule_btn)

        # Scheduled posts list
        schedule_layout.addWidget(QLabel("Scheduled Posts:"))
        self.scheduled_posts_list = QListWidget()
        self.scheduled_posts_list.setMaximumHeight(100)
        self.refresh_scheduled_posts_list()
        schedule_layout.addWidget(self.scheduled_posts_list)

        # Control buttons
        schedule_control_layout = QHBoxLayout()
        self.start_schedule_btn = QPushButton("Start Scheduler")
        self.start_schedule_btn.clicked.connect(self.start_scheduler)
        self.stop_schedule_btn = QPushButton("Stop Scheduler")
        self.stop_schedule_btn.clicked.connect(self.stop_scheduler)
        self.delete_schedule_btn = QPushButton("Delete Selected")
        self.delete_schedule_btn.clicked.connect(self.delete_scheduled_post)

        schedule_control_layout.addWidget(self.start_schedule_btn)
        schedule_control_layout.addWidget(self.stop_schedule_btn)
        schedule_control_layout.addWidget(self.delete_schedule_btn)
        schedule_layout.addLayout(schedule_control_layout)

        # Schedule log
        self.schedule_log_box = QTextEdit()
        self.schedule_log_box.setObjectName("logBox")
        self.schedule_log_box.setReadOnly(True)
        self.schedule_log_box.setMaximumHeight(120)
        schedule_layout.addWidget(self.schedule_log_box)

        self.tab_schedule.setLayout(schedule_layout)

        # --- Edit Account Tab ---
        edit_layout = QVBoxLayout()
        edit_title = QLabel("Edit Instagram Accounts")
        edit_title.setObjectName("titleLabel")
        edit_title.setAlignment(Qt.AlignCenter)
        edit_layout.addWidget(edit_title)

        # Instructions
        instructions = QLabel("Select an account to edit. Chrome will open with your saved session.\nMake your changes and click 'Done Editing' when finished.")
        instructions.setWordWrap(True)
        instructions.setStyleSheet("color: #666; margin: 10px; padding: 10px; background: #f0f0f0; border-radius: 5px;")
        edit_layout.addWidget(instructions)

        # Accounts list with edit buttons
        self.edit_accounts_layout = QVBoxLayout()
        self.refresh_edit_accounts_list()
        self.account_widget = QWidget()
        self.account_widget.setLayout(self.edit_accounts_layout)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFixedHeight(400) 
        self.scroll_area.setWidget(self.account_widget)
        edit_layout.addWidget(self.scroll_area)
        # self.edit_accounts_layout.addStretch()

        # Done editing button (initially hidden)
        self.done_editing_btn = QPushButton("Done Editing")
        self.done_editing_btn.clicked.connect(self.done_editing)
        self.done_editing_btn.setVisible(False)
        self.done_editing_btn.setStyleSheet("background-color: #4CAF50; font-size: 16px; padding: 15px;")
        edit_layout.addWidget(self.done_editing_btn)

        # Edit log
        self.edit_log_box = QTextEdit()
        self.edit_log_box.setObjectName("logBox")
        self.edit_log_box.setReadOnly(True)
        self.edit_log_box.setMaximumHeight(150)
        edit_layout.addWidget(self.edit_log_box)

        self.tab_edit_account.setLayout(edit_layout)

        # --- Proxy Tab ---
        proxy_layout = QVBoxLayout()
        proxy_title = QLabel("Proxy Settings (per user)")
        proxy_title.setObjectName("titleLabel")
        proxy_title.setAlignment(Qt.AlignCenter)
        proxy_layout.addWidget(proxy_title)
        self.proxy_input = QLineEdit()
        self.proxy_input.setPlaceholderText("host:port or user:pass@host:port")
        current_proxy = self.proxy_manager.get_proxy(self.username)
        if current_proxy:
            self.proxy_input.setText(current_proxy)
        proxy_layout.addWidget(QLabel("Proxy for this user:"))
        proxy_layout.addWidget(self.proxy_input)
        self.save_proxy_btn = QPushButton("Save Proxy")
        self.save_proxy_btn.clicked.connect(self.save_proxy)
        proxy_layout.addWidget(self.save_proxy_btn)
        self.remove_proxy_btn = QPushButton("Remove Proxy")
        self.remove_proxy_btn.clicked.connect(self.remove_proxy)
        proxy_layout.addWidget(self.remove_proxy_btn)
        # --- Add Test Proxy button ---
        self.test_proxy_btn = QPushButton("Test Proxy")
        self.test_proxy_btn.clicked.connect(self.test_proxy)
        proxy_layout.addWidget(self.test_proxy_btn)
        # --- Add Check Proxy List button ---
        self.check_proxy_list_btn = QPushButton("Check Proxy List (Find Free Proxy)")
        self.check_proxy_list_btn.clicked.connect(self.check_proxy_list)
        proxy_layout.addWidget(self.check_proxy_list_btn)
        self.proxy_status = QLabel()
        proxy_layout.addWidget(self.proxy_status)
        self.tab_proxy.setLayout(proxy_layout)

        self.tabs.addTab(self.tab_upload, "Upload Reel")
        self.tabs.addTab(self.tab_add_account, "Add Account")
        self.tabs.addTab(self.tab_banned, "Banned Accounts")
        self.tabs.addTab(self.tab_schedule, "Schedule Posts")
        self.tabs.addTab(self.tab_edit_account, "Edit Accounts")
        self.tabs.addTab(self.tab_proxy, "Proxy Settings")

        main_layout = QVBoxLayout()
        main_layout.addWidget(self.tabs)
        self.setLayout(main_layout)

    def browse_video(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Video", "", "Video Files (*.mp4 *.mov *.avi)")
        if path:
            self.video_path_input.setText(path)

    def browse_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Logo", "", "Image Files (*.png *.jpg *.jpeg)")
        if path:
            self.logo_path_input.setText(path)

    def refresh_account_list(self):
        self.account_list.clear()
        if not os.path.exists(SESSION_DIR):
            os.makedirs(SESSION_DIR)
        for folder in os.listdir(SESSION_DIR):
            if os.path.isdir(os.path.join(SESSION_DIR, folder)) and os.path.exists(os.path.join(SESSION_DIR, folder, "Default")):
                item = QListWidgetItem(folder)
                item.setCheckState(Qt.Checked)
                self.account_list.addItem(item)

    def refresh_banned_list(self):
        self.banned_list.clear()
        for username in get_banned_accounts():
            self.banned_list.addItem(username)

    def refresh_schedule_account_list(self):
        self.schedule_account_list.clear()
        if not os.path.exists(SESSION_DIR):
            os.makedirs(SESSION_DIR)
        for folder in os.listdir(SESSION_DIR):
            if os.path.isdir(os.path.join(SESSION_DIR, folder)) and os.path.exists(os.path.join(SESSION_DIR, folder, "Default")):
                item = QListWidgetItem(folder)
                item.setCheckState(Qt.Checked)
                self.schedule_account_list.addItem(item)

    def refresh_scheduled_posts_list(self):
        self.scheduled_posts_list.clear()
        posts = load_scheduled_posts()
        for post in posts:
            # Calculate total videos and accounts
            if 'video_distribution' in post:
                total_videos = sum(len(videos) for videos in post['video_distribution'].values())
                total_accounts = len(post['video_distribution'])
            else:
                total_videos = 1
                total_accounts = len(post.get('usernames', []))
            
            display_text = f"{post['title']} - {post['scheduled_time']} ({total_videos} videos, {total_accounts} accounts)"
            item = QListWidgetItem(display_text)
            item.setData(Qt.UserRole, post['id'])
            self.scheduled_posts_list.addItem(item)

    def browse_videos_folder(self):
        from PyQt5.QtWidgets import QFileDialog
        folder = QFileDialog.getExistingDirectory(self, "Select Videos Folder")
        if folder:
            self.videos_folder_input.setText(folder)

    def load_videos_from_folder(self):
        folder = self.videos_folder_input.text().strip()
        if not os.path.exists(folder):
            QMessageBox.warning(self, "Folder Error", "Videos folder does not exist.")
            return
        
        # Get all video files from folder
        video_extensions = ['*.mp4', '*.mov', '*.avi', '*.mkv', '*.wmv']
        video_files = []
        for ext in video_extensions:
            video_files.extend(glob.glob(os.path.join(folder, ext)))
            # video_files.extend(glob.glob(os.path.join(folder, ext.upper())))
        
        if not video_files:
            QMessageBox.information(self, "No Videos", "No video files found in the selected folder.")
            return
        
        # Populate videos list
        self.videos_list.clear()
        for video_file in sorted(video_files):
            item = QListWidgetItem(os.path.basename(video_file))
            item.setCheckState(Qt.Unchecked)
            item.setData(Qt.UserRole, video_file)  # Store full path
            self.videos_list.addItem(item)
        
        self.log_box.append(f"Loaded {len(video_files)} videos from folder.")

    def select_all_videos(self):
        for i in range(self.videos_list.count()):
            self.videos_list.item(i).setCheckState(Qt.Checked)

    def deselect_all_videos(self):
        for i in range(self.videos_list.count()):
            self.videos_list.item(i).setCheckState(Qt.Unchecked)

    def select_first_n_videos(self):
        n = self.first_n_spinbox.value()
        for i in range(self.videos_list.count()):
            if i < n:
                self.videos_list.item(i).setCheckState(Qt.Checked)
            else:
                self.videos_list.item(i).setCheckState(Qt.Unchecked)

    def get_selected_videos(self):
        selected_videos = []
        for i in range(self.videos_list.count()):
            item = self.videos_list.item(i)
            if item.checkState() == Qt.Checked:
                raw_path = item.data(Qt.UserRole)
                p = Path(raw_path)
                clean_path = p.as_posix()
                selected_videos.append(clean_path)
            
        return selected_videos

    def get_selected_accounts(self):
        usernames = []
        for i in range(self.account_list.count()):
            item = self.account_list.item(i)
            if item.checkState() == Qt.Checked:
                usernames.append(item.text())
        return usernames

    def distribute_videos_to_accounts(self, videos, accounts, strategy):
        """
        Distribute videos to accounts based on strategy
        Returns: dict {account: [video_paths]}
        """
        distribution = {}
        
        if strategy == 0:  # Same video for all
            if videos:
                for account in accounts:
                    distribution[account] = [videos[0]]
        
        elif strategy == 1:  # Different videos per account (distribute evenly)
            if videos:
                for i, account in enumerate(accounts):
                    video_index = i % len(videos)
                    distribution[account] = [videos[video_index]]
        
        elif strategy == 2:  # Custom videos per account
            videos_per_account = self.videos_per_account_spinbox.value()
            video_index = 0
            for account in accounts:
                account_videos = []
                for _ in range(videos_per_account):
                    if video_index < len(videos):
                        account_videos.append(videos[video_index])
                        video_index += 1
                    else:
                        break
                if account_videos:
                    distribution[account] = account_videos
        
        return distribution

    def start_upload(self):
        selected_videos = self.get_selected_videos()
        selected_accounts = self.get_selected_accounts()
        logo_path = self.logo_path_input.text().strip()
        logo_position = self.logo_position_combo.currentText()
        caption = self.caption_input.toPlainText().strip()
        
        if not selected_videos:
            QMessageBox.warning(self, "Input Error", "No videos selected.")
            return
        
        if not selected_accounts:
            QMessageBox.warning(self, "Input Error", "No accounts selected.")
            return
        strategy = self.distribution_group.checkedId()

        converted_paths = []
        for f in selected_videos:
            try:
                output_path = convert_to_vertical(Path(f))
                converted_paths.append(str(output_path))
            except subprocess.CalledProcessError:
                print(f"⚠️ Conversion failed for: {f}")
        print("\n🎯 Converted file paths:")
        for p in converted_paths:
            print(p)

        distribution = self.distribute_videos_to_accounts(converted_paths, selected_accounts, strategy)
        if not distribution:
            QMessageBox.warning(self, "Distribution Error", "Could not distribute videos to accounts.")
            return
        
        self.log_box.clear()
        self.start_btn.setEnabled(False)
        
        # Create and start worker with distribution
        self.worker_signals = WorkerSignals()
        self.worker_signals.log.connect(self.log_box.append)
        self.worker_signals.finished.connect(self.upload_finished)
        self.worker = DistributedInstaBotWorker(distribution, self.worker_signals, logo_path, logo_position, caption)
        self.worker.start()

    def upload_finished(self, success):
        self.start_btn.setEnabled(True)
        self.refresh_account_list()
        if success:
            QMessageBox.information(self, "Success", "Upload process finished!")
        else:
            QMessageBox.critical(self, "Failed", "Upload failed or timed out.")

    def add_account(self):
        username = self.add_username_input.text().strip()
        if not username:
            QMessageBox.warning(self, "Input Error", "Please enter a username.")
            return
        self.add_log_box.clear()
        self.add_btn.setEnabled(False)
        self.add_signals = WorkerSignals()
        self.add_signals.log.connect(self.add_log_box.append)
        self.add_signals.finished.connect(self.add_account_finished)
        self.add_worker = AddAccountWorker(username, self.add_signals)
        self.add_worker.start()

    def add_account_finished(self, success):
        self.add_btn.setEnabled(True)
        self.refresh_account_list()
        self.refresh_edit_accounts_list()
        if success:
            QMessageBox.information(self, "Success", "Account added and profile saved!")
            self.refresh_banned_list()
        else:
            QMessageBox.critical(self, "Failed", "Could not add account.")

    def delete_selected_banned(self):
        selected = self.banned_list.selectedItems()
        if not selected:
            QMessageBox.warning(self, "No Selection", "Please select account(s) to delete.")
            return
        for item in selected:
            username = item.text()
            remove_account_dir(username)
            # Remove from banned.csv
            banned = get_banned_accounts()
            banned = [u for u in banned if u != username]
            with open(BANNED_FILE, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                for u in banned:
                    writer.writerow([u])
        self.refresh_banned_list()
        self.refresh_account_list()
        self.refresh_edit_accounts_list()
        QMessageBox.information(self, "Deleted", "Selected account(s) deleted from sessions and banned list.")

    def schedule_browse_video(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Video", "", "Video Files (*.mp4 *.mov *.avi)")
        if path:
            self.schedule_video_input.setText(path)

    def schedule_browse_videos_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Videos Folder for Schedule")
        if folder:
            self.schedule_videos_folder_input.setText(folder)

    def schedule_load_videos_from_folder(self):
        folder = self.schedule_videos_folder_input.text().strip()
        if not os.path.exists(folder):
            QMessageBox.warning(self, "Folder Error", "Videos folder does not exist.")
            return
        
        # Get all video files from folder
        video_extensions = ['*.mp4', '*.mov', '*.avi', '*.mkv', '*.wmv']
        video_files = []
        for ext in video_extensions:
            video_files.extend(glob.glob(os.path.join(folder, ext)))
            # video_files.extend(glob.glob(os.path.join(folder, ext.upper())))
        
        if not video_files:
            QMessageBox.information(self, "No Videos", "No video files found in the selected folder.")
            return
        
        # Populate videos list
        self.schedule_videos_list.clear()
        for video_file in sorted(video_files):
            item = QListWidgetItem(os.path.basename(video_file))
            item.setCheckState(Qt.Unchecked)
            item.setData(Qt.UserRole, video_file)  # Store full path
            self.schedule_videos_list.addItem(item)
        
        self.schedule_log_box.append(f"Loaded {len(video_files)} videos from folder for scheduling.")

    def schedule_select_all_videos(self):
        for i in range(self.schedule_videos_list.count()):
            self.schedule_videos_list.item(i).setCheckState(Qt.Checked)

    def schedule_deselect_all_videos(self):
        for i in range(self.schedule_videos_list.count()):
            self.schedule_videos_list.item(i).setCheckState(Qt.Unchecked)

    def schedule_select_first_n_videos(self):
        n = self.schedule_first_n_spinbox.value()
        for i in range(self.schedule_videos_list.count()):
            if i < n:
                self.schedule_videos_list.item(i).setCheckState(Qt.Checked)
            else:
                self.schedule_videos_list.item(i).setCheckState(Qt.Unchecked)

    def schedule_browse_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Logo for Schedule", "", "Image Files (*.png *.jpg *.jpeg)")
        if path:
            self.schedule_logo_path_input.setText(path)

    def get_schedule_selected_videos(self):
        selected_videos = []
        for i in range(self.schedule_videos_list.count()):
            item = self.schedule_videos_list.item(i)
            if item.checkState() == Qt.Checked:
                selected_videos.append(item.data(Qt.UserRole))
        return selected_videos

    def get_schedule_selected_accounts(self):
        usernames = []
        for i in range(self.schedule_account_list.count()):
            item = self.schedule_account_list.item(i)
            if item.checkState() == Qt.Checked:
                usernames.append(item.text())
        return usernames

    def add_to_schedule(self):
        title = self.schedule_title_input.text().strip()
        selected_videos = self.get_schedule_selected_videos()
        caption = self.schedule_caption_input.toPlainText().strip()
        scheduled_datetime = self.schedule_datetime.dateTime().toPyDateTime()
        logo_path = self.schedule_logo_path_input.text().strip()
        logo_position = self.schedule_logo_position_combo.currentText()
        
        if not title:
            QMessageBox.warning(self, "Input Error", "Please enter a post title.")
            return
        
        if not selected_videos:
            QMessageBox.warning(self, "Input Error", "No videos selected.")
            return
        
        if scheduled_datetime <= datetime.now():
            QMessageBox.warning(self, "Input Error", "Scheduled time must be in the future.")
            return

        # Get selected accounts
        selected_accounts = self.get_schedule_selected_accounts()
        
        if not selected_accounts:
            QMessageBox.warning(self, "Input Error", "No accounts selected.")
            return

        # Get distribution strategy
        strategy = self.schedule_distribution_group.checkedId()
        distribution = self.distribute_videos_to_accounts(selected_videos, selected_accounts, strategy)
        
        if strategy == 2:  # Custom videos per account
            videos_per_account = self.schedule_videos_per_account_spinbox.value()
            distribution = {}
            video_index = 0
            for account in selected_accounts:
                account_videos = []
                for _ in range(videos_per_account):
                    if video_index < len(selected_videos):
                        account_videos.append(selected_videos[video_index])
                        video_index += 1
                    else:
                        break
                if account_videos:
                    distribution[account] = account_videos

        # Create post data
        post_id = str(int(time.time()))
        post_data = {
            "id": post_id,
            "title": title,
            "video_distribution": distribution,  # Store distribution instead of single video
            "caption": caption,
            "logo_path": logo_path,
            "logo_position": logo_position,
            "scheduled_time": scheduled_datetime.strftime("%Y-%m-%d %H:%M:%S"),
            "strategy": strategy
        }

        # Save to scheduled posts
        posts = load_scheduled_posts()
        posts.append(post_data)
        save_scheduled_posts(posts)

        # Schedule the job
        schedule.every().day.at(scheduled_datetime.strftime("%H:%M")).do(
            execute_scheduled_post, post_data, self.schedule_signals
        ).tag(post_id)

        self.refresh_scheduled_posts_list()
        total_videos = sum(len(videos) for videos in distribution.values())
        self.schedule_log_box.append(f"Post '{title}' scheduled for {scheduled_datetime.strftime('%Y-%m-%d %H:%M')} ({total_videos} videos, {len(selected_accounts)} accounts)")
        
        # Clear form
        self.schedule_title_input.clear()
        self.schedule_caption_input.clear()
        self.schedule_deselect_all_videos()

    def start_scheduler(self):
        if self.schedule_worker is None or not self.schedule_worker.is_alive():
            # Connect existing signals to log box
            self.schedule_signals.log.connect(self.schedule_log_box.append)
            
            # Load existing scheduled posts and register them
            posts = load_scheduled_posts()
            for post in posts:
                scheduled_time = datetime.strptime(post['scheduled_time'], "%Y-%m-%d %H:%M:%S")
                if scheduled_time > datetime.now():
                    schedule.every().day.at(scheduled_time.strftime("%H:%M")).do(
                        execute_scheduled_post, post, self.schedule_signals
                    ).tag(post['id'])
            
            self.schedule_worker = ScheduleWorker(self.schedule_signals)
            self.schedule_worker.start()
            self.start_schedule_btn.setEnabled(False)
            self.stop_schedule_btn.setEnabled(True)
            self.schedule_log_box.append("Scheduler started!")

    def stop_scheduler(self):
        if self.schedule_worker:
            self.schedule_worker.stop()
            self.schedule_worker = None
        schedule.clear()
        self.start_schedule_btn.setEnabled(True)
        self.stop_schedule_btn.setEnabled(False)
        self.schedule_log_box.append("Scheduler stopped!")

    def delete_scheduled_post(self):
        selected = self.scheduled_posts_list.selectedItems()
        if not selected:
            QMessageBox.warning(self, "No Selection", "Please select a scheduled post to delete.")
            return
        
        for item in selected:
            post_id = item.data(Qt.UserRole)
            remove_scheduled_post(post_id)
            schedule.clear(post_id)  # Remove from schedule
        
        self.refresh_scheduled_posts_list()
        self.schedule_log_box.append("Selected scheduled post(s) deleted.")

    def refresh_edit_accounts_list(self):
        # Clear existing widgets
        for i in reversed(range(self.edit_accounts_layout.count())): 
            self.edit_accounts_layout.itemAt(i).widget().setParent(None)

        if not os.path.exists(SESSION_DIR):
            os.makedirs(SESSION_DIR)
            
        accounts = []
        for folder in os.listdir(SESSION_DIR):
            if os.path.isdir(os.path.join(SESSION_DIR, folder)) and os.path.exists(os.path.join(SESSION_DIR, folder, "Default")):
                accounts.append(folder)
        
        if not accounts:
            no_accounts_label = QLabel("No accounts found. Add accounts first in the 'Add Account' tab.")
            no_accounts_label.setStyleSheet("color: #666; font-style: italic; text-align: center; padding: 20px;")
            self.edit_accounts_layout.addWidget(no_accounts_label)
            return

        # Create account items with edit buttons
        for account in sorted(accounts):
            account_widget = QWidget()
            account_layout = QHBoxLayout()
            account_layout.setContentsMargins(10, 5, 10, 5)
            
            # Account name
            account_label = QLabel(account)
            account_label.setStyleSheet("font-size: 16px; font-weight: bold;")
            account_layout.addWidget(account_label)
            
            # Spacer
            account_layout.addStretch()
            
            # Edit button with pencil icon
            edit_btn = QPushButton("✏️ Edit")
            edit_btn.setStyleSheet("""
                QPushButton {
                    background-color: #2196F3;
                    color: white;
                    border: none;
                    padding: 8px 15px;
                    border-radius: 5px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #1976D2;
                }
            """)
            edit_btn.clicked.connect(lambda checked, username=account: self.edit_account(username))
            account_layout.addWidget(edit_btn)
            
            account_widget.setLayout(account_layout)
            account_widget.setStyleSheet("""
                QWidget {
                    border: 1px solid #ddd;
                    border-radius: 8px;
                    margin: 2px;
                    background-color: white;
                }
                QWidget:hover {
                    border-color: #2196F3;
                    background-color: #f8f9fa;
                }
            """)
            
            self.edit_accounts_layout.addWidget(account_widget)

    def edit_account(self, username):
        self.edit_log_box.clear()
        self.edit_log_box.append(f"Opening {username} for editing...")
        
        # Show done editing button
        self.done_editing_btn.setVisible(True)
        self.done_editing_btn.setText(f"Done Editing {username}")
        
        # Disable all edit buttons
        for i in range(self.edit_accounts_layout.count()):
            widget = self.edit_accounts_layout.itemAt(i).widget()
            if widget:
                edit_btn = widget.findChild(QPushButton)
                if edit_btn:
                    edit_btn.setEnabled(False)
        
        # Start edit worker
        self.edit_signals = WorkerSignals()
        self.edit_signals.log.connect(self.edit_log_box.append)
        self.edit_signals.finished.connect(self.edit_account_finished)
        self.edit_worker = EditAccountWorker(username, self.edit_signals)
        self.edit_worker.start()
        
        # Store current editing account
        self.current_editing_account = username

    def done_editing(self):
        # Close the browser and cleanup
        try:
            if hasattr(self, 'edit_worker') and hasattr(self.edit_worker, 'driver') and self.edit_worker.driver:
                self.edit_worker.driver.quit()
        except:
            pass
        
        self.edit_log_box.append(f"Finished editing {self.current_editing_account}")
        
        # Hide done editing button
        self.done_editing_btn.setVisible(False)
        
        # Re-enable all edit buttons
        for i in range(self.edit_accounts_layout.count()):
            widget = self.edit_accounts_layout.itemAt(i).widget()
            if widget:
                edit_btn = widget.findChild(QPushButton)
                if edit_btn:
                    edit_btn.setEnabled(True)
        
        # Clear current editing account
        self.current_editing_account = None

    def edit_account_finished(self, success):
        # This method is called when edit worker finishes
        pass

    def save_proxy(self):
        proxy = self.proxy_input.text().strip()
        if True:
            self.proxy_manager.set_proxy(self.username, proxy)
            self.proxy_status.setText("Proxy saved!")
        else:
            self.proxy_status.setText("Enter a valid proxy.")

    def remove_proxy(self):
        self.proxy_manager.remove_proxy(self.username)
        self.proxy_input.clear()
        self.proxy_status.setText("Proxy removed.")

    def test_proxy(self):
        import undetected_chromedriver as uc
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from PyQt5.QtWidgets import QMessageBox
        import traceback
        proxy = self.proxy_manager.get_proxy(self.username)
        if not proxy:
            QMessageBox.warning(self, "Proxy Test", "No proxy set for this user.")
            return
        options = uc.ChromeOptions()
        options.add_argument('--disable-blink-features=AutomationControlled')
        # Use the same user-data-dir as the bot for consistency, but for testing, a temp dir is safer
        import tempfile
        temp_profile = tempfile.mkdtemp()
        options.add_argument(f'--user-data-dir={temp_profile}')
        plugin_path = _build_proxy_extension(HOST, PORT, USER, PWD)
        options.add_extension(plugin_path)
        # options.add_argument(f'--proxy-server=http://p.webshare.io:80')
        driver = None
        try:
            driver = uc.Chrome(options=options,headless=False, version_main=141)
            driver.set_page_load_timeout(30)
            driver.get('https://api.ipify.org')
            WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, 'body')))
            ip = driver.find_element(By.TAG_NAME, 'body').text.strip()
            driver.quit()
            driver = None
            QMessageBox.information(self, "Proxy Test Success", f"Proxy is working!\nDetected IP: {ip}")
        except Exception as e:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
            QMessageBox.critical(self, "Proxy Test Failed", f"Proxy test failed!\n{str(e)}")

    def check_proxy_list(self):
        import requests
        from PyQt5.QtWidgets import QMessageBox
        import undetected_chromedriver as uc
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        import tempfile
        proxy_sources = [
            'https://free-proxy-list.net/',
            'https://www.sslproxies.org/',
            ' https://spys.one/en/',
            ' https://hidemy.name/en/proxy-list/'
        ]
        proxies = []
        try:
            # Fetch proxies from sslproxies.org
            r = requests.get('https://www.sslproxies.org/', timeout=10)
            import re
            proxies += re.findall(r'<td>(\d+\.\d+\.\d+\.\d+)</td><td>(\d+)</td>', r.text)
            proxies = [f"{ip}:{port}" for ip, port in proxies]
        except Exception:
            pass
        if not proxies:
            QMessageBox.warning(self, "Proxy List", "Could not fetch proxy list.")
            return
        # Test proxies
        for proxy in proxies[:20]:  # Only test first 20 for speed
            options = uc.ChromeOptions()
            options.add_argument('--disable-blink-features=AutomationControlled')
            temp_profile = tempfile.mkdtemp()
            options.add_argument(f'--user-data-dir={temp_profile}')
            plugin_path = _build_proxy_extension(HOST, PORT, USER, PWD)
            options.add_extension(plugin_path)
            # options.add_argument(f'--proxy-server=http://p.webshare.io:80')
            driver = None
            try:
                driver = uc.Chrome(options=options,headless=False, version_main=141)
                driver.set_page_load_timeout(20)
                driver.get('https://api.ipify.org')
                WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, 'body')))
                ip = driver.find_element(By.TAG_NAME, 'body').text.strip()
                driver.quit()
                driver = None
                self.proxy_input.setText(proxy)
                QMessageBox.information(self, "Free Proxy Found!", f"Proxy: {proxy}\nDetected IP: {ip}\nYou can now save and test this proxy.")
                return
            except Exception:
                if driver:
                    try:
                        driver.quit()
                    except:
                        pass
                continue
        QMessageBox.warning(self, "Proxy List", "No working free proxy found. Try again later.")

# Also add the missing DistributedInstaBotWorker class before EditAccountWorker
class DistributedInstaBotWorker(threading.Thread):
    def __init__(self, video_distribution, signals, logo_path, logo_position, caption):
        super().__init__()
        self.video_distribution = video_distribution
        self.signals = signals
        self.logo_path = logo_path
        self.logo_position = logo_position
        self.caption = caption

    def run(self):
        for username, video_paths in self.video_distribution.items():
            self.signals.log.emit(f"[{username}] Processing {len(video_paths)} videos...")
            for i, video_path in enumerate(video_paths, 1):
                try:
                    self.signals.log.emit(f"[{username}] Uploading video {i}/{len(video_paths)}: {os.path.basename(video_path)}")
                    # Single video upload logic here
                    worker = InstaBotWorker([username], self.signals, video_path, self.caption)
                    worker.run()  # Run synchronously
                except Exception as e:
                    self.signals.log.emit(f"[{username}] Error with video {i}: {str(e)}")
        self.signals.finished.emit(True)

class EditAccountWorker(threading.Thread):
    def __init__(self, username, signals):
        super().__init__()
        self.username = username
        self.signals = signals
        self.driver = None

    def run(self):
        proxy_manager = ProxyManager()
        try:
            user_folder = os.path.join(SESSION_DIR, self.username)
            profile_path = os.path.abspath(user_folder)
            options = uc.ChromeOptions()
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_argument(f'--user-data-dir={profile_path}')
            proxy = proxy_manager.get_proxy(self.username)
            print(proxy)
            if True:
                # options.add_argument(f'--proxy-server=http://p.webshare.io:80')
                plugin_path = _build_proxy_extension(HOST, PORT, USER, PWD)
                options.add_extension(plugin_path)
            else:
                options.add_argument('--proxy-server=')
            if not os.path.exists(user_folder):
                self.signals.log.emit(f"Profile for {self.username} not found.")
                self.signals.finished.emit(False)
                return
            self.driver = uc.Chrome(options=options,headless=False, version_main=141)
            self.driver.get("https://www.instagram.com/")
            self.signals.log.emit(f"✅ Browser opened for {self.username}")
            self.signals.log.emit("Make your changes to the account and click 'Done Editing' when finished.")
            while hasattr(self, 'driver') and self.driver:
                time.sleep(1)
        except Exception as e:
            self.signals.log.emit(f"Error opening account {self.username}: {str(e)}")
            self.signals.finished.emit(False)

if __name__ == "__main__":
    if not os.path.exists(SESSION_DIR):
        os.makedirs(SESSION_DIR)
    app = QApplication(sys.argv)
    auth_manager = AuthManager()
    login_dialog = LoginDialog(auth_manager)
    if login_dialog.exec_() == QDialog.Accepted:
        gui = InstaBotGUI(login_dialog.username, auth_manager)
        gui.show()
        sys.exit(app.exec_())
    else:
        sys.exit(0)


