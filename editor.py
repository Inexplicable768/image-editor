import tkinter as tk
import sys, os
from tkinter import PhotoImage, filedialog, messagebox, colorchooser
from tkinter.simpledialog import askstring
from PIL import Image, ImageTk, ImageGrab

# we need to make sure it can actually figure out where the damn window is
if sys.platform.lower() == "win32":
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)  # or (2) for per-monitor DPI awareness
    except Exception as error:
        print(error)

# Constants
S_WIDTH = 800
S_HEIGHT = 600
FAVICON = "Assets/Images/icon.png"
IMGPATH = "Assets/Images"
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
Y_OFF = 10

# Utility variables
currentPhoto = None
currentTool = None
canvas_widget = None  
selected_font = None
last_x, last_y = 0,0
myColor, myWidth = "black", 5
isDrawing = False
textboxs = []
crop_start_x, crop_start_y = 0, 0
crop_rect = None
img_offset_x, img_offset_y = 0, 0
pan_start_x, pan_start_y = 0, 0
font_size = 14
undo_stack = []
redo_stack = []

# classes

class Menubar(tk.Frame):
    def __init__(self):
        super().__init__()
        self.initUI(["File", "Edit"])
        self.tabs = []
    def initUI(self, catagories: list):
        menubar = tk.Menu(self.master)
        fileMenu = tk.Menu(menubar)
        menubar.add_cascade(label="File", menu=fileMenu)
        menubar.add_cascade(label="Edit", menu=fileMenu)
    def onExit(self):
        return 


class Photo:
    def __init__(self, path):
        self.name = path
        self.image = Image.open(self.name)
        self.dimensions = self.image.size

    def get_width(self):
        return self.image.width

    def get_height(self):
        return self.image.height

    def draw(self, canvas, scale_percent=100):
        canvas.delete("all")  
        img_w, img_h = self.image.size
        scale = scale_percent / 100.0
        new_size = (int(img_w * scale), int(img_h * scale))
        resized = self.image.resize(new_size)
        tk_image = ImageTk.PhotoImage(resized)
        x = (canvas.winfo_width() - new_size[0]) // 2
        y = (canvas.winfo_height() - new_size[1]) // 2
        canvas.create_image(x, y, anchor="nw", image=tk_image)
        canvas.image = tk_image  # Prevent garbage collection

# functions and stuff

def get_canvas_image(root: tk.Tk, canvas: tk.Canvas):
    root.update_idletasks()
    root.update()

    x = canvas.winfo_rootx()
    y = canvas.winfo_rooty()
    x1 = x + canvas.winfo_width()
    y1 = y + canvas.winfo_height()

    try:
        img = ImageGrab.grab(bbox=(x, y, x1, y1))
        img.save("canvas_grab.png")
        print("Saved canvas as canvas_grab.png")
    except Exception as e:
        print(f"Failed to grab canvas image: {e}")

def crop_start(event):
    global crop_start_x, crop_start_y, crop_rect
    crop_start_x, crop_start_y = event.x, event.y
    crop_rect = canvas_widget.create_rectangle(event.x, event.y, event.x, event.y, outline="red", dash=(2, 2))

def draw_crop_rect(event):
    global crop_rect
    canvas_widget.coords(crop_rect, crop_start_x, crop_start_y, event.x, event.y)

def crop_finish(event):
    global currentPhoto, crop_start_x, crop_start_y, crop_rect, currentTool
    end_x, end_y = event.x, event.y

    # Convert canvas coords to image coords
    canvas_coords = canvas_widget.bbox(crop_rect)
    canvas_widget.delete(crop_rect)

    if not currentPhoto:
        return

    # Calculate crop region relative to displayed image
    img = currentPhoto.image
    img_w, img_h = img.size
    canvas_w, canvas_h = canvas_widget.winfo_width(), canvas_widget.winfo_height()

    scale = min(S_WIDTH / img_w, (S_HEIGHT - 50) / img_h) / 2
    disp_w, disp_h = int(img_w * scale), int(img_h * scale)
    offset_x = (canvas_w - disp_w) // 2
    offset_y = (canvas_h - disp_h) // 2

    # Adjust for display offset
    x1 = max(canvas_coords[0] - offset_x, 0)
    y1 = max(canvas_coords[1] - offset_y, 0)
    x2 = max(canvas_coords[2] - offset_x, 0)
    y2 = max(canvas_coords[3] - offset_y, 0)

    # Map canvas crop to image coordinates from calculated info
    crop_box = (int(x1 / scale), int(y1 / scale), int(x2 / scale), int(y2 / scale))

    # Crop and update on canvas
    cropped_img = img.crop(crop_box)
    currentPhoto.image = cropped_img
    currentPhoto.dimensions = cropped_img.size
    currentPhoto.draw(canvas_widget)
    currentTool = None

def place_textbox(event, canvas):
    global font_size, selected_font, textboxs

    tb = tk.Text(canvas, wrap="word", font=(selected_font.get(), font_size), height=1, fg=myColor)
    tb.place(x=event.x, y=event.y, width=150, height=font_size + 10)
    tb.bind("<Button-3>", lambda e, t=tb: remove_textbox(t))
    tb.bind("<Return>", lambda e, t=tb: place_text(t, canvas))

    textboxs.append(tb)
def remove_textbox(tb):
    if tb in textboxs:
        textboxs.remove(tb)
        tb.destroy()
def place_text(tb: tk.Text, canvas: tk.Canvas):
    text = tb.get("1.0", "end-1c")  # Get text from Text widget
    if not text.strip(): # if blank
        tb.destroy()
        return "break"
    x, y = tb.winfo_x(), tb.winfo_y()
    canvas.create_text(x, y, anchor="nw", text=text, font=(selected_font.get(), font_size), fill=myColor)
    if tb in textboxs:
        textboxs.remove(tb)
    tb.destroy()

    return "break"  
def load_image(image_path, canvas):
    global currentPhoto
    currentPhoto = Photo(image_path)
    currentPhoto.draw(canvas)

def open_image(canvas):
    global currentPhoto
    file_path = filedialog.askopenfilename(
        title="Open Image File",
        filetypes=[("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp")]
    )
    if file_path:
        currentPhoto = file_path
        load_image(file_path, canvas)

def select_tool(tool: str):
    global currentTool
    currentTool = tool.lower().strip()
    if currentTool == "pen":
        canvas_widget.bind("<Button-1>", startReg)
        canvas_widget.bind("<ButtonRelease-1>", stopReg)
        canvas_widget.bind("<B1-Motion>", lambda event, arg=canvas_widget: regBrush(event, canvas_widget))
    elif currentTool == "text":
        canvas_widget.bind("<Button-1>", lambda event, arg=canvas_widget: place_textbox(event, canvas_widget))
    elif tool == "crop":
            canvas_widget.bind("<Button-1>", crop_start)
            canvas_widget.bind("<B1-Motion>", draw_crop_rect)
            canvas_widget.bind("<ButtonRelease-1>", crop_finish)
def clear(board):
    board.delete("all")
    load_image(currentPhoto, board)

def regBrush(event, board):
    global last_x, last_y
    global myWidth
    if isDrawing:
        x=event.x
        y=event.y
        board.create_line((last_x, last_y, x, y), fill=myColor, width=myWidth)
        last_x, last_y = x, y
def line(board):
    global myWidth, myColor, req, x, y
    board.create_line((x[0],y[0],x[1],y[1]), fill=myColor, width=myWidth)
def startReg(event):
    global isDrawing
    isDrawing = True
    global last_x, last_y
    last_x, last_y = event.x, event.y
def stopReg(event):
    global isDrawing
    isDrawing = False
def startPix():
    pass
def pixel_brush():
    pass
def crop_image():
    pass
def pick_color(label):
    global myColor
    color = colorchooser.askcolor(title="Choose a color")
    if color[1]:  # If a color is selected
        label.config(text=f"Color: {color[1]}", bg=color[1])
        myColor = color[1]
def tryexit():
    if not currentPhoto is None:
         messagebox.askquestion("Warning", "Progress not saved? Exit anyway Y/N")
         if messagebox:
             sys.exit(0)
         return
    sys.exit(0)
def save_image(root, canvas: tk.Canvas):
    get_canvas_image(root, canvas)
def main():
    global canvas_widget, selected_font, currentTool
    window = tk.Tk()
    window.title("Image Editor Application")
    window.geometry(f"{S_WIDTH}x{S_HEIGHT}")
    window.resizable(False, False)

    try:
        icon = PhotoImage(file=FAVICON)
        window.iconphoto(False, icon)
    except:
        pass  # error dont matter

    def on_scale_change(value):
        if currentPhoto:
            try:
                currentPhoto.draw(canvas_widget, int(value))
            except Exception as e:
                print("Error scaling image:", e)
    def select_font_size(*args):
        global font_size 
        font_size = int(selected_fontsz.get())
    
    # Toolbar
    toolbar = tk.Frame(window, bd=1, relief=tk.RAISED, bg="lightgrey", width=S_WIDTH, height=50)
    toolbar.place(x=0, y=0)
    buttons = [tk.Button(toolbar, text="Text", command=lambda:select_tool("text")), tk.Button(toolbar, text="Bold"), tk.Button(toolbar, text="Pen", command=lambda:select_tool("pen"))]
    positions = [(0, 0), (40, 0), (310, 0)]
    for i, button in enumerate(buttons):
        button.place(x=positions[i][0] + 5, y=positions[i][1] + Y_OFF)
    scalebar = tk.Scale(
    toolbar, from_=10, to=400, orient="horizontal", width=140,
    tickinterval=10, resolution=10, command=on_scale_change
)
    scalebar.set(100)  
    scalebar.place(x=S_WIDTH - 140, y=5, height=40)
    selected_font = tk.StringVar()
    selected_font.set("Arial")
    selected_fontsz = tk.StringVar()
    selected_fontsz.set("14")
    selected_fontsz.trace_add("write", select_font_size)

    options = ["Times New Roman", "Calibri", "Comic Sans", "IMPACT"]
    fontsz = [2,5, 10, 14, 16, 18, 20, 24, 30, 40, 50, 60, 70, 100, 120]
    dropdown = tk.OptionMenu(window, selected_font, *options)
    dropdown.place(x=150, y=8, width=150)
    dropdown = tk.OptionMenu(window, selected_fontsz, *fontsz)
    
    dropdown.place(x=90, y=8, width=80)
    # color picker
    label = tk.Label(text="Black")
    label.place(x=394, y=15)
    tk.Button(toolbar, text="Color", command=lambda:pick_color(label)).place(x=350, y=10)
    tk.Button(toolbar, text="Crop", command=lambda: select_tool("crop")).place(x=480, y=10)
    tk.Button(toolbar, text="Pan", command=lambda: select_tool("pan")).place(x=430, y=10)

    # Canvas 
    canvas_widget = tk.Canvas(window, bg="white", width=S_WIDTH - 100, height=500 - 50)
    canvas_widget.place(x=50, y=50)
    # Menubar
    menubar = tk.Menu(window)
    file_menu = tk.Menu(menubar, tearoff=0)
    edit_menu = tk.Menu(menubar, tearoff=0)
    img_menu = tk.Menu(menubar, tearoff=0)
    prop_menu = tk.Menu(menubar, tearoff=0)
    about_menu = tk.Menu(menubar, tearoff=0)
    exit_menu = tk.Menu(menubar, tearoff=0)

    file_menu.add_command(label="Open", command=lambda: open_image(canvas_widget))
    file_menu.add_command(label="Close", command=lambda: open_image(canvas_widget))
    file_menu.add_command(label="Save Edits", command=lambda: open_image(canvas_widget))
    file_menu.add_command(label="Save New", command=lambda: save_image(window, canvas_widget))
    file_menu.add_command(label="Discard Edits", command=lambda: clear(canvas_widget))
    file_menu.add_command(label="Exit", command=lambda: tryexit())
    edit_menu.add_command(label="Delete All")
    edit_menu.add_command(label="Undo")
    edit_menu.add_command(label="Redo")
    edit_menu.add_command(label="Copy")
    edit_menu.add_command(label="Paste")
    img_menu.add_command(label="Dimensions")
    img_menu.add_command(label="Brightness")
    img_menu.add_command(label="Saturation")
    img_menu.add_command(label="Invert")
    img_menu.add_command(label="Blur")
    img_menu.add_command(label="Swirl")
    img_menu.add_command(label="Sheer")
    img_menu.add_command(label="Deepfry")
    img_menu.add_command(label="Sharpen")



    menubar.add_cascade(label="File", menu=file_menu)
    menubar.add_cascade(label="Edit", menu=edit_menu)
    menubar.add_cascade(label="Image", menu=img_menu)
    menubar.add_cascade(label="Properties", menu=prop_menu)
    menubar.add_cascade(label="About", menu=about_menu)
    menubar.add_cascade(label="Exit", menu=exit_menu)

    window.config(menu=menubar)

    window.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        raise Exception("App failed to initialize :( ") from e
