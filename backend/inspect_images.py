
from pathlib import Path
from PIL import Image

for category in ["clean", "defective"]:
    folder = Path("dataset") / category

    print(f"\n{category.upper()} IMAGES")

    for file in folder.iterdir():
        if file.is_file():
            with Image.open(file) as img:
                print(
                    f"{file.name} | "
                    f"Size: {img.size} | "
                    f"File: {file.stat().st_size} bytes"
                )
