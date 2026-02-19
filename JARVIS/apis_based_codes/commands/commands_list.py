import os
import subprocess
import time
import json
import shutil
import psutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple

class UbuntuSystemController:
    """Comprehensive system controller for Ubuntu Linux"""
    
    def __init__(self):
        self.applications = self._load_applications()
        self.system_paths = self._get_system_paths()
    
    def _load_applications(self) -> Dict[str, str]:
        """Load common applications and their commands"""
        return {
            # Browsers
            "chrome": "google-chrome",
            "firefox": "firefox",
            "chromium": "chromium-browser",
            "edge": "microsoft-edge",
            
            # Communication
            "teams": "teams",
            "discord": "discord",
            "slack": "slack",
            "telegram": "telegram-desktop",
            "whatsapp": "whatsapp-for-linux",
            "zoom": "zoom",
            "skype": "skypeforlinux",
            
            # Office & Productivity
            "libreoffice": "libreoffice",
            "writer": "libreoffice --writer",
            "calc": "libreoffice --calc",
            "impress": "libreoffice --impress",
            "word": "libreoffice --writer",
            "excel": "libreoffice --calc",
            "powerpoint": "libreoffice --impress",
            "notion": "notion-app",
            "obsidian": "obsidian",
            
            # Development
            "vscode": "code",
            "visual studio code": "code",
            "pycharm": "pycharm-community",
            "intellij": "idea",
            "sublime": "subl",
            "atom": "atom",
            "vim": "gvim",
            "emacs": "emacs",
            "terminal": "gnome-terminal",
            "konsole": "konsole",
            
            # Media
            "vlc": "vlc",
            "spotify": "spotify",
            "audacity": "audacity",
            "gimp": "gimp",
            "blender": "blender",
            "obs": "obs",
            "krita": "krita",
            
            # File Managers
            "files": "nautilus",
            "nautilus": "nautilus",
            "dolphin": "dolphin",
            "thunar": "thunar",
            
            # System
            "calculator": "gnome-calculator",
            "calendar": "gnome-calendar",
            "settings": "gnome-control-center",
            "system monitor": "gnome-system-monitor",
            "task manager": "gnome-system-monitor",
            "software center": "gnome-software",
            
            # Text Editors
            "notepad": "gedit",
            "gedit": "gedit",
            "kate": "kate",
            "nano": "gnome-terminal -- nano",
        }
    
    def _get_system_paths(self) -> Dict[str, str]:
        """Get common system paths"""
        home = str(Path.home())
        return {
            "home": home,
            "desktop": f"{home}/Desktop",
            "documents": f"{home}/Documents",
            "downloads": f"{home}/Downloads",
            "pictures": f"{home}/Pictures",
            "videos": f"{home}/Videos",
            "music": f"{home}/Music",
            "templates": f"{home}/Templates",
            "public": f"{home}/Public",
        }
    
    # ===============================
    # APPLICATION MANAGEMENT
    # ===============================
    
    def open_application(self, app_name: str) -> Tuple[bool, str]:
        """Open an application by name"""
        app_name = app_name.lower().strip()
        
        if app_name in self.applications:
            try:
                command = self.applications[app_name]
                subprocess.Popen(command.split(), 
                               stdout=subprocess.DEVNULL, 
                               stderr=subprocess.DEVNULL)
                return True, f"Successfully opened {app_name}"
            except Exception as e:
                return False, f"Failed to open {app_name}: {str(e)}"
        else:
            # Try to run it directly
            try:
                subprocess.Popen([app_name], 
                               stdout=subprocess.DEVNULL, 
                               stderr=subprocess.DEVNULL)
                return True, f"Successfully opened {app_name}"
            except Exception as e:
                return False, f"Application '{app_name}' not found: {str(e)}"
    
    def close_application(self, app_name: str) -> Tuple[bool, str]:
        """Close an application by name"""
        try:
            # Use pkill to close the application
            subprocess.run(["pkill", "-f", app_name], check=True)
            return True, f"Successfully closed {app_name}"
        except subprocess.CalledProcessError:
            return False, f"Could not close {app_name} or it's not running"
        except Exception as e:
            return False, f"Error closing {app_name}: {str(e)}"
    
    def list_running_applications(self) -> List[str]:
        """List currently running applications"""
        running_apps = []
        try:
            for proc in psutil.process_iter(['pid', 'name']):
                try:
                    proc_name = proc.info['name']
                    if proc_name and proc_name not in running_apps:
                        running_apps.append(proc_name)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except Exception:
            pass
        return running_apps
    
    # ===============================
    # SYSTEM CONTROLS
    # ===============================
    
    def adjust_volume(self, action: str, amount: int = 10) -> Tuple[bool, str]:
        """Adjust system volume (up/down/mute/unmute/set)"""
        try:
            if action.lower() == "up":
                subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"+{amount}%"], check=True)
                return True, f"Volume increased by {amount}%"
            elif action.lower() == "down":
                subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"-{amount}%"], check=True)
                return True, f"Volume decreased by {amount}%"
            elif action.lower() == "mute":
                subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1"], check=True)
                return True, "Volume muted"
            elif action.lower() == "unmute":
                subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"], check=True)
                return True, "Volume unmuted"
            elif action.lower() == "set":
                subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{amount}%"], check=True)
                return True, f"Volume set to {amount}%"
        except Exception as e:
            return False, f"Failed to adjust volume: {str(e)}"
    
    def adjust_brightness(self, action: str, amount: int = 10) -> Tuple[bool, str]:
        """Adjust screen brightness (up/down/set)"""
        try:
            if action.lower() == "up":
                subprocess.run(["brightnessctl", "set", f"{amount}%+"], check=True)
                return True, f"Brightness increased by {amount}%"
            elif action.lower() == "down":
                subprocess.run(["brightnessctl", "set", f"{amount}%-"], check=True)
                return True, f"Brightness decreased by {amount}%"
            elif action.lower() == "set":
                subprocess.run(["brightnessctl", "set", f"{amount}%"], check=True)
                return True, f"Brightness set to {amount}%"
        except Exception as e:
            return False, f"Failed to adjust brightness: {str(e)}"
    
    def system_power(self, action: str) -> Tuple[bool, str]:
        """System power controls (shutdown/restart/suspend/lock)"""
        try:
            if action.lower() == "shutdown":
                subprocess.run(["systemctl", "poweroff"], check=True)
                return True, "System shutting down"
            elif action.lower() == "restart":
                subprocess.run(["systemctl", "reboot"], check=True)
                return True, "System restarting"
            elif action.lower() == "suspend":
                subprocess.run(["systemctl", "suspend"], check=True)
                return True, "System suspended"
            elif action.lower() == "lock":
                subprocess.run(["gnome-screensaver-command", "--lock"], check=True)
                return True, "Screen locked"
        except Exception as e:
            return False, f"Failed to {action}: {str(e)}"
    
    # ===============================
    # FILE & FOLDER OPERATIONS
    # ===============================
    
    def open_folder(self, folder_name: str) -> Tuple[bool, str]:
        """Open a folder by name or path"""
        folder_name = folder_name.lower().strip()
        
        # Check if it's a system path
        if folder_name in self.system_paths:
            path = self.system_paths[folder_name]
        else:
            path = folder_name
        
        try:
            if os.path.exists(path):
                subprocess.Popen(["nautilus", path])
                return True, f"Opened folder: {path}"
            else:
                return False, f"Folder not found: {path}"
        except Exception as e:
            return False, f"Failed to open folder: {str(e)}"
    
    def create_folder(self, path: str) -> Tuple[bool, str]:
        """Create a new folder"""
        try:
            os.makedirs(path, exist_ok=True)
            return True, f"Created folder: {path}"
        except Exception as e:
            return False, f"Failed to create folder: {str(e)}"
    
    def delete_file_or_folder(self, path: str) -> Tuple[bool, str]:
        """Delete a file or folder"""
        try:
            if os.path.isfile(path):
                os.remove(path)
                return True, f"Deleted file: {path}"
            elif os.path.isdir(path):
                shutil.rmtree(path)
                return True, f"Deleted folder: {path}"
            else:
                return False, f"Path not found: {path}"
        except Exception as e:
            return False, f"Failed to delete: {str(e)}"
    
    def copy_file_or_folder(self, source: str, destination: str) -> Tuple[bool, str]:
        """Copy file or folder"""
        try:
            if os.path.isfile(source):
                shutil.copy2(source, destination)
                return True, f"Copied file from {source} to {destination}"
            elif os.path.isdir(source):
                shutil.copytree(source, destination)
                return True, f"Copied folder from {source} to {destination}"
            else:
                return False, f"Source not found: {source}"
        except Exception as e:
            return False, f"Failed to copy: {str(e)}"
    
    # ===============================
    # NETWORK & CONNECTIVITY
    # ===============================
    
    def wifi_control(self, action: str, network_name: str = None) -> Tuple[bool, str]:
        """Control WiFi (on/off/connect/disconnect)"""
        try:
            if action.lower() == "on":
                subprocess.run(["nmcli", "radio", "wifi", "on"], check=True)
                return True, "WiFi turned on"
            elif action.lower() == "off":
                subprocess.run(["nmcli", "radio", "wifi", "off"], check=True)
                return True, "WiFi turned off"
            elif action.lower() == "connect" and network_name:
                subprocess.run(["nmcli", "device", "wifi", "connect", network_name], check=True)
                return True, f"Connected to {network_name}"
            elif action.lower() == "disconnect":
                subprocess.run(["nmcli", "device", "disconnect", "wlan0"], check=True)
                return True, "Disconnected from WiFi"
        except Exception as e:
            return False, f"WiFi operation failed: {str(e)}"
    
    def get_network_info(self) -> Dict[str, str]:
        """Get network information"""
        info = {}
        try:
            # Get IP address
            result = subprocess.run(["hostname", "-I"], capture_output=True, text=True)
            info["ip_address"] = result.stdout.strip().split()[0] if result.stdout.strip() else "Unknown"
            
            # Get WiFi status
            result = subprocess.run(["nmcli", "radio", "wifi"], capture_output=True, text=True)
            info["wifi_status"] = result.stdout.strip()
            
            # Get connected network
            result = subprocess.run(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"], 
                                  capture_output=True, text=True)
            for line in result.stdout.split('\n'):
                if line.startswith('yes:'):
                    info["connected_network"] = line.split(':')[1]
                    break
            else:
                info["connected_network"] = "Not connected"
                
        except Exception:
            info["error"] = "Could not retrieve network info"
        
        return info
    
    # ===============================
    # SYSTEM INFORMATION
    # ===============================
    
    def get_system_info(self) -> Dict[str, str]:
        """Get system information"""
        info = {}
        try:
            # CPU usage
            info["cpu_percent"] = f"{psutil.cpu_percent(interval=1)}%"
            
            # Memory usage
            memory = psutil.virtual_memory()
            info["memory_percent"] = f"{memory.percent}%"
            info["memory_available"] = f"{memory.available // (1024**3)} GB"
            
            # Disk usage
            disk = psutil.disk_usage('/')
            info["disk_percent"] = f"{(disk.used / disk.total) * 100:.1f}%"
            info["disk_free"] = f"{disk.free // (1024**3)} GB"
            
            # Battery (if available)
            try:
                battery = psutil.sensors_battery()
                if battery:
                    info["battery_percent"] = f"{battery.percent}%"
                    info["battery_plugged"] = "Yes" if battery.power_plugged else "No"
            except:
                info["battery_percent"] = "N/A"
            
            # Uptime
            boot_time = psutil.boot_time()
            uptime_seconds = time.time() - boot_time
            uptime_hours = uptime_seconds // 3600
            info["uptime"] = f"{uptime_hours:.1f} hours"
            
        except Exception as e:
            info["error"] = f"Could not retrieve system info: {str(e)}"
        
        return info
    
    # ===============================
    # UTILITY FUNCTIONS
    # ===============================
    
    def run_terminal_command(self, command: str) -> Tuple[bool, str]:
        """Run a terminal command and return output"""
        try:
            result = subprocess.run(command.split(), 
                                  capture_output=True, 
                                  text=True, 
                                  timeout=30)
            if result.returncode == 0:
                return True, result.stdout.strip()
            else:
                return False, result.stderr.strip()
        except subprocess.TimeoutExpired:
            return False, "Command timed out"
        except Exception as e:
            return False, f"Command failed: {str(e)}"
    
    def take_screenshot(self, filename: str = None) -> Tuple[bool, str]:
        """Take a screenshot"""
        try:
            if not filename:
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                filename = f"screenshot_{timestamp}.png"
            
            filepath = os.path.join(self.system_paths["pictures"], filename)
            subprocess.run(["gnome-screenshot", "-f", filepath], check=True)
            return True, f"Screenshot saved to {filepath}"
        except Exception as e:
            return False, f"Failed to take screenshot: {str(e)}"
    
    def get_available_applications(self) -> List[str]:
        """Get list of available applications"""
        return list(self.applications.keys())
    
    def search_files(self, query: str, directory: str = None) -> List[str]:
        """Search for files containing the query"""
        if not directory:
            directory = self.system_paths["home"]
        
        found_files = []
        try:
            for root, dirs, files in os.walk(directory):
                for file in files:
                    if query.lower() in file.lower():
                        found_files.append(os.path.join(root, file))
                        if len(found_files) >= 20:  # Limit results
                            break
                if len(found_files) >= 20:
                    break
        except Exception:
            pass
        
        return found_files

# ===============================
# CONVENIENCE FUNCTIONS
# ===============================

def create_system_controller():
    """Create and return a system controller instance"""
    return UbuntuSystemController()

# Example usage functions
def demo_usage():
    """Demonstrate how to use the system controller"""
    controller = create_system_controller()
    
    print("=== Ubuntu System Controller Demo ===")
    
    # Open application
    success, message = controller.open_application("firefox")
    print(f"Open Firefox: {message}")
    
    # Get system info
    info = controller.get_system_info()
    print(f"CPU Usage: {info.get('cpu_percent', 'N/A')}")
    print(f"Memory Usage: {info.get('memory_percent', 'N/A')}")
    
    # List available apps
    apps = controller.get_available_applications()
    print(f"Available apps: {apps[:5]}...")  # Show first 5
    
    # Volume control
    success, message = controller.adjust_volume("up", 5)
    print(f"Volume control: {message}")

if __name__ == "__main__":
    demo_usage()