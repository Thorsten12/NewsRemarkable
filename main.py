import os
import sys
import json
from scr.fetcher import run_fetch
from scr.syncer import background_watcher

def load_config():
    if not os.path.exists("config.json"):
        print("Erstelle Standard config.json...")
        with open("config.json", "w") as f:
            json.dump({"ip": "192.168.254.122"}, f)
            
    with open("config.json", "r") as f:
        return json.load(f)

if __name__ == "__main__":
    config = load_config()
    
    if len(sys.argv) < 2:
        print("=== reMarkable News System ===")
        print("Bitte gib einen Modus an. Beispiele:")
        print("  python main.py fetch    -> Lädt News & Wetter in das Archiv (für Aufgabenplanung 6:00 Uhr)")
        print("  python main.py sync     -> Startet den Hintergrundwächter (für Windows-Autostart)")
        print("  python main.py all      -> Macht beides direkt hintereinander")
        sys.exit(1)

    mode = sys.argv[1].lower()

    if mode == "fetch":
        print("Starte den Sammler...")
        run_fetch()
        
    elif mode == "sync":
        # Stellt sicher, dass das Archiv existiert, bevor der Watcher startet
        os.makedirs("News_Archive", exist_ok=True) 
        background_watcher(config["ip"])
        
    elif mode == "all":
        print("Sammle News und starte danach den Wächter...")
        run_fetch()
        background_watcher(config["ip"])
        
    else:
        print(f"Unbekannter Modus: '{mode}'")