from typing import Dict, Any
import os
import time
import subprocess
import uiautomator2 as u2

class AndroidDevice():
    """
    Concrete implementation for Android devices (e.g. via ADB).
    """
    def __init__(self):
        # connect to device
        self.d = u2.connect()
        
    def snapshot(self) -> str:
        """
        Capture screenshot via ADB and pull to local data directory.
        """
        # Ensure data directory exists
        data_dir = os.path.join(os.getcwd(), 'data')
        os.makedirs(data_dir, exist_ok=True)
        
        timestamp = int(time.time())
        local_filename = f"{timestamp}.png"
        local_path = os.path.join(data_dir, local_filename)
        remote_path = "/sdcard/screenshot.png"
        
        # 1. Capture screenshot to device storage
        cmd_cap = f"adb shell screencap -p {remote_path}"
        subprocess.run(cmd_cap, shell=True, check=True)
        
        # 2. Pull screenshot to local
        cmd_pull = f"adb pull {remote_path} {local_path}"
        subprocess.run(cmd_pull, shell=True, check=True)
        
        return local_path
        
    def dump_hierarchy(self) -> str:
        """
        Get existing UI hierarchy using uiautomator2.
        """
        return self.d.dump_hierarchy()
        
    def execute(self, action: Dict[str, Any]):
        # Placeholder for now as requested
        pass
