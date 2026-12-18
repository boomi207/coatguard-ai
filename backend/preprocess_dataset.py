
from pathlib import Path
from PIL import Image
import numpy as np

INPUT_DIR = Path("dataset_prepared")
OUTPUT_DIR = Path("dataset_processed")

categories = ["clean", "defective"]

for category in categories:
    input_folder = INPUT_DIR / category
    output_folder = OUTPUT_DIR / category

    output_folder.mkdir(parents=True, exist_ok=True)

    for image_path in input_folder.glob("*"):
        if not image_path.is_file():
            continue

        with Image.open(image_path) as img:
            img = img.convert("RGB")
            img = img.resize((224, 224))

            image_array = np.array(img, dtype=np.float32) / 255.0

            output_path = output_folder / f"{image_path.stem}.npy"
            np.save(output_path, image_array)

            print(f"Processed: {category}/{image_path.name}")

print("\nImage preprocessing completed!")
