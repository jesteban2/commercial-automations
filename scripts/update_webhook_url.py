# scripts/update_webhook_url.py
import subprocess, json, re
from pathlib import Path

def get_url_from_log():
    log_path = Path("/tmp/devtunnel.log")
    if not log_path.exists():
        return None
    content = log_path.read_text()
    match = re.search(r"https://[\w\-]+-\d+\.[\w]+\.devtunnels\.ms", content)
    return match.group(0).rstrip("/") if match else None

def get_url_from_show(tunnel_id):
    result = subprocess.run(
        ["devtunnel", "show", tunnel_id],
        capture_output=True, text=True
    )
    match = re.search(r"https://[\w\-]+-\d+\.[\w]+\.devtunnels\.ms", result.stdout)
    return match.group(0).rstrip("/") if match else None

settings = json.loads(Path(".vscode/settings.json").read_text())
tunnel_id = settings.get("devtunnel.tunnelId")

if not tunnel_id:
    print("ERROR: devtunnel.tunnelId no encontrado en .vscode/settings.json")
    exit(1)

tunnel_url = get_url_from_log() or get_url_from_show(tunnel_id)

if not tunnel_url:
    print("ERROR: no se pudo obtener la URL del túnel")
    exit(1)

webhook_url = f"{tunnel_url}/api/marketing/webhook/apollo_phones"

settings_path = Path("local.settings.json")
local_settings = json.loads(settings_path.read_text())
local_settings["Values"]["WEBHOOK_RECEIVER_URL"] = webhook_url
settings_path.write_text(json.dumps(local_settings, indent=2))

print(f"✓ WEBHOOK_RECEIVER_URL → {webhook_url}")