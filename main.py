import os
import ctypes
import random
import time
import threading
import json
from PIL import Image, ImageTk, ImageEnhance, ImageDraw
import customtkinter as ctk
from tkinter import filedialog
import datetime

# --- Configuration & Setup ---
SETTINGS_FILE = "settings.json"
PREVIEW_SIZE = (380, 240)

# --- Wallpaper Setter (Windows only) ---
def set_wallpaper(path):
    """Sets the wallpaper using the Windows API."""
    try:
        # SPI_SETDESKWALLPAPER = 20, SPIF_UPDATEINIFILE = 1, SPIF_SENDCHANGE = 2
        ctypes.windll.user32.SystemParametersInfoW(20, 0, path, 3) 
    except AttributeError:
        # Placeholder for non-Windows or ctypes error
        pass 

# --- App Class ---
class WallpaperCyclerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Auto Wallpaper Cycler Pro: Ultimate Edition 💎")
        self.geometry("900x650")
        self.minsize(800, 550)
        
        # Sleek, professional dark theme
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue") 

        # State Variables
        self.settings = self.load_settings()
        self.folder_path = self.settings.get("folder_path", "")
        self.running = False
        self.interval = self.settings.get("interval", 60)
        self.transition_type = self.settings.get("transition", "Smooth Fade")
        self.image_list = []
        self.current_preview_image = None
        
        # Thread safety variables
        self.log_messages = []
        self.log_lock = threading.Lock()
        
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

        # UI Setup
        self.create_ui()
        self.update_image_list()
        self.load_initial_preview()
        
        self.log("App Initialized. Ready to rock! 🚀")

    # ------------------ UI Creation ------------------
    def create_ui(self):
        
        # Header Frame
        header_frame = ctk.CTkFrame(self, fg_color="#1e1e1e", height=50)
        header_frame.pack(fill="x", pady=(0, 10))
        title = ctk.CTkLabel(header_frame, text="Ultimate Wallpaper Cycler", 
                             font=("Segoe UI", 30, "bold"), text_color="#3B8EDC")
        title.pack(side="left", padx=20, pady=10)
        
        # Tab View for Organization
        self.tab_view = ctk.CTkTabview(self, segmented_button_fg_color="#3B8EDC", 
                                       segmented_button_selected_color="#1E90FF", 
                                       segmented_button_selected_hover_color="#3B8EDC")
        self.tab_view.pack(fill="both", expand=True, padx=20, pady=10)

        # Tabs
        self.tab_settings = self.tab_view.add("⚙️ Settings")
        self.tab_preview = self.tab_view.add("🖼️ Live Preview")
        self.tab_log = self.tab_view.add("📜 Activity Log")

        self.setup_settings_tab()
        self.setup_preview_tab()
        self.setup_log_tab()
        
        # Footer
        self.status_label = ctk.CTkLabel(self, text="Status: Idle", text_color="#A9A9A9", font=("Segoe UI", 12))
        self.status_label.pack(side="bottom", pady=5)
        
        self.mode_btn = ctk.CTkSwitch(self, text="Light/Dark Mode", command=self.toggle_mode, font=("Segoe UI", 12))
        self.mode_btn.pack(side="bottom", pady=5)


    def setup_settings_tab(self):
        tab = self.tab_settings
        tab.grid_columnconfigure(0, weight=1)
        
        # --- Section 1: Folder Selection ---
        folder_frame = ctk.CTkFrame(tab, corner_radius=10, fg_color="#2b2b2b")
        folder_frame.pack(fill="x", padx=20, pady=15)
        ctk.CTkLabel(folder_frame, text="1. Select Wallpaper Folder", font=("Segoe UI", 18, "bold"), text_color="#FFFFFF").pack(anchor="w", padx=15, pady=(10, 5))
        
        self.folder_btn = ctk.CTkButton(folder_frame, text="📁 Choose Directory", command=self.select_folder, 
                                        fg_color="#1E90FF", hover_color="#3B8EDC")
        self.folder_btn.pack(side="left", padx=(15, 10), pady=10)

        folder_name = os.path.basename(self.folder_path) if self.folder_path else "No folder selected"
        self.folder_label = ctk.CTkLabel(folder_frame, text=f"Path: {folder_name}", wraplength=400, text_color="#A9A9A9")
        self.folder_label.pack(side="left", fill="x", expand=True, padx=10, pady=10)

        # --- Section 2: Timer & Transition ---
        controls_frame = ctk.CTkFrame(tab, corner_radius=10, fg_color="#2b2b2b")
        controls_frame.pack(fill="x", padx=20, pady=15)
        
        # Timer (Left)
        timer_frame = ctk.CTkFrame(controls_frame, fg_color="transparent")
        timer_frame.pack(side="left", fill="x", expand=True, padx=20, pady=10)
        ctk.CTkLabel(timer_frame, text="2. Change Interval", font=("Segoe UI", 18, "bold")).pack(pady=(0, 5))
        
        self.timer_slider = ctk.CTkSlider(timer_frame, from_=10, to=300, number_of_steps=290,
                                          command=self.update_interval, button_color="#1E90FF")
        self.timer_slider.set(self.interval)
        self.timer_slider.pack(padx=10, fill="x")
        self.timer_label = ctk.CTkLabel(timer_frame, text=f"Current: {self.interval} seconds", text_color="#A9A9A9")
        self.timer_label.pack(pady=(5, 0))

        # Transition (Right)
        transition_frame = ctk.CTkFrame(controls_frame, fg_color="transparent")
        transition_frame.pack(side="right", fill="x", expand=True, padx=20, pady=10)
        ctk.CTkLabel(transition_frame, text="3. Preview Transition", font=("Segoe UI", 18, "bold")).pack(pady=(0, 5))
        
        self.transition_menu = ctk.CTkSegmentedButton(transition_frame,
                                                      values=["Smooth Fade", "Slide Left (Sim)", "Zoom In (Sim)"],
                                                      command=self.update_transition,
                                                      selected_color="#1E90FF", selected_hover_color="#3B8EDC")
        self.transition_menu.set(self.transition_type)
        self.transition_menu.pack(pady=5, fill="x", padx=10)
        ctk.CTkLabel(transition_frame, text="The desktop change is instantaneous.", text_color="#E0E0E0").pack(pady=(5, 0))

        # --- Section 3: Start/Stop ---
        start_frame = ctk.CTkFrame(tab, corner_radius=10, fg_color="#2b2b2b")
        start_frame.pack(fill="x", padx=20, pady=20)
        
        self.start_btn = ctk.CTkButton(start_frame, text="▶ START CYCLER", command=self.toggle_cycle,
                                       font=("Segoe UI", 24, "bold"), height=60, 
                                       fg_color="#1A936F", hover_color="#20B2AA")
        self.start_btn.pack(pady=20, padx=20, fill="x")


    def setup_preview_tab(self):
        tab = self.tab_preview
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(0, weight=1)
        
        preview_container = ctk.CTkFrame(tab, fg_color="#1e1e1e", corner_radius=10)
        preview_container.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        preview_container.grid_columnconfigure(0, weight=1)
        preview_container.grid_rowconfigure(1, weight=1)
        
        ctk.CTkLabel(preview_container, text="Desktop Wallpaper Simulation", 
                     font=("Segoe UI", 20, "bold"), text_color="#1E90FF").grid(row=0, column=0, pady=(15, 5))

        # Placeholder for preview image
        self.preview_label = ctk.CTkLabel(preview_container, 
                                          text="Select a folder and start the cycler.", 
                                          width=PREVIEW_SIZE[0], height=PREVIEW_SIZE[1], 
                                          corner_radius=10, 
                                          fg_color="#3b3b3b", text_color="#E0E0E0")
        self.preview_label.grid(row=1, column=0, padx=20, pady=(5, 20), sticky="") # Center the preview

    
    def setup_log_tab(self):
        tab = self.tab_log
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(0, weight=1)
        
        # Textbox for logs
        self.log_textbox = ctk.CTkTextbox(tab, corner_radius=10, fg_color="#2b2b2b", text_color="#A9A9A9", font=("Courier New", 12))
        self.log_textbox.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.log_textbox.insert("end", "--- System Log ---")
        self.log_textbox.configure(state="disabled") # Read-only
        
        
    # ------------------ Logic & Core Functions ------------------
    
    def log(self, message):
        """Thread-safe logging to the UI and console."""
        timestamp = datetime.datetime.now().strftime("[%H:%M:%S]")
        log_entry = f"{timestamp} {message}"
        
        with self.log_lock:
            self.log_messages.append(log_entry)
            if len(self.log_messages) > 100: # Keep log length manageable
                self.log_messages.pop(0)

        # Use self.after for thread-safe UI update
        self.after(0, self.update_log_ui, log_entry)
        print(log_entry)

    def update_log_ui(self, log_entry):
        """Updates the log textbox in the main thread."""
        try:
            self.log_textbox.configure(state="normal")
            self.log_textbox.insert("end", "\n" + log_entry)
            self.log_textbox.see("end")
            self.log_textbox.configure(state="disabled")
        except Exception:
            pass # Ignore errors if the app is closing

    def update_image_list(self):
        """Refreshes the internal list of images."""
        if not self.folder_path or not os.path.exists(self.folder_path):
            self.image_list = []
            return
            
        self.image_list = [f for f in os.listdir(self.folder_path)
                           if f.lower().endswith((".jpg", ".jpeg", ".png", ".bmp"))]
        self.log(f"Found {len(self.image_list)} images in folder.")
        
    def select_folder(self):
        path = filedialog.askdirectory()
        if path:
            self.folder_path = path
            self.folder_label.configure(text=f"Path: {os.path.basename(path)}")
            self.update_image_list()
            self.load_initial_preview()
            self.save_settings()
            self.log(f"Folder set to: {self.folder_path}")

    def load_initial_preview(self):
        """Loads a random image for startup preview."""
        if not self.image_list:
            self.preview_label.configure(text="No Images Found in folder.", image=None)
            return

        img_name = random.choice(self.image_list)
        img_path = os.path.join(self.folder_path, img_name)
        
        try:
            img = Image.open(img_path).convert("RGB")
            img.thumbnail(PREVIEW_SIZE)
            self.show_preview(img)
            self.log("Initial preview loaded.")
        except Exception as e:
            self.log(f"Error loading initial preview: {e}")
            self.preview_label.configure(text="Preview Error", image=None)


    def update_interval(self, value):
        self.interval = int(float(value))
        self.timer_label.configure(text=f"Current: {self.interval} seconds")
        self.save_settings()

    def update_transition(self, choice):
        self.transition_type = choice
        self.save_settings()
        self.log(f"Preview transition set to: {choice}")
        
    def toggle_mode(self):
        mode = ctk.get_appearance_mode()
        new_mode = "light" if mode == "dark" else "dark"
        ctk.set_appearance_mode(new_mode)
        self.log(f"App mode changed to {new_mode.capitalize()}")


    def toggle_cycle(self):
        if not self.folder_path or not self.image_list:
            self.log("ERROR: Select a valid folder with images before starting!")
            self.status_label.configure(text="Status: ERROR - Invalid folder!", text_color="#FF4500")
            return

        self.running = not self.running
        if self.running:
            self.start_btn.configure(text="⏹ STOP CYCLER", fg_color="#b71c1c", hover_color="#E53935")
            self.status_label.configure(text="Status: Running", text_color="#1A936F")
            self.log("Wallpaper cycler started.")
            threading.Thread(target=self.cycle_wallpapers, daemon=True).start()
        else:
            self.start_btn.configure(text="▶ START CYCLER", fg_color="#1A936F", hover_color="#20B2AA")
            self.status_label.configure(text="Status: Paused", text_color="#FFD700")
            self.log("Wallpaper cycler stopped.")

    def cycle_wallpapers(self):
        while self.running:
            try:
                self.update_image_list() 
                if not self.image_list:
                    self.log("ERROR: Image list is empty. Stopping cycle.")
                    self.running = False
                    self.after(0, self.toggle_cycle) # Reset button state
                    return

                img_name = random.choice(self.image_list)
                img_path = os.path.join(self.folder_path, img_name)
                
                if not os.path.exists(img_path):
                    self.log(f"Image not found: {img_name}. Skipping.")
                    continue 

                self.log(f"Changing to: {img_name}")
                self.status_label.configure(text=f"Status: Cycling ({img_name})", text_color="#3B8EDC")
                
                # 1. Elegant transition simulation (Main thread update via self.after)
                self.after(0, lambda p=img_path: self.transition_preview(p)) 
                
                # 2. Set the actual desktop wallpaper (instantaneous change)
                set_wallpaper(img_path)
                
                # 3. Wait for the interval
                time.sleep(self.interval)

            except Exception as e:
                self.log(f"FATAL ERROR during cycle: {e}")
                time.sleep(10) # Wait longer on error

    # ------------------ Transition Simulation ------------------
    
    def get_thumbnail(self, image_path, size=PREVIEW_SIZE):
        """Helper to safely open and resize an image."""
        try:
            img = Image.open(image_path).convert("RGB")
            img.thumbnail(size)
            return img
        except Exception:
            placeholder = Image.new('RGB', size, color = '#696969')
            d = ImageDraw.Draw(placeholder)
            d.text((10,10), "LOAD ERROR", fill=(255,0,0))
            return placeholder

    def transition_preview(self, image_path):
        """Handles the animation logic in the main thread."""
        new_img = self.get_thumbnail(image_path)
        
        # --- Smooth Fade ---
        if self.transition_type == "Smooth Fade":
            # Fade from black to the new image
            for alpha in range(0, 256, 30): # 8-9 steps
                opacity = alpha / 255.0
                # Use self.after to ensure thread safety
                self.after(0, lambda o=opacity: self.fade_frame(new_img, o))
                time.sleep(0.04) # Control speed
                
        # --- Slide Left (Sim) ---
        elif self.transition_type == "Slide Left (Sim)":
            w, h = new_img.size
            for offset in range(0, w + 1, w // 8):
                if offset > w: offset = w # Ensure it finishes
                
                # Create a sliding effect image
                current_img = Image.new('RGB', (w, h), color = 'black')
                # Paste the new image, shifting it in from the right
                current_img.paste(new_img, (w - offset, 0)) 
                
                self.after(0, lambda img=current_img: self.show_preview(img))
                time.sleep(0.05)
                
        # Ensure final image is set
        self.after(0, lambda: self.show_preview(new_img))


    def fade_frame(self, new_img, opacity):
        """Performs the fade animation frame by frame."""
        # Use a black background for a clean fade-in
        black = Image.new('RGB', new_img.size, color = 'black')
        blended = Image.blend(black, new_img, opacity)
        self.show_preview(blended)


    def show_preview(self, pil_image):
        """The only function that should directly update the Tkinter label."""
        tk_img = ImageTk.PhotoImage(pil_image)
        self.preview_label.configure(image=tk_img, text="")
        self.preview_label.image = tk_img 
        self.current_preview_image = pil_image
        self.update_idletasks() # Force UI update immediately

    # ------------------ Settings persistence & Exit ------------------
    
    def on_closing(self):
        """Stops the cycle thread and destroys the window on exit."""
        self.running = False
        self.log("Shutting down...")
        self.save_settings() 
        self.destroy()

    def save_settings(self):
        data = {
            "folder_path": self.folder_path,
            "interval": self.interval,
            "transition": self.transition_type
        }
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump(data, f, indent=4)
        except Exception:
            pass

    def load_settings(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                self.log("Warning: settings.json corrupted. Using defaults.")
        return {}

# --- Run App ---
if __name__ == "__main__":
    app = WallpaperCyclerApp()
    app.mainloop()