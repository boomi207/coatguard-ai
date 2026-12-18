
from pathlib import Path
from PIL import Image

DATASET_DIR = Path("dataset")

for category in ["clean", "defective"]:
    folder = DATASET_DIR / category
    valid_count = 0
    invalid_count = 0

    for image_path in folder.iterdir():
        if not image_path.is_file():
            continue

        try:
            with Image.open(image_path) as img:
                img.verify()
            valid_count += 1
            print(f"Valid: {image_path.name}")

        except Exception:
            invalid_count += 1
            print(f"Invalid: {image_path.name}")

    print(f"\n{category.upper()} SUMMARY")
    print("Valid images:", valid_count)
    print("Invalid images:", invalid_count)
    print("-" * 30)
