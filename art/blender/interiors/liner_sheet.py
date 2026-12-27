"""Shared pixel rectangles, measured from the top left of the liner sheet."""

SIZE = 2048
RECT = {
    "roof": (5, 5, 1540, 543),
    "end": (1555, 5, 488, 444),
    "rack": (5, 558, 2038, 88),
    "wall": (5, 656, 1980, 474),
    "frame": (1995, 656, 48, 474),
    "door": (5, 1140, 1520, 260),
    "nose end": (1535, 1140, 281, 260),
    "shoe": (1826, 1140, 217, 110),
    "retainer": (1826, 1260, 190, 128),
    "guard": (953, 1996, 572, 47),
    "nose door": (1535, 1410, 508, 134),
    "well door": (5, 1410, 938, 134),
    "main wall": (5, 1554, 938, 260),
    "main roof": (5, 1824, 938, 219),
    "nose wall": (953, 1410, 572, 281),
    "nose roof": (953, 1701, 572, 285),
    "main end": (1535, 1554, 248, 322),
    "main aft": (1793, 1554, 250, 322),
    "inner wall": (1535, 1886, 508, 157),
}
SWATCHES = ("edge", "black", "brass", "silver", "green", "steel", "rim", "rib", "inset")
for i, name in enumerate(SWATCHES):
    RECT[name] = (1555+i*46, 485, 34, 34)


def uv(key, x, y):
    left, top, width, height = RECT[key]
    return ((left + width*x)/SIZE, 1-(top + height*y)/SIZE)
