"""One primary-display frame per authenticated request. No filesystem output."""
from io import BytesIO

def encode(image, cursor=None):
    from PIL import Image, ImageDraw
    w,h = image.size
    image.thumbnail((1280,900),Image.Resampling.BILINEAR)
    if cursor:
        x,y = round(cursor[0]*image.width/w),round(cursor[1]*image.height/h)
        draw = ImageDraw.Draw(image)
        draw.ellipse((x-7,y-7,x+7,y+7), fill='#80efd1',outline='black',width=2)
    buf = BytesIO()
    image.convert('RGB').save(buf,'JPEG',quality=72)
    return buf.getvalue()

def capture():
    import ctypes
    from ctypes.wintypes import POINT
    from PIL import ImageGrab
    pos = POINT()
    image = ImageGrab.grab()
    cursor = (pos.x,pos.y) if ctypes.windll.user32.GetCursorPos(ctypes.byref(pos)) else None
    return encode(image,cursor)
