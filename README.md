# Pure Badminton Career Editor & Real-Time Trainer

A hybrid offline Save Game Editor and Real-Time Memory Trainer for the career mode of **Pure Badminton** (a Unity-based offline badminton game on Steam). 

This tool is designed to let you customize your player stats, appearance, ranking, points, and energy. It supports editing offline save files directly, as well as hacking character statistics in real-time while the game is running, without needing to restart the game.

![App Header](https://img.shields.io/badge/Pure_Badminton-Trainer_%26_Editor-blueviolet?style=for-the-badge&logo=steam)
![OS Support](https://img.shields.io/badge/Platform-Windows_10_/_11-blue?style=for-the-badge&logo=windows)
![Python Version](https://img.shields.io/badge/Python-3.13+-yellow?style=for-the-badge&logo=python)

---

## ⚡ Key Features

* **Real-Time Memory Trainer (RAM Injector):**
  * Auto-detects the running game process (`Pure Badminton.exe`).
  * Utilizes high-performance memory scanning (AOB Scan) to locate active character statistics in RAM.
  * Allows you to apply modified stats **instantly** without reloading or closing the game.
  * *Requires running the editor as Administrator to allow Windows process memory access.*
* **Comprehensive Save File Editor:**
  * Auto-detects Steam save files on your system.
  * Modifies player statistics: **Defense, Power, Precision, Speed, and Stamina** (0 - 100).
  * Modifies career summary: **Points, World Rank, Energy, and Progression/Growth Rate**.
  * Modifies player profile: **Name, Height, Handedness, Gender, and Country** (117 countries supported).
  * Modifies appearance and outfit: **Haircut, Beard type, Hair/Beard/Eye/Skin colors, Tops, Bottoms, Shoes, Rackets, Grip, and String colors** (includes an integrated hex color picker!).
* **Automatic Backup Protection:**
  * Automatically creates time-stamped backups in a hidden `.editor_backups/` folder every time you save, ensuring you never lose your progress.
  * Features a **Restore** button to immediately revert to your original save file.
* **Modern & Responsive Dark UI:**
  * Custom dark-themed Tkinter GUI built with smooth animated sliders, color pickers, quick presets (Max All 99, Speed Build, Power Build), and a live connection status lamp.
  * Extremely lightweight (~11 MB standalone EXE) with zero external heavy DLL dependencies.

---

## 🎮 How to Use

### Option A: Real-Time Trainer Mode (Modify Stats Instantly While Playing)

1. **Launch the Game:** Open *Pure Badminton* on Steam, enter **Career Mode**, and load your character's career menu.
2. **Launch the Trainer as Admin:**
   * Right-click `PureBadmintonEditor.exe`.
   * Select **"Run as Administrator"** *(Windows requires Admin privileges to read/write memory of other processes).*
3. **Select Your Save File:** In the tool's toolbar, select your player's save file.
4. **Trainer Connection:** The top-right indicator lamp will automatically turn green: `🟢 Game Running (Real-Time Trainer Active)`. The tool will automatically locate your character in the game's RAM.
5. **Modify and Apply:** Adjust the sliders (e.g. set them all to 99) and click **"⚡ Hack Trực Tiếp vào RAM"** (or *Apply to Live Game*).
6. **Enjoy!** Switch back to your game — your stats are now instantly modified!

---

### Option B: Offline Save Editor Mode (Modify Save Files Directly)

1. Keep the game **closed**.
2. Launch `PureBadmintonEditor.exe` (no Admin privileges required for offline mode).
3. Select your save file from the drop-down menu (or click **📂 Tải File Save** to select one manually).
4. Modify any stats, career summary info, appearance, or equipment.
5. Click **💾 Lưu Savefile** (or *Save Savefile*).
6. Launch the game and load your career to see your updated character!

---

## 🛠 Technical Details (For Developers)

* **Game Engine:** Unity (Mono runtime, x64 architecture).
* **Save File Format:** A 256-byte header containing metadata (including a magic string `PB` and character name), followed by GZip-compressed JSON data.
* **Memory Management:** Written in pure Python using `ctypes` to invoke Windows APIs (`OpenProcess`, `VirtualQueryEx`, `ReadProcessMemory`, `WriteProcessMemory`).
* **Memory Scan Pattern:** The C# class `CharacterStats` contains consecutive 32-bit floats (`Single`) for:
  `[float defense][float power][float precision][float speed][float stamina]` (20 bytes total).
  The tool converts the loaded save file's stats into this float signature and performs a high-speed memory page-by-page scan using Python's native binary search, which locates the player in RAM in under 0.5 seconds.
* **Non-Moving Garbage Collector:** The game uses Mono's Boehm garbage collector, meaning objects are not relocated in memory. Once mapped, the character address remains perfectly stable for the entire game session!

---

## 🚀 Building from Source

If you want to compile the standalone executable yourself, make sure you have Python 3.13+ installed, then follow these steps:

1. Clone this repository to your local machine:
   ```bash
   git clone https://github.com/yourusername/PureBadmintonEditor.git
   cd PureBadmintonEditor
   ```
2. Install PyInstaller:
   ```bash
   pip install pyinstaller
   ```
3. Compile using the provided `.spec` file:
   ```bash
   pyinstaller --noconfirm PureBadmintonEditor.spec
   ```
4. The standalone executable will be generated inside the `dist/` folder.

---

## ⚖ Disclaimer

This tool is created for **personal, offline educational use only**. *Pure Badminton* is an offline single-player game, so using this tool does not affect other players or compromise fair play. No multiplayer servers are harmed, and no network policies are breached. Please use it responsibly to enhance your offline gameplay experience.

---

## 💖 Contributing

Feel free to fork this project, report bugs, or submit pull requests to add new features (e.g. modifying other player characters, unlocking tournaments, etc.)!
