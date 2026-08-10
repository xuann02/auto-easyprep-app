import subprocess
import os
import sys
import socket
import json
import urllib.request
import datetime

# === Configuration ===

# 1. Hệ điều hành mặc định (nếu không truyền tham số qua dòng lệnh)
DEFAULT_PLATFORM = "android"  # "android" hoặc "ios"

# 2. Cấu hình Discord Webhook URL (nhận thông báo kết quả)
# LƯU Ý BẢO MẬT: Không nên commit file có chứa Webhook URL này lên các kho chứa mã nguồn công khai (public GitHub).
DISCORD_WEBHOOK_URL = os.environ.get(
    "DISCORD_WEBHOOK_URL",
    "https://discord.com/api/webhooks/1488793084434317332/CnGZdQrzLbLuSFd5eGpsZuOt8LlDD78AbHGND0hQ1r5vmI4qa9gQnBZ5IPeboZMx9ayt"
)

# 3. Cấu hình cho máy ANDROID
ANDROID_APP_IDS = [
"com.sima.cast"
]
ANDROID_DEVICE_ID = "emulator-5554"  # Device ID máy ảo hoặc máy thật Android (để trống nếu chỉ có 1 thiết bị kết nối)

# 4. Cấu hình cho máy IOS
IOS_APP_IDS = [
#"com.easypass.ccna"
#"com.easypass.asvab"
#"com.edupass.accuplacertest"
#"com.edupass.cna",
#"com.edupass.part107"
#"com.edupass.teas"
#"com.edupass.pmp"
"com.edupass.comptianetworkplus"
#"com.edupass.ged"
#   "com.edupass.comptiasecurityplus" # Điền các Bundle ID của iOS tại đây
#    "com.easypass.app.pro.ios",
#    "com.easypass.app.lite.ios"
]
IOS_DEVICE_ID = "E531A99B-7878-4A73-B28C-3865FE226FE1"  # "Booted" đại diện cho Simulator iOS đang mở, hoặc điền UUID của Simulator/Thiết bị thật

# 5. File kịch bản Maestro chính
YAML_FILE = "run_once.yaml"


def send_discord_notification(webhook_url, platform, app_id, success, log_snippet=None):
    """Sends a rich status notification to Discord via Webhook using standard libraries only."""
    if not webhook_url or webhook_url == "YOUR_DISCORD_WEBHOOK_URL_HERE":
        print("⚠️ Discord Webhook URL is not configured. Skipping notification.")
        return False
        
    machine_name = socket.gethostname()
    
    # Color coding: 3066993 (Green) for Success, 15158332 (Red) for Failure
    color = 3066993 if success else 15158332
    status_emoji = "✅ SUCCESS" if success else "❌ FAILED"
    platform_emoji = "🤖 Android" if platform.lower() == "android" else "🍎 iOS"
    
    # Build Discord Embed payload
    embed = {
        "title": "📱 Maestro Test Report",
        "color": color,
        "fields": [
            {"name": "🖥️ Machine Name", "value": f"`{machine_name}`", "inline": True},
            {"name": "🏷️ App ID", "value": f"`{app_id}`", "inline": True},
            {"name": "📊 Status", "value": f"**{status_emoji}**", "inline": True},
            {"name": "⚙️ Platform", "value": f"{platform_emoji}", "inline": True}
        ],
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z"
    }
    
    # If failed, attach the last few lines of the logs
    if not success and log_snippet:
        snippet = log_snippet.strip()
        if len(snippet) > 950:
            snippet = "...\n" + snippet[-950:]
            
        embed["fields"].append({
            "name": "📝 Failure Log Snippet",
            "value": f"```\n{snippet}\n```",
            "inline": False
        })
        
    payload = {
        "username": "Maestro Test Bot",
        "avatar_url": "https://raw.githubusercontent.com/mobile-dev-inc/maestro/main/art/maestro_logo.png",
        "embeds": [embed]
    }
    
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'}
    )
    
    try:
        with urllib.request.urlopen(req) as response:
            return response.status in (200, 204)
    except Exception as e:
        print(f"💥 Failed to send Discord notification: {str(e)}")
        return False


def run_maestro_test(platform, app_id, device=None):
    print(f"\n{'='*60}")
    print(f"🚀 Starting test for AppID: {app_id} on {platform.upper()}")
    print(f"{'='*60}")
    
    # Base command: maestro --device <id> test -e APP_ID=<id> <file>
    cmd = ["maestro"]
    
    if device:
        cmd.extend(["--device", device])
        
    cmd.extend(["test", "-e", f"APP_ID={app_id}", YAML_FILE])
    
    print(f"Running command: {' '.join(cmd)}")
    
    try:
        # Popen allows us to stream logs in real-time while capturing them in a buffer
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,  # Redirect stderr to stdout so we capture everything in order
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        output_lines = []
        for line in process.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            output_lines.append(line)
            
        process.wait()
        full_output = "".join(output_lines)
        
        if process.returncode == 0:
            print(f"\n✅ Successfully completed test for {app_id}")
            send_discord_notification(DISCORD_WEBHOOK_URL, platform, app_id, success=True)
        else:
            print(f"\n❌ Test failed for {app_id} with exit code {process.returncode}")
            send_discord_notification(DISCORD_WEBHOOK_URL, platform, app_id, success=False, log_snippet=full_output)
            
    except Exception as e:
        error_msg = f"An execution error occurred: {str(e)}"
        print(f"\n💥 {error_msg}")
        send_discord_notification(DISCORD_WEBHOOK_URL, platform, app_id, success=False, log_snippet=error_msg)


def main():
    # Set working directory to the script's location
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    
    # 1. Đọc platform từ tham số dòng lệnh (CLI argument)
    platform_val = DEFAULT_PLATFORM
    if len(sys.argv) > 1:
        arg_platform = sys.argv[1].strip().lower()
        if arg_platform in ("android", "ios"):
            platform_val = arg_platform
        else:
            print(f"❌ Error: Platform '{sys.argv[1]}' is not supported.")
            print("💡 Usage: python3 run_all_apps_discord.py [android|ios]")
            sys.exit(1)
            
    # 2. Chọn cấu hình tương ứng với platform đã chọn
    platform_lower = platform_val.strip().lower()
    if platform_lower == "ios":
        app_ids = IOS_APP_IDS
        device_id = IOS_DEVICE_ID
        platform_name = "iOS"
    else:
        app_ids = ANDROID_APP_IDS
        device_id = ANDROID_DEVICE_ID
        platform_name = "Android"
        
    print(f"Starting Maestro test suite in: {script_dir}")
    print(f"Target Platform: {platform_name}")
    print(f"Target Device: {device_id if device_id else 'Default'}")
    print(f"Total Apps: {len(app_ids)}")
    
    if not DISCORD_WEBHOOK_URL or DISCORD_WEBHOOK_URL == "YOUR_DISCORD_WEBHOOK_URL_HERE":
        print("\n⚠️ WARNING: DISCORD_WEBHOOK_URL has not been set.")
        print("Please configure your Webhook URL in the script or set the environment variable DISCORD_WEBHOOK_URL.")
        print("Continuing with tests, but no Discord notifications will be sent.\n")
    
    for app_id in app_ids:
        run_maestro_test(platform_lower, app_id, device_id)
        
    print(f"\n{'='*60}")
    print("🏁 All tests finished.")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
