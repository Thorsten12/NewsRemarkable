import os
import json
import time
import subprocess
import platform
import paramiko
import uuid
from datetime import datetime, timedelta
from plyer import notification

SSH_USER = "root"
REMOTE_DIR = "/home/root/.local/share/remarkable/xochitl/"
FOLDER_NAME = "News"
ARCHIVE_DIR = "News_Archive"
KEEP_DAYS = 7
SYNC_STATE_FILE = "last_sync.txt"

def show_notification(title, message):
    try:
        notification.notify(title=title, message=message, app_name="reMarkable News", timeout=10)
    except Exception as e:
        print(f"Benachrichtigung fehlgeschlagen: {e}")

def has_synced_today():
    if not os.path.exists(SYNC_STATE_FILE):
        return False
    with open(SYNC_STATE_FILE, "r") as f:
        return f.read().strip() == datetime.now().strftime("%Y-%m-%d")

def mark_synced_today():
    with open(SYNC_STATE_FILE, "w") as f:
        f.write(datetime.now().strftime("%Y-%m-%d"))

def ping_check(ip):
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    response = subprocess.call(['ping', param, '1', '-w', '1000', ip], 
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return response == 0

def get_or_create_folder(ssh, sftp, folder_name):
    cmd = f"grep -l '\"visibleName\": \"{folder_name}\"' {REMOTE_DIR}*.metadata"
    _, stdout, _ = ssh.exec_command(cmd)
    files = stdout.read().decode().strip().split('\n')
    
    for file_path in files:
        if not file_path: continue
        try:
            _, out, _ = ssh.exec_command(f"cat {file_path}")
            meta = json.loads(out.read().decode())
            if meta.get("type") == "CollectionType" and not meta.get("deleted"):
                return file_path.split('/')[-1].replace('.metadata', '')
        except Exception:
            continue
            
    folder_uuid = str(uuid.uuid4())
    meta = {
        "deleted": False, "lastModified": str(int(datetime.now().timestamp() * 1000)),
        "metadatamodified": False, "modified": False, "parent": "",
        "pinned": False, "synced": False, "type": "CollectionType",
        "visibleName": folder_name
    }
    with open(f"{folder_uuid}.metadata", "w") as f: json.dump(meta, f)
    with open(f"{folder_uuid}.content", "w") as f: json.dump({}, f)
    
    sftp.put(f"{folder_uuid}.metadata", f"{REMOTE_DIR}{folder_uuid}.metadata")
    sftp.put(f"{folder_uuid}.content", f"{REMOTE_DIR}{folder_uuid}.content")
    
    os.remove(f"{folder_uuid}.metadata")
    os.remove(f"{folder_uuid}.content")
    return folder_uuid

def run_sync(ip):
    all_files = os.listdir(ARCHIVE_DIR)
    uuids = set(f.split('.')[0] for f in all_files if f.endswith('.pdf'))
    cutoff = datetime.now() - timedelta(days=KEEP_DAYS)
    
    valid_uuids, old_uuids = [], []
    for u in uuids:
        filepath = os.path.join(ARCHIVE_DIR, f"{u}.metadata")
        if os.path.exists(filepath):
            file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
            if file_time < cutoff: old_uuids.append(u)
            else: valid_uuids.append(u)

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(ip, username=SSH_USER)
    sftp = ssh.open_sftp()
    
    folder_uuid = get_or_create_folder(ssh, sftp, FOLDER_NAME)
    changed = False
    
    for u in old_uuids:
        ssh.exec_command(f"rm -f {REMOTE_DIR}{u}.*")
        for ext in ['pdf', 'metadata', 'content']:
            try: os.remove(os.path.join(ARCHIVE_DIR, f"{u}.{ext}"))
            except FileNotFoundError: pass
        changed = True

    for u in valid_uuids:
        try:
            sftp.stat(f"{REMOTE_DIR}{u}.pdf")
        except IOError:
            meta_path = os.path.join(ARCHIVE_DIR, f"{u}.metadata")
            with open(meta_path, "r") as f: meta = json.load(f)
            meta["parent"] = folder_uuid
            with open(meta_path, "w") as f: json.dump(meta, f)
            
            for ext in ['pdf', 'metadata', 'content']:
                sftp.put(os.path.join(ARCHIVE_DIR, f"{u}.{ext}"), f"{REMOTE_DIR}{u}.{ext}")
            changed = True

    sftp.close()
    if changed: ssh.exec_command("systemctl restart xochitl")
    ssh.close()

def background_watcher(ip):
    print("👀 reMarkable Hintergrund-Wächter gestartet...")
    while True:
        if has_synced_today():
            time.sleep(3600)
            continue
            
        if ping_check(ip):
            print("\n🚀 reMarkable gefunden! Starte Übertragung...")
            try:
                run_sync(ip)
                mark_synced_today()
                print("✅ Erfolgreich synchronisiert!")
                show_notification("reMarkable News", "News wurden erfolgreich aufs Tablet geladen!")
            except Exception as e:
                print(f"❌ Fehler bei der Übertragung: {e}")
                time.sleep(60)
        else:
            time.sleep(30)