# To-Do List & Wallpaper

A simple desktop app that keeps track of your pending and completed tasks in a file on your computer and turns your To-Do list into a clean desktop wallpaper.

## What You Can Do
- **Manage tasks:** Add, edit, complete, revert, or delete active and completed tasks.
- **Track long-term tasks:** Click the calendar button to pick an exact date, a partial date (Month & Year, Quarter & Year, or Year), or `TBD`. Long-term tasks are automatically sorted by date, and moving one to Active (and even completing it) keeps its original date saved in the JSON file so you can revert it back (`Completed → Active → Long-Term`) anytime.
- **Keep everything saved:** Your active, completed, and long-term tasks along with screen size settings are saved automatically in a `.json` file you choose.
- **Set your wallpaper size:** Enter **Width**, **Height**, and **Unit** (`pixels`, `inches`, `cm`, `mm`, or `ratio`).
- **Remember your choices:** The app remembers the last task file you picked and the last folder where you saved your wallpaper image.
- **Export & apply:** Click **Export & Set Wallpaper** to set your Windows desktop background (the temporary image is deleted automatically afterwards unless **Keep image** is checked).

## How to Run the App
1. Make sure **Python** is installed on your computer.
2. Open a terminal (PowerShell or Command Prompt) in this folder (`D:\To-Do-List`).
3. Run the app normally:
   ```powershell
   py app.py
   ```
4. If you want to test with past dates enabled, run:
   ```powershell
   py app.py --isTesting=true
   ```

## How to Make the `.exe` File
1. Make sure **Python** is installed on your computer.
2. Open a terminal (PowerShell or Command Prompt) in this folder (`D:\To-Do-List`).
3. Install the required packages (you only need to do this once):
   ```powershell
   py -m pip install pillow pywebview pyinstaller
   ```
4. If `ToDo.exe` is currently open, close it first.
5. Run this command to create the `.exe`:
   ```powershell
   py -m PyInstaller --noconfirm --onefile --windowed --icon images\app_icon.ico --name "ToDo" app.py
   ```
6. When it finishes, your standalone app will be ready at:
   ```text
   dist\ToDo.exe
   ```
